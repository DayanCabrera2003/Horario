// Comprueba en un navegador de verdad que la pagina guarda y devuelve sus datos.
//
// Es la mitad de pagina de la prueba de portabilidad
// (./demostrar-portabilidad.sh). Con la pagina recien generada, los datos con
// que se genero, las ediciones que eligio ediciones_portabilidad.py y los
// datos que devolvio el libro editado:
//
//   1. Sin tocar nada, "Descargar los datos" baja los datos originales.
//   2. Se hacen las ediciones como un usuario: se teclea en los controles,
//      se elige en los desplegables, se pulsa "+ Añadir fila" y se escribe la
//      fila nueva, y se cambian los parametros. Lo descargado tiene que ser
//      lo esperado.
//   3. Se recarga la pagina: todo tiene que seguir ahi, y la pagina tiene
//      que decir que lo recupero.
//   4. "Volver a los datos originales" (se acepta la pregunta) deja los de
//      partida.
//   5. "Cargar datos..." con el archivo que devolvio el libro deja lo
//      esperado: lo escrito en el libro pasa a la pagina.
//   6. Un archivo con la huella de otra descripcion se rechaza, lo dice, y
//      no toca nada.
//
// Lo descargado en el paso 2 se escribe en <salida.json>: con eso se
// regenera el libro.
//
// Uso:
//   node sonda-portabilidad.js <puerto> <pagina.html> <datos.json> <ediciones.json> \
//        <devuelto-por-el-libro.json> <salida.json>

const fs = require('fs');
const path = require('path');
const {abrir} = require('./cdp.js');

const espera = ms => new Promise(r => setTimeout(r, ms));

// Unos datos en forma comparable: en una coleccion con orden declarado la
// pagina coloca una fila nueva en su sitio y el libro la deja al final, y
// las dos cosas son lo mismo (al regenerar, el nucleo ordena).
function canonico(d, ordenes) {
  const fila = f => JSON.stringify(Object.keys(f).sort().map(k => [k, f[k]]));
  const colecciones = {};
  for (const [n, filas] of Object.entries(d.colecciones || {})) {
    colecciones[n] = (ordenes[n] && ordenes[n].length)
      ? filas.map(fila).sort() : filas.map(fila);
  }
  return JSON.stringify([d.huella, d.parametros, colecciones]);
}

function diferencia(obtenido, esperado, ordenes) {
  if (canonico(obtenido, ordenes) === canonico(esperado, ordenes)) return null;
  for (const n of Object.keys(esperado.colecciones)) {
    const a = JSON.stringify(obtenido.colecciones[n]), b = JSON.stringify(esperado.colecciones[n]);
    if (canonico({colecciones: {[n]: obtenido.colecciones[n] || []}}, ordenes) !==
        canonico({colecciones: {[n]: esperado.colecciones[n]}}, ordenes))
      return `${n}: ${a} y no ${b}`.slice(0, 600);
  }
  return `parametros: ${JSON.stringify(obtenido.parametros)} y no ${JSON.stringify(esperado.parametros)}`;
}

