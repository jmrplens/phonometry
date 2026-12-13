---
title: "About"
description: "About phonometry: who maintains it, how each metric is built from its governing standard and checked in CI, how to report an error and how to cite it."
---

This page exists because a library that asks you to trust its numbers owes you
the name of the person behind them, the method those numbers come from, and a
way to tell me when one of them is wrong.

## Who maintains phonometry

I am José Manuel Requena Plens. I wrote phonometry (originally released as
PyOctaveBand) and I maintain it: the implementations, the test suite, this
documentation site and the releases. There is no company behind it and no team,
so if something on this site is wrong, it is mine to fix.

You can verify who I am through any of these:

- **ORCID:** [0000-0003-1250-6212](https://orcid.org/0000-0003-1250-6212)
- **Google Scholar:** [scholar.google.com/citations?user=9b0kPaUAAAAJ](https://scholar.google.com/citations?user=9b0kPaUAAAAJ)
- **ResearchGate:** [Jose Requena Plens](https://www.researchgate.net/profile/Jose-Requena-Plens-2)
- **GitHub:** [@jmrplens](https://github.com/jmrplens)
- **Personal site:** [jmrp.io](https://jmrp.io)

The same identity is also published on
[MathWorks File Exchange](https://www.mathworks.com/matlabcentral/profile/authors/5890853),
[LinkedIn](https://www.linkedin.com/in/jmrplens),
[Mastodon](https://mstdn.jmrp.io/@jmrplens) and
[Keyoxide](https://keyoxide.org/0A993B268654DBBA52B7E8D3FCF653391E2C91FC),
where the OpenPGP key that signs my work is listed.

My background is in acoustics and in signal processing, and it is on the
record rather than self-described: I trained as a Telecommunications Engineer
specialised in Sound and Image at the Universidad de Alicante (2011-2018),
took the MSc in Acoustics Engineering at the Universitat Politècnica de
València (2018-2019), and worked as an acoustics researcher at the UPV from
2019 to 2023, publishing there on acoustic metasurfaces, sound diffusers and
acoustic field prediction; the papers are listed under the Google Scholar and
ORCID profiles above.

The library grew out of the measurement side of that acoustics research: I
kept needing octave-band levels and sound level meter quantities that I could
defend against a tolerance table, so I built them once, properly, instead of
re-deriving them for each project.

## History

I published the code on GitHub in June 2020 as PyOctave, an octave-band and
fractional-octave-band filter for signals in the time domain, and renamed it
PyOctaveBand that July. Its first release on PyPI, PyOctaveBand 1.0.1, came
in January 2026. In July 2026, with release 3.0.0, the library took the name
phonometry. PyOctaveBand stays on PyPI as a shim pinned to phonometry 3.x
(`phonometry>=3.0.0,<4`), and acoustic-toolbox, the community successor to
python-acoustics, depends on it; a project that installs the shim gets 3.x
and cannot install 4.x beside it. Every release of the library since 2.0.0,
published that same July, is archived on Zenodo under one concept DOI, the
one given below under Cite this software. A paper describing the library has
been submitted to the Journal of Open Source Software, where it is still
pending. phonometry 4.0.0, released on 17 November 2026, is a hard break with
3.x, and the [upgrading guide](/start/upgrading/) maps every old name to its
new one. Since 20 November 2026 this documentation is served at
phonometry.dev; until then it was published at docs.jmrp.io/phonometry, and
every address there now answers with a permanent redirect to the same page
here. Since 21 November 2026 phonometry is also on conda-forge.

## How I build the library

The method is the whole point of the project, and it is deliberately narrow:

1. **I implement each metric from the text of its governing standard**, clause
   by clause, rather than from a secondary description of it or from another
   implementation. When a formula is ambiguous, the ambiguity is resolved from
   the document itself or from the physics, and the reading I chose is written
   down.
2. **I transcribe the standard's own reference values into the test suite.**
   Where a standard publishes a worked example, a tolerance table or a set of
   nominal responses (the IEC 61672-1 Table 3 weighting values, its Table 4
   tone-burst responses, the IEC 61260-1 Table 1 filter limits, the ISO 226
   Annex B contours, and so on), those numbers become the expected values of
   real tests.
3. **CI enforces them on every change.** A regression that moves a computed
   value outside the standard's acceptance limit fails the build, so the claim
   cannot quietly stop being true between releases.

Not every standard publishes a numerical example. Where one does not, the
implementation is anchored to the closed-form expressions in the normative text
and pinned with a case synthesized to a known result, which is a weaker
guarantee than a transcribed worked example. Those checks say so in the
[conformance report](/reference/conformance/), in the expected-value
cell itself rather than as a separate flag you could filter on: the phrase to
look for is "closed form" or "analytic". I would rather say that plainly than
round it up, and I would rather you knew which kind of evidence you are
holding: a closed-form check proves the implementation agrees with the
equations as written and cannot catch a misreading of the clause those
equations came from. That is why the
[errata registry](/reference/errata/) exists beside it.

I use AI tools to draft code, tests and documentation. The reading of each
standard, the decisions and the review are mine, and I answer for everything
that enters the library. A draft has to reach the same numbers whoever wrote
it: where a standard prints worked examples, tables or tolerances, those
numbers are the expected values, transcribed from the standard and not taken
from what the code returns. A metric that is implemented wrongly does not
reproduce them: the tests that hold those numbers fail, as does any
conformance check that exercises that metric (not every metric has one), and
CI turns red. I do not merge a change in that state, and the release workflow
does not publish one: it stops unless CI has passed on that exact commit, and
it runs every conformance check again on the built package before it uploads
anything.

What that cannot catch is an error in a case no printed number exercises, or a
clause I misread when its only check is a closed form, because the test then
repeats the misreading. Against those there are my own review; the
[conformance report](/reference/conformance/), which names the clause behind
each check so that anyone can look it up; the
[errata registry](/reference/errata/), which records the reading I took where
the printed text is wrong or ambiguous; and the reader who
[tells me a number is wrong](#reporting-an-error).

The numbers are public: the conformance report lists, per check, the standard
and clause, the normative expected value, the value the library actually
computes, the delta and a pass or fail verdict; it is regenerated by CI on
every pull request, so it cannot drift from the code.
[Why phonometry](/start/why-phonometry/) walks through the
method on a single worked case (time weighting under IEC 61672-1:2013) if you
want to see it applied end to end before trusting it in general.

## Reporting an error

Please report it. A wrong number that nobody tells me about stays wrong.

Open an issue at
[github.com/jmrplens/phonometry/issues](https://github.com/jmrplens/phonometry/issues).
The most useful report gives me the standard and clause you are checking
against, the expected value, the value phonometry produced, and a short snippet
that reproduces it. If you cannot share the signal, the parameters alone are
usually enough for me to rebuild a case.

If an issue tracker is not an option for you, write to me directly at
[mail@jmrp.io](mailto:mail@jmrp.io); the issue is still the better channel,
because the report and the fix stay public next to the code they concern.

That includes errors you find in the standards themselves. Re-deriving formulas
and recomputing worked examples from the source documents occasionally turns up
defects in the sources: misprints, worked examples that contradict their own
normative clauses, ambiguous wording. I do not silently work around those. Each
confirmed case is recorded in the
[errata registry](/reference/errata/) with the location, the
evidence, the reading the library implements, and whether it has been reported
to the issuing body. It is maintained as
[`docs/ERRATA.md`](https://github.com/jmrplens/phonometry/blob/main/docs/ERRATA.md)
in the repository and transplanted into the site at build time, so the two
cannot disagree. The registry covers standards
(ISO, IEC, EN), guidance documents and technical reports, textbooks and journal
papers alike. If you disagree with one of those readings, that is exactly the
kind of issue I want to receive.

## Cite this software

If phonometry contributed to published work, please cite it. The archived
record and its DOI are on Zenodo:

**[doi.org/10.5281/zenodo.21215280](https://doi.org/10.5281/zenodo.21215280)**

That is the concept DOI: it always resolves to the most recent archived
release, and each release also has its own version DOI on the same record. Cite
the version you actually ran.

APA:

> Requena-Plens, J. M. (2026). *phonometry: acoustic measurement, analysis and
> prediction for Python (formerly PyOctaveBand)* (Version 4.1.0)
> [Computer software]. https://doi.org/10.5281/zenodo.21215280

BibTeX:

```bibtex
@software{requenaplens_phonometry,
  author  = {Requena-Plens, Jos{\'e} M.},
  title   = {phonometry: acoustic measurement, analysis and prediction for
             Python (formerly PyOctaveBand)},
  year    = {2026},
  version = {4.1.0},
  doi     = {10.5281/zenodo.21215280},
  url     = {https://phonometry.dev/},
  license = {MIT}
}
```

Both entries are derived from
[`CITATION.cff`](https://github.com/jmrplens/phonometry/blob/main/CITATION.cff)
in the repository, which is the authoritative metadata and the file GitHub and
Zenodo read. If you use a reference manager, import that file rather than
copying the block above, and adjust the version and year to the release you
used.

## Licence

phonometry is released under the
[MIT licence](https://github.com/jmrplens/phonometry/blob/main/LICENSE), so you
can use it in commercial and academic work, modify it and redistribute it, as
long as the copyright notice and the licence text travel with it. Data bundled
from a third party keeps its source's terms: the EASA Aircraft Noise and
Performance (ANP) tables, for one, are reproduced under EASA's notice that
authorises reproduction provided the source is acknowledged, as their
[provenance note](https://github.com/jmrplens/phonometry/blob/main/src/phonometry/aircraft/data/anp/PROVENANCE.md)
records. The software is provided without warranty: it is verified against
the standards it implements, as described above, but it is not a calibrated
instrument and it carries no accreditation. Deciding whether a result is fit
for your purpose remains yours.

Concretely, for the laboratories and consultancies this is mostly written for:
the library computes and documents, it does not measure, so **traceability
stays with the hardware chain**: a calibrator and a microphone with valid
certificates, and type-approved instrumentation wherever the measurement has
legal effect. Accreditation bodies expect **calculation software to be
validated for its intended use, with the record retained**, and the artefact
for that is the conformance report of the exact version that ran: pin the
version, archive its report with the measurement data, and keep the errata
registry alongside, since it documents every place where the implemented
reading differs from a printed source. And the uncertainty machinery propagates
what you give it: the calibrator tolerance and the pre/post drift are still
yours to enter.

The standards themselves are copyrighted by their issuing bodies and are not
redistributed here. This documentation cites clauses and reference values as
needed to explain and verify the implementations; it is not a substitute for
buying the documents.

## Where to go from here

If you have read this far and want to start using it,
[Getting Started](/start/getting-started/) installs the library and
runs a first calibrated analysis, [What do you need to
measure?](/start/tasks/) finds the page for a particular job, and
[All guides](/start/guides/) is the map of the whole library grouped
by topic. If you arrived to check a number rather than to install anything, the
[conformance report](/reference/conformance/) and the [errata
registry](/reference/errata/) are the two pages that answer that.
And if the project is useful to you,
[Support the project](/start/support/) says how to help, starting
with the sources it still lacks.
