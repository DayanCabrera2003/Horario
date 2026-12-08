// Cliente minimo del protocolo de depuracion de Chromium.
//
// Lo usan las comprobaciones que necesitan ver la pagina dibujada de verdad
// (sonda-foco.js, verificar-dom.js). Abre una pestana en un Chromium que ya
// escucha en PUERTO, carga el archivo y devuelve con que hablarle. Recoge
// las excepciones de JavaScript que salten.
//
// La pagina guarda lo que se escribe en ella en el almacenamiento del
// navegador, y todas las pestanas de un Chromium lo comparten: una sonda
// veria lo que escribio la anterior en la misma pagina. Por eso, antes de
// abrir, se vacia lo guardado por los archivos locales, y cada sonda empieza
// con la pagina tal como salio del generador. Solo la sonda que comprueba el
// guardado (sonda-portabilidad.js) pide conservarlo, con conservarGuardado.

const path = require('path');

async function abrir(puerto, archivo, {conservarGuardado = false} = {}) {
  const t = await (await fetch(`http://127.0.0.1:${puerto}/json/new?about:blank`,
                               {method: 'PUT'})).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  let id = 0;
  const pendientes = {};
  const excepciones = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pendientes[m.id]) { pendientes[m.id](m); delete pendientes[m.id]; }
    if (m.method === 'Runtime.exceptionThrown') {
      const d = m.params.exceptionDetails;
      excepciones.push((d.exception && d.exception.description) || d.text);
    }
  };
  await new Promise(r => { ws.onopen = r; });
  const enviar = (method, params = {}) => new Promise(r => {
    const i = ++id; pendientes[i] = r; ws.send(JSON.stringify({id: i, method, params}));
  });
  const evaluar = async expr => {
    const r = await enviar('Runtime.evaluate', {expression: expr, returnByValue: true,
                                                awaitPromise: true});
    return r.result.result.value;
  };
  await enviar('Runtime.enable');
  await enviar('Page.enable');
  if (!conservarGuardado) {
    await enviar('Storage.clearDataForOrigin', {origin: 'file://',
                                                storageTypes: 'local_storage'});
  }
  await enviar('Page.navigate', {url: 'file://' + path.resolve(archivo)});
  await new Promise(r => setTimeout(r, 1500));
  const cerrar = async () => {
    await fetch(`http://127.0.0.1:${puerto}/json/close/${t.id}`);
    ws.close();
  };
  return {enviar, evaluar, excepciones, cerrar};
}


module.exports = {abrir};
