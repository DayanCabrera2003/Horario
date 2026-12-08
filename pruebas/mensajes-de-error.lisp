;;;; Pruebas de los mensajes de error y de los avisos de errores tipicos.
;;;;
;;;; Cada prueba escribe una descripcion con un error que de verdad ha
;;;; cometido alguien (o que el tutorial invita a cometer) y comprueba que el
;;;; mensaje dice donde esta y que hacer, no solo que algo esta mal.

(in-package #:situacion.pruebas)

(defun situacion-de (forma)
  "La situacion que declara FORMA, una (DEFSITUACION ...) citada."
  (symbol-value (eval forma)))

(defun mensaje-al-compilar (forma)
  "El mensaje del error que da compilar FORMA, una (DEFSITUACION ...)
   citada, o NIL si compila."
  (handler-case (progn (situacion-de forma) nil)
    (error (e) (princ-to-string e))))

(defun mensajes-del-analisis (forma)
  "Los textos de los problemas que el analisis encuentra en la situacion de
   FORMA, con su gravedad: lista de (GRAVEDAD . TEXTO)."
  (mapcar (lambda (p) (cons (analisis:gravedad-de-problema p) (analisis:texto-de-problema p)))
          (analisis:comprobar-situacion (situacion-de forma))))

(defun dice-todo-p (texto &rest trozos)
  "Cierto si TEXTO contiene cada uno de TROZOS, sin mirar mayusculas."
  (and texto (every (lambda (trozo) (search (string-downcase trozo) (string-downcase texto)))
                    trozos)))

;;; ---------------------------------------------------------------------
;;; Rejilla de entrada con casillas sin fila
;;; ---------------------------------------------------------------------

(defun situacion-de-notas-cruzadas (&optional (muestra 'nota))
  "Unas notas por alumno y asignatura, con una rejilla de entrada que
   muestra MUESTRA."
  (situacion-de
   `(situacion.lenguaje:defsituacion notas-cruzadas ()
      (coleccion notas (:clave alumno asignatura)
        (campo alumno :rol fijo)
        (campo asignatura :rol fijo)
        (campo nota :rol entrada :tipo entero))
      (vista rejilla :de notas :entrada t
                     :filas alumno :columnas asignatura :muestra ,muestra))))

(defun datos-de-notas-cruzadas ()
  "Dos notas que dejan dos casillas de la rejilla sin fila."
  (list (cons (nucleo:nombrar "notas")
              (list (list (cons (nucleo:nombrar "alumno") "Ana")
                          (cons (nucleo:nombrar "asignatura") "Algebra"))
                    (list (cons (nucleo:nombrar "alumno") "Luis")
                          (cons (nucleo:nombrar "asignatura") "Logica"))))))

(definir-prueba aviso-de-casillas-sin-fila
    "Avisos: una rejilla de entrada con casillas sin fila dice cuantas, cuales y que hacer"
  (let* ((situacion (situacion-de-notas-cruzadas))
         (entorno (nucleo:hacer-entorno situacion (datos-de-notas-cruzadas)))
         (vista (first (nucleo:vistas situacion)))
         (aviso (nucleo:aviso-casillas-sin-fila entorno vista)))
    (comprobar (= 2 (length (nucleo:casillas-sin-fila entorno vista)))
               "Ana-Logica y Luis-Algebra no tienen fila: ~s"
               (nucleo:casillas-sin-fila entorno vista))
    (comprobar (dice-todo-p aviso "2 casillas" "Alumno Ana, Asignatura Logica"
                            "(fila \"alumno\" \"Ana\" \"asignatura\" \"Logica\")")
               "el aviso tiene que decir cuantas, una de ejemplo y la fila que falta: ~a"
               aviso))
  ;; Si la casilla no es de entrada, la rejilla entera es de solo lectura y
  ;; eso lo avisa el analisis: aqui no se repite.
  (let* ((situacion (situacion-de-notas-cruzadas 'alumno))
         (entorno (nucleo:hacer-entorno situacion (datos-de-notas-cruzadas))))
    (comprobar (null (nucleo:aviso-casillas-sin-fila entorno (first (nucleo:vistas situacion))))
               "una rejilla cuya casilla no es de entrada no avisa de casillas sin fila"))
  ;; Y sale en el informe de cada arquitectura.
  (multiple-value-bind (resultado informe)
      (protocolo:materializar (situacion.texto:hacer-texto) (situacion-de-notas-cruzadas)
                              (datos-de-notas-cruzadas) (make-broadcast-stream))
    (declare (ignore resultado))
    (comprobar (find-if (lambda (e) (dice-todo-p (protocolo:entrada-de-informe-nota e)
                                                 "sin fila"))
                        (protocolo:entradas-del-informe informe))
               "el informe tiene que llevar el aviso de las casillas sin fila")))
