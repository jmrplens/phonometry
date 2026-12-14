← [Documentation index](../README.md)

# Documentation and figures

This page governs what a reader of phonometry sees outside the code: the guides of the site, their Spanish twins and the copies written from them, the GitHub edition under `docs/` among them; the code fences those pages print; the figures, plates, fiches and clips the generators draw, and the `.plot()` code that draws them; how a record shows itself in a notebook; the published catalogues pages; the errata register; the frames of a clip, held to the figure gates before it is encoded, and the device its field steps on; the install commands a page prints; the description a search result shows for each page; how much HTML a page may weigh; the processes a page may start; which schema.org properties its structured data may use; what of the bibliography is written by hand; how a check that walks `docs/` tells the GitHub edition from the files written there by hand; and the credit a page gives the measured data it reads. Read it before you add or change a guide, a figure or a renderer, an animation, an errata entry or an install command. The signature of `.plot()` and where a renderer imports matplotlib are API rules ([A28](api.md#a28), [A10](api.md#a10)); the slope of a subscript, in a docstring or on a plate, is set by [D16 to D21](docstrings.md#d16); the wording of the prose itself is in [prose.md](prose.md). Examples that import from `phonometry._plot`, `phonometry._i18n` or `phonometry._internal` stand for code inside the package, where the import is relative ([A11](api.md#a11)).

## Guides and the copies written from them

<a id="f1"></a>
### F1. Change a guide's English page and its Spanish twin together; its copies are generated from them

**Why.** The site page is the one source of a guide: the site build writes the Markdown copy published beside it and the llms files from it, and `make llms` writes its GitHub edition under `docs/`. While `docs/` held a third copy written by hand, a guide edit reached one copy at a time, and the copy said less than its page: at the last hand-written state, its 229 pages held about 30% fewer words than the pages they stood for, outside code, and 40 of them under half.

**Do**

```text
one commit edits site/src/content/docs/<route>.mdx and
site/src/content/docs/es/<route>.mdx, then runs make llms
```

**Don't**

```text
the English page fixed now and the Spanish twin later, or docs/<route>.md edited by hand
```

**Enforced by:** `site/scripts/check-i18n-parity.mjs`, `CI: guards-prose/llms`, review

**Exceptions.** The contributor guide (`docs/contributing/`) is repository-only: no site page, no Spanish twin. The source documents under `docs/` (the README, the curated API table, the errata registers) are written where they live ([F5](#f5)). `check-i18n-parity.mjs` proves each English page has a twin at the same path, not that a change reached both.

<a id="f2"></a>
### F2. Give every component a page uses a Markdown writer beside it

**Why.** `site/src/lib/agent-md/` writes a page as Markdown from its source, for the copy an agent reads: prose, tables, TeX and code keep their bytes, and each component is replaced by what its writer returns. A component with no writer would reach the copy as nothing, which is how the copies cut from the source by regular expressions lost every figure and table a component drew; and a prop the writer does not read is lost with it, as were the See also links fourteen guides passed to `SeeAlso` as a prop it never declared, which published an empty panel.

**Do**

```text
site/src/components/Catalogues.astro      the component
site/src/components/Catalogues.md.mjs     its writer: markdownFor({ tag, props, toMarkdown }),
                                          opening with a comment that says what it keeps
                                          and what it drops on purpose
```

**Don't**

```text
a new component imported by a guide with no <Name>.md.mjs beside it, or a prop
passed to a component whose writer does not list it in props
```

**Enforced by:** `site/scripts/check-markdown-writers.mjs`, `CI: docs.yml:build/markdown-writers`, `site/src/lib/agent-md/test/check-markdown-writers.test.mjs`, `CI: docs.yml:build/agent-md-tests`

**Exceptions.** A component that shows nothing a reader of the copy could use (a filter over a table the copy already writes, a script that reroutes old links) still has a writer, one that returns `""` and whose opening comment starts `<Name>: dropped on purpose.` and then says why, so the rule needs no list of exceptions. The layout's own components (`References`) are not imported by a page and have none. The GitHub edition under `docs/` is written by the same writers in their GitHub form, so a writer serves both: it carries no frontmatter, a figure as a `<picture>` with raw.githubusercontent.com URLs, a `<details>` as a collapsible block and an aside as a GitHub alert, and its references section is written from the frontmatter.

<a id="f3"></a>
### F3. Link every new guide from `docs/README.md`

**Why.** `docs/README.md` is the hand-kept front door of the GitHub edition under docs/; `make llms`, which writes the edition, fails while a page of it is not linked from the README or the README links a file that is not there. A new guide's route goes into `site/src/lib/agent-md/test/edition-routes.json` as well: `pnpm run test:agent-md` holds the pages of the edition to that list in both directions, so a page that joins or leaves the edition shows in the diff of its pull request.

**Do**

```markdown
- [Spatial sound decay in workrooms (ISO 14257, ISO 11690-3)](buildings/rooms/workroom-sound-decay.md): the spatial sound distribution curve of a workroom, the rate of spatial decay ...
```

**Don't**

```text
docs/buildings/rooms/workroom-sound-decay.md added, docs/README.md unchanged
```

**Enforced by:** `site/scripts/agent-md.mjs`, `site/src/lib/agent-md/edition.mjs`, `CI: guards-prose/llms`

<a id="f4"></a>
### F4. Register a new guide in `topics.mjs` and the guides index, counted in figures and words

**Why.** The site sidebar is not automatic: without `topics.mjs` the Astro build fails the page ('Failed to find the topic'), and the guides index carries the count of guides in figures and in words, in both languages (#676 took two CI rounds for this).

**Do**

```text
site/src/data/topics.mjs: the slug under its topic (no es/ prefix)
site/src/content/docs/start/guides.md and es/: the link, its one-line summary,
the count in figures (description and body) and in words
```

**Don't**

```text
The new .mdx page added alone, the sidebar assumed to find it.
```

**Enforced by:** `site/scripts/check-guides-index.mjs`, `CI: docs.yml:build/guides-index`

**Exceptions.** A guide that opens a new area also needs its `AREAS` entry in `scripts/generate_llms.py`, its section in `docs/README.md` and a 24x24 drawing in `site/src/data/icons.mjs` (look at the icon sheet at 16 px); renumber the guides index's JSON-LD positions top to bottom.

<a id="f5"></a>
### F5. Never edit a generated file by hand; change its source and regenerate it

**Why.** The pages of docs/ that stand for a page of the site are its GitHub edition, written from the page's source by `make llms` (`site/scripts/agent-md.mjs --docs`), and `docs/conformance.json` and `docs/CONFORMANCE.md` are written by `make conformance`: a hand edit of either is undone by the next run and fails the job that compares them, and a hand edit of the artifact passes a byte diff on one machine and breaks the site build.

**Do**

```text
edit site/src/content/docs/<route>.mdx and es/<route>.mdx, then make llms
change a conformance script, then make conformance
```

**Don't**

```text
edit docs/<route>.md or docs/conformance.json directly
```

**Enforced by:** `site/scripts/agent-md.mjs`, `scripts/check_conformance_artifact.py`, `make conformance`, `CI: guards-package/conformance-artifact`, `CI: guards-package/conformance`, `CI: guards-prose/llms`

**Exceptions.** A file of the edition opens with a comment that names the page it is written from. `docs/README.md`, the curated API table `docs/reference/api/index.md`, the errata registers `docs/ERRATA.md` and `docs/ERRATA.es.md` and `docs/contributing/` are written by hand.

<a id="f6"></a>
### F6. Never type a conformance count in prose; `make conformance` writes it

**Why.** Pages that typed the counts fell a release behind (the landing page said 427 checks while Why phonometry said 371; the READMEs put the standards at 'more than 250' against 365), and PyPI freezes a long description at upload. The check and the writer read one list of patterns, so a count in a matching sentence is rewritten in place. They read it line by line, so a count wrapped away from its noun is reported rather than left to go stale. And a count of standards is refused outright, beside conformance wording or, when it is the citation-group figure itself, in any sentence, bold, capitalised or before a no-break space as much as plain: the figure once published as one counted citation groups, a book cited at seven clauses seven times, so the claim names the normative designations and the further published sources instead.

**Do**

```bash
make conformance   # writes docs/CONFORMANCE.md, then the counts quoted from it
python scripts/check_conformance_claims.py
```

**Don't**

```text
Edit docs/CONFORMANCE.md, or type "1905 conformance checks" into a guide or .zenodo.json.
```

**Enforced by:** `scripts/check_conformance_claims.py`, `make conformance`, `CI: guards-package/conformance-claims`, `CI: guards-package/conformance`

**Exceptions.** Site page bodies import the counts from `site/src/data/conformance-stats.mjs` at build time; that module withholds `counts.citation_groups` and the site's content schema does not name it, so no page or component can print it. A new place a count is quoted needs a pattern in `CLAIMS` of the script and nothing else. Generated and historical files (`docs/CONFORMANCE.md`, `CHANGELOG.md`, `docs/ERRATA.md`, and the GitHub edition under `docs/`, which `make llms` writes from the site pages) are excluded from the rewriting. The refusal of a count of standards reads the files the rewriting reads (the site's guides, the other files of `docs/` written by hand, the root Markdown, `stub/README.md` and `.zenodo.json`) and `docs/CONFORMANCE.md`, the llms files and the banner. It does not read `CHANGELOG.md`, `docs/ERRATA.md` or `paper/paper.md`, the parked JOSS draft, which is revised on its own after the release.

<a id="f7"></a>
### F7. Put a site page's references in its frontmatter, never under a hand-written heading

**Why.** The layout renders the frontmatter `references:` with `id="references"`; a hand `## References` adds a second one and html-validate fails `no-dup-id`, on the English page only (the Spanish heading makes `id="referencias"`), and no local gate sees it short of building the site (#647).

**Do**

```markdown
---
references:
  - type: standard
    designation: ITU-R BS.468-4
    note: Clauses used: 2 and 3.
---
```

**Don't**

```markdown
## References

- ITU-R BS.468-4
```

**Enforced by:** `CI: docs.yml:build/build`, `site/scripts/check-structured-data.mjs`, `CI: docs.yml:build/structured-data`, `site/scripts/citations.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** The GitHub edition of a page, read on GitHub without the layout, prints the frontmatter references as its own section, written by `make llms`. Clauses used go in each reference's `note:`. A standard cited on several pages carries one designation on all of them, and an edition, a date or an annex that only one page needs goes in that page's note. The build refuses two designations of one body whose bases carry the same numbers in one year, whatever words surround them (`ECMA-418-2:2025` and `ECMA-418-2, 4th ed.`, or `Recomendación UIT-R BS.468-4` and `Recommendation ITU-R BS.468-4` on the Spanish pages), unless `SEPARATE_STANDARDS` in `site/src/lib/citations.mjs` lists them with the reason they are different documents. A work a standards body publishes names that body as its publisher, in either language: a reference whose publisher writes out a known body's name inside a longer one ("Official Journal of the European Union" for a directive of the EU) fails check:structured-data, and `citations.test.mjs` reads every page for it, unless `NOT_THE_BODY` in `site/src/lib/citations.mjs` lists the name with the reason it is another organization (the Publications Office of the European Union, which publishes the reports of the EU institutions). A standard a conformance check cites is a work the site cites too: the report's structured data names each one as the bibliography defines it, so the build fails until the guide that implements the check cites it, or `SAME_WORKS` in `site/src/lib/conformance-evidence.mjs` says, with the reason, which cited work it is (a national edition, a consolidated text).

<a id="f8"></a>
### F8. Give every `<ScopeClaim>` its `status`

**Why.** The component validates `status` at build time, so a bare `<ScopeClaim>` fails 'Build site' after twenty minutes of queue (three new guides, six pages, 2026-09-08).

**Do**

```markdown
<ScopeClaim status="covered" label="What this guide covers">...</ScopeClaim>
```

**Don't**

```markdown
<ScopeClaim>...</ScopeClaim>
```

**Enforced by:** `CI: docs.yml:build/build`

**Exceptions.** `label` is separate and optional: give it where the status varies in the panel (one of each in a guide's 'What this guide covers'), only on the first of a run of the same status, and omit it in an index's 'What this section does not cover'.

<a id="f9"></a>
### F9. Pass `<ThemeImage>` the plain figure name; it adds the language and theme suffixes

**Why.** The component appends `_es` and `_dark` from the page and refuses a source that already carries them ('would resolve to _es_es'), so a Spanish page copies the English `src` and translates only the `alt` (#763).

**Do**

```markdown
<ThemeImage src="workroom_spatial_decay.svg" alt="Decaimiento espacial del nivel..." />
```

**Don't**

```markdown
<ThemeImage src="workroom_spatial_decay_es.svg" alt="..." />
```

**Enforced by:** `CI: docs.yml:build/build`

<a id="f10"></a>
### F10. Link an API reference page by its hyphenated module slug

**Why.** `train_categories.py` publishes at `/reference/api/vibration/train-categories/`; a link written `train_categories` builds without a complaint and is a 404 on the site, and no gate sees it.

**Do**

```markdown
[train categories](/reference/api/vibration/train-categories/)
```

**Don't**

```markdown
[train categories](/reference/api/vibration/train_categories/)
```

**Enforced by:** review

**Exceptions.** The package folder keeps its own name (`reference/api/noise_control/...`); only the module segment is hyphenated. Check the slug against `ls site/src/content/docs/reference/api/<family>/`.

<a id="f11"></a>
### F11. Write only absolute URLs in README.md: it is the PyPI page

**Why.** PyPI renders the README and does not resolve relative links; images already use raw.githubusercontent.com URLs.

**Do**

```markdown
[Documentation](https://phonometry.dev/)
```

**Don't**

```markdown
[Documentation](docs/README.md)
```

**Enforced by:** review

**Exceptions.** Keep a prominent Documentation section with absolute links near the top.

## Markdown that renders the way it reads

<a id="f12"></a>
### F12. Never let a hard-wrapped line start with `-`, `>`, `=` or `N.` in mid-sentence

**Why.** CommonMark reads such a line as a list item, a block quote or an ordered list and ends the paragraph: an inline `$...$` that wrapped onto `- K_{ij}` never closed and the MDX page failed with 'ReferenceError: n is not defined'; a wrapped `>` silently turned the tail of a sentence into a quote, three times. A wrapped line of nothing but `=` or `-` is a setext underline that makes the text above it a heading: a formula wrapped before its `=` gave the errata page a second h1 and rendered the rest of its list item inside out.

**Do**

```markdown
the sum of the paths, minus $K_{ij}$, gives
$L_{n,ij,w}$.
```

**Don't**

```markdown
the sum $L_{n,ij,w} = L_{n,w} - \Delta R_{j,w}
- K_{ij}$ gives ...
```

**Enforced by:** `scripts/check_markdown_hazards.py`, `make hazards`, `CI: guards-prose/markdown-hazards`

**Exceptions.** A list that follows its introducing line without a blank line is ordinary (3830 of them) and only reported when it interrupts an open `$`. A deliberate block quote, and a thematic break, are preceded by a blank line. A display block between two `$$` lines is maths, not markdown: a formula written one term per line may put `=` alone on a line.

<a id="f13"></a>
### F13. Link an accented heading through an ASCII `<span id>` placed above it

**Why.** Markdown percent-encodes non-ASCII in a URL, so a link to the fragment `#la-medición` ships as `#la-medici%C3%B3n` while the heading keeps its id unencoded; the accessibility check reports a dangling anchor, and five of six such links went unreported because it samples. A link into another page of the site breaks the same way: a search engine audit of the published site found 150 of them, all from one Spanish page to another.

**Do**

```markdown
<span id="la-medicion"></span>

## La medición

... ver [la medición](#la-medicion)
```

**Don't**

```markdown
... ver [la medición](#la-medición)
```

**Enforced by:** `scripts/check_markdown_hazards.py`, `make hazards`, `CI: guards-prose/markdown-hazards`, `site/scripts/check-crawl.mjs`, `CI: docs.yml:build/crawl`

<a id="f14"></a>
### F14. Open and close a `$$` display block on lines of their own

**Why.** Display math is a fence: `$$\tau = ...` opens a block that ends only at the next line that is exactly `$$`, so it swallowed two hundred lines of prose and the build failed with 'Could not parse expression with acorn' two hundred lines from the cause. Closed on the same line, it parses silently as inline math.

**Do**

```markdown
$$
\tau = \frac{1}{2}
$$
```

**Don't**

```markdown
$$\tau = \frac{1}{2}$$
```

**Enforced by:** `scripts/check_markdown_hazards.py`, `make hazards`, `CI: guards-prose/markdown-hazards`

<a id="f15"></a>
### F15. Escape a `<` in MDX prose unless a space or a tag name follows it

**Why.** MDX reads `<` as the start of a JSX tag, so a quoted '<0,02 above 200 Hz' in the prose of an .mdx page fails the build with 'Unexpected character `0` before name', and only the site build sees it.

**Do**

```markdown
a deviation of \<0.02 dB above 200 Hz
```

**Don't**

```markdown
a deviation of <0.02 dB above 200 Hz
```

**Enforced by:** `scripts/check_markdown_hazards.py`, `make hazards`, `CI: guards-prose/markdown-hazards`

**Exceptions.** A `<` in inline code, in math, inside a quoted JSX attribute value, or in the YAML frontmatter is fine; a plain .md page is not read as MDX.

## Code fences

<a id="f16"></a>
### F16. Write a page's Python blocks to run in reading order, on this branch's names

**Why.** A guide is a narrative and an example that does not run teaches the wrong thing: every English page, its Spanish twin, the README, llms.txt, the files of `docs/` written by hand and the site home page run as one script per page; the GitHub edition under `docs/` carries its English page's code byte for byte and is run there. A guide used `fluids.sea_water` before the change that adds it had landed; the working tree had it, the reader of that pull request did not.

**Do**

```python
from phonometry import filters

bands = filters.nominal_frequencies(3)
```

**Don't**

```py
spl, freq = filters.octave_filter(x, fs)  # a tuple unpacking that is false in 4.0
```

**Enforced by:** `scripts/check_doc_snippets.py`, `make snippets`, `CI: doc-snippets/doc-snippets`

**Exceptions.** `_SKIP` in `scripts/check_doc_snippets.py`, keyed by page slug with a specific reason ('needs a file the repository does not ship' is a fact, 'example' is not); a page that starts passing must leave it. A file the reader brings is written first by `_FIXTURES`. A block that passes `...` to a call is a sketch: read by the static checks, not run. `--static` runs nothing: run the full check (about five minutes) before pushing prose with snippets.

<a id="f17"></a>
### F17. Use in a fence only names that an earlier fence of the same page defined

**Why.** The blocks of a page form one sequential example. One page used `ir` and `fs` defined only in the figure block further down, and an `ir` from an earlier, different room was in scope, so reading the page top to bottom gave numbers that were not the annotated ones, with no visible error. The llms.txt shards inherit the fences verbatim.

**Do**

```markdown
(first fence)  volume = 200.0
(later fence)  room.sabine_reverberation_time(volume, [(120.0, 0.25)])
```

**Don't**

```markdown
(first fence)  room.sabine_reverberation_time(volume, surfaces)
(later fence)  volume = 200.0
```

**Enforced by:** `scripts/check_fence_names.py`, `make fence-names`, `CI: guards-prose/fence-names`

**Exceptions.** Names the reader owns are registered placeholders ([F19](#f19)). Builtins and `_` are exempt.

<a id="f18"></a>
### F18. Define an annotated value in the fence that annotates it, or the one just before

**Why.** A value annotated a section away from where it is computed is the one a reader cannot check by reading down the page; no script can tell which values matter.

**Do**

```python
from phonometry import room

t60 = room.sabine_reverberation_time(200.0, [(120.0, 0.25)])  # 1.07 s
```

**Don't**

```py
print(t60)  # 1.07 s   (t60 computed three sections earlier)
```

**Enforced by:** review

<a id="f19"></a>
### F19. Register a name the reader owns in `PLACEHOLDERS`, and introduce it as theirs

**Why.** Inventing a value for the reader's measurement would replace their data with the page's, so the page never defines it; the registry tells the fence checker the name is deliberate.

**Do**

```text
scripts/check_fence_names.py, PLACEHOLDERS:
    "signals/levels/time-weighting": frozenset({"audio_blocks"}),
the page's fence:
    # audio_blocks: successive frames of your microphone recording
```

**Don't**

```py
audio_blocks = np.random.default_rng(0).normal(size=(10, 4800))  # the page's data posing as the reader's
```

**Enforced by:** `scripts/check_fence_names.py`, `make fence-names`, `CI: guards-prose/fence-names`

**Exceptions.** Key the entry by the page's route with the es/ prefix stripped, so the Spanish twin is held to the same set; the GitHub edition carries the English page's fences, which are read there, and needs no entry of its own. A page of `docs/` written by hand is keyed `docs/<path>`. A page that uses a placeholder cannot run, so it also goes in `_SKIP` of `scripts/check_doc_snippets.py` with its reason ([F16](#f16)). Binding the name to `...` (Ellipsis) with the same comment is the older idiom and also valid: it defines the name, needs no registry line, and makes the fence unrunnable.

<a id="f20"></a>
### F20. Never rebind a name imported from phonometry inside a documentation example

**Why.** When the package split, `from scipy import signal` next to `from phonometry import signal` rebound the name silently and the snippet crashed several lines further down with an `AttributeError` pointing nowhere near the import. Python gives no warning.

**Do**

```python
from scipy import signal as sp_signal

from phonometry import signals
```

**Don't**

```py
from phonometry import signals
from scipy import signal as signals
```

**Enforced by:** `scripts/check_doc_snippets.py`, `make snippets-static`, `CI: doc-snippets/doc-snippets`

<a id="f21"></a>
### F21. Import exactly the same phonometry names on a Spanish page as on its English twin

**Why.** A Spanish page may translate comments and labels and ask for `plot(language="es")`, but it must teach the same API; comparing whole token streams was tried and failed on the language argument, which is the one difference the twins are meant to have.

**Do**

```text
guide.mdx and its Spanish twin both write: from phonometry import room
```

**Don't**

```text
English twin: from phonometry import room
Spanish twin: from phonometry.room import spatial_decay
```

**Enforced by:** `scripts/check_doc_snippets.py`, `make snippets-static`, `CI: doc-snippets/doc-snippets`

**Exceptions.** The GitHub edition under `docs/` carries its English page's code, so it needs no pairing of its own.

<a id="f22"></a>
### F22. Fence an example that must not run as `py`; only a `python` fence runs

**Why.** The snippet gate and the fence-name gate read a fence as Python when the first word of its info string is `python`; a wrong example fenced `python` either fails the build or, worse, passes and teaches the wrong code as working.

**Do**

````markdown
```py
result = octave_filter(signal, sample_rate)  # the old spelling, shown as wrong
```
````

**Don't**

````markdown
```python
result = octave_filter(signal, sample_rate)  # runs, and fails the gate
```
````

**Enforced by:** `scripts/check_doc_snippets.py`, `tests/test_contributing_guide.py`

**Exceptions.** A non-Python example takes its own language (`text`, `markdown`, `json`, `bash`).

<a id="f23"></a>
### F23. Read a page's fences through `scripts/markdown_fences.py`, never by hand

**Why.** Each script that worked out fences its own way (a flag flipped on any line starting with three backticks, a three-character slice, a regex running to the next backticks) read a page with a fence inside another inside out, and one never saw a tilde fence. A fence closes only on its own marker, at least as long as the opener, with nothing after it (CommonMark 0.31.2, 4.5). Whether a line opens a block depends on the lines above it, so the module walks the page once (`page_lines`), keeping the quotations, the list items and the paragraph open at each line; a reader that knows the page's kind says it (`kind="md"`), since four columns of indentation and a tag mean something else on an `.mdx` page.

**Do**

```python
import pathlib
import sys

import phonometry

checkout = pathlib.Path(phonometry.__file__).resolve().parents[2]
sys.path.insert(0, str(checkout / "scripts"))  # a script in scripts/ has it already
from markdown_fences import python_fences

bodies = python_fences("Prose.\n\n~~~python\nx = 1\n~~~\n")  # ['x = 1\n']
```

**Don't**

```py
in_code = False
for line in text.splitlines():
    if line.startswith("```"):
        in_code = not in_code
```

**Enforced by:** `scripts/check_fence_readers.py`, `make fence-readers`, `CI: guards-prose/fence-readers`

**Exceptions.** The site's code reads fences through `site/src/lib/markdown-fences.mjs` (`codeLines()`, `prose()`, `fences()`), and a test holds the two readers to the same answer. A script that writes a fence is not reading one. A pattern joined from names that stand for several strings, or written as a choice (`a if flag else b`, `a or b`), is read as every string it can make; one that can make more than 1024 is refused unread, never read in part. A name is read where Python binds it: a comprehension's variable stands for the items it walks inside the comprehension only, a name a `:=` in a comprehension binds stands for its value in the function around it, one declared `global` or `nonlocal` in the module or in the function that binds it, and a parameter of a lambda or a function for its default, read in the scope around it, as well as for whatever its caller passes; a method does not see the names of its class body. `EXEMPT` of the check, keyed (file, function) with its reason, is empty.

## What a guide shows

<a id="f24"></a>
### F24. Show in a guide figure a realistic result through its `.plot()`, one concept each

**Why.** A figure of the standard's own curves (a printed limit table, the coordinates of a microphone array, a sweep of a constant) is reference, not a result: it teaches nothing the reader can reproduce with the library. A guide shows what a user's computation returns, drawn the way the user will draw it.

**Do**

```text
example data -> the real function -> its result record -> result.plot()
(one concept per figure; two concepts are two results and two figures)
```

**Don't**

```text
A figure of the standard's limit table, drawn by hand, with no result behind it.
```

**Enforced by:** review

**Exceptions.** Setup diagrams and infographics (`scripts/diagrams`) are schematics with no `.plot()`. Every snippet whose result has `.plot()` carries its figure beside it, in both languages of the site guides; the GitHub edition draws the same figures.

<a id="f25"></a>
### F25. Give each figure its code in a `<details>`: the `.plot()` line and plain matplotlib

**Why.** The reader gets both the one line that reproduces the figure and the matplotlib that shows what it draws (decided 2026-07-08 with the `.plot()` convention).

**Do**

```markdown
<details>
<summary>Show the code for this figure</summary>

(one fence: result.plot())

(one fence: the same figure in plain matplotlib)

</details>
```

**Don't**

```markdown
<details>
<summary>Show the code for this figure</summary>

(one fence: result.plot())

</details>
```

**Enforced by:** review

<a id="f26"></a>
### F26. Give an example the real dimensions of a standard's or common equipment's setup

**Why.** Teaching figures with invented dimensions lose credibility; with the dimensions of real setups the reader recognizes the hardware (2026-07-27).

**Do**

```text
impedance tube: 100 mm (B&K 4206), microphone spacing 50 mm; p-p probe spacer
12 mm; ISO 13472-1 loudspeaker at 1.25 m and microphone at 0.25 m
```

**Don't**

```text
a 37 mm tube with microphones 21 mm apart
```

**Enforced by:** review

**Exceptions.** The source of the dimensions need not be cited in the prose. Adjust unrealistic published examples when you touch that area.

## The language of a figure

<a id="f27"></a>
### F27. Pass the caller's language on to every helper that takes one

**Why.** A figure is drawn in Spanish by handing `language="es"` from `.plot()` down to every helper that writes text, and every helper defaults to English. A call that forgets it raises nothing: the K-weighting response drew its lowest octave as 31.5 under `plot(language="es")`, and no later pass can repair a frequency axis `format_frequency_axis` already wrote as fixed strings.

**Do**

```python
import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from phonometry._i18n import Language
from phonometry._plot.common import format_frequency_axis


def _label_band_axis(ax: Axes, *, language: Language = "en") -> None:
    format_frequency_axis(ax, 63.0, 8000.0, language=language)


fig, ax = plt.subplots()
_label_band_axis(ax, language="es")
plt.close(fig)
```

**Don't**

```py
def _label_band_axis(ax, *, language="en"):
    format_frequency_axis(ax, 63.0, 8000.0)                 # dropped
    format_frequency_axis(ax, 63.0, 8000.0, language="en")  # also dropped
```

**Enforced by:** `scripts/check_language_forwarding.py`, `make language-forwarding`, `CI: guards-prose/language-forwarding`

**Exceptions.** A call that must stay English on purpose goes in `EXEMPT` of the script, keyed by 'file:line::caller -> callee' with its reason (one entry), so one approved call cannot cover a second; a moved or fixed entry fails. `MIXED_NAMESAKES` and `FOREIGN_NAMESAKES` record method names shared by unrelated things (`plot` is also `Axes.plot`). A callable pulled out of a mapping, reached by `getattr` or passed in as a parameter is out of the gate's reach and is review.

<a id="f28"></a>
### F28. Write every number of a Spanish figure with a decimal comma

**Why.** Three machines put the comma there (`localize_axes`, `format_frequency_axis` given the language, and the save-time pass of `scripts/figures/i18n.py`), and a panel none reached shipped 31.5 next to "52,4" with every gate green: a frequency axis that did not get the language, a log distance axis, the z of a 3-D array, a zoom inset, a colorbar.

**Do**

```python
from phonometry._i18n import localize_axes

fig, ax = plt.subplots()
ax.plot([0.5, 1.5], [1.25, 2.5])
twin = ax.twinx()
twin.plot([0.5, 1.5], [0.1, 0.2])
for axes in (ax, twin):
    localize_axes(axes, "es")
plt.close(fig)
```

**Don't**

```py
twin = ax.twinx()
...
localize_axes(ax, language)  # the twin keeps 0.1 and 0.2
```

**Enforced by:** `tests/test_plot_localized_panels.py`, `scripts/check_figure_decimal_point.py`, `make figure-decimal-point`, `CI: figures/figure-decimal-point`

**Exceptions.** End a plot function with `localize_axes` on every axes it built (a twin, a colorbar, the z of a 3-D panel each carry their own formatter); a panel the save-time pass cannot reach (a zoom inset, a contour colorbar) is localized by the generator with `figures.i18n.localize_panel`. Write the clause word before a clause number a figure cites after a designation ('(ISO 7626-5, clause 6.4)'), or the pass turns it into a decimal. A clause number is not a measurement and keeps its point (`ALLOWED` of the check, keyed 'figure: label' with its reason).

<a id="f29"></a>
### F29. Format a number in a label beside mathtext through `format_number(value, language)`

**Why.** The Spanish figure is the English one rewritten at save time, and the decimal-comma pass skips any string containing `$` (a bare comma inside `$...$` sets with math spacing). So `'$L_\mathrm{eq}$ = 52.4 dB'` kept the English point in Spanish, and no other gate could see it.

**Do**

```python
from phonometry._i18n import format_number

label = f"$L_\\mathrm{{eq}}$ = {format_number(52.4, 'es')} dB"
```

**Don't**

```py
label = "$L_\\mathrm{eq}$ = 52.4 dB"
```

**Enforced by:** `scripts/check_decimal_comma.py`, `make decimal-comma`, `CI: figures/decimal-comma-labels`

**Exceptions.** Numbers that are not measurements keep their point in both languages and are skipped by `_NOT_A_MEASUREMENT`: clause numbers (5.3.3), designations (S3.5, ISO 9613-2), and a pointer into a document (Eq., clause, table, figure, annex, note, in English and Spanish). Placeholders are ignored. The alternative fix the guard accepts is baking the comma into the Spanish value.

<a id="f30"></a>
### F30. Sign a negative number in a figure or plate with U+2212, never a hyphen

**Why.** The hyphen is shorter and sits lower, so a figure that mixes the two puts the short one wherever a label escaped the formatter: the polar `ThetaFormatter` wrote '-30°' under '−15', an f-string reading wrote '$c_3$ = -0.6', and a plate numbered a decay range '-10' to '-70'.

**Do**

```python
from phonometry._i18n import fmt_minus

label = fmt_minus(-3.5, ".1f")  # "−3.5", signed with U+2212
```

**Don't**

```py
label = f"{value:.1f} dB"  # -3.5 with a hyphen-minus
```

**Enforced by:** `scripts/check_figure_minus_sign.py`, `make figure-minus-sign`, `CI: figures/figure-minus-sign`

**Exceptions.** A hyphen that is not a sign (a part number after a slash, 'ISO 9053-1/-2'; code quoted as typed) goes in `ALLOWED` of the script with its reason; a stale entry fails. Generators use `_fmt_minus` from `scripts/figures/i18n.py`, plates sign from `scripts/diagrams/canvas.py`, and a polar angle grid below zero restates its labels. Mathtext in a matplotlib figure is not read (matplotlib sets U+2212 itself).

<a id="f31"></a>
### F31. Add every string a figure draws to the Spanish translation tables, in the same edit

**Why.** Figures are drawn in English and translated at save time by exact match or pattern (`scripts/figures/i18n.py`, `scripts/diagrams/i18n.py`); a string nobody added is written into `X_es.svg` in English and nothing downstream sees it. About two hundred figures reached the tree that way.

**Do**

```text
scripts/figures/i18n.py, _ES_EXACT:  "Scattering coefficient": "Coeficiente de dispersión"
```

**Don't**

```py
ax.set_ylabel("Scattering coefficient")  # and no entry added to _ES_EXACT or _ES_PATTERNS
```

**Enforced by:** `scripts/check_figure_language.py`, `make figure-language`, `CI: figures/figure-language`

**Exceptions.** When a drawn English label changes, change its Spanish key in the same edit: the language gate sees the old key only on a full run. Give each drawn label its own constant and Spanish twin; never derive one from another (a legend cut from the title at the dash breaks when a translation punctuates differently). `ENGLISH_BY_DESIGN` of the script holds a string that stays English with its reason (an API call quoted as typed); `scripts/figure_language_baseline.txt` is a ratchet of debt, empty, never added to by hand.

<a id="f32"></a>
### F32. Translate a label built from fixed numbers as an exact entry, not a pattern

**Why.** A pattern is selected for a clip when all its fixed spans appear in the clip's literals: `^(\d+\.\d+) to (\d+\.\d+) Hz$` has the spans ' to ' and ' Hz', present in nearly every clip, and marked all 43 clips stale (2026-09-07). Short generic exact keys (`height`, `short-term`) staled three clips each; longer, specific labels fixed both.

**Do**

```text
_ES_EXACT:    "0.56 to 1.19 Hz": "0,56 a 1,19 Hz"
```

**Don't**

```text
_ES_PATTERNS: (r"^(\d+\.\d+) to (\d+\.\d+) Hz$", r"\1 a \2 Hz")
```

**Enforced by:** `scripts/check_animation_freshness.py`, `make animation-freshness`

**Exceptions.** Keep patterns for labels that really vary at run time. Before adding a one-word key to `_ES_EXACT`, run `scripts/check_animation_freshness.py`: it takes seconds.

## Drawing code

<a id="f33"></a>
### F33. Default a matplotlib style through `style_default`, `style_get`, `style_pop` or `styled`

**Why.** Matplotlib aliases seven artist properties (color/c, linewidth/lw, linestyle/ls, markersize/ms and the three marker-edge and marker-face pairs) and refuses a call that receives both spellings. `kwargs.setdefault("color", ...)` therefore breaks every caller who wrote `c=`, `kwargs.pop("color", ...)` silently draws a second artist in the library's color, and `{"color": ..., **kwargs}` does the same as a literal. The defect reads exactly like the hundred lines around it.

**Do**

```python
from phonometry._plot.common import style_default, styled

kwargs = {"c": "red"}
style_default(kwargs, "color", "#1f77b4")  # the caller's c is kept
line_style = styled({"lw": 2.0}, color="#1f77b4", linewidth=1.5)  # {'lw': 2.0, 'color': '#1f77b4'}
```

**Don't**

```py
kwargs.setdefault("color", _C_PRIMARY)
color = kwargs.pop("color", _C_PRIMARY)
ax.plot(x, y, **{"color": _C_PRIMARY, "lw": 1.5, **kwargs})
```

**Enforced by:** `scripts/check_plot_style_defaults.py`, `make plot-style-defaults`, `CI: guards-prose/plot-style-defaults`, `tests/test_check_plot_style_defaults.py::test_the_package_is_clean`

**Exceptions.** Only the aliased properties are refused; `label`, `marker` and `zorder` have one name. A local dictionary the caller never sees may hold anything. The gate also fails if its alias table drifts from `_STYLE_ALIASES` in `src/phonometry/_plot/common.py`.

<a id="f34"></a>
### F34. Copy the keyword arguments per curve before setting a label inside a loop

**Why.** `dict.setdefault` mutates, so one `setdefault("label", ...)` on the shared kwargs inside a loop names every curve after the first; nothing crashes, the legend repeats one entry, and the only thing that noticed was a report preview drifting by 693 pixels.

**Do**

```python
from collections.abc import Mapping
from typing import Any

from phonometry._internal.types import NumericArrayLike


def draw(ax: Axes, curves: Mapping[str, NumericArrayLike], **kwargs: Any) -> None:
    for name, values in curves.items():
        style = {**kwargs}
        style.setdefault("label", name)
        ax.plot(values, **style)
```

**Don't**

```py
def draw(ax, curves, **kwargs):
    for name, values in curves.items():
        kwargs.setdefault("label", name)
        ax.plot(values, **kwargs)
```

**Enforced by:** `tests/test_result_plots.py::test_no_renderer_defaults_a_label_on_the_shared_kwargs_inside_a_loop`

<a id="f35"></a>
### F35. Label a frequency axis with `format_frequency_axis`, and clear hand-set log minor labels

**Why.** matplotlib's default log formatter writes 10^2 and 10^3, which reads badly in acoustics, and review kept finding it on new renderers (2026-07-21). The helper labels the nominal octave centers (below 1000 as the number, from 1000 as `1k`, `2k`) and writes them in the caller's language.

**Do**

```python
from matplotlib.ticker import NullFormatter

fig, (ax, ax_hand) = plt.subplots(1, 2)
format_frequency_axis(ax, 63.0, 8000.0, language="es")
ax_hand.set_xscale("log")
ax_hand.set_xticks([125, 250, 500], ["125", "250", "500"])
ax_hand.xaxis.set_minor_formatter(NullFormatter())
plt.close(fig)
```

**Don't**

```py
ax.set_xscale("log")
ax.set_xticks([125, 250, 500], ["125", "250", "500"])  # minor labels left to the scale
```

**Enforced by:** `scripts/check_figure_ticks.py`, `make figure-ticks`, `CI: figures/figure-ticks`, review

**Exceptions.** A categorical band axis uses `_band_axis`. A log axis that is not a frequency (distance, speed, wavelength, ka) takes `NullFormatter` for its minor ticks. A frequency axis that reaches below 1 Hz keeps a plain log axis, because the octave centers the helper labels start at 1 Hz (the whole-body vibration verifications, `plot_weighting_verification` and `plot_phase_verification`). The check catches stray minor labels beside hand-set major ticks and tick labels that touch, not a default formatter left on a frequency axis: that half is review.

## Mathematics and type in figures

<a id="f36"></a>
### F36. Wrap only mathematics in `$...$`; words, units and numbers stay text

**Why.** matplotlib routes any string with a `$` through mathtext, and review found titles and legends of plain words set as math in many new plots (`$Thomson multitaper density$`). Policy of 2026-08-13; the corpus was migrated in #540 to #545.

**Do**

```python
title = "Thomson multitaper density, $K$ = 5"
```

**Don't**

```py
title = "$Thomson multitaper density, K = 5$"
```

**Enforced by:** review

**Exceptions.** Inside the math: variables, Greek, sub- and superscripts, formulas. Outside: units, numbers in prose, prose acronyms and words. In the diagram canvas the math is a tspan composer, not LaTeX: a backslash there is an error.

<a id="f37"></a>
### F37. Write mathtext a figure label can parse; never chain two superscripts

**Why.** A label mathtext cannot parse raises and the figure is never written; the only gate that notices is check_figures, which calls the figure 'stale' and sends the reader after a data change. `^{\prime}^{\prime}` is a double superscript matplotlib rejects, and a mechanical substitution of a double prime produced it in three labels.

**Do**

```python
label = r"$x^{\prime\prime}$"
```

**Don't**

```py
label = r"$x^{\prime}^{\prime}$"
```

**Enforced by:** `scripts/check_mathtext.py`, `make mathtext`, `CI: figures/mathtext`

**Exceptions.** Strings that carry a dollar without being a label are recognized by shape, not listed: the `_ES_PATTERNS` regexes and their replacements, and the shell text of the GPU ffmpeg wrapper.

<a id="f38"></a>
### F38. Set figure titles in regular weight, never bold

**Why.** matplotlib does not carry the weight into `$...$`, so a bold title with a formula mixes two weights; the ISO 80000 argument for keeping them was false (ISO 80000 rules the slope of a symbol 'irrespective of the type used in the rest of the text', never its weight), and published figures carry no bold title (decided 2026-08-14; 551 sites changed).

**Do**

```python
fig, ax = plt.subplots()
ax.set_title("Spatial decay of the level, $DL_2$")
plt.close(fig)
```

**Don't**

```py
ax.set_title("Spatial decay of the level, $DL_2$", fontweight="bold")
```

**Enforced by:** review

<a id="f39"></a>
### F39. Name a plate's descriptive letter outside `_ROMAN_SCRIPTS` with `upright=`, a sloped one with `sloped=`

**Why.** The plate composer keys the slope on the letter run, and the runs that must stay italic somewhere (the i of an index, the p of $L_p$) are deliberately absent from `_ROMAN_SCRIPTS`, so the call that draws a descriptive one has to say so.

**Do**

```text
s.text(x, y, "$S_p$", 13, th.muted, upright=("S_p",))   # ISO 8297 plant area, upright on its plate
s.text(x, y, "$ΔL_f$", 12, th.fg, sloped=("ΔL_f",))     # ISO 3747 prints the f italic
```

**Don't**

```text
Add "p" to _ROMAN_SCRIPTS so one plate's S_p reads upright (every L_p of every plate turns upright with it).
```

**Enforced by:** `scripts/check_subscript_slope.py`, `make subscripts`

**Exceptions.** Extend `_ROMAN_SCRIPTS` only for a run that abbreviates a word and is never an index. A key no label of the plate uses is refused when the plate is written. Subscripts in figures and plates follow the slope rules of [D16 to D21](docstrings.md#d16). After changing a plate, regenerate it (`python scripts/generate_diagrams.py`) before running the check.

## Generating figures

<a id="f40"></a>
### F40. Generate every documentation image with `make graphs`, and commit exactly what it writes

**Why.** CI regenerates every figure on a pull request and compares it with the committed files (structure exactly, numbers within a tolerance), which is what catches an unintended change to a plotted result; an image made any other way cannot be regenerated or compared, and an added or orphaned file always fails.

**Do**

```bash
make graphs   # python scripts/generate_graphs.py && python scripts/generate_diagrams.py
make figures  # the same generation, then the legibility and staleness checks CI runs
git add .github/images/<the figures that changed> src/<the change>
```

**Don't**

```text
Export a chart from a notebook or an editor, drop it in .github/images and reference it from a guide.
```

**Enforced by:** `scripts/check_figures.py`, `make figures`, `CI: figures/figures`

**Exceptions.** Each figure ships as `<n>`, `<n>_dark`, `<n>_es` and `<n>_es_dark`, in SVG, except the figures named in `_RASTER_FIGURES` of `scripts/figures/theme.py`, which are lossless WebP. Example fiches are generated the same way (`make reports`) and compared by their preview within a tolerance (`scripts/check_reports.py`, the CI step `reports/reports`); `make reports` rewrites every PDF, so judge drift with `check_reports.py`, never with `git status`. Clips are not committed here ([F51](#f51)).

<a id="f41"></a>
### F41. Register a figure, diagram or fiche builder in its package's registry

**Why.** `make graphs` walks the registry, so a builder added to the command-line script itself is never drawn.

**Do**

```text
A plot:     scripts/figures/<subject>.py, registered in _FIGURE_FUNCS (scripts/figures/registry.py)
A diagram:  scripts/diagrams/<domain>.py, registered in DIAGRAMS (scripts/diagrams/registry.py)
A fiche:    scripts/reports/<subject>.py, registered in _FICHES (scripts/generate_reports.py), shown with
            <ReportPreview> in its guide and in that guide's Spanish twin, then make reports; the fiche
            prints the address of the guide in its own language
```

**Don't**

```text
def generate_my_figure(output_dir): ...   # added to scripts/generate_graphs.py
```

**Enforced by:** `scripts/check_reports.py`, `CI: reports/reports`, `tests/test_generate_reports.py::test_every_committed_example_says_where_it_is_explained`, review

<a id="f42"></a>
### F42. Draw figure text as outlines and save every figure byte-stable

**Why.** With `svg.fonttype="none"` the viewer swapped DejaVu for a narrower sans while keeping DejaVu's advances, so every label with math shipped letter-spaced (1172 of 2296 figures); random ids and the date made every `make graphs` a noisy diff.

**Do**

```text
scripts/figures/theme.py, save_figure: svg.fonttype = "path", svg.hashsalt = "phonometry",
metadata={"Date": None}; a raster figure: lossless WebP from a PNG with no Software or Date chunk
```

**Don't**

```text
svg.fonttype = "none" and the font family normalized to a generic sans
```

**Enforced by:** `scripts/check_figures.py`, `make figures`, `CI: figures/figures`

**Exceptions.** Set the hash salt at save time, in `save_figure`: `set_theme()` runs `plt.style.use()`, which resets it. Generate with the pinned matplotlib, never a system one.

<a id="f43"></a>
### F43. Move a figure only on purpose, then look at it in light, dark and Spanish

**Why.** The gates check contrast, clearance, determinism and translation, not whether a figure reads well: `weighting_bs468` (#645) shipped with its annotations across the curves, hard to read, while every gate was green. A change that should move nothing (a rename, a refactor) leaves every figure byte-identical, so a figure it moves is a defect to find, not a figure to look at.

**Do**

```text
Rasterize, look at the region in doubt at a size that settles it (3200 px and
a crop, not a 1200 px thumbnail), in light and dark, and in Spanish where the
text changes length; a fiche: page 1 of the PDF.
```

**Don't**

```text
The generator finished and the gates passed, so the figure is done.
```

**Enforced by:** `scripts/check_figures.py`, `CI: figures/figures`, review

## Legibility

<a id="f44"></a>
### F44. Move a label off a curve, or chip it opaquely above the curves

**Why.** Letter strokes and a curve's stroke are the same weight and, on the dark page, nearly the same lightness, so a label with a curve behind it cannot be read; a translucent box loses its contrast on the dark page. A chip is opaque and hides any datum under it, so it is the second choice. Something painted over the letters needs a zorder, not a chip.

**Do**

```python
COLOR_PANEL, COLOR_GRID = "#f0f2f5", "#e0e0e0"  # the light theme of scripts/figures/theme.py
fig, ax = plt.subplots()
ax.plot([0, 1], [0, 1])
chip = {"boxstyle": "round,pad=0.5", "facecolor": COLOR_PANEL, "edgecolor": COLOR_GRID}
ax.text(0.5, 0.5, "$L_p$", zorder=5, bbox=chip)
plt.close(fig)
```

**Don't**

```py
ax.text(0.5, 0.5, "$L_p$", bbox={"boxstyle": "round", "facecolor": COLOR_GRID, "alpha": 0.6})  # across the curve
```

**Enforced by:** `scripts/check_figure_annotations.py`, `make figure-annotations`, `CI: figures/figure-annotations`

**Exceptions.** The chip's `pad` follows the neighbors (0.5 most, 0.4 tight, 0.3 a small label pinned to a point). The translucent box is for a note in an empty corner. `scripts/figure_annotation_exemptions.txt` takes an entry only when the fix would make the figure wrong, never because a chip is inconvenient (empty). The check reads a `make graphs` recording, so `make figure-annotations` needs `make graphs` first.

<a id="f45"></a>
### F45. Draw nothing over a tick label: legends, curves, markers and insets stay clear

**Why.** A legend wide enough reached back over the radial '15' and '−90°' of a half disc; a dipole lobe ran through the '−10.0' of a polar ray; a unit circle ran through the '1.0000' of a zoom inset. No other gate measures what is drawn over a tick label.

**Do**

```python
fig, ax = plt.subplots(subplot_kw={"projection": "polar"})
ax.plot([0.0, 1.0, 2.0], [1.0, 2.0, 1.5])
ax.set_rlabel_position(200.0)  # a ray no curve runs along
plt.close(fig)
```

**Don't**

```py
ax = fig.add_subplot(projection="polar")  # radial labels left on the default ray, under the curve
```

**Enforced by:** `scripts/check_figure_tick_clearance.py`, `make figure-tick-clearance`, `CI: figures/figure-tick-clearance`

**Exceptions.** Fills, gridlines and tick marks are not counted. There is no exemption table.

<a id="f46"></a>
### F46. Place a hand-set label clear of tick labels, other text and strokes, in both languages

**Why.** A label placed by hand can land on a tick label ('$U$ = 1.0 dB' over the '90' of its axis), on another label (two notes apart in English, run together in Spanish), or under a stroke (a lane heading crossed by the impulse it names; a note struck through by the spine it runs past) while every other gate stays green.

**Do**

```python
fig, ax = plt.subplots()
ax.plot([0, 10], [0, 10])
ax.text(0.97, 0.05, "Banda de octava", transform=ax.transAxes, ha="right")
ax.axvline(5.0, ymin=0.0, ymax=0.8)  # stops short of the words above it
plt.close(fig)
```

**Don't**

```py
ax.text(0.85, 0.05, "Banda de octava", transform=ax.transAxes)  # runs out through the right spine in Spanish
```

**Enforced by:** `scripts/check_figure_text_clearance.py`, `make figure-text-clearance`, `CI: figures/figure-text-clearance`

**Exceptions.** `EXEMPTIONS` of the script, keyed by drawing with its reason, is empty; a stale entry fails. Gridlines, tick marks, legend frames, chips and an annotation's own leader are not counted as strokes. A fill or a chip under a label is its backing; one painted after the label over its letters (the chip of a later label, a legend plate) is counted. A label drawn with a halo (a path effect) is read as its string, and the halo hides what is painted before it, not what is painted after.

<a id="f47"></a>
### F47. Place a legend or a label's chip where it covers no plotted point, in English and in Spanish

**Why.** A legend's width is set by its longest label and a Spanish label is routinely half again as long, so a box that clears the data in one language covers it in the other; a point under an opaque legend is a datum the reader no longer has. The chip of a label is the same kind of plate: the image-source clip put its "source" chip over the first image of the source, and the two-room clip its caption chip over two microphones of the sphere.

**Do**

```python
fig, ax = plt.subplots()
ax.plot([1, 2, 3], [3, 2, 1], label="Nivel medido")
ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0))  # beside the axes
plt.close(fig)
```

**Don't**

```py
ax.legend(loc="lower right")  # over the last markers once the labels are Spanish
```

**Enforced by:** `scripts/check_figure_legends.py`, `make figure-legends`, `CI: figures/figure-legends`

**Exceptions.** `EXEMPTIONS` in `scripts/check_figure_legends.py`, keyed by drawing with the reason it is a decision (a legend that is merely inconvenient to move does not belong); one entry, `true_peak_intersample` (a comb of identical grid ticks). Ratcheted both ways. A legend with `frameon=False` is not measured (its letters are the annotation check's business). A chip counts only over a point painted before it, and not when it is fainter than half opacity or filled with the point's own colour: a badge centred on the point it numbers stands in for it. A tick mark is the frame of the axes, not a plotted point, and is not counted.

<a id="f48"></a>
### F48. Shade a region so it clears CIEDE2000 10 against the page in both themes

**Why.** `alpha=0.10` of a mid-tone hue reads as a pale tint on the white page but collapses onto the near-black page of the dark theme; the staleness gate knows nothing about how a figure looks. A dE00 of 10 is where a difference is read at a glance, and a documentation figure is skimmed, not inspected.

**Do**

```python
fig, ax = plt.subplots()
ax.axvspan(500.0, 1000.0, color="C0", alpha=0.25)  # read on the white and the near-black page
plt.close(fig)
```

**Don't**

```py
ax.axvspan(f1, f2, color="tab:blue", alpha=0.10)  # invisible on the dark page
```

**Enforced by:** `scripts/check_figure_contrast.py`, `make figure-contrast`, `CI: figures/figure-contrast`

**Exceptions.** SVG only: raster figures (`_RASTER_FIGURES` in `scripts/figures/theme.py`) map color through the background-aware `_field_cmap` of `src/phonometry/_plot/common.py`. Regions below `MIN_AREA_FRACTION` of the axes are ignored. There is no exemption table.

<a id="f49"></a>
### F49. Keep every line legible on the dark page: 3:1 for hairlines, 2:1 for thicker strokes

**Why.** The contrast check measures filled regions, and a stroke is not a fill: the ISO 3745 microphone array shipped with its hemisphere in a half-opacity gray hairline that composited to 1.3:1 on the dark theme, present in the SVG and invisible to a reader.

**Do**

```python
fig, ax = plt.subplots()
ax.plot([0, 1], [0, 1], color="C0", linewidth=1.0)
plt.close(fig)
```

**Don't**

```py
ax.plot(x, y, color="#555555", alpha=0.5, linewidth=0.4)
```

**Enforced by:** `scripts/check_stroke_contrast.py`, `CI: figures/stroke-contrast`

**Exceptions.** A hairline is a stroke under 0.6 pt. A stroke is read at the opacity it is painted with (its `stroke-opacity`, times the `opacity` matplotlib writes for a patch faded with `set_alpha`, times that of every group round it) against the page its drawing paints behind it: the axes or figure background (black for a dark matplotlib figure), a diagram's plate, else the site's dark ground. Grid and axis furniture is exempt by color (`SCAFFOLDING`: #555555, #e0e0e0, #b0b0b0) and the 3-D grid by group name (`grid3d`); strokes inside an axes covered by a filled contour or a mesh (`QuadContourSet`, `QuadMesh`) are read against that field, which `scripts/check_figure_contrast.py` judges. No other exemption.

<a id="f50"></a>
### F50. Color a fiche's bars by category with a legend; never rotate long tick labels

**Why.** On the vibration-exposure fiche (#298) long X labels rotated 45 degrees overlapped each other and the layout and squashed the chart.

**Do**

```text
one color per category + legend (ncol <= 3), X tick labels removed or
shortened, height reserved for the embedded chart
```

**Don't**

```text
ax.set_xticklabels(long_names, rotation=45)
```

**Enforced by:** review

## Animations

<a id="f51"></a>
### F51. Publish animation clips to phonometry-assets; never commit a clip to this repository

**Why.** A clip is binary and re-encoded whole whenever its drawing code changes, and every re-encode kept here stayed in the history every clone downloads. The render and publish procedure is in [CONTRIBUTING.md](../../CONTRIBUTING.md), with the rest of the generated media.

**Do**

```bash
make assets      # once: the checkout of phonometry-assets
make animations  # render, publish, and write assets.lock and scripts/animation_fingerprints.txt
git add assets.lock scripts/animation_fingerprints.txt
```

**Don't**

```text
git add .github/images/anim_reverberation.webm
```

**Enforced by:** `scripts/check_figures.py`, `scripts/check_animation_freshness.py`

<a id="f52"></a>
### F52. Re-render a clip whenever the code that draws it changes

**Why.** CI regenerates figures but cannot regenerate clips (FDTD plus four video encodes each), so a clip keeps whatever it was drawn with: after the Spanish minus-sign repair, twelve clips kept an ASCII hyphen in their Spanish tick labels for months with every gate green. Each render stamps a fingerprint of the code that drew it, and the guard recomputes it; a render also writes the poster still and the two English GIFs, and the guard fails when any of the ten files is missing from jmrplens/phonometry-assets at the commit `assets.lock` records.

**Do**

```bash
# with the ffmpeg build the clips are calibrated on, as CONTRIBUTING.md shows
ffmpeg_dir="$(make -s clip-ffmpeg)" && PATH="$ffmpeg_dir:$PATH" make animations ANIM=anim_epnl_flyover
```

**Don't**

```text
Change a scene in scripts/figures/ (or a phonometry._plot helper it draws with) and commit without re-rendering the clip: the fingerprint next to the clip no longer matches.
```

**Enforced by:** `scripts/check_animation_freshness.py`, `make animation-freshness`

**Exceptions.** The fingerprint (`scripts/animation_fingerprint.py`) follows a clip's code through `scripts/figures`, through the drawing helpers of `phonometry._plot` it calls (the colours of a fill or a quiet line, the frequency axis, the dark field map) and through the encode path of `phonometry.io`, and stops at the rest of the library: a change to the physics moves the static figures, where `scripts/check_figures.py` catches it. A clip that steps an FDTD engine is tied instead to what the engines compute, through their golden digests (`engine-digests.json`, which one CI job measures and checks, and `make engine-digests RUN=<run id>` takes from it): rewording an engine moves no clip, and a change that moves the engines' numbers moves the digests and makes every field clip stale. Each line of the manifest also names the encoder that wrote the clip's WebM (`av1_nvenc` or `libsvtav1`), and `make clip-codecs` (`scripts/check_clip_codecs.py`) reads every published WebM and checks that it is AV1 from that encoder; CI never fetches a clip, so it runs where the clips are, after a render and before publishing.

<a id="f53"></a>
### F53. Embed an animation lazily, with its space reserved

**Why.** Decided when the v2 animation style was approved (2026-07-15): always deferred, with its space reserved so the layout does not shift while it loads.

**Do**

```markdown
<img src="https://.../clip.gif" loading="lazy" width="960" height="540" alt="...">
```

**Don't**

```markdown
![clip](https://.../clip.gif)
```

**Enforced by:** review

**Exceptions.** On the site: `<video>` with `preload="none"`, a `poster` and `width`/`height` (or an aspect ratio); in the GitHub docs: `<img>`/`<picture>` with `loading="lazy"` and explicit `width`/`height`.

## Records in a notebook

<a id="f54"></a>
### F54. Let every public record inherit `RichDisplay`, and give it no display method of its own

**Why.** Jupyter, VS Code, Colab and IPython display the last expression whole, and a dataclass with no display of its own is its repr: every field, every array printed in full up to a thousand values, pages of numbers. Before the mechanism all 673 public records did this.

**Do**

```python
from dataclasses import dataclass

from phonometry._internal.display import RichDisplay


@dataclass(frozen=True)
class RoomVerdict(RichDisplay):
    volume_m3: float
    passes: bool
```

**Don't**

```py
@dataclass(frozen=True)
class RoomVerdict:
    volume_m3: float
    def _repr_html_(self):   # its own display
        ...
```

**Enforced by:** `scripts/check_record_display.py`, `make record-display`, `CI: guards-source/record-display`, `tests/test_check_record_display.py::test_the_package_shows_every_public_record_as_a_table`, `scripts/check_notebook.py`, `CI: notebook/notebook`

**Exceptions.** A record that can hold an array has it already through `OwnsArrays`. A private record that cannot take a base (a named tuple) defines `_repr_html_` and `_repr_pretty_` as calls to `record_html` and `record_pretty`. `EXEMPT` of the script takes a record that must display otherwise, with its reason (empty). The display reads the fields and, on a verdict, `passes`, so keep `passes` cheap; `repr()` and `print()` keep the dataclass's.

<a id="f55"></a>
### F55. Let a record field's unit read from its name, or declare it in `_display_units`

**Why.** A renamed bare field (`frequencies`, `insertion_loss`) would have lost the unit its old suffix showed. A bare level shows dB, a loudness level phon, and a field whose name misreads its number declares `_display_units`. A field whose name says no unit at all, as the `edt`, `t20` and `c80` of `RoomAcousticsResult` or the `a_div` of `OutdoorAttenuation`, showed its number bare: 157 of them in the results of `tests/result_factories.py`, until each record declared them.

**Do**

```python
from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar


@dataclass(frozen=True)
class ReflectionResult(RichDisplay):
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType({"reflection_index": ""})  # a ratio of energies
    reflection_index: float
    distance_m: float
```

**Don't**

```py
@dataclass(frozen=True)
class ReflectionResult(RichDisplay):
    reflection_index: float   # shown in dB by the head-noun reading
```

**Enforced by:** `tests/test_record_display.py::test_every_unit_a_record_names_is_needed_and_shown`, `tests/test_record_display.py::test_no_public_field_that_holds_no_number_is_shown_in_a_unit`, `tests/test_record_display.py::test_every_public_field_ending_in_a_unit_shows_it`, `tests/test_record_display.py::test_a_number_its_name_misreads_shows_its_own_unit`, `tests/test_record_display.py::test_every_number_a_result_shows_has_its_unit_or_a_reason`

**Exceptions.** An entry must name a real field and say something the name does not. A number a result of `tests/result_factories.py` shows with no unit, a pure number or a quantity in the unit of what it was given, stands in `_SHOWN_WITHOUT_A_UNIT` of `tests/test_record_display.py` under its reason, and an entry that comes to show a unit fails as stale. A truth value, a text, a complex factor or a nested record shows no unit. A bare axis name has its one unit (frequencies in Hz, levels in dB, times in s); a loudness level is in phon. A name that ends in a symbol's subscript rather than a unit goes in `_SYMBOL_NAMES` of `tests/test_record_display.py` (`a_atm`). A unit suffix the display does not spell yet goes in `_UNITS` of `phonometry._internal.display`, or a public field that ends in it shows no unit and `test_every_public_field_ending_in_a_unit_shows_it` fails.

## Catalogues

<a id="f56"></a>
### F56. Register every `PUBLISHED_` catalogue in the catalogues page generator

**Why.** A catalogue nobody can see is a catalogue nobody has. When the guard first ran it found six catalogues (two of them years old) that were written, tested and in the API reference, yet invisible on /reference/catalogues/, the only place a reader who does not read Python meets the rows.

**Do**

```text
scripts/generate_catalogue_data.py names every PUBLISHED_ mapping (PUBLISHED_SOLIDS ...) with its columns,
and a catalogue page shows it in both languages
```

**Don't**

```text
a new PUBLISHED_RESILIENT_LAYERS in src, absent from scripts/generate_catalogue_data.py
```

**Enforced by:** `scripts/check_published_catalogues_reach_the_page.py`, `make published-catalogues`, `CI: guards-package/published-catalogues`, `site/src/lib/catalogue-pages.ts`, `site/scripts/catalogue-sources.test.mjs`, `site/scripts/catalogue-datasets.test.mjs`, `tests/test_catalogue_data_generator.py::test_every_band_column_names_the_quantity_it_holds`, `tests/test_catalogue_data_generator.py::test_every_band_quantity_is_named_as_the_pages_of_its_language_name_it`, `site/scripts/check-structured-data.mjs`, `CI: docs.yml:build/structured-data`

**Exceptions.** A mapping deliberately kept off the page goes in `EXEMPT` with the reason, and only when showing it would mislead, never because registering it is work (empty). Registering means: the generator names it with its columns, a page under `site/src/content/docs/reference/catalogues/` renders it in both languages (a new catalogue gets a page of its own, listed in `catalogueSlugs` in `site/src/data/topics.mjs`; a table that belongs beside another, as the absorption areas belong beside the absorption coefficients, joins that page), and its key joins the union in `site/src/components/Catalogues.astro`. The page's frontmatter `references` name the work behind every table its rows come from, in both languages, each entry listing in `tables` the keys of the tables it printed (the `table` every row carries), so the bibliography describes every book a row cites; the airs the library fixes itself (`phonometry-...`) name none. A key starts with its work, the first word of the first author's surname or of the organization (`ORGANIZATION_KEYS` in `site/src/lib/catalogue-sources.mjs` holds a short name such as `ashrae`) with the year, or a standard's issuer and number, and only that work's entry may claim it: for a standard, an entry whose designation carries the key's number. The issuer is not held, since one text carries the designations of several bodies (`en-12354-annex-a` is claimed by ISO 12354-1:2017, which Europe publishes as EN ISO 12354-1:2017). Each entry's note names its catalogue ("the source of the rows of the catalogue of carpets that cite it"), never "this catalogue": a work only catalogue pages cite is described on the bibliography by those notes, unless `site/src/data/bibliography.mjs` writes a note of its own for it, and the structured data check fails on a description that points at a catalogue it does not name. Each catalogue a page renders is a `Dataset` in the page's structured data, and the overview of the catalogues is the `DataCatalog` that lists them: the first catalogue takes the page's title, and its description too unless the page renders more than one, when the paragraph that opens the page describes it, and a catalogue the page renders after it sits under a `##` heading of its own, whose text names its dataset and whose opening paragraph describes it. That paragraph is one the page itself holds, never one inside an aside, a list, a quotation or a component, and its text is what the page shows of it, so write each of those paragraphs to stand on its own. A column headed by its band alone (`125 Hz`) holds a quantity the dataset has to name, so a new banded table adds its quantity to `BAND_QUANTITIES` in the generator, in English and Spanish, named as the pages of each language already name it. The dataset is based on the works its tables were read from, is dated as its page is, and offers no download of its own; its licence is the library's MIT, which the package ships the same rows under, and each work it is based on keeps its rights over the values it printed. Every `Dataset` a page publishes, a catalogue the overview lists and a data set a guide cites included, carries a name, a description, a creator and a licence on that page, since Google reads each page alone and refuses a `Dataset` without a description: the overview lists each catalogue with what its page says, and a page cites a data set with its note as the description, so a data set in a page's `references` needs a `note`, its authors or organization, and its `license`. The structured data check holds each dataset to its built page: its name is the page's title or one of its `##` headings, and its description one of its paragraphs, or the page's own description on a page of one catalogue. The guard sees only the generator; the generator fails on a band column whose quantity it does not name, and the site build fails on the rest, a catalogue the generator writes that no page of a language renders, a page under `reference/catalogues/` missing from `catalogueSlugs`, a printed table no entry of the page's references claims or two entries claim, a claim on a key of another work, `tables` on a page that is not a catalogue page, a first catalogue of several with no paragraph before it, a later catalogue with no heading or no paragraph of its own, and a heading or a paragraph that names or describes a dataset and holds what the page shows as something other than text: a component of its own, an expression or a formula.

## Errata entries

<a id="f57"></a>
### F57. Cite an errata entry's page by document, edition, PDF page and printed folio

**Why.** Text extraction silently deletes glyphs (most cited documents emit no radical at all), and an entry drafted from extracted text once accused an author of printing 2/(3 pi) where the page prints 2/(sqrt(3) pi). The entry states what the page prints, not how it was read ([P10](prose.md#p10)).

**Do**

```markdown
- **Evidence:** ... Verified on PDF page 31 (printed p. 25) of ISO 3744:2010.
```

**Don't**

```text
- **Evidence:** the extracted text of /home/me/iso9613.pdf reads ...
```

**Enforced by:** `scripts/check_errata_evidence.py`, `make errata-evidence`, `CI: guards-prose/errata-evidence`

**Exceptions.** Cite the document, never a file path. A claimed ratio within 0.5 % of a familiar irrational (sqrt 2, sqrt 3, pi, 2 pi, ln 2) or a small integer is the signature of a lost glyph, and clears only when the same entry cites the page it read (`--ratios`). `PAGE_CITATION_ALLOWLIST` of the script holds, by entry title with its reason, the entries filed before the page rule or whose claim is not a reading of characters (24); it only shrinks.

<a id="f58"></a>
### F58. Quote a printed value and its symbols as the source prints them, and restate it with a decimal point

**Why.** The registry cites what is printed, and a reader checks an entry against the page: a quotation that changes a character of the print is no quotation. Everything around the quotation is our own English, and English takes a point ([P9](prose.md#p9)): until 2026-11-15 the registry kept the comma of an ISO, EN, IEC, DIN, ECMA, UNE, OJEU or BOE print in its own arithmetic too, "though the prose is English", and the guides and docstrings that restated a printed value followed it, so a page wrote “83,523 4 dB” for a sum it had computed beside `0.5 dB` for one it had measured. The site renders the registers with KaTeX and GitHub renders docs/ERRATA.md with its own maths, so the LaTeX has to work in both.

**Do**

```markdown
- **The print:** $L_{n,\text{sum}} = 83{,}523\,8\ldots = 84\ \text{dB}$.
- **The problem:** the column sums to 83.523 4 dB, not the printed 83.523 8 dB;
  ISO 9613-1 prints $a = 2.2560 \times 10^{-5}$ per metre.
```

**Don't**

```markdown
- **The print:** $L_{n,\text{sum}} = 83.523\,8\ldots = 84\ \text{dB}$.
- **The problem:** the column sums to 83,523 4 dB, not the printed 83,523 8 dB;
  ISO 9613-1 prints a = 2,2560 × 10⁻⁵ m⁻¹ (`a = 2.256e-5`).
```

**Enforced by:** `scripts/check_decimal_comma.py`, `make decimal-comma`, `CI: guards-prose/decimal-comma`, review

**Exceptions.** A literal transcription keeps the print's separator, whichever it is: the `**The print:**` field of an entry, every line of it; text between quotation marks (`Clause 7.6 lists "0,5 m between any microphone position and the wall"`); a block quote that reproduces the page; the printed column of the conformance report. Look at the page before assuming the separator: a comma for ISO, EN, IEC, DIN, ECMA, UNE, the EU Official Journal and the BOE, a point for English books and papers. Outside a transcription a restated value takes the point and keeps its digits and its grouping: `83,523 4` becomes `83.523 4`, `$0{,}16/5$` becomes `$0.16/5$`, the printed “75,2527 dB” becomes the printed `75.2527 dB`. A decimal comma in transcribed maths is `{,}`; display math sits on its own lines; no Unicode superscripts, no `3.2e5`, no formula in backticks; a quantity in prose stays prose (`20 kHz`). The English wording is authoritative; the Spanish edition quotes the same print and writes its own text with the comma ([F28](#f28)). A number that may be a thousands group as well as a decimal (`1,840 m`) is decided by a person against the page, not by a sweep.

<a id="f59"></a>
### F59. Add or remove an errata entry in docs/ERRATA.md and docs/ERRATA.es.md together

**Why.** The Spanish register is translated entry for entry, and the evidence pages are generated from both. Each page names the documents it corrects by their bibliography entry, in its `corrects` field and in its structured data, where they are what the page is about beside the software; so the generator stops on a document no page cites (`--list-unmatched` lists them), the site build on one its bibliography does not define, and the structured data check on a page whose `about` names other works than its `corrects` lists, or in another order. Until they did, each of the 95 family pages per language was about phonometry alone for a search engine.

**Do**

```text
One commit adds the entry to docs/ERRATA.md and its translation, same position, same document named in the heading, to docs/ERRATA.es.md; and, if no page cites that document yet, adds it to the references of the guide that implements it (its Spanish twin too; `make llms` writes its GitHub copy).
```

**Don't**

```text
A commit that adds the English entry and leaves the Spanish register for later.
```

**Enforced by:** `make site-reports`, `CI: guards-prose/site-reports`, `tests/test_generate_site_reports.py::test_every_family_page_names_the_works_it_corrects`, `tests/test_generate_site_reports.py::test_a_family_page_names_these_works`, `tests/test_generate_site_reports.py::test_the_documents_that_print_a_defect_too_are_named_apart`, `tests/test_generate_site_reports.py::test_the_index_says_each_thing_of_its_introduction_once`, `tests/test_generate_site_reports.py::test_an_edit_inside_a_paragraph_left_out_stops_the_run`, `site/scripts/check-structured-data.mjs`, `CI: docs.yml:build/structured-data`

**Exceptions.** A document no guide implements goes in the references of the bibliography page itself. Where the registry writes a cited document otherwise than the guides do, its spelling goes in `DESIGNATED_AS` in `scripts/generate_site_reports.py`, never a second entry, and only for the same text: one amendment written two ways, or an identical-text adoption whose defect the registry shows in the original. A translation or any other adoption whose errata may be its own is cited under its own designation, in an entry of its own, marked `implemented: false` when the guide implements the original. A book or a paper's family names its works in its `SOURCES` row. The generator writes `corrects`, never `references`, on an errata page: references would also make its chips and its search tokens and rank it with the guides written to the document. An entry whose defect other documents print too, as ISO 3741, 3743-1, 3746 and 3747 print Equation (21) of ISO 3744, stays one entry under the document its heading names; its row in `SHARED_PRINT` in the generator names the others, which the page lists in `correctsAlso` and not in `corrects`, so the guides to them are led to the entry and the page's `about` stays what its headings print. The page of each of those documents that has a family of its own gets a sentence under its introduction that links the entry. The registry's index opens with an introduction of its own, so the generator transplants only the paragraphs of the registry's introduction the index does not say (`said_on_index` in the generator, each by its opening words, the digest of its text and the words the index says it in); a paragraph added to the registry's introduction reaches the index, and the run stops when the index no longer says one it leaves out, or when the registry edits one: carry the edit to the index's introduction, then pin the digest the stop prints.

## Clip frames

<a id="f60"></a>
### F60. Hold every frame of a clip to the figure gates before it is encoded

**Why.** The figure gates read the committed SVGs, and a clip has none: its frames exist only while the encoder pulls them. The EPNL flyover clip shipped its "microphone" label struck through by the ground line in every frame, and it was found by eye. A render now draws each frame as the SVG the figures are saved as, in the order the animation draws it, and holds it to the gates that apply to a frame: text and tick clearance, legends and chips over a datum, and the tick labels of an axis on the light frames in both languages, the contrast of a fill on every frame and of a stroke on the dark ones, the minus sign everywhere and the decimal comma in Spanish. A label drawn with a halo is read like any other. The four variants of a clip are inspected before any is encoded, so a finding in one, the dark page or the Spanish text alone, stops the whole clip; it names the clip, the variant, the frame and the finding, and nothing is encoded, stamped or published.

**Do**

```bash
make animation-audit ANIM=anim_epnl_flyover   # every frame of its four variants, no video
# the render audits first, with the ffmpeg build the clips are calibrated on
ffmpeg_dir="$(make -s clip-ffmpeg)" && PATH="$ffmpeg_dir:$PATH" make animations ANIM=anim_epnl_flyover
```

**Don't**

```text
Place a clip's label by eye on the poster still and publish the clip: the
frames between the first and the poster are never looked at.
```

**Enforced by:** `scripts/clip_frame_audit.py`, `make animation-audit`, `tests/test_clip_frame_audit.py`

**Exceptions.** Every frame is inspected, none sampled: run over every frame of the 43 clips as they were drawn before the audit, 24 of the 314 runs of a finding held for a single frame (in six clips), which any stride would have let through. A finding that is a decision goes in the gate's own exemption table, with the reason, keyed for a clip the way that table keys a figure: `check_figure_text_clearance.EXEMPTIONS` by the drawing with its language suffix (`anim_epnl_flyover`, `anim_epnl_flyover_es`) or `drawing: text`; `check_figure_legends.EXEMPTIONS` by the clip alone; `check_figure_minus_sign.ALLOWED` and `check_figure_decimal_point.ALLOWED` by `clip: text`, with no language or theme suffix. The figure gates leave such an entry alone, and the audit-only run fails it once no frame fires it. No CI job runs the audit, because CI cannot render a clip: the freshness check ([F52](#f52)) fails a change to a clip's drawing code, in `scripts/figures`, in the `phonometry._plot` helpers it draws with or in the encode path of `phonometry.io`, until the clip is rendered again, and the render runs the audit. A change to the audit or to a checker moves no fingerprint, so after one, `make animation-audit` over every clip shows whether the published clips still pass.

## Clip fields

<a id="f61"></a>
### F61. Step a clip's field where the registry puts it, and keep it on that device between captures

**Why.** A scene steps `phonometry.simulation` on the device its clip is measured to want (`scripts/clip_placement.py`, `figures.registry._ANIM_DEVICES`), which is a GPU for the large fields. Code that works on NumPy breaks there: CuPy refuses a host array added into a device field, and a field read to the host on every step costs a copy and a sync per step, which can cost more than the step.

**Do**

```python
import clip_placement
import numpy as np
from figures.fields._core import _host

from phonometry.simulation import FDTD2D

sim = FDTD2D(c=..., dx=..., compute=clip_placement.compute_for("anim_fdtd_open_end"))
xp = sim._backend.xp
row, omega, phase, beta, steps, every = 40, 2.0 * np.pi * 500.0, 0.0, 0.98, 600, 6
taper = sim._backend.asarray(np.hanning(sim.p.shape[1]))   # once, before the loop
ms = sim._backend.zeros(tuple(sim.p.shape))
frames = []
for i in range(steps):
    sim.step()
    sim.vy[row] += taper * xp.sin(omega * sim.time - phase)
    ms = beta * ms + (1.0 - beta) * sim.p**2
    if (i + 1) % every == 0:
        frames.append(_host(sim, sim.p[::2, ::2]))
```

**Don't**

```py
sim = FDTD2D(c=..., dx=...)           # no compute=: PHONOMETRY_COMPUTE decides
ms = np.zeros_like(sim.p)
for i in range(steps):
    sim.step()
    sim.vy[row] += np.hanning(sim.p.shape[1]) * np.sin(omega * sim.time - phase)
    level = float(sim.p[iy, ix])
    frames.append(sim.p[::2, ::2].astype(np.float32))
```

**Enforced by:** `tests/test_clip_scenes_on_devices.py`, `tests/test_clip_placement.py`

**Exceptions.** Code before the loop builds maps and drive vectors with any NumPy call; they go to the device once, through the engine's `asarray`. A capture brings its frame to the host with `_host`; a reduction over every step stays in the engine's namespace and crosses once, after the loop. A clip's device is measured, never guessed: it is the GPU only where the field was measured to save a fifth or more of its time there and to stay close to its NumPy field, output by output, with the NumPy reference run in the same container image as the GPU run (NumPy's float32 `log10` changed bits between 2.5.3 and 2.5.4 on the same CPU). Every output keeps its NaN and infinities in the same places; a float64 output stays within 1e-9 of its peak; a float32 output, a frame among them, within 1e-9 of its peak or within one float32 step (one unit in the last place) of every value, since a bound below a float32 value's own resolution would demand bit identity, and neither result is more accurate than the other. The fields step in float64 on every device.

## Install commands

<a id="f62"></a>
### F62. Quote the extras of every install command

**Why.** zsh, the default shell on macOS, reads the brackets of an extras requirement as a glob and stops with "no matches found" before pip runs. A command copied from a page, a docstring, a message the library raises or the README must run as written in every shell.

**Do**

```bash
pip install "phonometry[torch]"
pip install -e ".[full]"
pip install torch --index-url https://download.pytorch.org/whl/cpu   # a CPU-only Linux machine, first
```

**Don't**

```bash
pip install phonometry[torch]   # zsh: no matches found: phonometry[torch]
```

**Enforced by:** `scripts/check_quoted_extras.py`, `make quoted-extras`, `CI: guards-prose/quoted-extras`, `tests/test_check_quoted_extras.py`

**Exceptions.** A line that shows zsh's own "no matches found" is the failure shown on purpose. Tests are not published and are not read. A sentence that names an extra without installing it (the `[torch]` extra) is not a command. A requirement is one word of the command, so a quote that opens it quotes all of it, a path or a variable inside included.

## Page descriptions

<a id="f63"></a>
### F63. Give every page a description of 160 characters or fewer that no other page of its language repeats

**Why.** The frontmatter `description` is the line a search result shows under the title, and no reader of the page ever sees it. 461 of the 996 published pages carried one longer than 160 characters: Bing's tools flag "Meta Description too long or too short" (160 is the figure its older guidelines stated), Google cuts the snippet wherever it needs to, so the reader gets half a sentence, and Bing's Recommendations count "Too many pages with identical meta descriptions". A page with no description inherits the 319-character site description and fails as too long, and as a duplicate once a second page of its language forgets too. An API page takes its description from the opening of the module docstring ([D1](docstrings.md#d1)): the lead paragraph when it fits in 155 characters, otherwise its opening sentence, and `make api-docs` stops on a module where neither fits rather than cut one mid-sentence.

A guide whose first section asks how to do something "in Python?" ("con Python?" or "en Python?") says Python in its description too: the question is there for a reader who looks for a library, and the description is the line that reader sees first.

**Do**

```yaml
description: "Airport noise by ECAC Doc 29: the noise-power-distance engine, per-segment corrections of a single event and SEL contours on a ground grid."
```

**Don't**

```yaml
description: "The ECAC Doc 29 airport-noise method: the noise-power-distance engine, the per-segment corrections of the single-event calculation (impedance, lateral attenuation, engine installation, duration, noise fraction, start-of-roll directivity) and the ground-grid SEL contour."
```

**Enforced by:** `site/scripts/check-descriptions.mjs`, `CI: docs.yml:build/descriptions`, `site/scripts/check-descriptions.test.mjs`, `CI: docs.yml:build/script-tests`, `tests/test_api_docs_generator.py::test_every_api_page_has_a_description_short_enough_to_show_whole`

**Exceptions.** The Spanish API pages carry the English description of their twin and name that twin canonical (`site/src/lib/fallback-routes.mjs`), and the redirect stubs and the error page are not pages a search engine indexes; the check skips all three. A Spanish description is written for its page, not cut down from the English one, and the length counts characters, not bytes.

## Page size

<a id="f64"></a>
### F64. Keep every built page under 1 800 000 bytes of HTML

**Why.** Googlebot fetches the first 2 MB of a page, counted on the uncompressed HTML, and indexes nothing past it ([Googlebot](https://developers.google.com/search/docs/crawling-indexing/googlebot)). No console reports the cut: the page shows as indexed and its tail is simply never searchable. The published catalogues reached 4.7 MB in English and 5.2 MB in Spanish on one page, so about two thirds of their rows never reached the index, and the errata registry (4.9 MB) and the conformance report (2.5 MB) were past the limit as well. The cap is a tenth under 2 000 000 bytes, so a page is caught while a table can still grow by some rows. A page that outgrows it is split where its readers already think of it as parts (one page per catalogue, one per document family of the errata), or loses the markup every row repeats (a scoped class on each cell, a copy of the row's text, a per-cell attribute the client can work out from the column).

**Do**

```text
one page per catalogue under /reference/catalogues/, each well under 1 MB,
and a row that carries only what its position does not say
```

**Don't**

```text
every catalogue on one page, each of its 25 800 cells carrying a scoped
class, its column's heading and its unit
```

**Enforced by:** `site/scripts/check-page-size.mjs`, `CI: docs.yml:build/page-size`

**Exceptions.** None. The redirect stubs and the error page are small and are counted like any other file; a page that cannot be split or slimmed below the cap is a design question to settle before it is published, not an entry here.

## Inline code spans

<a id="f65"></a>
### F65. Read a page's inline code spans through `scripts/markdown_spans.py`, never with a pattern of your own

**Why.** A code span opens on a run of backticks and closes on the next run of exactly as many; a backslash before the opening run escapes its first backtick, and inside the span a backslash escapes nothing (CommonMark 0.31.2, 2.4 and 6.1). Nine scripts that read the prose of a page found spans with a pattern of their own, a backtick, anything but a backtick, a backtick, and each misread a span of two backticks that holds one, an escaped backtick, or a span that ends in a backslash: the prose up to the next backtick was hidden from the check, or code was checked as prose. The curated API table and the translation tables were read that way until this rule. What a reader takes out of the prose besides its spans, a comment, a URL, a link destination or the value of an attribute, opens where it is written, and whichever of them and the spans opens first wins (CommonMark 0.31.2, 6.1): a URL in a code span is code, and a backtick inside a URL opens no span. So a reader hands them to the same pass, `comments=` for the comments a page does not show and `constructs=` for its own patterns, and takes nothing out before the spans: the em dash check blanked its URLs and comments first, a URL in a span took the backtick that closed it, and every span after it paired with the wrong run, so that an option two spans on read as prose and the prose between two spans read as code.

**Do**

```python
import pathlib
import sys

import phonometry

checkout = pathlib.Path(phonometry.__file__).resolve().parents[2]
sys.path.insert(0, str(checkout / "scripts"))  # a script in scripts/ has it already
from markdown_spans import inline_spans

cell = "``a`b`` and `c`"
spans = [cell[start:end] for start, end in inline_spans(cell)]  # ['``a`b``', '`c`']
```

**Don't**

```py
names = re.findall(r"`([^`]+)`", cell)  # ['a', ' and ']: the prose read as code
```

**Enforced by:** `scripts/check_span_readers.py`, `make span-readers`, `CI: guards-prose/span-readers`, `tests/test_check_span_readers.py`, `tests/test_markdown_spans.py`, review

**Exceptions.** The site's scripts read spans through `site/scripts/shared/markdown-spans.mjs`, the same reading in JavaScript. A backtick right after a colon opens a role of reStructuredText (`:math:` and its kin), which Markdown does not have, and is not read as a span. A script that reads the docstrings of the library reads reStructuredText, whose inline literal is two backticks, and one that reads a JavaScript template literal reads no span at all: each is listed in `EXEMPT` of the check, keyed by the file, with the reason, and an entry that covers nothing fails. The site's code is read line by line, without a parser, so a pattern built across lines is not seen there. The check knows a span by its opening, a backtick or a run of them written out or with a quantifier, with any white space after it, and by what it holds written as anything but a backtick or as anything at all; a pattern that takes only some characters between two backticks, a word (`\S+?`) or a file name (`[\w./-]+\.json`), reads a token that no span reader stops at, and is left alone: a pattern of that kind that is meant as a span reader is not seen. A pattern built from names bound to several strings (in two branches, to the items of a tuple, by `+=`, or by a loop or a comprehension to each item it walks), or written as a choice (`a if flag else b`, `a or b`), is read as every string it can be; one that can be more than 1024 is refused unread, never read in part. A name is read where Python binds it: a comprehension's variable stands for the items it walks inside the comprehension only, a name a `:=` in a comprehension binds stands for its value in the function around it, one declared `global` or `nonlocal` in the module or in the function that binds it, and a parameter of a lambda or a function for its default, read in the scope around it, as well as for whatever its caller passes, whatever the function or the module binds under that name; a method does not see the names of its class body.

## Processes a page starts

<a id="f66"></a>
### F66. Start a process from the site's source once per build, never once per page

**Why.** A build renders about a thousand pages, so a process a page starts is about a thousand processes, and a synchronous one stops every other page while it runs: `build.concurrency` buys nothing. One `git log --follow` per page, called from the head of each page through `site/src/lib/page-dates.mjs`, was 86 % of a CPU profile of the route phase. In the docs workflow's blobless clone each one could also wait on old blobs from the network. And the same pages took 12 minutes on one day and 45 on the next with every check of the job green, because nothing fails on a build that is merely slow. Read what the whole build needs in one pass, on first use, and answer each page from the result.

**Do**

```text
the first page that asks runs one git log over the docs tree, and every page
after it reads the map that pass built
```

**Don't**

```text
each page runs git log --follow on its own file while it renders its head
```

**Enforced by:** `site/scripts/check-render-spawns.mjs`, `CI: docs.yml:build/render-spawns`, `site/scripts/check-render-spawns.test.mjs`, `site/scripts/page-dates.test.mjs`, `site/scripts/content-dates.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** A file whose process does run once per build is listed in `ONCE_PER_BUILD` of the check, with the reason, the number of calls it holds and what it exports; a call the entry does not count, an export it does not name, which would hand the process to every page, and an entry that covers nothing, fail. The check reads what a page can run: everything under `site/src/`, `site/astro.config.mjs` and what those import from elsewhere in the site, found the way Vite finds them. The scripts the build runs before and after it renders start what they need, because each runs once. The check reads text, so that it needs no install: a module name built up at run time is not seen, a call under an alias is not counted, and it does not read the dependencies. The packages it knows to wrap `child_process` are a closed list, `SPAWNER`: a package not on it is not seen, and a new wrapper has to be added to it.

## Printed outputs

<a id="f67"></a>
### F67. Write beside a print what it writes: its values first, in their order

**Why.** The guides teach through the value a print writes, given in a comment at the end of the print's line or on the comment line under it: about 2 000 such comments on some 150 English pages, and as many again in the Spanish twins and in the copy `docs/` then held by hand. The snippet gate ran every one of them and judged only whether the page finished, so a change to a solver, a catalogue row or a rounding that moved a printed value would pass CI with the old value still in the comment, and a translator's edit to one twin's comment could leave the two languages promising different numbers.

**Do**

```python
print(round(2 / 3, 2), 5)  # 0.67 m, 5 s: the second room
```

**Don't**

```py
print(round(2 / 3, 2), 5)  # 0.66 m, 5 s: a value the print does not write
```

**Enforced by:** `scripts/check_doc_snippets.py`, `make snippets`, `CI: doc-snippets/doc-snippets`, `tests/test_check_doc_snippets.py`

**Exceptions.** A comment is an output when it opens like one: with a digit, a sign or a decimal point before one, a bracket or a quote around a value, an empty container (`()`), `True`, `False`, `None`, `nan`, `inf`, an ellipsis or `~`, or with the word the print's own label opens with. What leads the output is read past first: the second `#` of a comment aligned under another, an `e.g.` (`p. ej.`), and the symbol the value is named by with any arithmetic that leads to it, so that `LWA = 89.7 dB(A)` and `Ld = 12 - 10 = 2.0 dB` are read from the value after the last `=` and `ΔLta ≈ 11.1 dB` from the value the `≈` gives roughly. The reference of a formula that the print writes before its values (`(A.4) -0.638 0.035`) is read with them. A comment that opens on any other word is held when the run shows the print writes that word first, as it writes a rating, the name of a class or a message (`engineering`, `GuideValues(a_u=0.1, ...)`, `leq() takes 1 positional argument but 2 were given`); otherwise it describes the line and is not read, and neither is a comment that opens on a bracket around words (`(n_samples,)`). A comment that names the values in words of its own before giving them (`well depths in cm: [ 0. 4.9 ...]`) is therefore not held, since it reads exactly like a row quoted from a source beside the print (`Long: 52 42 30 18 ...`): write the values first and the note after them to have them held. Every call of `print` in a block the check runs is read, a statement of its own or inside another (`result = print(2)`), and a name `print` the page binds to something else, by a statement (`from rich import print`), by importing every name of a module (`from rich import *`) or as it runs (`builtins.print = ...`, `globals()["print"] = ...`, which the run shows by what the name holds when it ends), is held when its calls reach the builtin, and on such a page a print whose calls the run did not record is not reported as one the page does not run; a sketch is not run, and a page of `_SKIP` is run only to show that it still fails, so neither has its comments held ([F16](#f16)). A print is read as it writes: with the separator and the ending it was given, so `print(1, 2, sep="")` writes the one value `12` and a loop of `print(x, end=" ")` writes one line, and with only what its file took of each argument, each separator and the ending, so a print to a closed file writes nothing, one to a file whose `write` says it took the first character of each piece writes those characters, and one to a file that takes none of the separator writes `print(1, 2)` as `12`; a minus sign (U+2212) it writes reads as a hyphen, as it does in a comment. A sign right after a digit, a letter, a point or a closing bracket joins what stands either side of it and signs no value, in a comment and in what the print wrote alike, whichever wrote it, as the hyphen of a range or a name does (`50-80 Hz`, `NC-35`, which `f"{a}-{b} Hz"` and `f"NC{n}"` with a negative `n` print); any other sign is the sign of the value after it, so a sign the print's own string writes right before a value it formats is that value's (`f"-{x:.2f} dB"` writes a negative number). A comment is read at the end of the print's last line or on the comment line under it, where, inside a statement that runs on past the print, only a comment that opens like its output is its own; a print that has none there is read at the end of the statement it stands in or on the comment line under it, as are the other such prints of that statement, held together to what their calls wrote in the order they came (`0 10 1 11` beside two prints of a comprehension that take turns), each call read with the label of the print that made it. A print inside another's arguments makes a call of its own, told apart from the other by where it stands and not by the line both open on: a comment on the inner print's own lines holds its call and those of the prints inside its own arguments that have no comment of their own, at any depth, and the comment of the print around it holds that print's call and none of theirs (`None 2` beside `print(print(1), 2)` when `# 1` stands on the inner print's line, `None 3` beside `print(print(print(1, end=" "), 2), 3)` when `# 1 None 2` stands on the middle print's last line). An inner print that closes on the line the print around it closes on shares its comment, which then holds the calls of both in the order they wrote (`2 1 None` beside `print(1,` over `print(2))`), and the comment of a statement whose prints are all held by comments on their own lines stands for none of them. A comment goes on over the comment lines under it which open like an output or that an open bracket carries on to. Prints that follow one another with no comment of their own share the comment lines under the last of them, one each; when one of those lines opens on a word, only if there is exactly one line for each print. The values are held, not the layout or the words: a unit or a word may stand between two of them, a word or a number of the print's own string literal (its label) need not be repeated, a unit's power (`m/s^2`) and a symbol's index (`A(8)`) are not values, a number holds at the last digit it writes (`0.67` states `0.6666`, `1.0012e6` states `1001249`), read digit for digit rather than as the float it becomes (`9007199254740993` does not state `9007199254740992`, the one float both read as), a complex number holds each of its parts that way (`(1.23+4.57j)` states `(1.234+4.567j)`), spaces around the sign of its imaginary part, as NumPy pads an array (`[ 1. +1.j 10.5+2.j]`), not splitting it, nor a print that spells it from two values it computes and its own sign and `j` (`f"{a} + {b}j"`), nor one whose own string writes one of its parts (`f"{a} + 2.5j"`), which the comment may state whole (`1.0 + 2.5j`) or by the part the code computes alone (`1.0`), and a part it does not write at exactly zero, `~` widens that to a unit of the digit, digits followed by an ellipsis (`55.350667...`, or the imaginary part of `1.23+4.56j...`, whose real part is written in full and rounds) state the start of the printed ones, sign and all (`-0.0...` does not state `0.00`), an ellipsis stands for the values it leaves out and the ones after it end a line, two ellipses with only words between them leave out one stretch, one value states an output that is that value throughout, and a Spanish page may write a decimal comma, a comma between two digits inside a bracket being read as the comma of a list (`[1,2]`) when that is how the comment states the output, the commas of all its brackets alike: a comment that writes a decimal comma in one of its brackets has said what its commas are, so “[0,5; 1,5] [1,2]” reads `[1,2]` as 1.2, as a reader does, and a list beside it is written `[1, 2]` or `[1; 2]`; one outside a bracket is read only as a decimal point (“0,5 dB” does not state `0.4 dB`). What a comment writes after the last value the print wrote is a note, except a value that stands inside a bracket still open at that last value, or that follows it with only spaces, commas or opening brackets between and no word after it, the words the print wrote and the numbers of its label read past with a colon or an equals sign after them, so that the value right after them is the comment's opening value when the print wrote no value; and except the first value after the first ellipsis, a note before it or not, which says the print goes on to it: a print that writes `[0.52 0.7  0.8 ]`, `(5,)`, `Bands: []`, `[99.8]` or `99.8 dB` beside the comment `[0.52 0.7  0.8  0.89]`, `(5, 59225)`, `Bands: [12.6, 15.8]`, `[99.8 ... 87.7]` or `99.8 dB at 125 Hz ... 87.7 dB at 8000 Hz` fails, while `0.358  (0.458 with normal hearing)`, `4.606 1/s` and `engineering (Table 2 class 3)` beside `engineering` keep their note. An arrow (`->`) may end what a line states and start its note, unless the print writes the arrow itself; a note that writes an ellipsis before a number of its own (`7 octaves ... 3 thirds`) goes after an arrow, since the number after that ellipsis is read as promised. A comment beside a print in a loop states the first lines it writes; a comment over several lines may instead state one line each, with its own note; a comment that quotes a message word for word may stop where its quotation does, inside the message: the words of the print's own label are repeated, not quoted, and a value the print writes apart from the message, as another argument, is still to be stated (`Levels: 1` does not state `print("Levels:", 1, 2)`). Every edition written by hand runs and is held to its own run: the English page and the Spanish twin; the GitHub edition carries the English page's code byte for byte and is not run again. There is no list of excused comments and none is to be started: a comment the check misreads is taught to it, and a comment that is wrong is corrected in all three editions.

## Figures a plot leaves

<a id="f68"></a>
### F68. Close the figure a plot made when it raises, through `closes_its_figures`

**Why.** A `.plot()` makes its figure first and draws into it after, so a keyword matplotlib refuses (`colour="red"` for `color`) raised from the drawing and left the half-drawn figure open: a notebook showed it under the traceback, and pyplot held it until the kernel ended. 220 of the results `tests/result_factories.py` builds did so. `closes_its_figures` in `src/phonometry/_internal/figures.py` closes every figure that opened during the call when the call raises, and leaves the figure of an axes the caller handed it. `RichDisplay` wraps the `plot` and `plot_*` methods of every record with it as the class is made; a plotting class that is no record wraps the renderer its method hands the drawing to; every `plot_*` function a domain publishes, such as `materials.plot_qrd_geometry` or `room.plot_excitation`, carries the decorator on its renderer, and so does `_showfilter`, which draws the response a filter bank's `ResponsePlot` asks for.

**Do**

```python
from phonometry._internal.figures import closes_its_figures


@closes_its_figures
def plot_chain_geometry(chain, ax=None, **kwargs):
    if ax is None:
        _, ax = plt.subplots()
    ax.plot([0.0, 1.0], [0.0, 0.0], **kwargs)
    return ax
```

**Don't**

```py
def plot_chain_geometry(chain, ax=None, **kwargs):  # of a class that is no record
    _, ax = plt.subplots()
    ax.plot([0.0, 1.0], [0.0, 0.0], **kwargs)  # a refused keyword leaves the figure open
```

**Enforced by:** `tests/test_plot_errors.py`

**Exceptions.** The renderer is wrapped rather than the method where the method's file is fingerprinted by the GPU proof, as `FDTD2D`'s is. A plotting class that is no record, and a `plot_*` function a public module publishes, is listed in the test with an input it is drawn from, and the test fails on one it does not list or on a published function without the decorator.


## What the build prints

<a id="f69"></a>
### F69. Leave the site build printing no warning

**Why.** A build that passes says nothing about what it printed on the way, and a log of a thousand route lines is read by nobody. Three warnings rode in every build of the site that way: Astro's notice that the Markdown plugins were set through `markdown.remarkPlugins` and `markdown.rehypePlugins`, which it deprecates; KaTeX's report, twice per language, that it had no metrics for the µ written inside `\text{}` on the sound-strength page, which therefore took its glyph from a fallback font; and Starlight's lookup of a 404 entry the site does not have, printed glued to the end of a route line. The first two were ours to fix and stayed until an audit read the log by hand. The docs workflow keeps the build's output, and `site/scripts/check-build-output.mjs` fails on a warning of Astro's logger (which Vite and the integrations log through), on a line that says something is deprecated, on KaTeX's strict-mode report and on a process warning from Node, read from where it starts to the end of its line wherever on the line it starts. Fix what it names where it is printed from: the config, the page, the script.

**Do**

```text
the formula writes the micro prefix as KaTeX knows it, \mu\text{Pa}, and the
build prints nothing about it
```

**Don't**

```text
the formula writes the character µ inside \text{}, the page builds, and every
build prints "LaTeX-incompatible input and strict mode is set to 'warn'"
```

**Enforced by:** `site/scripts/check-build-output.mjs`, `CI: docs.yml:build/build-output`, `site/scripts/check-build-output.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** A warning the site cannot silence is listed in `KNOWN` of the check, word for word as the build prints it from where its shape starts, with the reason; an entry the build no longer prints fails, so the list empties as the fixes land upstream, and today it is empty. The check reads the output of `pnpm build` alone: `pnpm install` and the checks after the build are not read. A warning printed in a shape the check does not know is not seen; a new shape is added to `WARNINGS` with a test.

## Catalogue links

<a id="f70"></a>
### F70. Link a standard's catalogue page by the number its catalogue gives the edition the page cites

**Why.** A link to the ISO catalogue or the IEC webstore carries a number and nothing else, so a slip of the number opens another document while the page builds, the link resolves and nothing looks wrong until a reader follows it. A review found the tone-burst guide's reference to IEC 60268-1:1985, in English and in Spanish, opening IEC 60264-2-1:1989; the sweep that followed found 89 more such links in the pages and their mirrors, copied from page to page: ISO 4871:1996 opening ISO 4878:1981, ISO 16283-2:2020 opening two plastics standards, the four parts of ISO 10140 a theory page cites opening numbers the catalogue does not hold, and 5 links opening a later edition than the one the page cites; a review of the check found 5 more opening IEC 60268-5:2003 beside the amended edition, IEC 60268-5:2003+A1:2007, that the pages cite. `scripts/check_catalogue_links.py` reads every such link beside the designation its page gives (a reference's `url` beside its `designation`; a link in its `note` beside the last designation its own clause names, the clause starting after the link before it, the last semicolon or the last full stop, or beside the reference's `designation` when the clause names none; a table link beside its own cell or, when that names no designation, the nearest cell before it that does; a work written as its References section prints it, the title in emphasis as the label of its link, beside the designation in parentheses right after the link even where the title's words name other documents, as the GitHub copy of the bibliography writes every entry; any other link beside its own clause or, when that names none, its entry or paragraph without the clauses that name a later edition, such as "since revised as ISO 13472-1:2022"; in each case with the other links taken out; a link whose label names a designation, publisher and number, beside its label alone, wherever it is written, a table cell, a reference's `note` and a References-section entry whose label is a designation and nothing else among them, so that a cell before it, the reference's `designation` or the designation in parentheses after it naming the document the link opens does not vouch for a label that names another: such a label is read first) and holds it to the designation `scripts/catalogue_ids.json` pins for the number, by a publisher that designation writes, its number and, when the page gives them, its year and its amendments: "IEC 12354-1:2017" does not vouch for an iso.org link, while either publisher names a joint ISO/IEC document in either catalogue; the IEC webstore numbers an edition consolidated with its amendment apart from the edition (IEC 60268-5:2003+AMD1:2007 CSV, not IEC 60268-5:2003), while ISO numbers no consolidated edition, so a page citing ISO 17497-1:2004+A1:2014 links the page of ISO 17497-1:2004, which lists the amendment. An address in a code block, an inline code span or a comment is an example and no link, read as the site reads it through `scripts/markdown_spans.py` (F65); the rest of an inline code span is text the page shows, so a designation set in code beside a link is read as any other, while a comment, which the page hides, is read beside none; a reference's note in the frontmatter is YAML that the site shows as text, so every address in it is a link. A page that gains a catalogue link runs `python scripts/check_catalogue_links.py --refresh`, which pins the new number from ISO's open data or the IEC webstore's own page and drops the numbers no page links.

**Do**

```markdown
- International Organization for Standardization. (1996). *Acoustics —
  Declaration and verification of noise emission values of machinery and
  equipment* (ISO 4871:1996).
  [iso.org catalogue](https://www.iso.org/standard/10855.html).
```

**Don't**

```markdown
- International Organization for Standardization. (1996). *Acoustics —
  Declaration and verification of noise emission values of machinery and
  equipment* (ISO 4871:1996).
  [iso.org catalogue](https://www.iso.org/standard/10868.html).
```

**Enforced by:** `scripts/check_catalogue_links.py`, `make catalogue-links`, `CI: guards-prose/catalogue-links`, `tests/test_check_catalogue_links.py`

**Exceptions.** A document the catalogue no longer lists (IEC 651:1979 has no page on the webstore) is cited without a link. A later edition is linked under its own designation, as a "since revised as" link in an entry or in a reference's `note`, and the entry's catalogue link and the reference's `url` stay on the edition the page cites. Only the ISO and IEC catalogues are read: their numbers are opaque, where the other publishers the pages link put the designation in the address; the two CEN project links are read by review. A file of the GitHub edition under `docs/` is left to the site page it is written from ([F74](#f74)): its links are that page's, read there.

## Structured data

<a id="f71"></a>
### F71. Give a JSON-LD property only to a type schema.org allows it on, and only a value of a type it allows

**Why.** schema.org lists, for each property, the types it may sit on (`domainIncludes`) and the types its value may have (`rangeIncludes`). A consumer that reads the vocabulary drops a property it finds anywhere else, so the page says less than its source does, and nothing that reads the build noticed: the guides hub's ItemList carried `inLanguage`, the journal articles in the bibliography carried `volumeNumber` and `issueNumber`, as far as their reference named them, and the 536 API pages, the English ones and their Spanish fallbacks, carried `codeRepository` and `programmingLanguage`, none of them on a type its property allows. A property that belongs to a related node goes on that node: the volume and the issue of an article are the `PublicationVolume` and `PublicationIssue` it is part of, and the repository and the language of the library are said once, on the software node that every page's `about` names.

**Do**

```json
{
  "@type": "ScholarlyArticle",
  "isPartOf": {
    "@type": "PublicationIssue",
    "issueNumber": "1",
    "isPartOf": {
      "@type": "PublicationVolume",
      "volumeNumber": "64",
      "isPartOf": { "@type": "Periodical", "name": "Applied Acoustics" }
    }
  }
}
```

**Don't**

```json
{
  "@type": "ScholarlyArticle",
  "isPartOf": { "@type": "Periodical", "name": "Applied Acoustics" },
  "volumeNumber": "64",
  "issueNumber": "1"
}
```

**Enforced by:** `site/scripts/check-schema-vocabulary.mjs`, `CI: docs.yml:build/schema-vocabulary`, `site/scripts/check-schema-vocabulary.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** The software node carries `codeRepository` and `programmingLanguage`, which schema.org defines on SoftwareSourceCode only: jmrp.io publishes the same node, `@id` for `@id`, with both, and its software drift check compares the values this site publishes with its own. `DOMAIN_EXCEPTIONS` in the check names each with that reason, and the check fails on an exception no page uses any more. The Person node is jmrp.io's: the build fetches it from jmrp.io's main branch and splices it in as published, so a change made there reaches this site's next build with nothing changed here. On that node, and on every node nested in it, a value outside its range fails, as it does in jmrp.io's own check, but a type or a property schema.org does not define, a property outside its domain and a node with no type are reported and do not fail, so that change cannot stop this site from deploying. The check knows that node by its `@id`, `personId` in `site/src/data/site.mjs`, the one each page's head names the maintainer by; every other node is this site's writing, whatever its `@id`, and fails on every finding. A literal stands for Text in any property, and a Role stands in for the value it qualifies and carries the property it qualifies, as the Schema Markup Validator accepts. A node with no `@type` of its own that adds properties to a node typed elsewhere, by its `@id`, is held to that node's types; one whose `@id` names a node of another site is reported as a reference to it, and is still held to what does not depend on a type: each property defined, each node value in its range. The JSON-LD keywords are read as a JSON-LD processor reads them: a value object is a literal whatever datatype its `@type` names, each member of a `@list` or a `@set` is held to the range on its own, a property under `@reverse` holds the node under it to the domain and the node that carries it to the range, and the properties a node groups under `@nest` are its own. The vocabulary is one pinned release in `site/scripts/schema-vocabulary.json`, written by `site/scripts/generate-schema-vocabulary.mjs`; moving to a newer one is a change of its own, reviewed as the terms that changed.

## The bibliography

<a id="f72"></a>
### F72. Write a bibliography note and section as data keyed by the work, never an entry of the list by hand

**Why.** The bibliography page's list was written by hand, and it fell behind the pages that cite: 212 entries for the 440 works the pages cited, and "Cited by" lists that named the pages of the day an entry was written and none after (Bendat and Piersol, cited by ten pages, listed for four). The build now writes every entry, its citation and its "Cited by" list from the pages' frontmatter `references`, the same works the page's structured data describes (`site/src/lib/remark-bibliography.mjs`); what is left to write by hand is why a work matters and which section of the page it sits in.

**Do**

```js
// site/src/data/bibliography.mjs, keyed by the work's fragment on the English bibliography
'doi-10-1002-9781118032428': Object.freeze({
  section: 'signal-analysis',
  note: Object.freeze({
    en: 'The reference for the Welch spectral estimators and their statistical quality.',
    es: 'La referencia de los estimadores espectrales de Welch y su calidad estadística.',
  }),
}),
```

**Don't**

```markdown
- Bendat, J. S., & Piersol, A. G. (2010). *Random data*. Wiley.
  Cited by [Calibrated spectral analysis](/signals/spectra/spectral-analysis/).
```

**Enforced by:** `site/src/lib/remark-bibliography.mjs`, `CI: docs.yml:build/build`, `site/scripts/check-structured-data.mjs`, `CI: docs.yml:build/structured-data`, `site/scripts/agent-md.mjs`, `CI: guards-prose/llms`, `site/scripts/bibliography-entries.test.mjs`, `site/scripts/check-structured-data.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** A work with nothing written of it still gets its entry, with no note, in the section most of the pages that cite it belong to (`BIBLIOGRAPHY_PREFIXES`). The Spanish page reads the record of the English work it is, whatever its own fragment, and a note carries both languages. The page keeps its headings and the prose under them, each section closed by the comment that marks where its list goes, `<!-- bibliography: signal-analysis -->`. The build stops on a record of a work no page cites, a section the page does not mark or marks twice, a citing page with no title, and a list the page writes itself, the Don't above; check:structured-data then holds the built list to the structured data and to the pages that cite each work, each page once, and fails an item of a list no reference wrote. The GitHub copy, `docs/reference/bibliography.md`, is the page's file in the GitHub edition, written from the same source and the same pages by `make llms`, and CI fails while it is stale, so a citation that changes the list reaches the site page, its Spanish twin and the copy together ([F1](#f1)) with nothing written in any of them by hand.

## Markdown copies of the pages

<a id="f73"></a>
### F73. Publish beside every page a Markdown copy that carries what the page carries

**Why.** An agent reads a page through its copy at `<page>/index.md`, which the page's head, its structured data, its page actions and the llms files all point to. The copies cut from the page source by regular expressions fell short of the page where nobody looked: the two landing pages had none, the Spanish copies started without a title, a self-closing component took its data with it, and `{totalChecks}`, `:::` asides, HTML comments, links that only resolve on the site and a link written relative to the file the text was copied from reached the text. A copy is now written from the page source by `site/src/lib/agent-md/` before the build: the title, a header that says where the page lives, in which language, for which release, by whom, when and against which standards, the body, and the references the page prints. The build is then read the way a crawler reads it, and every copy is held to its page. A crawler also reads an address up to the next space: two asked the site for 24 agent files with the full stop of the sentence that named them on the end, so in a copy and in an llms file an address is a link, an autolink or bare with nothing after it but a space or the end of its line.

**Do**

```text
site/src/content/docs/<route>.mdx  the page, which the copy is written from
dist/<route>/index.md              the copy, each part held to the page:
  # <title>                        the page's <title> without " | phonometry"
  Canonical:, Language:            its canonical link, its language
  Alternate:                       the copy of its hreflang translation
  Version:, Install:, Author:      present; Version: the release being built
  Published:                       the datePublished of the node that
                                   declares the copy
  Updated:                         the moment of the footer's last
                                   <time datetime>, YYYY-MM-DDTHH:MM:SSZ,
                                   on the day of the sitemap's <lastmod>
  Standards:                       documents separated by "; "
  Verified:                        exactly where it states its checks
  Errata:, Used-by:                exactly where it links the errata of the
                                   documents it implements, or the pages that
                                   use the document of an errata page: the same
                                   links in the same order
  License:                         the library's, on every page, a
                                   catalogue's included
  Summary:                         its meta description
  the body                         never empty; a catalogue's tables with
                                   every row the page's tables show
  ## References                    the entries the page prints
dist/llms-full.txt, dist/llms/     every English guide, catalogue and
                                   errata family, as its copy reads: once
                                   in llms-full.txt and in one shard, a page
                                   cut into parts whole again in order
dist/llms.txt                      links every shard file, and no other
site/src/data/llms-shards.json     every shard name the site has published,
                                   each written again or redirected to the
                                   file that covers its subject
every address of a copy or an      [label](https://...), <https://...>, or
llms file                          bare at a space or the end of its line
```

**Don't**

```text
a kind of page that publishes no copy, a copy written or edited by hand, a
header line that says something the page does not (a day other than the
sitemap's <lastmod>), a copy that lost the body or a row of its tables, an
llms file that carries a page other than its copy reads, twice, or not at all,
a shard name the site published that no file answers, or an address the
sentence's full stop, comma, semicolon, colon or closing parenthesis follows:
"Part of https://phonometry.dev/llms.txt." asks for /llms.txt. with the stop on
```

**Enforced by:** `site/scripts/check-markdown-twins.mjs`, `CI: docs.yml:build/markdown-twins`, `site/src/lib/agent-md/test/check-markdown-twins.test.mjs`, `CI: docs.yml:build/agent-md-tests`, `scripts/generate_llms.py`, `tests/test_generate_llms_names.py`

**Exceptions.** A page with no copy of its own is a class of the check's table, with its reason: the Spanish API pages, which show the English text and name the English copy, the redirect stubs and the error page. A new kind of page is a new class with its reason, never a page left out of the table.

## The GitHub edition in the checks

<a id="f74"></a>
### F74. Leave a file of the GitHub edition to its generator: a check that walks `docs/` tells it by its opening comment

**Why.** `make llms` writes a file of `docs/` for every English guide, and the page it is written from is read by every check already. A check that walks `docs/` and reads such a file as written by hand reports each finding of the page a second time, in a file a hand edit cannot fix, and keys its registries by a path the generator owns: the fence check held six `docs/<path>` placeholder lines and the subscript check four `docs/<path>` declarations, each only for the copy of a page it already read.

**Do**

```text
scripts/check_<name>.py:
    from github_edition import is_edition_file
    pages = [path for path in DOCS.rglob("*.md") if not is_edition_file(path)]
```

**Don't**

```py
pages = sorted(DOCS.rglob("*.md"))  # reads the edition as if it were written by hand
```

**Enforced by:** `tests/test_github_edition.py::test_every_script_that_walks_docs_knows_the_edition`, `tests/test_github_edition.py::test_every_module_of_the_site_that_walks_docs_knows_the_edition`

**Exceptions.** The first test reads every Python script under `scripts/` through its syntax tree, and a script that names the tree imports `github_edition`; the second reads the site's own code under `site/` line by line, no JavaScript parser running there, and a module that names the tree imports from `site/src/lib/agent-md/edition.mjs`, where `EDITION_MARK` and `isEditionFile` live (`site/scripts/check-math-render.mjs` walked `docs/` for a stray display delimiter and reported each one of a page a second time, at its copy). Each check that walks `docs/` holds what it does with a file of the edition to a test of its own, named `test_a_file_of_the_github_edition_is_left_to_its_generator` or, in the snippet check, `test_a_file_of_the_github_edition_is_read_at_its_site_page`. A script that names one file under `docs/` (`docs/ERRATA.md`, `docs/conformance.json`) walks no tree and needs no test of the edition. `scripts/check_published_sources.py` reads `docs/reference/bibliography.md`, a file of the edition, on purpose: the site page builds its entries from the references of the pages that cite each work, so the edition holds the only text of the list, and the drift check of CI keeps it to what the site would write. `scripts/check_quoted_extras.py` reads the files of the edition on purpose too, beside the llms files: it holds the install commands a reader copies to their quoting, and a reader browsing the repository copies them from the edition. A file named on a check's command line is read as named.

## Data other people published

<a id="f75"></a>
### F75. Print on every page that reads a folder of `tests/data/audio` the attribution its README gives that folder

**Why.** Three folders there hold measured data their authors published under CC BY 4.0, and the licence lets a page share it only with the credit, the licence and the changes made to it, on the page itself. `io/audio-files` read the XL2 calibration take in both languages, and in its GitHub copy, with no more than "CC BY 4.0; provenance, licence and attribution in `tests/data/audio/README.md`", and the README's removal policy still said nothing outside the tests depended on the folder.

**Do**

```markdown
**The data.** Five-minute LAeq series from the Dublin City Council Ambient
Sound Monitoring Network (Ballymun and Ringsend, 2015), Smart Dublin /
[data.gov.ie](https://data.gov.ie/dataset/ambient-sound-monitoring-network),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes:
daily logs concatenated, sorted and de-duplicated; level values unmodified.
```

**Don't**

```markdown
The series is in `tests/data/audio/dublin/` (CC BY 4.0; provenance, licence
and attribution in `tests/data/audio/README.md`).
```

**Enforced by:** `tests/test_data_attribution.py::test_every_page_that_reads_a_data_folder_prints_its_attribution`, `tests/test_data_attribution.py::test_every_folder_of_measured_data_is_attributed_in_the_readme`

**Exceptions.** The README words each folder's string once, after `Attribution:` for the English pages and after `Atribución:` for the Spanish pages; a page prints it in its prose, never only in a code comment, a comment, the frontmatter, a code span or a tag's attribute, none of which the page shows as prose, and may wrap it and set a link on a run of its words, and nothing else. A page reads a folder when it names a path inside it or builds one in a Python fence from string literals, put side by side with `/` or `joinpath`, glued with `+`, joined by `"/".join` or given to one call together, wherever that call stands in the path; a path built from a name is not followed, so a page writes the folder it reads as a literal. Every guide the README's table of files names as reading a folder is seen reading it in both languages, or the test fails, so a page whose path the test stops following does not pass in silence. The GitHub copy of a guide is left to its generator ([F74](#f74)): `make llms` writes it from the English page, which carries the string. The API reference, which the generator writes from the docstrings, and this guide, which quotes paths in its examples, are not read. A new folder takes its strings in the README, in each language a page reads it in, before the page that reads it.

<a id="f76"></a>
### F76. Write a site link root-relative, with no base path and no old host

**Why.** The site moved from `docs.jmrp.io/phonometry/` to the root of `phonometry.dev`. Its 12 000 links had written the base path by hand, `](/phonometry/signals/)`, and the absolute ones the old host: a link written either way now reaches its page only through a redirect, or leaves the site for the host it was published on before. The links validator of the build fails on a leftover in a Markdown link, but not on a quoted `href`, a `src=`, a string in a component or a data file, or a link to the old host, which it takes for an outside link.

**Do**

```markdown
See [sound levels](/signals/levels/levels/) and the
[conformance report](https://phonometry.dev/reference/conformance/).
```

**Don't**

```markdown
See [sound levels](/phonometry/signals/levels/levels/) and the
[conformance report](https://phonometry.dev/reference/conformance/).
```

**Enforced by:** `site/scripts/base-path.mjs`, `CI: docs.yml:build/base-path-guard`, `site/scripts/base-path.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** The check reads every text file of the site's source: everything under `site/src` (the pages, the data files, the components, the library modules, the routes, the utilities and the styles) and `site/astro.config.mjs`, and it fails when one of those paths is not there. Two lines of `site/src/data/site-targets.json` may write the old host and base path, each allowance naming its line and its reason: the legacy origin, which the redirect list for the old host is written from, and which fails the check once it is gone; and the clip host to fall back on, `"clipBase": "https://docs.jmrp.io/phonometry/media/"`, which the file holds only while the clips are served from the old host, so the check lets it through when it is there and does not ask for it when it is not. Two lines of About's History, `src/content/docs/start/about.md` and its Spanish twin, name `docs.jmrp.io/phonometry` in plain text, never as a link, so that a reader or an assistant that still holds the old address learns it is this site; each is allowed by its exact line, so every other mention and every link to the old host still fails. A name that only contains the word is no link and passes: `github.com/jmrplens/phonometry`, `src/phonometry/...`, `phonometry-assets`. The redirect generator and its tests, which have to name the old addresses, live in `site/scripts/`, outside what the check reads; so do the Worker's tests, which pass a base path to the code as a fixture. The repository files outside `site/` that name the site by its address are read too, for the old host only: README.md and its PyPI copy, SECURITY.md, pyproject.toml, .zenodo.json, the paper, the two hand-written pages of the GitHub edition (`docs/README.md` and `docs/reference/api/index.md`) and the `.github` issue and discussion templates. Outside the site `/phonometry` is a package name or a repository path, never a site link, so the base path is not looked for there.

## Link text

<a id="f77"></a>
### F77. Give every link a text that names where it goes, never a bare "here", "more" or "start"

**Why.** Lighthouse's SEO audit "Links do not have descriptive text" fails a page that carries a link whose whole text is a word that names no destination, and a search engine and a screen reader both read a link by its text alone. The topic list above the sidebar linked the Start topic with the word "Start" on every English page, and PageSpeed Insights flagged the home page, with every check of the build green.

**Do**

```markdown
See [how to install phonometry](/start/getting-started/) first.
```

**Don't**

```markdown
To install phonometry, start [here](/start/getting-started/).
```

**Enforced by:** `site/scripts/check-link-text.mjs`, `CI: docs.yml:build/link-text`, `site/scripts/check-link-text.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** The check is Lighthouse's own audit, run on every page of the build in Chrome at the two form factors PageSpeed Insights reports, so what it leaves out is what Lighthouse leaves out: a link with no address, a `javascript:` or `mailto:` link, a `rel="nofollow"` link and a link to a place on its own page, and text the browser does not render, under the `hidden` attribute, hidden by a stylesheet at that width or in an SVG title. A link is held to the list of its own language, and to every list Lighthouse has when its language is not marked. The redirect stubs, which are no pages, are not read. A label is read whole, so "Start here" and "Inicio" pass.

## The software node jmrp.io publishes too

<a id="f78"></a>
### F78. Change a property of the software node that jmrp.io also states on jmrp.io first, then here

**Why.** jmrp.io's /projects/ publishes the same SoftwareApplication node as every page of this site, under the same `@id`, `https://github.com/jmrplens/phonometry#software`, and a search engine or an assistant that reads both merges them into one entity: where the two state different values, the entity states both. jmrp.io's CI compares the two, but only on jmrp.io's own pushes and pull requests, so a change made here went out with every check of this site green and was left for jmrp.io's next unrelated commit to turn red. It happened twice in four days: the conformance count in the description, then the licence, which this site states as MIT and the EASA ANP terms the package declares, while jmrp.io still stated MIT alone.

**Do**

```text
1. jmrp.io, src/content/profile/projects.yaml: license MIT AND LicenseRef-EASA-ANP, both URLs
2. here, the software node: the same two licence URLs; check:software-drift passes
```

**Don't**

```text
1. here, the software node: the EASA licence added; jmrp.io still states MIT alone
2. check:software-drift: license: this site states ".../LicenseRef-EASA-ANP.txt" that jmrp.io does not
```

**Enforced by:** `site/scripts/check-software-drift.mjs`, `CI: docs.yml:build/software-drift`, `site/scripts/check-software-drift.test.mjs`, `CI: docs.yml:build/script-tests`

**Exceptions.** The properties compared are the ones jmrp.io's check compares, its `CONTRADICTABLE` list: `name`, `alternateName`, `description` and its Spanish literal, `license`, `programmingLanguage`, `applicationCategory`, `applicationSubCategory`, `operatingSystem`, `codeRepository` and `url`; every other property of the node is this site's alone. The list also names `disambiguatingDescription` and `keywords`, each with its Spanish literal, which the record jmrp.io publishes does not carry (its own `keywords` lists the project's topics, another value): the check names those four on every run and compares them with nothing. A localized property (`description`, `disambiguatingDescription`, `keywords`) is read as jmrp.io reads a docs site, its first literal tagged `en` (or its untagged value) and its first literal tagged `es`. A property only one side states is not compared, values are compared as the sets JSON-LD makes them (a list of systems and the same systems joined by commas agree), and a divergence jmrp.io lists in its `ACCEPTED_DIVERGENCES` is reported and passes. The decision is jmrp.io's `scripts/ci/software-drift-decision.mjs`, copied verbatim into `site/scripts/shared/software-drift-decision.mjs`; the check reads that file on jmrp.io's main branch too and fails when either copied block differs, so a change to the decision is made there first, and every docs run is red until its two blocks are copied here. The check reads the built home page, then the record jmrp.io publishes in `public/identity/projects.json` and that decision, both from jmrp.io's main branch on raw.githubusercontent.com, where the build reads the Person node; a file it cannot read fails the check, as a Person node the build cannot read stops the build.

The description carries the conformance counts (`site/src/data/scope.mjs`, from `docs/conformance.json`), so a pull request that adds or removes a conformance row changes a value jmrp.io states, and this check is red on it until jmrp.io states the counts that pull request will merge with; two such pull requests go one after the other. A contributor who cannot change jmrp.io leaves the check red and says so in the pull request, and the maintainer merges the two changes back to back: the docs pull request green on every other check, then jmrp.io's `projects.yaml` with the new counts, whose own drift check reads the live site and is red until this site deploys, then the docs pull request at once. Between those two merges every docs run, the deploy of main included, is red on this step, so nothing else is merged here in between. Any other value jmrp.io changes first goes the same way.

## The licence of the data a page publishes

<a id="f79"></a>
### F79. Say in words, once on the page, the licence its Dataset gives

**Why.** Each catalogue page, their overview and the conformance report publish a schema.org Dataset whose `license` is the library's MIT, and for a while only that field and the page's Markdown copy said so: a person reading one of the 50 pages was never told that the transcription may be reused, nor that the books and standards behind it keep their own rights. A licence only a program reads is one the reader of the page cannot rely on.

**Do**

```text
site/src/data/dataset-licence.mjs   the words of the line, per kind of page and language
<DatasetLicence data="catalogue" lang={lang} class="legend" />
                                    drawn by the component that shows the data, once per page
datasetLicenceMarkdown('catalogue', lang)
                                    printed by its .md.mjs writer, so the copy says the same
```

**Don't**

```text
a Dataset with a license on a page that never names it, the line under each of the two
tables of absorption-coefficients, or a sentence about the licence written into an .mdx page
```

**Enforced by:** `site/scripts/check-structured-data.mjs`, `CI: docs.yml:build/structured-data`, `site/scripts/check-structured-data.test.mjs`, `CI: docs.yml:build/script-tests`, `site/src/lib/agent-md/test/writers.test.mjs`, `CI: docs.yml:build/agent-md-tests`

**Exceptions.** The line is asked of the Datasets this site makes, the ones whose `creator` is its Person. A data set a guide cites was made by others, and its attribution gives its licence ([F75](#f75)).

## Links to the errata registry

<a id="f80"></a>
### F80. Link what a page says of a document's erratum to that document's errata page, at its entry

**Why.** The registry is an index and a page per document. Of the 117 links the pages of each language made to it, every one led to the index, 107 of them from a sentence about the defects of one or two documents, so a reader of the weighting factor ISO 8041-2 misprints landed on a list of 97 errata pages and had to find it again. Nine more in each language led to the registry's source file on GitHub, four of them from Spanish pages to the English file. Two of the sentences spoke of an entry the registry does not hold, which a link to the index could not show and a link to the entry's anchor does: the build fails on an anchor that is not there. The line under a page's title already links the errata page of every document the page implements, and each errata page the pages that use its document, both from `references`, `corrects` and `correctsAlso`, so neither list is written by hand.

**Do**

```markdown
The 2020 print gives $-10$; the registry has
[the entry](/reference/errata/iso-717/#iso-717-22020-annex-c-example-c1-ci-of-the-bare-floor).
```

**Don't**

```markdown
The 2020 print gives $-10$; the entry is in the [errata registry](/reference/errata/).
The misprint is recorded in the [errata registry](https://github.com/jmrplens/phonometry/blob/main/docs/ERRATA.md).
```

**Enforced by:** `site/scripts/errata-links.test.mjs`, `CI: docs.yml:build/script-tests`, `CI: docs.yml:build/build`

**Exceptions.** A sentence about several entries of one document links its page without an anchor, and one about two documents links both pages. An entry whose heading holds an accent or a Greek letter is linked by the ASCII anchor `scripts/generate_site_reports.py` writes above it on the errata page ([F13](#f13)), in Spanish most of them. The index is the target where the text means the registry itself: the pages of `start/` and `reference/`, and the guides the test names with the reason. The registry's source file is linked only where a page says where the registry is kept: the about page and the registry's index.
