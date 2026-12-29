---
title: "Erratas de Arau-Puchades (1999)"
description: "Erratas de Arau-Puchades (1999): 1 defecto del texto impreso, con la evidencia y lo que hace phonometry al respecto."
searchTitle: ""
corrects:
  - "book-arau-puchades-1999-abc-de-la-acustica-arquitectonica"
---

<!-- Generated from docs/ERRATA.es.md by scripts/generate_site_reports.py (`make site-reports`). Edit the source document, never this page. -->

Esta es la entrada del [registro de erratas](/es/reference/errata/) sobre Arau-Puchades (1999). La introducción del registro explica cómo se comprueba cada afirmación contra la página impresa y qué significa el estado de una entrada. La redacción autoritativa es la inglesa; las citas textuales, las matemáticas y los valores impresos se reproducen sin traducir.

## Arau-Puchades (1999), Tabla 6.1 (tres cifras fuera de su fila, y dos filas con las cifras de otras)

- **Localización:** Tabla 6.1 de *ABC de la acústica arquitectónica*: la
  fila 10, «Yeso, escayola fibrosa, 5 cm», y la 18, «Contrachapado de madera de
  10 mm formando pequeñas cavidades máx. 25 mm en dorso», en la página impresa
  190 (PDF 193); la fila 62, «Ídem 100 mm», en la página impresa 191 (PDF 194);
  y las filas 97, «Grava suelta y húmeda de 20 cm de grosor», y 98, «Suelo
  áspero», en la página impresa 192 (PDF 195). Fuente no normativa: un libro de
  texto.
- **Lo impreso:** la fila 10 imprime 0,35, 0,30, 0,20, 0,55, 0,10 y 0,04 de
  125 Hz a 4 kHz; la 18, 0,28, 0,22, 0,17, 0,09, 0,10 y 0,08; la 62, 0,54,
  0,87, 0,1, 0,96, 0,97 y 0,93; la 97, 0,15, 0,25, 0,40, 0,55, 0,60 y 0,60; y
  la 98, 0,21, 0,52, 0,64, 0,64, 0,60 y 0,62.
- **El problema:** el 0,55 de la fila 10 está en una fila que cae de 0,35 a
  0,04, y otro libro imprime la fila con 0,15 en ese lugar. El 0,08 de la
  fila 18 es 0,11 en los cinco libros que imprimen sus otras cinco cifras. El
  0,1 de la fila 62 está entre 0,87 y 0,96, y la misma fibra con 30, 50 y 70 mm
  da 0,55, 0,77 y 0,88 a 500 Hz en las tres filas de encima, así que con 100 mm
  no puede dar 0,1. Las seis cifras de la fila 97 son las que otros libros
  imprimen para el suelo áspero, y no para la grava; y las seis de la 98, que
  es el suelo áspero, son las seis que esta misma tabla imprime en la fila 79
  para una espuma de poliuretano con film de plástico.
- **Evidencia:** Barron (2003), Apéndice D (pág. 510), imprime «Plaster,
  fibrous» con 0,35, 0,30, 0,20, 0,15, 0,10 y 0,04. El contrachapado de 3/8 de
  pulgada, o 1 cm, es 0,28, 0,22, 0,17, 0,09, 0,10 y 0,11 en Cox y D'Antonio
  (2017), Apéndice A (pág. 477), Everest (2001), el apéndice (pág. 586), Egan
  (2007), n.º 14 (pág. 52), Harris (1995), Tabla 30.1 (pág. 30.19), y Barron
  (pág. 511); ninguno nombra la cavidad del dorso, que se notaría primero en
  las bandas graves, y esas son iguales. El suelo áspero es 0,15, 0,25, 0,40,
  0,55, 0,60 y 0,60 en Egan (2007), n.º 64 (pág. 53), y en Rossing (2014),
  Tabla 11.1 (pág. 407), y la grava suelta y húmeda es 0,25, 0,60, 0,65, 0,70,
  0,75 y 0,80 en Egan, n.º 61 (pág. 53), para una capa de cuatro pulgadas, en
  Barron (pág. 513) y en Llinares, Llopis y Sancho (1996) (pág. 183); los 20 cm
  de la fila 97 son una capa más gruesa y no absorberían menos. El defecto de
  la fila 62 se sigue de la página, y no se ha encontrado ningún otro libro que
  imprima esa fila, así que no se sabe qué cifra debería ser. Verificado en la
  página PDF 193 (página impresa 190), en la página PDF 194 (página impresa
  191) y en la página PDF 195 (página impresa 192) de Arau-Puchades (1999),
  *ABC de la acústica arquitectónica*.
- **Consecuencia para las tablas del propio libro:** quince celdas de cinco
  filas.
- **Comportamiento de la biblioteca:** en
  [`PUBLISHED_ABSORPTION`](https://github.com/jmrplens/phonometry/blob/main/src/phonometry/materials/absorbers/measured.py)
  las quince celdas están vacías y se guardan como `misprinted`, así que las
  filas 97 y 98 no sirven ninguna banda y el `spectrum()` de cada una está
  vacío. La cifra buena de la fila 18 la tienen las filas de Cox y D'Antonio y
  de Everest; ninguna otra tabla de la biblioteca tiene la escayola fibrosa, la
  grava ni el suelo áspero, y sus motivos citan lo que imprimen los libros
  nombrados arriba.
  `test_the_100_mm_of_glass_fibre_keep_no_figure_under_the_thinner_ones` y
  `test_the_gravel_and_the_rough_soil_of_arau_hold_no_figure_of_another_row`,
  de
  [`tests/materials/absorbers/test_measured_absorption.py`](https://github.com/jmrplens/phonometry/blob/main/tests/materials/absorbers/test_measured_absorption.py),
  fijan las filas 62, 97 y 98, y
  `test_a_figure_the_other_books_print_otherwise_is_withheld_and_quoted` fija
  la 10 y la 18.
- **Estado:** sin notificar.
