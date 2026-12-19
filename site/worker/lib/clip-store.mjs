// The clip host's bucket, through R2's S3 API: the few calls the deploy's
// upload and the prune by hand make.
//
// The clips are served from the R2 bucket phonometry-media at its custom
// domain (README, "Where the clips are served from"), each under a
// content-addressed key, `<stem>.<16 hex>.webm` (site/src/lib/clip-name.mjs).
// A key is written once, by the deploy that first stages its bytes, with
// `If-None-Match: *` so that R2 refuses to overwrite it, and never again.
//
// The requests are signed with AWS Signature Version 4 written here on
// node:crypto, about eighty lines held to the published test vectors
// (test/clip-store.test.mjs), so the job that holds the Cloudflare
// credentials gains no dependency to install. Credentials come from the
// environment only, CF_PHONOMETRY_CLIPS_KEY_ID and CF_PHONOMETRY_CLIPS_SECRET
// (an R2 token's Access Key ID and Secret Access Key), and go into the
// signature only. An error says the method, the key, the status and the S3
// error code, and nothing more: R2's error bodies can echo the access key id
// and the whole string-to-sign, so no body and no header is ever printed.
import { createHash, createHmac } from 'node:crypto';

import { ACCOUNT_ID } from './cloudflare.mjs';

/** The bucket the clip host serves. */
export const BUCKET = 'phonometry-media';

/** R2's S3 endpoint for the Phonometry account. */
export const ENDPOINT = `https://${ACCOUNT_ID}.r2.cloudflarestorage.com`;

/** The environment variables the credentials are read from. */
export const KEY_ID_VARIABLE = 'CF_PHONOMETRY_CLIPS_KEY_ID';
export const SECRET_VARIABLE = 'CF_PHONOMETRY_CLIPS_SECRET';

/** What every uploaded clip is served with. */
export const CLIP_CACHE_CONTROL = 'public, max-age=31536000, immutable';
export const CLIP_CONTENT_TYPE = 'video/webm';

/** A key this module will name: the clip host holds nothing else. */
const SAFE_KEY = /^[A-Za-z0-9_][A-Za-z0-9_.-]*$/;

/** SHA-256 of nothing, the payload hash of a request without a body. */
export const EMPTY_SHA256 = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855';

const sha256 = (data) => createHash('sha256').update(data).digest('hex');
const hmac = (key, data) => createHmac('sha256', key).update(data).digest();

/** RFC 3986 encoding as SigV4 wants it: every byte but the unreserved, `/` kept when asked. */
export function uriEncode(text, { keepSlash = false } = {}) {
	return [...Buffer.from(text, 'utf8')]
		.map((byte) => {
			const char = String.fromCharCode(byte);
			if (/[A-Za-z0-9\-._~]/.test(char) || (keepSlash && char === '/')) return char;
			return `%${byte.toString(16).toUpperCase().padStart(2, '0')}`;
		})
		.join('');
}

/**
 * Signs a request with AWS Signature Version 4.
 *
 * @param {object} request
 * @param {string} request.method
 * @param {URL} request.url Path and query as sent (the path is encoded here, once).
 * @param {Record<string, string>} request.headers Every header to sign, `host` added here.
 * @param {string} request.payloadHash Hex SHA-256 of the body, or `UNSIGNED-PAYLOAD`.
 * @param {{keyId: string, secret: string}} credentials
 * @param {{region: string, service: string, date: Date}} scope
 * @returns {{headers: Record<string, string>, canonicalRequest: string, stringToSign: string, signature: string}}
 */
export function signRequest({ method, url, headers, payloadHash }, { keyId, secret }, { region, service, date }) {
	const amzDate = date.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
	const day = amzDate.slice(0, 8);
	const all = { ...headers, host: url.host, 'x-amz-date': amzDate };
	const names = Object.keys(all)
		.map((name) => name.toLowerCase())
		.sort();
	const lower = Object.fromEntries(Object.entries(all).map(([name, value]) => [name.toLowerCase(), String(value).trim().replace(/\s+/g, ' ')]));
	const query = [...url.searchParams]
		.map(([name, value]) => [uriEncode(name), uriEncode(value)])
		.sort(([a, x], [b, y]) => (a === b ? (x < y ? -1 : 1) : a < b ? -1 : 1))
		.map(([name, value]) => `${name}=${value}`)
		.join('&');
	const path = decodeURIComponent(url.pathname);
	const signedHeaders = names.join(';');
	const canonicalRequest = [method, uriEncode(path, { keepSlash: true }), query, ...names.map((name) => `${name}:${lower[name]}`), '', signedHeaders, payloadHash].join('\n');
	const scopeText = `${day}/${region}/${service}/aws4_request`;
	const stringToSign = ['AWS4-HMAC-SHA256', amzDate, scopeText, sha256(canonicalRequest)].join('\n');
	const key = [day, region, service, 'aws4_request'].reduce((acc, part) => hmac(acc, part), `AWS4${secret}`);
	const signature = createHmac('sha256', key).update(stringToSign).digest('hex');
	return {
		headers: { ...all, authorization: `AWS4-HMAC-SHA256 Credential=${keyId}/${scopeText}, SignedHeaders=${signedHeaders}, Signature=${signature}` },
		canonicalRequest,
		stringToSign,
		signature,
	};
}

/** A failed call: what was asked and the answer's status and S3 code, never its body or headers. */
export class ClipStoreError extends Error {
	constructor(method, key, status, code) {
		super(`${method} ${key || BUCKET}: HTTP ${status}${code ? ` ${code}` : ''}`);
		this.status = status;
		this.code = code;
	}
}

/**
 * The S3 error code of an answer, read from its body and nothing else kept.
 *
 * @param {Response} response
 * @returns {Promise<string | undefined>} A bare code such as `SignatureDoesNotMatch`.
 */
