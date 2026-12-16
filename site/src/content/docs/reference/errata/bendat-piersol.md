---
title: "Errata in Bendat & Piersol (2010)"
description: "Errata in Bendat & Piersol (2010): 1 defect in the printed text, with the evidence and what phonometry does about it."
searchTitle: ""
corrects:
  - "doi-10-1002-9781118032428"
---

<!-- Generated from docs/ERRATA.md by scripts/generate_site_reports.py (`make site-reports`). Edit the source document, never this page. -->

This is the entry of the [errata registry](/reference/errata/) on Bendat & Piersol (2010). The registry's introduction says how each claim is checked against the printed page and what the status of an entry means.

## Bendat & Piersol, Random Data 4e (2010), Example 5.14 ($\mathrm{e}^{-8}$ printed as 0.00033)

*Textbook, not a standard.*

- **Location:** Example 5.14, the answer under Figure 5.12 (printed
  p. 161).
- **The print:** "Prob[positive peak > 4] = exp(−8) = 0.00033".
- **The problem:** $\mathrm{e}^{-8} = 0.000335463$, which reads 0.00034 to the two
  significant figures printed; the print truncates it. Example 5.15 carries
  the 0.00033 on.
- **Evidence:** the exponential evaluated directly. Verified on PDF page 179
  (printed p. 161) of Bendat & Piersol, Random Data: Analysis and Measurement
  Procedures 4e (2010).
- **Library behaviour:** the conformance row on Example 5.14 compares
  `metrology.peak_statistics` with $\mathrm{e}^{-8}$ itself, at a numerical tolerance.
- **Status:** unreported.
