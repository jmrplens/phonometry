/**
 * How to read a row of the conformance report, in English and in Spanish.
 *
 * One text, read in two places: the key the pages draw (Conformance.astro,
 * open under "How to read it" on the index and folded at the top of every
 * topic page) and the Markdown copies of those pages (Conformance.md.mjs), so
 * the copy says what the page says and neither can drift from the other. It
 * used to be a paragraph of 314 words under the closest checks and, in the
 * page's own source, a list that said most of it again; it is one definition
 * per column now, each short enough to read beside the column it names, and
 * the vocabulary of the bases under its own fold.
 *
 * The figures the key draws are the bar itself (`.cb` in Conformance.astro),
 * so the legend cannot show a mark the rows do not.
 *
 * A copy holds another table: the rows as docs/CONFORMANCE.md prints them,
 * with the window, the computed value, the deviation and the share in
 * columns of their own and no bar. Its key defines those columns
 * (`copyColumns`), each named as the table's head names it, in English on
 * either copy, since the table is the English one.
 */

/** @typedef {{ term: string, text: string }} Entry */

/**
 * @type {Record<'en' | 'es', {
 *   summary: string,
 *   figures: { window: string, worst: string, bound: string, past: string },
 *   columns: Entry[],
 *   copyColumns: Entry[],
 *   basesSummary: string,
 *   names: Record<string, string>,
 *   bases: Record<string, string>,
 * }>}
 */
