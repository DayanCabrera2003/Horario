;;;; Evaluar una descripcion sobre filas de ejemplo.
;;;;
;;;; Una sola responsabilidad: compilar la descripcion que escribio la
;;;; entrevista, darle unas filas inventadas y devolver lo que calcula el
;;;; evaluador de referencia del nucleo: el valor de cada dato en cada fila y
;;;; los avisos que saltan. Es lo que se le ensena al usuario para que
;;;; confirme un calculo o un aviso con un ejemplo ("para Ana saldria 14, ¿es
;;;; asi?") en vez de leerle la formula.
;;;;
;;;; Se usa el evaluador del nucleo, y no uno escrito aparte en Python, para
;;;; que lo que ve el usuario sea exactamente lo que va a calcular la hoja.
;;;;
;;;; Los datos llegan en un archivo con una sola forma de Lisp, escrita por
;;;; filas_de_ejemplo.py:
;;;;
;;;;   (("lista" (("campo" . valor) ...) ...) ...)
;;;;
;;;; Se lee con *READ-EVAL* apagado. Solo se aceptan cadenas y numeros.
;;;; La respuesta es una linea de JSON:
;;;;
;;;;   {"etapa":"ok","listas":[{"lista":"x","filas":[{"valores":{...},
;;;;    "avisos":["aviso-1"]}]}]}
;;;;
;;;; o, si algo falla, {"etapa":"compilacion"|"datos"|"evaluacion",
;;;; "mensajes":[...]} como el validador.

(in-package #:nlbench)

(defun json-valor (v)
  "V como valor de JSON: numeros, cadenas, null; una relacion, su largo."
  (cond ((null v) "null")
        ((integerp v) (format nil "~d" v))
        ((rationalp v) (format nil "~,6f" (float v 1d0)))
        ((floatp v) (format nil "~,6f" v))
        ((stringp v) (json-texto v))
        ((listp v) (format nil "~d" (length v)))
        ((eq v t) "\"si\"")
        (t (json-texto (string-downcase (princ-to-string v))))))

(defun nombre-json (simbolo)
  (json-texto (string-downcase (symbol-name simbolo))))

(defun dato-valido-p (x)
  (or (stringp x) (realp x) (null x)))

(defun leer-datos (ruta)
  "Los datos del archivo RUTA, ya con los nombres convertidos a simbolos del
   lenguaje, o un error si traen algo que no sea cadena o numero."
  (let* ((forma (let ((*package* (find-package '#:situacion.casos))
                      (*read-eval* nil))
                  (with-open-file (s ruta :external-format :utf-8)
                    (read s))))
         (res '()))
    (dolist (coleccion forma (nreverse res))
      (destructuring-bind (nombre &rest filas) coleccion
        (unless (stringp nombre) (error "Nombre de lista no valido: ~s" nombre))
        (push (cons (nucleo:nombrar nombre)
                    (loop for fila in filas
                          collect (loop for (campo . valor) in fila
                                        unless (and (stringp campo) (dato-valido-p valor))
                                          do (error "Dato no valido: ~s = ~s" campo valor)
                                        collect (cons (nucleo:nombrar campo) valor))))
              res)))))

(defun texto-evaluado (evaluado)
  "La respuesta en JSON para la lista que devuelve NUCLEO:EVALUAR-SITUACION.
   Se arma entera antes de escribirla: un error a medias no deja una linea
   rota."
  (format nil "{\"etapa\":\"ok\",\"listas\":[~{~a~^,~}]}"
          (loop for (coleccion . filas) in evaluado
                collect (format nil "{\"lista\":~a,\"filas\":[~{~a~^,~}]}"
                                (nombre-json coleccion)
                                (loop for (valores . marcas) in filas
                                      collect (format nil "{\"valores\":{~{~a~^,~}},\"avisos\":[~{~a~^,~}]}"
                                                      (loop for (campo . valor) in valores
                                                            collect (format nil "~a:~a" (nombre-json campo)
                                                                            (json-valor valor)))
                                                      (mapcar #'nombre-json marcas)))))))

(defun evaluar-ejemplos (ruta ruta-datos)
  "Compila la descripcion de RUTA, la evalua con los datos de RUTA-DATOS y
   escribe el resultado."
  (let* ((formas (handler-case (leer-formas (uiop:read-file-string ruta))
                   (error (e) (return-from evaluar-ejemplos
                                (responder "lectura" :mensajes (list (mensaje e)))))))
         (forma (find-if #'defsituacion-p formas))
         (nombre (intern "NLBENCH-CANDIDATO" '#:situacion.casos)))
    (unless (and forma (consp (cdr forma)) (symbolp (second forma)))
      (return-from evaluar-ejemplos
        (responder "forma" :mensajes (list "No hay una forma (defsituacion NOMBRE ...)."))))
    (handler-case
        (handler-bind ((warning #'muffle-warning))
          (eval (list* (first forma) nombre (cddr forma))))
      (error (e) (return-from evaluar-ejemplos
                   (responder "compilacion" :mensajes (list (mensaje e))))))
    (let ((datos (handler-case (leer-datos ruta-datos)
                   (error (e) (return-from evaluar-ejemplos
                                (responder "datos" :mensajes (list (mensaje e))))))))
      (let ((texto (handler-case (texto-evaluado (nucleo:evaluar-situacion (symbol-value nombre) datos))
                     (error (e) (return-from evaluar-ejemplos
                                  (responder "evaluacion" :mensajes (list (mensaje e))))))))
        (write-line texto)
        (finish-output)))))
