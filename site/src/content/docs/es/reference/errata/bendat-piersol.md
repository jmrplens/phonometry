---
title: "Erratas de Bendat & Piersol (2010)"
description: "Erratas de Bendat & Piersol (2010): 1 defecto del texto impreso, con la evidencia y lo que hace phonometry al respecto."
searchTitle: ""
corrects:
  - "doi-10-1002-9781118032428"
---

<!-- Generated from docs/ERRATA.es.md by scripts/generate_site_reports.py (`make site-reports`). Edit the source document, never this page. -->

Esta es la entrada del [registro de erratas](/es/reference/errata/) sobre Bendat & Piersol (2010). La introducción del registro explica cómo se comprueba cada afirmación contra la página impresa y qué significa el estado de una entrada. La redacción autoritativa es la inglesa; las citas textuales, las matemáticas y los valores impresos se reproducen sin traducir.

## Bendat & Piersol, Random Data 4e (2010), ejemplo 5.14 ($\mathrm{e}^{-8}$ impreso como 0.00033)

*Libro de texto, no una norma.*

- **Ubicación:** ejemplo 5.14, la respuesta bajo la figura 5.12 (p. 161
  impresa).
- **El impreso:** «Prob[positive peak > 4] = exp(−8) = 0.00033».
- **El problema:** $\mathrm{e}^{-8} = 0{,}000335463$, que se lee 0,00034 con las dos
  cifras significativas impresas; el impreso lo trunca. El ejemplo 5.15
  arrastra el 0,00033.
- **Evidencia:** la exponencial evaluada directamente. Verificado en la
  página 179 del PDF (p. 161 impresa) de Bendat & Piersol, Random Data:
  Analysis and Measurement Procedures 4e (2010).
- **Comportamiento de la biblioteca:** la fila de conformidad del ejemplo 5.14
  compara `metrology.peak_statistics` con el propio $\mathrm{e}^{-8}$, a una tolerancia
  numérica.
- **Estado:** sin notificar.
