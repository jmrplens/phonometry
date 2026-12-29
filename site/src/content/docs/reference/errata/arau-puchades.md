---
title: "Errata in Arau-Puchades (1999)"
description: "Errata in Arau-Puchades (1999): 1 defect in the printed text, with the evidence and what phonometry does about it."
searchTitle: ""
corrects:
  - "book-arau-puchades-1999-abc-de-la-acustica-arquitectonica"
---

<!-- Generated from docs/ERRATA.md by scripts/generate_site_reports.py (`make site-reports`). Edit the source document, never this page. -->

This is the entry of the [errata registry](/reference/errata/) on Arau-Puchades (1999). The registry's introduction says how each claim is checked against the printed page and what the status of an entry means.

## Arau-Puchades (1999), Table 6.1 (three figures out of their rows, and two rows with the figures of others)

- **Location:** Table 6.1 of *ABC de la acústica arquitectónica*: row 10,
  "Yeso, escayola fibrosa, 5 cm", and row 18, "Contrachapado de madera de 10 mm
  formando pequeñas cavidades máx. 25 mm en dorso", on printed page 190 (PDF
  page 193); row 62, "Ídem 100 mm", on printed page 191 (PDF page 194); and
  rows 97, "Grava suelta y húmeda de 20 cm de grosor", and 98, "Suelo áspero",
  on printed page 192 (PDF page 195). Non-normative source: a textbook.
- **The print:** row 10 prints 0.35, 0.30, 0.20, 0.55, 0.10 and 0.04 from
  125 Hz to 4 kHz; row 18 prints 0.28, 0.22, 0.17, 0.09, 0.10 and 0.08; row 62
  prints 0.54, 0.87, 0.1, 0.96, 0.97 and 0.93; row 97 prints 0.15, 0.25, 0.40,
  0.55, 0.60 and 0.60; and row 98 prints 0.21, 0.52, 0.64, 0.64, 0.60 and 0.62.
- **The problem:** the 0.55 of row 10 stands in a row that falls from 0.35 to
  0.04, and the row is printed elsewhere with 0.15 there. The 0.08 of row 18 is
  0.11 in the five books that print its other five figures. The 0.1 of row 62
  stands between 0.87 and 0.96, and the same fibre in 30, 50 and 70 mm gives
  0.55, 0.77 and 0.88 at 500 Hz in the three rows above it, so 100 mm cannot
  give 0.1. The six figures of row 97 are those other books print for rough
  soil, and not for gravel; and the six of row 98, which is the rough soil, are
  the six this same table prints in row 79 for a polyurethane foam with a
  plastic film.
- **Evidence:** Barron (2003), Appendix D (p. 510), prints "Plaster, fibrous"
  with 0.35, 0.30, 0.20, 0.15, 0.10 and 0.04. The plywood of 3/8 in, or 1 cm,
  is 0.28, 0.22, 0.17, 0.09, 0.10 and 0.11 in Cox and D'Antonio (2017),
  Appendix A (p. 477), Everest (2001), the appendix (p. 586), Egan (2007),
  No. 14 (p. 52), Harris (1995), Table 30.1 (p. 30.19), and Barron (p. 511);
  none of them names the cavity behind it, which would show in the low bands
  first, and those are equal. Rough soil is 0.15, 0.25, 0.40, 0.55, 0.60 and
  0.60 in Egan (2007), No. 64 (p. 53), and in Rossing (2014), Table 11.1
  (p. 407), and loose and moist gravel is 0.25, 0.60, 0.65, 0.70, 0.75 and
  0.80 in Egan, No. 61 (p. 53), for a layer of four inches, in Barron (p. 513)
  and in Llinares, Llopis and Sancho (1996) (p. 183); the 20 cm of row 97 are a
  thicker layer and would not absorb less. The defect of row 62 follows from
  the page, and no other book was found that prints that row, so the figure it
  should be is not known. Verified on PDF page 193 (printed p. 190), PDF
  page 194 (printed p. 191) and PDF page 195 (printed p. 192) of Arau-Puchades
  (1999), *ABC de la acústica arquitectónica*.
- **Consequence for the book's own tables:** fifteen cells of five rows.
- **Library behaviour:** in
  [`PUBLISHED_ABSORPTION`](https://github.com/jmrplens/phonometry/blob/main/src/phonometry/materials/absorbers/measured.py)
  the fifteen cells are empty and held as `misprinted`, so rows 97 and 98 serve
  no band at all and `spectrum()` of either is empty. The right figure of
  row 18 is in the rows of Cox and D'Antonio and of Everest; no other table of
  the library holds the fibrous plaster, the gravel or the rough soil, and
  their reasons quote what the books named above print.
  `test_the_100_mm_of_glass_fibre_keep_no_figure_under_the_thinner_ones` and
  `test_the_gravel_and_the_rough_soil_of_arau_hold_no_figure_of_another_row` in
  [`tests/materials/absorbers/test_measured_absorption.py`](https://github.com/jmrplens/phonometry/blob/main/tests/materials/absorbers/test_measured_absorption.py)
  pin rows 62, 97 and 98, and
  `test_a_figure_the_other_books_print_otherwise_is_withheld_and_quoted` pins
  rows 10 and 18.
- **Status:** unreported.