export const KEY = {
  en: {
    summary: 'How to read a row',
    figures: {
      window:
        'The band is the accepted window, the line its centre and the dot the computed value: green on a passing row, red on a failing one. The two hairlines are the edges of the window.',
      worst: 'The short tick above the axis is the share the worst of N exact cells is expected to spend.',
      bound: 'A mask open on one side: the shaded half is the side its bound allows.',
      past: 'A value far past the window is held at the edge of the bar, with an arrow pointing out.',
    },
    columns: [
      { term: 'Status', text: 'The verdict, decided at full precision before any rounding. The mark beside the word repeats it.' },
      {
        term: 'Standard',
        text: 'The document, its edition and the clause, table or equation the expected value is read from. A further document the row reads follows on a line of its own, introduced by what the citation says of it.',
      },
      { term: 'Quantity', text: 'What is computed, in the words of the check.' },
      {
        term: 'Accepted range, computed',
        text: 'The window the computed value has to fall in, at the decimals of its limit, or the one bound of a mask open on one side; the bar; and under it the value the library computes. Where the two print the same, a record or a closed form at machine rounding, the value is written once.',
      },
      {
        term: 'Deviation, used',
        text: 'The computed value minus the published one, and in bold the share of the limit it spends: 100 % sits on the limit, and a dash means the row states no two-sided limit. A high share is the room the check passes with, never a failure, and it never decides the verdict.',
      },
      { term: 'Basis', text: 'Where the limit comes from, one of the nine bases below.' },
    ],
    copyColumns: [
      {
        term: 'Standard',
        text: 'The document, its edition and the clause, table or equation the expected value is read from, as the citation writes them.',
      },
      { term: 'Quantity', text: 'What is computed, in the words of the check.' },
      {
        term: 'Accepted range',
        text: 'The window the computed value has to fall in, at the decimals of its limit, or the one bound of a mask open on one side. A closed form at machine rounding prints its value alone.',
      },
      { term: 'Computed', text: 'The value the library computes.' },
      { term: 'Δ', text: 'The computed value minus the published one; the table writes *exact* for a closed form at machine rounding.' },
      {
        term: 'Used',
        text: 'The share of the limit the deviation spends: 100 % sits on the limit, and a dash means the row states no two-sided limit. A high share is the room the check passes with, never a failure, and it never decides the verdict.',
      },
      { term: 'Basis', text: 'Where the limit comes from, one of the nine bases below.' },
      { term: 'Status', text: 'The verdict, decided at full precision before any rounding.' },
    ],
    basesSummary: 'The nine bases of a limit',
    // The words the rows print in their Basis column (Conformance.astro,
    // `bases`), which src/lib/agent-md/test/writers.test.mjs holds equal.
    names: {
      'printed-digit': 'printed digit',
      clause: 'clause tolerance',
      'closed-form': 'closed form, machine rounding',
      propagated: 'propagated from rounded terms',
      'worst-of-cells': 'worst of the cells',
      simulation: 'simulation or estimate, the error of its method',
      mask: 'mask',
      record: 'record, exact',
      'reference-implementation': 'reference implementation',
    },
    bases: {
      'printed-digit': 'half a unit of the last digit the source prints.',
      clause: 'a tolerance a named clause states.',
      'closed-form':
        'a formula with no error of method, judged at 32 times the spacing of doubles at the size of its operands; one with an error of method is judged at the bound of that error, whose size and source the basis names.',
      propagated: 'the half units of N rounded printed inputs, carried through the formula.',
      'worst-of-cells':
        'the worst of N printed cells, each at half a unit; an exact computation is expected to spend about N/(N+1) of it, the share printed under Used.',
      simulation: "the error of the method itself: a grid convergence index, the sampling error of its draws, an estimator's bias.",
      mask: 'an acceptance band a clause states.',
      record: 'a fact compared exactly.',
      'reference-implementation':
        'the precision of what a reference implementation gives: the program published with the source, or an independent implementation of its text run as printed.',
    },
  },
  es: {
    summary: 'Cómo leer una fila',
    figures: {
      window:
        'La franja es la ventana aceptada, la raya su centro y el punto el valor calculado: verde en una fila que cumple, rojo en una que no. Las dos rayas finas son los extremos de la ventana.',
      worst: 'La marca corta sobre el eje es la fracción que se espera que gaste la peor de N celdas exactas.',
      bound: 'Una máscara abierta por un lado: la mitad sombreada es el lado que permite su extremo.',
      past: 'Un valor muy fuera de la ventana se queda en el borde de la barra, con una flecha hacia fuera.',
    },
    columns: [
      { term: 'Estado', text: 'El veredicto, decidido a precisión completa antes de redondear. La marca junto a la palabra la repite.' },
      {
        term: 'Norma',
        text: 'El documento, su edición y el apartado, la tabla o la ecuación de la que se lee el valor esperado. Otro documento que lea la fila va en una línea propia, precedido de lo que la cita dice de él.',
      },
      { term: 'Magnitud', text: 'Lo que se calcula, con las palabras de la comprobación.' },
      {
        term: 'Intervalo aceptado, calculado',
        text: 'La ventana en la que tiene que caer el valor calculado, con los decimales de su límite, o el único extremo de una máscara abierta por un lado; la barra; y debajo el valor que calcula la biblioteca. Si los dos se escriben igual, un registro o una forma cerrada al redondeo de máquina, el valor aparece una vez.',
      },
      {
        term: 'Desviación, consumido',
        text: 'El valor calculado menos el publicado, y en negrita la fracción del límite que gasta: el 100 % cae justo en el límite, y un guion significa que la fila no fija un límite de dos lados. Una fracción alta es el margen con el que cumple, nunca un fallo, y nunca decide el veredicto.',
      },
      { term: 'Base', text: 'De dónde sale el límite, una de las nueve bases de abajo.' },
    ],
    copyColumns: [
      {
        term: 'Standard',
        text: 'El documento, su edición y el apartado, la tabla o la ecuación de la que se lee el valor esperado, como los escribe la cita.',
      },
      { term: 'Quantity', text: 'Lo que se calcula, con las palabras de la comprobación.' },
      {
        term: 'Accepted range',
        text: 'La ventana en la que tiene que caer el valor calculado, con los decimales de su límite, o el único extremo de una máscara abierta por un lado. Una forma cerrada al redondeo de máquina escribe solo su valor.',
      },
      { term: 'Computed', text: 'El valor que calcula la biblioteca.' },
      { term: 'Δ', text: 'El valor calculado menos el publicado; la tabla escribe *exact* en una forma cerrada al redondeo de máquina.' },
      {
        term: 'Used',
        text: 'La fracción del límite que gasta la desviación: el 100 % cae justo en el límite, y un guion significa que la fila no fija un límite de dos lados. Una fracción alta es el margen con el que cumple, nunca un fallo, y nunca decide el veredicto.',
      },
      { term: 'Basis', text: 'De dónde sale el límite, una de las nueve bases de abajo, con el nombre en inglés de la tabla.' },
      { term: 'Status', text: 'El veredicto, decidido a precisión completa antes de redondear.' },
    ],
    basesSummary: 'Las nueve bases de un límite',
    names: {
      'printed-digit': 'dígito impreso',
      clause: 'tolerancia del apartado',
      'closed-form': 'forma cerrada, redondeo de máquina',
      propagated: 'propagada de términos redondeados',
      'worst-of-cells': 'peor de las celdas',
      simulation: 'simulación o estimación, el error de su método',
      mask: 'máscara',
      record: 'registro, exacto',
      'reference-implementation': 'implementación de referencia',
    },
    bases: {
      'printed-digit': 'medio dígito de la última cifra que imprime la fuente.',
      clause: 'una tolerancia que fija un apartado con nombre.',
      'closed-form':
        'una fórmula sin error de método propio, juzgada a 32 veces la separación entre dobles al tamaño de sus operandos; una con error de método se juzga a la cota de ese error, cuyo tamaño y fuente nombra la base.',
      propagated: 'los medios dígitos de N datos impresos redondeados, arrastrados por la fórmula.',
      'worst-of-cells':
        'la peor de N celdas impresas, cada una a medio dígito; se espera que un cálculo exacto gaste en torno a N/(N+1) de ese límite, la fracción que imprime la fila.',
      simulation: 'el error de su propio método: el índice de convergencia de malla, el error de muestreo de sus tiradas, el sesgo del estimador.',
      mask: 'una banda de aceptación que fija un apartado.',
      record: 'un dato comparado exactamente.',
      'reference-implementation':
        'la precisión de lo que da una implementación de referencia: el programa publicado con la fuente, o una implementación independiente de su texto ejecutada tal como se imprime.',
    },
  },
};

/**
 * The key as Markdown, for a copy: the columns of the copy's own table as a
 * list of definitions, then the bases, each named as the rows of that table
 * name it. The copy draws no bar, so the key says nothing of one.
 *
 * @param {'en' | 'es'} lang
 * @returns {string}
 */
export function keyMarkdown(lang) {
  const key = KEY[lang];
  const columns = key.copyColumns.map(({ term, text }) => `- **${term}**: ${text}`);
  const names = KEY.en.names;
  const bases = Object.entries(key.bases).map(([name, text]) => `- *${names[name] ?? name}*: ${text}`);
  return [`**${key.summary}**`, '', ...columns, '', `**${key.basesSummary}**`, '', ...bases].join('\n');
}