async function main(argv) {
  if (argv.length < 8) {
    console.log('Uso: node sonda-portabilidad.js <puerto> <pagina.html> <datos.json> ' +
                '<ediciones.json> <devuelto-por-el-libro.json> <salida.json>');
    return 2;
  }
  const [, , puerto, archivo, datosRuta, edicionesRuta, delLibro, salida] = argv;
  const nombre = path.basename(archivo);
  const original = JSON.parse(fs.readFileSync(datosRuta, 'utf8'));
  const ediciones = JSON.parse(fs.readFileSync(edicionesRuta, 'utf8'));
  const ordenes = ediciones.ordenes;
  const p = await abrir(puerto, archivo);
  const fallos = [];
  const exigir = (obtenido, esperado, paso) => {
    const d = diferencia(obtenido, esperado, ordenes);
    if (d) fallos.push(`${paso}: ${d}`);
  };

  // Pulsa "Descargar los datos" y devuelve lo que se bajo, leyendo el
  // archivo que la pagina entrega al navegador. El enlace de descarga no se
  // sigue: el navegador de pruebas no tiene que escribir nada en disco.
  const descargar = async () => {
    const texto = await p.evaluar(`(async () => {
      const blobs = [];
      const original = URL.createObjectURL;
      const seguir = HTMLAnchorElement.prototype.click;
      URL.createObjectURL = b => { blobs.push(b); return original.call(URL, b); };
      HTMLAnchorElement.prototype.click = function () {};
      try { document.getElementById('descargar-datos').click(); }
      finally { URL.createObjectURL = original; HTMLAnchorElement.prototype.click = seguir; }
      return blobs.length ? await blobs[0].text() : null;
    })()`);
    return texto ? JSON.parse(texto) : {colecciones: {}};
  };
  const estado = () => p.evaluar(
    `(document.getElementById('estado-guardado') || {}).textContent || ''`);

  // Escribe VALOR en el control REF: tecleando si es un cuadro de texto o
  // de numero, y eligiendo si es un desplegable, una fecha o una hora.
  const escribir = async (ref, valor) => {
    const como = await p.evaluar(`(() => {
      const c = Array.from(document.querySelectorAll('[data-ref]'))
                     .find(x => x.dataset.ref === ${JSON.stringify(ref)});
      if (!c) return 'falta';
      c.focus();
      const v = ${JSON.stringify(valor === null ? '' : String(valor))};
      const teclea = c.tagName === 'INPUT' && (c.type === 'text' || c.type === 'number') && v !== '';
      if (teclea) { c.value = ''; return 'teclea'; }
      c.value = v;
      c.dispatchEvent(new Event('input', {bubbles: true}));
      c.dispatchEvent(new Event('change', {bubbles: true}));
      return 'elige';
    })()`);
    if (como === 'falta') { fallos.push(`no hay control ${ref}`); return; }
    if (como === 'teclea') await p.enviar('Input.insertText', {text: String(valor)});
    await espera(40);
  };
  const tablaDe = coleccion => p.evaluar(`(() => {
    const t = TABLAS.find(t => t.coleccion === ${JSON.stringify(coleccion)} && !t.soloLectura);
    return t ? {vista: t.vista, id: t.id} : null; })()`);

  try {
    exigir(await descargar(), original, 'sin tocar');

    for (const c of ediciones.cambios) {
      const t = await tablaDe(c.coleccion);
      if (!t) { fallos.push(`no hay tabla de datos de ${c.coleccion}`); continue; }
      await escribir(`t|${t.vista}|${c.fila}|${c.campo}`, c.valor);
    }
    for (const n of ediciones.nuevas) {
      const t = await tablaDe(n.coleccion);
      if (!t) { fallos.push(`no hay tabla de datos de ${n.coleccion}`); continue; }
      // La fila anadida se marca para encontrarla aunque se reordene al
      // escribir su orden.
      const hay = await p.evaluar(`(() => {
        const b = Array.from(document.getElementById(${JSON.stringify(t.id)})
                              .querySelectorAll('button'))
                       .find(x => x.textContent.includes('Añadir fila'));
        if (!b) return false;
        const antes = new Set(D[${JSON.stringify(n.coleccion)}]);
        b.click();
        const nueva = D[${JSON.stringify(n.coleccion)}].find(f => !antes.has(f));
        if (!nueva) return false;
        nueva.__sonda = true;
        return true; })()`);
      if (!hay) { fallos.push(`en la tabla de ${n.coleccion} no se pudo pulsar "+ Añadir fila"`); continue; }
      for (const [campo, valor] of Object.entries(n.valores)) {
        const i = await p.evaluar(
          `D[${JSON.stringify(n.coleccion)}].findIndex(f => f.__sonda)`);
        await escribir(`t|${t.vista}|${i}|${campo}`, valor);
      }
    }
    for (const [n, cambio] of Object.entries(ediciones.parametros))
      await escribir(`parametro.${n}`, cambio.valor);
    await p.evaluar('document.activeElement && document.activeElement.blur(), true');
    await espera(300);

    const editado = await descargar();
    exigir(editado, ediciones.esperado, 'editado');
    fs.writeFileSync(salida, JSON.stringify(editado, null, 1) + '\n');

    await p.enviar('Page.reload');
    await espera(1500);
    exigir(await descargar(), ediciones.esperado, 'tras recargar');
    if (!(await estado()).includes('Se recuperaron'))
      fallos.push('tras recargar la pagina no dice que recupero los cambios');

    await p.evaluar(`window.confirm = () => true;
      document.getElementById('volver-a-los-originales').click(); true`);
    await espera(200);
    exigir(await descargar(), original, 'al volver a los originales');
    if (await p.evaluar('localStorage.getItem(CLAVE_GUARDADO) !== null'))
      fallos.push('al volver a los originales sigue habiendo algo guardado');

    // Cargar un archivo: el selector de archivos se rellena como lo haria
    // quien lo elige en el dialogo.
    const cargar = async ruta => {
      const doc = await p.enviar('DOM.getDocument');
      const nodo = await p.enviar('DOM.querySelector', {nodeId: doc.result.root.nodeId,
                                                         selector: '#cargar-datos'});
      await p.enviar('DOM.setFileInputFiles', {files: [path.resolve(ruta)],
                                               nodeId: nodo.result.nodeId});
      await espera(500);
    };
    await cargar(delLibro);
    exigir(await descargar(), ediciones.esperado, 'al cargar lo que devolvio el libro');
    if (!(await estado()).includes('Se cargaron'))
      fallos.push('al cargar un archivo la pagina no lo dice');

    const ajeno = salida.replace(/\.json$/, '') + '-ajeno.json';
    fs.writeFileSync(ajeno, JSON.stringify(Object.assign({}, original, {huella: '00000000'})));
    await cargar(ajeno);
    exigir(await descargar(), ediciones.esperado, 'tras rechazar un archivo ajeno');
    if (!(await estado()).includes('No se cargó'))
      fallos.push('un archivo de otra descripcion no se rechaza diciendolo');
    fs.unlinkSync(ajeno);

    for (const e of p.excepciones) fallos.push('excepcion de JavaScript: ' + e);
  } finally {
    await p.cerrar();
  }
  if (fallos.length) {
    console.log(`FALLA  ${nombre}: ${fallos.slice(0, 6).join('; ')}`);
    return 1;
  }
  console.log(`  ok   ${nombre}: guarda, recupera al recargar, vuelve a los originales, ` +
              `carga lo del libro y rechaza lo ajeno`);
  return 0;
}

main(process.argv).then(c => process.exit(c), e => { console.error(e); process.exit(1); });
