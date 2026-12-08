;;;; La pagina guarda lo que se escribe y devuelve sus datos.
;;;;
;;;; La pagina cumple CON-DEVOLUCION-DE-DATOS (protocolo/devolucion.lisp):
;;;;
;;;;   - Tras cada cambio guarda los datos, en el formato neutral, en el
;;;;     almacenamiento del navegador (localStorage), y al abrirse los
;;;;     recupera. Antes, recargar la pagina perdia todo lo escrito.
;;;;   - "Descargar los datos" baja el archivo de datos, que sirve para
;;;;     generar un libro o una pagina nuevos (generar.sh).
;;;;   - "Cargar datos..." lee un archivo de datos, por ejemplo el que
;;;;     devolvio el libro (materializador/devolver_datos.py).
;;;;   - "Volver a los datos originales" deshace todo, despues de preguntar.
;;;;
;;;; LA CLAVE DE GUARDADO
;;;;
;;;; Es "situacion|<nombre>|<huella>|<resumen de los datos originales>". El
;;;; ultimo trozo hace falta porque la pagina se abre como archivo (file://):
;;;; Chromium da el mismo origen a todos los archivos locales, y dos paginas
;;;; de la misma descripcion generadas con datos distintos (dos cursos, dos
;;;; departamentos) compartirian lo guardado si la clave fuera solo el
;;;; nombre. La huella hace que unos datos guardados no se carguen en la
;;;; pagina de otra descripcion. Si lo escrito vuelve a ser lo original, se
;;;; borra lo guardado.
;;;;
;;;; FILAS ANADIDAS
;;;;
;;;; En la pagina solo se escriben los campos fijos de una fila que anadio el
;;;; usuario (__nueva). Al recuperar o cargar unos datos, es nueva toda fila
;;;; de una coleccion que crece cuya clave no estaba en los datos
;;;; originales: asi sus fijos se siguen pudiendo corregir tras recargar.
;;;;
;;;; Todo esto va detras del corte del dibujo (web/dibujo.lisp): toca el
;;;; navegador, y materializador/verificar-web.js solo ejecuta lo de arriba.

(in-package #:situacion.web)

(defun clave-para-guardar (coleccion)
  "Los campos que identifican una fila de COLECCION al recuperar unos
   datos: su clave o, si no declara ninguna, sus campos fijos."
  (or (nucleo:clave coleccion)
      (mapcar #'nucleo:nombre (nucleo:campos-de-rol coleccion :fijo))))

(defun escribir-devolucion (plan flujo)
  "La constante DEVOLUCION: que viaja de esta pagina cuando devuelve sus
   datos, con su huella. Es null si en la pagina no se escribe nada: una
   descripcion de solo lectura no tiene nada que guardar ni que devolver."
  (let ((situacion (situacion plan)))
    (if (not (protocolo:algo-que-devolver-p situacion))
        (format flujo "~%const DEVOLUCION = null;~%")
        (format flujo "~%const DEVOLUCION = {formato: ~/situacion.web::js/, version: ~d, situacion: ~/situacion.web::js/, huella: ~/situacion.web::js/,~%  parametros: [~{~a~^, ~}],~%  colecciones: [~%~{    ~a~^,~%~}]};~%"
                protocolo:+formato-de-datos+
                protocolo:+version-de-datos+
                (protocolo:nombre-de-dato (nucleo:nombre situacion))
                (protocolo:huella-de-los-datos situacion)
                (loop for p in (protocolo:parametros-que-viajan situacion)
                      collect (format nil "~/situacion.web::js/"
                                      (protocolo:nombre-de-dato (nucleo:nombre p))))
                (loop for c in (protocolo:colecciones-que-viajan situacion)
                      collect (format nil "{n: ~/situacion.web::js/, crece: ~a, campos: [~{~/situacion.web::js/~^, ~}], clave: [~{~/situacion.web::js/~^, ~}]}"
                                      (protocolo:nombre-de-dato (nucleo:nombre c))
                                      (if (eq (nucleo:crecimiento c) :crece) "true" "false")
                                      (mapcar (lambda (campo)
                                                (protocolo:nombre-de-dato (nucleo:nombre campo)))
                                              (protocolo:campos-que-viajan c))
                                      (mapcar #'protocolo:nombre-de-dato
                                              (clave-para-guardar c))))))))

(defparameter +guardado-js+ "
// === Guardar y devolver los datos (web/guardado.lisp) ===

let ORIGINAL = null;          // los datos con que se genero, en formato neutral
let ORIGINAL_TEXTO = '';
let CLAVE_GUARDADO = null;

// Un valor de la pagina como valor del formato neutral: el vacio es null.
function valorNeutral(v){
  if (VACIO(v)) return null;
  if (typeof v === 'number') return v;
  if (v === true || v === false) return v ? 'si' : 'no';
  return String(v);
}

// Los datos de la pagina, tal como estan ahora, en el formato neutral. De
// una coleccion que crece no cuenta una fila anadida y nunca escrita.
function datosNeutrales(){
  const parametros = {};
  for (const n of DEVOLUCION.parametros) parametros[n] = valorNeutral(P[n]);
  const colecciones = {};
  for (const c of DEVOLUCION.colecciones) {
    const filas = [];
    for (const f of D[c.n] || []) {
      const fila = {};
      for (const n of c.campos) fila[n] = valorNeutral(f[n]);
      if (c.crece && c.campos.every(n => fila[n] === null)) continue;
      filas.push(fila);
    }
    colecciones[c.n] = filas;
  }
  return {formato: DEVOLUCION.formato, version: DEVOLUCION.version,
          situacion: DEVOLUCION.situacion, huella: DEVOLUCION.huella,
          parametros, colecciones};
}

// El archivo de datos como texto: una fila por linea, para que se lea como
// una tabla.
function textoDeLosDatos(d){
  const l = ['{'];
  for (const k of ['formato', 'version', 'situacion', 'huella', 'parametros'])
    l.push('  ' + JSON.stringify(k) + ': ' + JSON.stringify(d[k]) + ',');
  l.push('  \"colecciones\": {');
  const nombres = Object.keys(d.colecciones);
  nombres.forEach((n, i) => {
    const filas = d.colecciones[n], fin = i < nombres.length - 1 ? ',' : '';
    if (!filas.length) { l.push('    ' + JSON.stringify(n) + ': []' + fin); return; }
    l.push('    ' + JSON.stringify(n) + ': [');
    filas.forEach((f, j) => l.push('      ' + JSON.stringify(f) + (j < filas.length - 1 ? ',' : '')));
    l.push('    ]' + fin);
  });
  l.push('  }', '}');
  return l.join('\\n') + '\\n';
}

// Un resumen corto de un texto (FNV-1a de 32 bits), para la clave.
function resumen(texto){
  let h = 0x811c9dc5;
  for (let i = 0; i < texto.length; i++) {
    h ^= texto.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, '0');
}

// Lanza un error que dice que esta mal si D no son datos de esta pagina.
// No toca nada: se llama antes de cargar.
function comprobarDatos(d){
  if (!d || typeof d !== 'object' || d.formato !== DEVOLUCION.formato)
    throw new Error('no es un archivo de datos de una situación');
  if (d.huella !== DEVOLUCION.huella)
    throw new Error('es de otra descripción (trae la huella ' + d.huella +
                    ' y esta página tiene la ' + DEVOLUCION.huella + ')');
  if (!d.colecciones || typeof d.colecciones !== 'object')
    throw new Error('no trae colecciones');
  for (const c of DEVOLUCION.colecciones) {
    const filas = d.colecciones[c.n];
    if (!Array.isArray(filas)) throw new Error('le falta la colección ' + c.n);
    for (const f of filas) {
      if (!f || typeof f !== 'object') throw new Error('una fila de ' + c.n + ' no es un objeto');
      for (const k of Object.keys(f))
        if (!c.campos.includes(k)) throw new Error('una fila de ' + c.n + ' trae ' + k +
                                                   ', que no se escribe en esa colección');
    }
  }
  for (const k of Object.keys(d.parametros || {}))
    if (!DEVOLUCION.parametros.includes(k)) throw new Error('trae el parámetro ' + k +
                                                            ', que no se escribe en esta página');
}

// Pone en la pagina los datos D, ya comprobados. No dibuja: quien llama
// construye despues.
function ponerDatos(d){
  for (const c of DEVOLUCION.colecciones) {
    const deAntes = new Set((ORIGINAL.colecciones[c.n] || [])
                              .map(f => JSON.stringify(c.clave.map(k => f[k]))));
    D[c.n] = d.colecciones[c.n].map(f => {
      const fila = {};
      for (const n of c.campos) fila[n] = (f[n] === null || f[n] === undefined) ? '' : f[n];
      if (c.crece && !deAntes.has(JSON.stringify(c.clave.map(k => f[k] === undefined ? null : f[k]))))
        fila.__nueva = true;
      return fila;
    });
    reordenar(c.n);
  }
  for (const n of DEVOLUCION.parametros)
    if (d.parametros && n in d.parametros) P[n] = d.parametros[n] === null ? '' : d.parametros[n];
}

function avisarGuardado(texto){
  const e = document.getElementById('estado-guardado');
  if (e) e.textContent = texto;
}

// Tras cada cambio. Si lo escrito es lo original, no se guarda nada.
function guardarCambios(){
  if (!DEVOLUCION || !CLAVE_GUARDADO) return;
  try {
    const texto = JSON.stringify(datosNeutrales());
    if (texto === ORIGINAL_TEXTO) localStorage.removeItem(CLAVE_GUARDADO);
    else localStorage.setItem(CLAVE_GUARDADO, texto);
  } catch (e) {
    avisarGuardado('Este navegador no deja guardar: usa \"Descargar los datos\" para no perder lo escrito.');
  }
}

function descargarDatos(){
  const blob = new Blob([textoDeLosDatos(datosNeutrales())], {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = DEVOLUCION.situacion + '-datos.json';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

function volverAlOriginal(){
  if (!confirm('Se deshace todo lo escrito y se vuelve a los datos con que se generó la página. ¿Seguir?'))
    return;
  ponerDatos(ORIGINAL);
  construir();
  guardarCambios();
  avisarGuardado('Se volvió a los datos originales.');
}

function cargarArchivo(archivo){
  const lector = new FileReader();
  lector.onload = () => {
    let d;
    try {
      d = JSON.parse(lector.result);
      comprobarDatos(d);
    } catch (e) {
      avisarGuardado('No se cargó ' + archivo.name + ': ' + e.message + '.');
      return;
    }
    ponerDatos(d);
    construir();
    guardarCambios();
    avisarGuardado('Se cargaron los datos de ' + archivo.name + '.');
  };
  lector.readAsText(archivo);
}

// La barra de encima de las tablas: el aviso y los tres botones.
function dibujarBarraDeGuardado(){
  const estilo = document.createElement('style');
  estilo.textContent = '.guardado { display:flex; flex-wrap:wrap; gap:8px; align-items:center;' +
    ' margin:0 0 16px; font-size:13px; } .guardado button { margin-top:0; }' +
    ' #estado-guardado { flex-basis:100%; color:var(--suave); }';
  document.head.appendChild(estilo);
  const barra = document.createElement('div');
  barra.id = 'guardado';
  barra.className = 'guardado';
  const nota = document.createElement('span');
  nota.textContent = 'Lo que escribes se guarda en este navegador.';
  barra.appendChild(nota);
  const boton = (id, texto, accion) => {
    const b = document.createElement('button');
    b.id = id; b.type = 'button'; b.textContent = texto;
    b.addEventListener('click', accion);
    barra.appendChild(b);
  };
  boton('descargar-datos', 'Descargar los datos', descargarDatos);
  const entrada = document.createElement('input');
  entrada.type = 'file'; entrada.id = 'cargar-datos'; entrada.accept = '.json,application/json';
  entrada.hidden = true;
  entrada.addEventListener('change', () => {
    if (entrada.files.length) cargarArchivo(entrada.files[0]);
    entrada.value = '';
  });
  barra.appendChild(entrada);
  boton('cargar-datos-boton', 'Cargar datos…', () => entrada.click());
  boton('volver-a-los-originales', 'Volver a los datos originales', volverAlOriginal);
  const estado = document.createElement('span');
  estado.id = 'estado-guardado';
  barra.appendChild(estado);
  const app = document.getElementById('app');
  const indice = document.getElementById('indice');
  app.parentNode.insertBefore(barra, indice || app);
}

// Al abrir: se toma nota de los datos originales y se recupera lo que
// hubiera guardado para esta pagina.
function iniciarGuardado(){
  if (!DEVOLUCION) return;
  ORIGINAL = datosNeutrales();
  ORIGINAL_TEXTO = JSON.stringify(ORIGINAL);
  CLAVE_GUARDADO = 'situacion|' + DEVOLUCION.situacion + '|' + DEVOLUCION.huella + '|' +
                   resumen(ORIGINAL_TEXTO);
  dibujarBarraDeGuardado();
  let guardado = null;
  try { guardado = localStorage.getItem(CLAVE_GUARDADO); } catch (e) {
    avisarGuardado('Este navegador no deja guardar: usa \"Descargar los datos\" para no perder lo escrito.');
  }
  if (guardado) {
    try {
      const d = JSON.parse(guardado);
      comprobarDatos(d);
      ponerDatos(d);
      avisarGuardado('Se recuperaron los cambios guardados en este navegador.');
    } catch (e) {
      avisarGuardado('Lo guardado en este navegador no se pudo recuperar: ' + e.message + '.');
    }
  }
}
"
  "Guardar lo escrito en el navegador, descargarlo y cargarlo.")
