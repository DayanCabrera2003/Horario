;;;; Pruebas de varias vistas de lista sobre la misma coleccion.
;;;;
;;;; Las tres arquitecturas dibujaban una tabla por coleccion, con la
;;;; agrupacion de la primera vista que agrupara: dos vistas sobre los mismos
;;;; prestamos, por lector y por sala, salian como una sola tabla por lector,
;;;; y el informe decia que se cumplian las dos.

(in-package #:situacion.pruebas)

(defun biblioteca () (situacion.lenguaje:situacion-llamada "CASO-BIBLIOTECA"))
(defun datos-de-biblioteca () (datos-del-caso "DATOS-DE-BIBLIOTECA"))

(definir-prueba varias-vistas-en-el-texto
    "Varias vistas: el texto escribe una tabla por vista, con su etiqueta"
  (let ((texto (materializar-en-cadena (situacion.texto:hacer-texto) (biblioteca)
                                       (datos-de-biblioteca))))
    (dolist (titulo '("Préstamos por lector" "Préstamos por sala"))
      (comprobar (search (format nil "~%~a~%" titulo) texto)
                 "el texto no tiene la tabla ~s" titulo))))

(definir-prueba varias-vistas-en-la-pagina
    "Varias vistas: la pagina dibuja una tabla por vista"
  (let ((html (materializar-en-cadena (situacion.web:hacer-web) (biblioteca)
                                      (datos-de-biblioteca))))
    (dolist (titulo '("Préstamos por lector" "Préstamos por sala"))
      (comprobar (search (format nil "titulo: \"~a\"" titulo) html)
                 "la pagina no tiene la tabla ~s" titulo))))

(definir-prueba varias-vistas-en-la-hoja-de-calculo
    "Varias vistas: la segunda vista sale como hoja derivada, agrupada por su campo"
  (let* ((plano (plano-de (biblioteca) (datos-de-biblioteca)))
         (derivada (find-if (lambda (h) (dato h "vista")) (hojas-del-plano plano))))
    (comprobar derivada "la vista por sala no tiene hoja")
    (when derivada
      (comprobar (equal (dato derivada "nombre") "Préstamos por sala")
                 "la hoja derivada tiene que llamarse como su vista: ~s"
                 (dato derivada "nombre"))
      ;; General (prestamo 1) primero, luego Infantil (prestamos 2 y 3).
      (comprobar (equal (mapcar (lambda (f) (dato f "indice"))
                                (lista-del-plano (dato (dato derivada "vista") "filas")))
                        '(0 1 2))
                 "las filas de la vista por sala no van agrupadas por sala"))))

(definir-prueba varias-vistas-el-informe-dice-la-verdad
    "Varias vistas: la hoja de calculo emula la vista derivada y degrada la de datos"
  (let* ((informe (nth-value 1 (materializar-en-cadena (situacion.excel:hacer-excel)
                                                       (biblioteca) (datos-de-biblioteca))))
         (entradas (remove 'protocolo:con-agrupacion-en-vista
                           (protocolo:entradas-del-informe informe)
                           :key #'protocolo:entrada-de-informe-capacidad :test-not #'eq)))
    (comprobar (equal (mapcar #'protocolo:entrada-de-informe-respuesta entradas)
                      '(:degrada :emula))
               "por lector se degrada (es la hoja de datos) y por sala se emula: ~s"
               (mapcar #'protocolo:entrada-de-informe-respuesta entradas))))

;;; Solo una tabla por coleccion deja escribir: la de su vista de datos (la
;;; de entrada, o la primera). En la hoja de calculo las otras vistas de
;;; lista salen como hojas derivadas de solo lectura; la pagina dibujaba
;;; todas con controles. Que no los tenga lo comprueba en un navegador
;;; materializador/sonda-solo-lectura.js; aqui, lo que la pagina sabe de
;;; cada tabla.

(defun tabla-de-la-pagina (html vista)
  "La descripcion de la tabla de VISTA (un nombre) en TABLAS, o NIL."
  (let* ((inicio (search (format nil "{id: \"t-~a\"," vista) html))
         (fin (and inicio (position #\Newline html :start inicio))))
    (and inicio (subseq html inicio fin))))

(defun solo-lectura-en-la-pagina (html vista)
  "Lo que dice TABLAS de VISTA: :SI, :NO o NIL si no lo dice."
  (let ((tabla (tabla-de-la-pagina html vista)))
    (cond ((null tabla) nil)
          ((search "soloLectura: true" tabla) :si)
          ((search "soloLectura: false" tabla) :no))))

(definir-prueba varias-vistas-solo-la-de-datos-se-edita-en-la-pagina
    "Varias vistas: en la pagina solo deja escribir la tabla de la vista de datos"
  (let ((html (materializar-en-cadena (situacion.web:hacer-web)
                                      (situacion.lenguaje:situacion-llamada "CASO-DOS-VISTAS")
                                      (datos-del-caso "DATOS-DE-DOS-VISTAS"))))
    ;; La de entrada es la de datos aunque se declare despues.
    (comprobar (eq (solo-lectura-en-la-pagina html "editar") :no)
               "la vista de entrada es la tabla de datos y tiene que poder editarse: ~s"
               (tabla-de-la-pagina html "editar"))
    (comprobar (eq (solo-lectura-en-la-pagina html "consulta") :si)
               "la otra vista de lista es de solo lectura, como su hoja derivada: ~s"
               (tabla-de-la-pagina html "consulta"))
    (comprobar (search "!tabla.soloLectura && (c.rol === 'entrada'" html)
               "una celda de una tabla de solo lectura no puede ser un control")
    (comprobar (search "if (tabla.crece && !tabla.soloLectura)" html)
               "una tabla de solo lectura no lleva el boton de anadir fila"))
  ;; Sin vista de entrada, la de datos es la primera.
  (let ((html (materializar-en-cadena (situacion.web:hacer-web) (biblioteca)
                                      (datos-de-biblioteca))))
    (comprobar (eq (solo-lectura-en-la-pagina html "por-lector") :no)
               "sin vista de entrada, la primera es la de datos: ~s"
               (tabla-de-la-pagina html "por-lector"))
    (comprobar (eq (solo-lectura-en-la-pagina html "por-sala") :si)
               "la segunda vista de la biblioteca es de solo lectura: ~s"
               (tabla-de-la-pagina html "por-sala"))))
