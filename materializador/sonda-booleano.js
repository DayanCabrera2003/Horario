// Comprueba en un navegador de verdad que un booleano tecleado como lo
// escribe una persona ("Sí", "SI", "NO") se acepta y se normaliza.
//
// EL PROBLEMA QUE RESUELVE
//
// Un booleano del lenguaje es la cadena "si" o la cadena "no". Hasta el
// 2026-12-08 la pagina guardaba lo tecleado tal cual: "No" en una casilla
// booleana quedaba fuera del dominio implicito (uno-de "si" "no"), la casilla
// decia "no está en la lista" sin mas, y las formulas lo tomaban por falso.
// Esta sonda escribe en la casilla, letra a letra y con eventos de teclado
// reales, la confirma (sale de ella) y comprueba que:
//
//   - el dato guardado es "si" o "no", y la casilla lo ensena asi;
//   - la casilla no dice "no está en la lista";
//   - los campos que dependen de el valen lo que se espera;
//   - no salta ninguna excepcion de JavaScript.
//
// Uso:
//   node sonda-booleano.js <puerto> <pagina.html> <coleccion> <fila> <campo>
//                          <tecleado> <canonico> [<campo>=<valor> ...]
//
// <fila> es la posicion de la fila en la coleccion, desde 0. Cada
// <campo>=<valor> es un campo de la misma fila y el valor que tiene que
// tener despues. Chromium tiene que estar ya escuchando en ese puerto, como
// para sonda-foco.js.

const path = require('path');
const {abrir} = require('./cdp.js');

async function main(argv) {
  if (argv.length < 9) {
    console.log('Uso: node sonda-booleano.js <puerto> <pagina.html> <coleccion> <fila>' +
                ' <campo> <tecleado> <canonico> [<campo>=<valor> ...]');
    return 2;
  }
  const [, , puerto, archivo, coleccion, fila, campo, tecleado, canonico, ...esperados] = argv;
  const nombre = path.basename(archivo);
  const p = await abrir(puerto, archivo);
  const fallos = [];
  try {
    // Se busca la casilla de esa fila y ese campo en la primera tabla de la
    // coleccion que la tenga, y se vacia con el foco puesto en ella.
    const ref = await p.evaluar(`(() => {
      for (const t of TABLAS.filter(t => t.coleccion === ${JSON.stringify(coleccion)})) {
        const ref = 't|' + t.vista + '|' + ${Number(fila)} + '|' + ${JSON.stringify(campo)};
        const c = Array.from(document.querySelectorAll('[data-ref]'))
                       .find(x => x.dataset.ref === ref);
        if (c) { c.focus(); c.value = ''; return ref; }
      }
      return null;
    })()`);
    if (!ref) {
      fallos.push(`no hay casilla para ${coleccion}.${campo} en la fila ${fila}`);
    } else {
      for (const ch of tecleado) {
        await p.enviar('Input.insertText', {text: ch});
        await new Promise(r => setTimeout(r, 60));
      }
      // Confirmarla es salir de ella: el navegador dispara 'change'.
      await p.evaluar(`document.activeElement && document.activeElement.blur()`);
      await new Promise(r => setTimeout(r, 200));
      const estado = await p.evaluar(`(() => {
        const c = Array.from(document.querySelectorAll('[data-ref]'))
                       .find(x => x.dataset.ref === ${JSON.stringify(ref)});
        const aviso = c.parentElement.querySelector('.aviso');
        return {dato: D[${JSON.stringify(coleccion)}][${Number(fila)}],
                casilla: c.value, aviso: aviso ? aviso.textContent : ''};
      })()`);
      if (estado.dato[campo] !== canonico) {
        fallos.push(`tras teclear ${JSON.stringify(tecleado)} el dato es ` +
                    `${JSON.stringify(estado.dato[campo])}, no ${JSON.stringify(canonico)}`);
      }
      if (estado.casilla !== canonico) {
        fallos.push(`la casilla ensena ${JSON.stringify(estado.casilla)}, no ${JSON.stringify(canonico)}`);
      }
      if (estado.aviso) fallos.push(`la casilla dice ${JSON.stringify(estado.aviso)}`);
      for (const par of esperados) {
        const [otro, valor] = par.split('=');
        if (String(estado.dato[otro]) !== valor) {
          fallos.push(`${otro} vale ${JSON.stringify(estado.dato[otro])}, no ${JSON.stringify(valor)}`);
        }
      }
    }
    for (const e of p.excepciones) fallos.push('excepcion de JavaScript: ' + e);
  } finally {
    await p.cerrar();
  }
  if (fallos.length) {
    console.log(`FALLA  ${nombre}: ${fallos.join('; ')}`);
    return 1;
  }
  console.log(`  ok   ${nombre}: ${JSON.stringify(tecleado)} tecleado en ${campo} queda ` +
              `${JSON.stringify(canonico)}${esperados.length ? ' y ' + esperados.join(', ') : ''}`);
  return 0;
}

main(process.argv).then(c => process.exit(c), e => { console.log('FALLA  ' + e); process.exit(1); });
