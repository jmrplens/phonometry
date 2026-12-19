// The clip host's bucket through R2's S3 API (lib/clip-store.mjs): the
// Signature Version 4 written on node:crypto, held to the vectors AWS
// publishes, and the calls on a recorded bucket, none of which may let a
// credential into an error or a log line.
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import { ACCOUNT_ID } from '../lib/cloudflare.mjs';
import { BUCKET, CLIP_CACHE_CONTROL, EMPTY_SHA256, ENDPOINT, clipStore, credentialsFrom, md5, signRequest, uriEncode } from '../lib/clip-store.mjs';

describe('Signature Version 4, on the published vectors', () => {
	// The AWS Signature Version 4 test suite (aws-sig-v4-test-suite): its
	// credentials, its date and the signature each request is given.
	const suite = { keyId: 'AKIDEXAMPLE', secret: 'wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY' };
	const at = { region: 'us-east-1', service: 'service', date: new Date('2015-08-30T12:36:00Z') };
	const sign = (method, url, credentials = suite, scope = at, headers = {}, payloadHash = EMPTY_SHA256) =>
		signRequest({ method, url: new URL(url), headers, payloadHash }, credentials, scope);

	test('get-vanilla', () => {
		const signed = sign('GET', 'https://example.amazonaws.com/');
		assert.equal(signed.canonicalRequest, `GET\n/\n\nhost:example.amazonaws.com\nx-amz-date:20150830T123600Z\n\nhost;x-amz-date\n${EMPTY_SHA256}`);
		assert.equal(signed.signature, '5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31');
		assert.equal(
			signed.headers.authorization,
			'AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20150830/us-east-1/service/aws4_request, SignedHeaders=host;x-amz-date, Signature=5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31',
		);
	});

	test('get-vanilla-query-order-key-case', () => {
		assert.equal(sign('GET', 'https://example.amazonaws.com/?Param2=value2&Param1=value1').signature, 'b97d918cfa904a5beff61c982a1b6f458b799221646efd99d3219ec94cdf2500');
	});

	test('post-vanilla', () => {
		assert.equal(sign('POST', 'https://example.amazonaws.com/').signature, '5da7c1a2acd57cee7505fc6676e4e544621c30862966e37dddb68e92efbe5d6b');
	});

	// The S3 examples of the Signature Version 4 guide for S3
	// (sig-v4-header-based-auth): an object read with a range, an object
	// written with a body and a storage class, and two bucket reads.
	const s3 = { keyId: 'AKIAIOSFODNN7EXAMPLE', secret: 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY' };
	const s3At = { region: 'us-east-1', service: 's3', date: new Date('2013-05-24T00:00:00Z') };
	const host = 'https://examplebucket.s3.amazonaws.com';

	test('S3: GET Object with a range', () => {
		const signed = sign('GET', `${host}/test.txt`, s3, s3At, { range: 'bytes=0-9', 'x-amz-content-sha256': EMPTY_SHA256 });
		assert.equal(signed.signature, 'f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41');
	});

	test('S3: PUT Object, a $ in the key encoded once', () => {
		const payload = '44ce7dd67c959e0d3524ffac1771dfbba87d2b6b4b4e99e42034a8b803f8b072';
		const signed = sign('PUT', `${host}/test$file.text`, s3, s3At, { date: 'Fri, 24 May 2013 00:00:00 GMT', 'x-amz-storage-class': 'REDUCED_REDUNDANCY', 'x-amz-content-sha256': payload }, payload);
		assert.match(signed.canonicalRequest, /^PUT\n\/test%24file\.text\n/);
		assert.equal(signed.signature, '98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd');
	});

	test('S3: GET Bucket Lifecycle and GET Bucket (List Objects)', () => {
		const headers = { 'x-amz-content-sha256': EMPTY_SHA256 };
		assert.equal(sign('GET', `${host}/?lifecycle`, s3, s3At, headers).signature, 'fea454ca298b7da1c68078a5d1bdbfbbe0d65c699e0f91ac7a200a0136783543');
		assert.equal(sign('GET', `${host}/?max-keys=2&prefix=J`, s3, s3At, headers).signature, '34b48302e7b5fa45bde8084f4b7868a86f0a534bc59db6670ed5711ef69dc6f7');
	});

	test('the encoding keeps the unreserved characters and nothing else', () => {
		assert.equal(uriEncode('a-b_c.d~e f/g+é'), 'a-b_c.d~e%20f%2Fg%2B%C3%A9');
		assert.equal(uriEncode('/a b/c', { keepSlash: true }), '/a%20b/c');
	});
});

/** Credentials no output may carry. */
const KEY_ID = 'AKIDNEVERPRINTED0001';
const SECRET = 'secret-never-printed-0123456789abcdef';
const credentials = { keyId: KEY_ID, secret: SECRET };

/** A recorded bucket: each request is kept and answered by `answer`. */
function bucket(answer) {
	const asked = [];
	const fetchImpl = async (url, init) => {
		asked.push({ url: String(url), method: init.method, headers: init.headers, body: init.body });
		return answer({ url: new URL(url), method: init.method, headers: init.headers });
	};
	return { asked, store: clipStore({ credentials, fetchImpl, now: () => new Date('2026-12-19T10:00:00Z') }) };
}

/** What R2 answers a request signed with the wrong secret, as recorded: the key id and the string-to-sign echoed. */
const SIGNATURE_DOES_NOT_MATCH = `<?xml version="1.0" encoding="UTF-8"?><Error><Code>SignatureDoesNotMatch</Code><Message>The request signature we calculated does not match the signature you provided. Check your secret access key and signing method.</Message><AWSAccessKeyId>${KEY_ID}</AWSAccessKeyId><StringToSign>AWS4-HMAC-SHA256\n20261219T100000Z\n20261219/auto/s3/aws4_request\n0123</StringToSign><SignatureProvided>${'ab'.repeat(32)}</SignatureProvided></Error>`;

describe('the calls', () => {
	test('the endpoint is the Phonometry account, the bucket phonometry-media, the region auto', async () => {
		assert.equal(ENDPOINT, `https://${ACCOUNT_ID}.r2.cloudflarestorage.com`);
		assert.equal(BUCKET, 'phonometry-media');
		const { asked, store } = bucket(() => new Response(null, { status: 404 }));
		assert.equal(await store.headClip('anim_x.0123abcd0123abcd.webm'), null);
		assert.equal(asked[0].url, `${ENDPOINT}/phonometry-media/anim_x.0123abcd0123abcd.webm`);
		assert.equal(asked[0].method, 'HEAD');
		assert.match(asked[0].headers.authorization, /^AWS4-HMAC-SHA256 Credential=AKIDNEVERPRINTED0001\/20261219\/auto\/s3\/aws4_request, SignedHeaders=host;x-amz-content-sha256;x-amz-date, Signature=[0-9a-f]{64}$/);
		assert.ok(!JSON.stringify(asked).includes(SECRET), 'the secret is never sent');
	});

	test('a key there gives its size and its bare ETag', async () => {
		const { store } = bucket(() => new Response(null, { status: 200, headers: { 'content-length': '6', etag: '"ABCDEF0123"' } }));
		assert.deepEqual(await store.headClip('anim_x.0123abcd0123abcd.webm'), { size: 6, etag: 'abcdef0123' });
	});

	test('a PUT sends If-None-Match, the type, a year of cache and the clip\'s own name, and signs the body', async () => {
		const { asked, store } = bucket(() => new Response('', { status: 200 }));
		const bytes = Buffer.from('a clip');
		assert.equal(await store.putClip('anim_x_es.0123abcd0123abcd.webm', bytes, 'anim_x_es'), 'uploaded');
		const { headers, method, body } = asked[0];
		assert.equal(method, 'PUT');
		assert.equal(body, bytes);
		assert.equal(headers['if-none-match'], '*');
		assert.equal(headers['content-type'], 'video/webm');
		assert.equal(headers['cache-control'], CLIP_CACHE_CONTROL);
		assert.equal(CLIP_CACHE_CONTROL, 'public, max-age=31536000, immutable');
		assert.equal(headers['content-disposition'], 'inline; filename="anim_x_es.webm"');
		assert.match(headers.authorization, /SignedHeaders=cache-control;content-disposition;content-type;host;if-none-match;x-amz-content-sha256;x-amz-date,/);
		assert.notEqual(headers['x-amz-content-sha256'], EMPTY_SHA256);
	});

	test('a 412 to a PUT is a key another run wrote, for the caller to read back', async () => {
		const { store } = bucket(() => new Response('<Error><Code>PreconditionFailed</Code></Error>', { status: 412 }));
		assert.equal(await store.putClip('anim_x.0123abcd0123abcd.webm', Buffer.from('x'), 'anim_x'), 'present');
	});

	test('a refused signature names the key, the status and the code, and no credential', async () => {
		const { store } = bucket(() => new Response(SIGNATURE_DOES_NOT_MATCH, { status: 403, headers: { 'x-amz-id': KEY_ID } }));
		const error = await store.putClip('anim_x.0123abcd0123abcd.webm', Buffer.from('x'), 'anim_x').catch((thrown) => thrown);
		assert.equal(error.message, 'PUT anim_x.0123abcd0123abcd.webm: HTTP 403 SignatureDoesNotMatch');
		const said = `${error.message}\n${error.stack}\n${JSON.stringify(error)}`;
		for (const secret of [KEY_ID, SECRET, 'StringToSign', 'aws4_request']) assert.ok(!said.includes(secret), `${secret} in the error`);
		const head = bucket(() => new Response(null, { status: 403 }));
		await assert.rejects(head.store.headClip('anim_x.0123abcd0123abcd.webm'), { message: 'HEAD anim_x.0123abcd0123abcd.webm: HTTP 403' });
	});

	test('a key that is not one of the clip host\'s is refused before any request', async () => {
		const { asked, store } = bucket(() => new Response(null, { status: 404 }));
		for (const key of ['../other', 'a/b.webm', '.hidden', 'a b.webm']) {
			await assert.rejects(store.headClip(key), /is not a key of the clip host/);
		}
		assert.equal(asked.length, 0);
	});

	test('the listing follows its continuation token', async () => {
		const page = (keys, next) =>
			`<ListBucketResult><IsTruncated>${next ? 'true' : 'false'}</IsTruncated>${next ? `<NextContinuationToken>${next}</NextContinuationToken>` : ''}${keys
				.map((key) => `<Contents><Key>${key}</Key><Size>3</Size><ETag>&quot;abc&quot;</ETag><LastModified>2026-06-01T00:00:00.000Z</LastModified></Contents>`)
				.join('')}</ListBucketResult>`;
		const { asked, store } = bucket(({ url }) => new Response(url.searchParams.get('continuation-token') ? page(['b.webm']) : page(['a.webm'], 'tok/1='), { status: 200 }));
		const listed = await store.listClips();
		assert.deepEqual(listed.map(({ key, size, etag }) => [key, size, etag]), [['a.webm', 3, 'abc'], ['b.webm', 3, 'abc']]);
		assert.equal(listed[0].lastModified.toISOString(), '2026-06-01T00:00:00.000Z');
		assert.equal(new URL(asked[1].url).searchParams.get('continuation-token'), 'tok/1=');
		assert.equal(new URL(asked[0].url).searchParams.get('list-type'), '2');
	});

	test('a delete answers 204', async () => {
		const { asked, store } = bucket(() => new Response(null, { status: 204 }));
		await store.deleteClip('anim_x.webm');
		assert.equal(asked[0].method, 'DELETE');
	});
});

describe('the credentials', () => {
	test('read from the two variables, and a missing one named without any value', () => {
		assert.deepEqual(credentialsFrom({ CF_PHONOMETRY_CLIPS_KEY_ID: ' id ', CF_PHONOMETRY_CLIPS_SECRET: 's' }), { keyId: 'id', secret: 's' });
		assert.throws(() => credentialsFrom({ CF_PHONOMETRY_CLIPS_KEY_ID: KEY_ID }), (error) => error.message.includes('CF_PHONOMETRY_CLIPS_SECRET') && !error.message.includes(KEY_ID));
		assert.throws(() => credentialsFrom({}), /CF_PHONOMETRY_CLIPS_KEY_ID and CF_PHONOMETRY_CLIPS_SECRET/);
	});

	test('the ETag of one PUT is the MD5 of the bytes', () => {
		assert.equal(md5(Buffer.from('')), 'd41d8cd98f00b204e9800998ecf8427e');
	});
});