async function errorCode(response) {
	const body = await response.text().catch(() => '');
	const code = /<Code>([A-Za-z0-9.]{1,64})<\/Code>/.exec(body)?.[1];
	return code;
}

/**
 * The credentials in the environment.
 *
 * @param {Record<string, string | undefined>} env
 * @returns {{keyId: string, secret: string}}
 * @throws {Error} Naming the variable that is unset, never a value.
 */
export function credentialsFrom(env) {
	const keyId = env[KEY_ID_VARIABLE]?.trim();
	const secret = env[SECRET_VARIABLE]?.trim();
	const unset = [!keyId && KEY_ID_VARIABLE, !secret && SECRET_VARIABLE].filter(Boolean);
	if (unset.length > 0) throw new Error(`set ${unset.join(' and ')} (an R2 token of the Phonometry account for ${BUCKET})`);
	return { keyId, secret };
}

/** The bare MD5 of an ETag, its quotes off. */
const bareEtag = (etag) => (etag ?? '').replace(/^W\//, '').replaceAll('"', '').toLowerCase();

/** The text of one element of an XML fragment, entities decoded. */
const element = (xml, name) =>
	new RegExp(`<${name}>([^<]*)</${name}>`)
		.exec(xml)?.[1]
		.replaceAll('&lt;', '<')
		.replaceAll('&gt;', '>')
		.replaceAll('&quot;', '"')
		.replaceAll('&apos;', "'")
		.replaceAll('&amp;', '&');

/**
 * A client for the bucket.
 *
 * @param {object} options
 * @param {{keyId: string, secret: string}} options.credentials
 * @param {typeof fetch} [options.fetchImpl]
 * @param {string} [options.endpoint]
 * @param {string} [options.bucket]
 * @param {() => Date} [options.now]
 */
export function clipStore({ credentials, fetchImpl = fetch, endpoint = ENDPOINT, bucket = BUCKET, now = () => new Date() }) {
	const send = (method, key, { query = {}, headers = {}, body } = {}) => {
		if (key && !SAFE_KEY.test(key)) throw new Error(`"${key}" is not a key of the clip host`);
		const url = new URL(`${endpoint}/${bucket}/${key ?? ''}`);
		for (const [name, value] of Object.entries(query)) url.searchParams.set(name, value);
		const payloadHash = body ? sha256(body) : EMPTY_SHA256;
		const signed = signRequest({ method, url, headers: { ...headers, 'x-amz-content-sha256': payloadHash }, payloadHash }, credentials, { region: 'auto', service: 's3', date: now() });
		const { host, ...sent } = signed.headers;
		return fetchImpl(url, { method, headers: sent, body, redirect: 'manual' });
	};

	return {
		/**
		 * A key's size and ETag, or null when the bucket lacks it.
		 *
		 * @param {string} key
		 * @returns {Promise<{size: number, etag: string} | null>}
		 */
		async headClip(key) {
			const response = await send('HEAD', key);
			if (response.status === 404) return null;
			if (response.status !== 200) throw new ClipStoreError('HEAD', key, response.status);
			return { size: Number(response.headers.get('content-length')), etag: bareEtag(response.headers.get('etag')) };
		},

		/**
		 * Writes a clip under a key the bucket does not hold yet.
		 *
		 * @param {string} key The content-addressed name.
		 * @param {Uint8Array} bytes
		 * @param {string} stem The clip's own name without `.webm`, the name a saved copy gets.
		 * @returns {Promise<'uploaded' | 'present'>} `present` when the key was there already
		 *   (R2 answers 412 to `If-None-Match: *`), which the caller verifies.
		 */
		async putClip(key, bytes, stem) {
			const response = await send('PUT', key, {
				body: bytes,
				headers: {
					'if-none-match': '*',
					'content-type': CLIP_CONTENT_TYPE,
					'cache-control': CLIP_CACHE_CONTROL,
					'content-disposition': `inline; filename="${stem}.webm"`,
				},
			});
			if (response.status === 200) {
				await response.body?.cancel();
				return 'uploaded';
			}
			if (response.status === 412) {
				await response.body?.cancel();
				return 'present';
			}
			throw new ClipStoreError('PUT', key, response.status, await errorCode(response));
		},

		/**
		 * Every key of the bucket.
		 *
		 * @returns {Promise<{key: string, size: number, etag: string, lastModified: Date}[]>}
		 */
		async listClips() {
			const found = [];
			let token;
			do {
				const query = { 'list-type': '2', 'max-keys': '1000', ...(token ? { 'continuation-token': token } : {}) };
				const response = await send('GET', '', { query });
				if (response.status !== 200) throw new ClipStoreError('LIST', '', response.status, await errorCode(response));
				const xml = await response.text();
				for (const [, entry] of xml.matchAll(/<Contents>([\s\S]*?)<\/Contents>/g)) {
					found.push({ key: element(entry, 'Key'), size: Number(element(entry, 'Size')), etag: bareEtag(element(entry, 'ETag')), lastModified: new Date(element(entry, 'LastModified')) });
				}
				token = element(xml, 'IsTruncated') === 'true' ? element(xml, 'NextContinuationToken') : undefined;
			} while (token);
			return found;
		},

		/**
		 * Deletes a key.
		 *
		 * @param {string} key
		 */
		async deleteClip(key) {
			const response = await send('DELETE', key);
			if (response.status !== 204 && response.status !== 200) throw new ClipStoreError('DELETE', key, response.status, await errorCode(response));
			await response.body?.cancel();
		},
	};
}

/** The MD5 of some bytes in hex: the ETag R2 gives an object written in one PUT. */
export const md5 = (bytes) => createHash('md5').update(bytes).digest('hex');
