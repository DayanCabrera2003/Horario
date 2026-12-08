;;;; Generar una situacion escrita por el usuario en su propio archivo.
;;;;
;;;; Una sola responsabilidad: cargar el archivo, encontrar en el la
;;;; situacion y los datos por su nombre, generar, y si algo falla escribir
;;;; solo un mensaje que diga que hacer. Es lo que hace generar.sh.
;;;;
;;;; Los errores de principiante que se resuelven aqui, porque no son de la
;;;; descripcion sino del archivo o de la orden:
;;;;
;;;;   - Olvidar (in-package #:situacion.casos). Hasta el 2026-12-08 salia
;;;;     una pantalla de avisos del compilador y al final "The variable
;;;;     CARGA is unbound", que no dice nada a quien empieza.
;;;;   - Escribir mal el nombre de la situacion o de los datos en la orden.
;;;;     Antes se generaba sobre NIL y el error hablaba de otra cosa.

(in-package #:situacion.demostracion)

(define-condition error-del-archivo (error)
  ((mensaje :initarg :mensaje :reader mensaje-del-archivo))
  (:report (lambda (c s) (write-string (mensaje-del-archivo c) s)))
  (:documentation "Un error del archivo del usuario o de la orden, no de la
                   descripcion: dice que hacer."))

(defun fallar-en-archivo (formato &rest argumentos)
  (error 'error-del-archivo :mensaje (apply #'format nil formato argumentos)))

(defun defsituacion-de-cl-user-p ()
  "Cierto si DEFSITUACION es un nombre propio de CL-USER: lo crea el lector
   al leer un archivo que no dice (in-package #:situacion.casos)."
  (let ((simbolo (find-symbol "DEFSITUACION" :cl-user)))
    (and simbolo (eq (symbol-package simbolo) (find-package :cl-user)))))

(defparameter +falta-in-package+
  "El archivo no empieza por (in-package #:situacion.casos).
Sin esa linea no se reconocen defsituacion, coleccion, campo ni vista.
Ponla como primera linea del archivo, antes de (defsituacion ...)."
  "El mensaje para un archivo sin IN-PACKAGE.")

(defun cargar-archivo (archivo)
  "Carga ARCHIVO, sin los avisos del compilador ni la nota en ingles con la
   que SBCL acompana un error de carga: lo que importa ya lo dicen los
   errores del lenguaje, con el sitio de la descripcion donde estan. Si
   falla porque falta el IN-PACKAGE, lo dice con un mensaje propio."
  (let ((ya-estaba (defsituacion-de-cl-user-p)))
    (handler-case
        (handler-bind ((warning #'muffle-warning))
          (let ((*package* (find-package :cl-user))
                (*error-output* (make-broadcast-stream)))
            (load archivo)))
      (error (e)
        ;; Solo cuenta si el nombre lo creo esta carga: otro archivo cargado
        ;; antes en la misma sesion no dice nada de este.
        (if (and (not ya-estaba) (defsituacion-de-cl-user-p))
            (fallar-en-archivo "~a" +falta-in-package+)
            (error e))))))

(defun nombres-definidos (prueba)
  "Los nombres de las variables del paquete de los casos cuyo valor cumple
   PRUEBA, en minusculas. Incluyen los de los casos de prueba, que viven en
   el mismo paquete: sirven para sugerir, no para listar."
  (let ((nombres '()))
    (do-symbols (s :situacion.casos)
      (when (and (eq (symbol-package s) (find-package :situacion.casos))
                 (boundp s) (funcall prueba (symbol-value s)))
        (push (string-downcase (symbol-name s)) nombres)))
    (sort nombres #'string<)))

(defun valor-llamado (nombre prueba que donde)
  "El valor de la variable NOMBRE del archivo, si cumple PRUEBA. Si no,
   falla diciendo que el archivo no define QUE (por ejemplo, una situacion) con ese
   nombre, cual se parece y DONDE se escribe el nombre en el archivo."
  (let ((simbolo (find-symbol (string-upcase nombre) :situacion.casos)))
    (if (and simbolo (boundp simbolo) (funcall prueba (symbol-value simbolo)))
        (symbol-value simbolo)
        (fallar-en-archivo "El archivo no define ~a con el nombre ~a.~@[ Quisiste decir ~a?~]~@
                            ~a"
                           que nombre (nucleo:nombre-parecido nombre (nombres-definidos prueba))
                           donde))))

(defun situacion-p (valor) (typep valor 'nucleo:situacion))

(defun datos-p (valor)
  "Cierto si VALOR tiene la forma de unos datos: una lista de colecciones,
   cada una (NOMBRE . FILAS)."
  (and (listp valor) (every #'consp valor) (not (situacion-p valor))))

(defun archivo-de-datos-p (datos)
  "Cierto si DATOS nombra un archivo en el formato neutral (termina en
   .json) en vez de una variable de Lisp del archivo del usuario."
  (let ((n (length datos)))
    (and (> n 5) (string-equal ".json" datos :start2 (- n 5)))))

(defun generar-archivo (archivo situacion datos salida)
  "Carga ARCHIVO y genera en SALIDA la situacion llamada SITUACION. DATOS es
   el nombre de la variable de Lisp con los datos o la ruta de un archivo
   en el formato neutral (.json): el que descarga la pagina o el que
   devuelve el libro. Si algo falla escribe solo el mensaje, sin la traza de
   SBCL, y devuelve NIL; si no, T."
  (handler-case
      (progn
        (cargar-archivo archivo)
        (let ((+salida+ (pathname salida))
              (descripcion (valor-llamado situacion #'situacion-p "una situacion"
                                          "Es el nombre que va justo despues de defsituacion:
(defsituacion NOMBRE (:etiqueta ...) ...).")))
          (if (archivo-de-datos-p datos)
              ;; Los datos de un archivo pueden traer valores de parametros:
              ;; LEER-DATOS-NEUTRALES devuelve tambien la situacion con ellos.
              (multiple-value-bind (leidos con-parametros)
                  (portabilidad:leer-datos-neutrales descripcion datos)
                (generar con-parametros leidos situacion))
              (generar descripcion
                       (valor-llamado datos #'datos-p "unos datos"
                                      "Es el nombre que va justo despues de defparameter:
(defparameter NOMBRE (datos ...)).")
                       situacion)))
        t)
    ((or portabilidad:datos-ajenos portabilidad:json-mal-formado) (e)
      (format *error-output* "~&~%ERROR en el archivo de datos:~%~a~%" e)
      nil)
    (error (e)
      (format *error-output* "~&~%ERROR en la descripcion:~%~a~%" e)
      nil)))
