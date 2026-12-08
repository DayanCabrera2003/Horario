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

;;; ---------------------------------------------------------------------
;;; Opciones, valores y clausulas que no existen donde se escriben
;;; ---------------------------------------------------------------------

(defun con-coleccion-de-notas (&rest resto)
  "Una (DEFSITUACION ...) citada con una coleccion de notas valida y RESTO
   despues, para poner el error en RESTO."
  `(situacion.lenguaje:defsituacion con-errores ()
     (coleccion notas (:clave alumno)
       (campo alumno :rol fijo)
       (campo nota :rol entrada :tipo entero))
     ,@resto))

(definir-prueba error-de-rol-en-una-vista
    "Errores: :rol entrada en una vista dice que en una vista se escribe :entrada t"
  (let ((mensaje (mensaje-al-compilar (con-coleccion-de-notas
                                       '(vista lista :de notas :rol entrada)))))
    (comprobar (dice-todo-p mensaje "situacion con-errores" "vista lista" ":rol"
                            ":entrada t" "las opciones de las vistas son")
               "el mensaje tiene que decir donde, que se quiso escribir y que opciones hay: ~a"
               mensaje)))

(definir-prueba error-de-opcion-mal-escrita
    "Errores: una opcion mal escrita en un campo sugiere la que se parece"
  (let ((mensaje (mensaje-al-compilar
                  '(situacion.lenguaje:defsituacion con-errores ()
                    (coleccion notas (campo alumno :rol fijo :etiquta "Alumno"))))))
    (comprobar (dice-todo-p mensaje "campo alumno de notas" ":etiquta"
                            "quisiste decir :etiqueta?")
               "el mensaje tiene que nombrar el campo y sugerir :etiqueta: ~a" mensaje)))

(definir-prueba error-de-valor-no-admitido
    "Errores: :rol entradas dice que valores admite :rol y sugiere entrada"
  (let ((mensaje (mensaje-al-compilar
                  '(situacion.lenguaje:defsituacion con-errores ()
                    (coleccion notas (campo nota :rol entradas))))))
    (comprobar (dice-todo-p mensaje ":rol entradas" "quisiste decir entrada?"
                            "fijo" "derivado")
               "el mensaje tiene que sugerir entrada y decir los valores: ~a" mensaje)
    (comprobar (not (search "::" mensaje))
               "el valor tiene que salir como se escribio, sin paquete: ~a" mensaje)))

(definir-prueba error-de-clausula-de-coleccion
    "Errores: una clausula que la coleccion no conoce sugiere la parecida y dice cuales hay"
  (let ((mensaje (mensaje-al-compilar
                  '(situacion.lenguaje:defsituacion con-errores ()
                    (coleccion notas (:etiquetas "Notas") (campo alumno :rol fijo))))))
    (comprobar (dice-todo-p mensaje "coleccion notas" "(:etiquetas \"Notas\")"
                            "quisiste decir :etiqueta?" "(:clave ...)")
               "el mensaje tiene que sugerir :etiqueta y listar las clausulas: ~a" mensaje)))

(definir-prueba error-de-forma-de-situacion
    "Errores: una forma mal escrita dentro de DEFSITUACION sugiere la parecida"
  (let ((mensaje (mensaje-al-compilar
                  '(situacion.lenguaje:defsituacion con-errores ()
                    (colecion notas (campo alumno :rol fijo))))))
    (comprobar (dice-todo-p mensaje "situacion con-errores" "(colecion ...)"
                            "quisiste decir coleccion?")
               "el mensaje tiene que sugerir coleccion: ~a" mensaje)))

(definir-prueba error-de-dominio-en-campo-fijo
    "Errores: :dominio en un campo fijo explica por que y que hacer"
  (let ((mensaje (mensaje-al-compilar
                  '(situacion.lenguaje:defsituacion con-errores ()
                    (coleccion notas
                      (campo alumno :rol fijo :dominio (uno-de "Ana" "Luis")))))))
    (comprobar (dice-todo-p mensaje "campo alumno de notas" ":rol fijo"
                            "el valor viene en los datos" "pon :rol entrada"
                            "quita el :dominio")
               "el mensaje tiene que decir por que no vale y las dos salidas: ~a" mensaje)))
