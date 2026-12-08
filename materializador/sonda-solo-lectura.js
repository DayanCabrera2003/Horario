// Comprueba en un navegador de verdad que la pagina deja escribir en las
// mismas tablas que la hoja de calculo.
//
// EL PROBLEMA QUE RESUELVE
//
// Una coleccion tiene una sola tabla de datos: la de su vista de datos (la
// de entrada, o la primera; nucleo/tablas.lisp). En la hoja de calculo cada
// OTRA vista de lista sobre la misma coleccion sale como hoja derivada, de
// solo lectura y sin filas de reserva (excel/vistas.lisp). La pagina decidia
// si una celda era editable solo por el rol del campo, y dibujaba con
// controles todas las vistas de lista de la coleccion.
//
// El oraculo es el plano del libro: cada hoja que lleva "vista" es una hoja
// derivada. Esta sonda abre la pagina en Chromium y comprueba que:
//
//   - la tabla de cada vista derivada no tiene ningun control ni el boton de
//     anadir fila: es texto que se pone al dia;
//   - las demas tablas (la de datos de cada coleccion, o la de respaldo de una
//     coleccion sin vista de lista) siguen teniendo controles si la coleccion
//     tiene campos de entrada y filas, y el boton si la coleccion crece. Asi
//     no pasa por bueno quitar los controles de todas partes.
//
// Uso:
//   node sonda-solo-lectura.js <puerto> <pagina.html> <plano.json>
//
// Chromium tiene que estar ya escuchando en ese puerto (lo arrancan
// demostrar.sh y demostrar-robustez.sh, una sola instancia, y la cierran al
// terminar).

const fs = require('fs');
const path = require('path');
const {abrir} = require('./cdp.js');

// Los nombres de las vistas que el libro saca como hoja derivada.
function vistasDerivadas(plano) {
  return plano.hojas.filter(h => h.vista && h.vista.vista).map(h => h.vista.vista);
}

async function main(argv) {
  if (argv.length !== 5) {
    console.log('Uso: node sonda-solo-lectura.js <puerto> <pagina.html> <plano.json>');
    return 2;
  }
  const [, , puerto, archivo, fPlano] = argv;
  const nombre = path.basename(archivo);
  const derivadas = vistasDerivadas(JSON.parse(fs.readFileSync(fPlano, 'utf8')));
  const p = await abrir(puerto, archivo);
  let tablas;
  try {
    // Por cada tabla de la pagina: su vista, cuantos controles tiene, si
    // tiene el boton de anadir fila y lo que hace falta para saber si deberia
    // tenerlos.
    tablas = await p.evaluar(`(() => TABLAS.map(t => {
      const seccion = document.getElementById(t.id);
      return {
        vista: t.vista, titulo: t.titulo, crece: t.crece,
        dibujada: !!seccion,
        controles: seccion ? seccion.querySelectorAll('input,select,textarea').length : 0,
        boton: !!seccion && Array.from(seccion.querySelectorAll('button'))
                                 .some(b => b.textContent.includes('Añadir fila')),
        conEntrada: t.campos.some(c => c.rol === 'entrada') &&
                    (D[t.coleccion] || []).length > 0
      };
    }))()`);
  } finally {
    await p.cerrar();
  }
  const fallos = [];
  for (const e of p.excepciones) fallos.push('excepcion de JavaScript: ' + e);
  if (!Array.isArray(tablas)) {
    fallos.push('la pagina no tiene TABLAS');
    tablas = [];
  }
  // Toda hoja derivada tiene que tener su tabla en la pagina: si no, la
  // comprobacion pasaria sin mirar nada.
  for (const v of derivadas) {
    if (!tablas.some(t => t.vista === v)) fallos.push(`la vista ${v} no tiene tabla en la pagina`);
  }
  let soloLectura = 0;
  for (const t of tablas) {
    if (!t.dibujada) { fallos.push(`${t.titulo}: la tabla no esta en la pagina`); continue; }
    if (derivadas.includes(t.vista)) {
      soloLectura++;
      if (t.controles) fallos.push(`${t.titulo}: es de solo lectura en el libro y tiene ${t.controles} controles`);
      if (t.boton) fallos.push(`${t.titulo}: es de solo lectura en el libro y tiene boton de anadir fila`);
    } else {
      if (t.conEntrada && !t.controles) fallos.push(`${t.titulo}: es la tabla de datos y no tiene controles`);
      if (t.crece && !t.boton) fallos.push(`${t.titulo}: es la tabla de datos, la coleccion crece y no tiene boton de anadir fila`);
    }
  }
  if (fallos.length) {
    console.log(`FALLA  ${nombre}: la pagina no deja escribir en las mismas tablas que el libro`);
    fallos.slice(0, 20).forEach(f => console.log('   ' + f));
    return 1;
  }
  console.log(`  ok   ${nombre}: ${tablas.length - soloLectura} tablas de datos editables y ` +
              `${soloLectura} de solo lectura, como en el libro`);
  return 0;
}

main(process.argv).then(c => process.exit(c), e => { console.log('FALLA  ' + e); process.exit(1); });
