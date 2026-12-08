;;;; Lo que el libro lleva dentro para devolver sus datos.
;;;;
;;;; Una hoja de calculo no sabe exportarse sola al formato neutral
;;;; (protocolo/devolucion.lisp): esta arquitectura emula
;;;; CON-DEVOLUCION-DE-DATOS. El libro lleva una hoja oculta que dice donde
;;;; esta cada dato, y materializador/devolver_datos.py la lee y escribe el
;;;; archivo de datos. Hace falta que el libro baste solo: generar.sh borra
;;;; el plano, y quien recibe el libro por correo no tiene nada mas.
;;;;
;;;; Aqui se arma esa descripcion, como la entrada "devolucion" del plano;
;;;; el materializador la escribe en la hoja oculta. Dice:
;;;;
;;;;   - el formato, la version, la situacion y la huella, que se copian tal
;;;;     cual al archivo de datos;
;;;;   - de cada coleccion que viaja: su hoja, la primera fila, cuantas filas
;;;;     trae, cuantas caben (con la reserva), si crece, su orden, su clave
;;;;     y, de cada campo que viaja, su columna, su tipo y su rol;
;;;;   - de cada campo que se escribe en una rejilla de entrada
;;;;     (excel/rejilla-de-entrada.lisp), la casilla de cada fila: en la hoja
;;;;     de datos esa columna es una formula que copia la casilla, y el dato
;;;;     de verdad esta en la rejilla;
;;;;   - de cada parametro de entrada, su celda en la hoja de parametros.
;;;;
;;;; Ejemplo, la carga docente de la leccion 4 del tutorial: profesores en la
;;;; hoja "Profesores", filas 4 a 6, nombre en A, categoria en B y tutorias
;;;; en E; asignaciones en "Reparto de asignaturas", filas 4 a 8 con reserva
;;;; hasta la 10; el tope en Parametros!B4.

(in-package #:situacion.excel)

(defun nombre-de-tipo (cosa)
  "El tipo de un campo o un parametro como lo lee el materializador."
  (string-downcase (symbol-name (or (nucleo:tipo cosa) :texto))))

(defun casillas-de-la-rejilla (plan hoja vista)
  "La casilla de cada fila de HOJA en la rejilla de entrada VISTA, en el
   orden de las filas: un objeto con la pestana y la celda, o NIL si la fila
   no tiene casilla."
  (let ((cruces (remove-if-not (lambda (c) (eq (vista c) vista)) (cruces plan))))
    (loop for fila in (nucleo:filas-de (entorno plan) (nucleo:nombre (coleccion hoja)))
          for casilla = (casilla-de-la-fila plan vista fila)
          collect (let ((cruce (and casilla
                                    (find-if (lambda (c)
                                               (eql 0 (search (format nil "~a!"
                                                                      (entrecomillar (nombre c)))
                                                              casilla)))
                                             cruces))))
                    (if cruce
                        (list (cons "hoja" (nombre cruce))
                              (cons "celda" (subseq casilla
                                                    (1+ (length (entrecomillar (nombre cruce)))))))
                        nil)))))

(defun campo-a-devolver (plan hoja campo)
  "Donde se lee CAMPO de HOJA: su columna, su tipo y su rol (fijo o de
   entrada) y, si se escribe en una rejilla de entrada, la casilla de cada
   fila."
  (let ((vista (rejilla-que-escribe plan hoja (nucleo:nombre campo))))
    (append
     (list (cons "campo" (protocolo:nombre-de-dato (nucleo:nombre campo)))
           (cons "columna" (columna-de hoja (nucleo:nombre campo)))
           (cons "tipo" (nombre-de-tipo campo))
           (cons "rol" (string-downcase (symbol-name (nucleo:rol campo)))))
     (when vista
       (list (cons "rejilla" (lista (casillas-de-la-rejilla plan hoja vista))))))))

(defun coleccion-a-devolver (plan coleccion)
  "Donde estan, en el libro, las filas de COLECCION."
  (let ((hoja (hoja-de plan (nucleo:nombre coleccion))))
    (list (cons "coleccion" (protocolo:nombre-de-dato (nucleo:nombre coleccion)))
          (cons "hoja" (nombre hoja))
          (cons "fila_primera" (fila-primera hoja))
          (cons "filas" (length (nucleo:filas-de (entorno plan) (nucleo:nombre coleccion))))
          (cons "capacidad" (capacidad hoja))
          (cons "crece" (if (eq (nucleo:crecimiento coleccion) :crece) t :false))
          (cons "orden" (lista (mapcar #'protocolo:nombre-de-dato (nucleo:orden coleccion))))
          (cons "clave" (lista (mapcar #'protocolo:nombre-de-dato (nucleo:clave coleccion))))
          (cons "campos" (lista (mapcar (lambda (campo) (campo-a-devolver plan hoja campo))
                                        (protocolo:campos-que-viajan coleccion)))))))

(defun parametro-a-devolver (plan parametro)
  "Donde esta, en el libro, el valor de PARAMETRO."
  (list (cons "parametro" (protocolo:nombre-de-dato (nucleo:nombre parametro)))
        (cons "tipo" (nombre-de-tipo parametro))
        (cons "hoja" (nombre-de-parametros plan))
        (cons "celda" (format nil "B~d" (fila-de-parametro plan parametro)))))

(defun plano-de-devolucion (plan)
  "La entrada \"devolucion\" del plano, o NIL si en el libro no se escribe
   nada y no hay nada que devolver."
  (let ((situacion (situacion plan)))
    (when (protocolo:algo-que-devolver-p situacion)
      (list (cons "formato" protocolo:+formato-de-datos+)
            (cons "version" protocolo:+version-de-datos+)
            (cons "situacion" (protocolo:nombre-de-dato (nucleo:nombre situacion)))
            (cons "huella" (protocolo:huella-de-los-datos situacion))
            (cons "colecciones"
                  (lista (mapcar (lambda (c) (coleccion-a-devolver plan c))
                                 (protocolo:colecciones-que-viajan situacion))))
            (cons "parametros"
                  (lista (mapcar (lambda (p) (parametro-a-devolver plan p))
                                 (protocolo:parametros-que-viajan situacion))))))))
