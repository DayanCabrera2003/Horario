;;;; La parte de Lisp de la prueba de portabilidad.
;;;;
;;;; ./demostrar-portabilidad.sh comprueba que los datos pasan de un
;;;; documento a otro: se genera, se edita el libro y la pagina, se les piden
;;;; los datos de vuelta y se regenera con ellos. Aqui estan los dos pasos que
;;;; hace Lisp:
;;;;
;;;;   PREPARAR-PORTABILIDAD    genera los artefactos de cada descripcion del
;;;;                            corpus y de cada caso, y escribe sus datos
;;;;                            originales en el formato neutral (<p>-datos.json).
;;;;   REGENERAR-PORTABILIDAD   genera de nuevo a partir de archivos de datos:
;;;;                            los que devolvieron el libro y la pagina, y el
;;;;                            esperado, para comparar lo que dice el
;;;;                            evaluador con cada uno.

(in-package #:situacion.demostracion)

(defun casos-de-portabilidad ()
  "Las descripciones del corpus y los casos de robustez, como (PREFIJO
   SITUACION DATOS)."
  (append
   (list (list "plan-del-grupo" situacion.corpus:plan-del-grupo situacion.corpus:datos-del-plan)
         (list "defensas-de-tesis" situacion.corpus:defensas-de-tesis
               situacion.corpus:datos-de-las-defensas)
         (list "horario-del-grupo" situacion.corpus:horario-del-grupo
               situacion.corpus:datos-del-horario)
         (list "departamento" situacion.corpus:departamento situacion.corpus:datos-del-departamento)
         (list "horario-saul" situacion.corpus:horario-saul situacion.corpus:datos-del-saul)
         (list "seder" situacion.corpus:seder situacion.corpus:datos-del-seder))
   (loop for caso in situacion.casos:*casos*
         collect (list (situacion.casos:caso-prefijo caso)
                       (situacion.casos:caso-situacion caso)
                       (situacion.casos:caso-datos caso)))))

(defun preparar-portabilidad (directorio)
  "Genera en DIRECTORIO los artefactos de cada caso de portabilidad en el
   que se puede escribir algo, con sus datos originales en el formato
   neutral. Escribe una linea \"Portabilidad: <prefijo>\" por cada uno, que
   es lo que lee el guion. Devuelve NIL si alguno no se pudo generar."
  (let ((+salida+ (uiop:ensure-directory-pathname directorio))
        (bien t))
    (dolist (caso (casos-de-portabilidad))
      (destructuring-bind (prefijo situacion datos) caso
        (when (protocolo:algo-que-devolver-p situacion)
          (handler-case
              (progn
                (generar situacion datos prefijo)
                (portabilidad:escribir-datos-neutrales
                 situacion datos (ruta (format nil "~a-datos.json" prefijo)))
                (format t "~&Portabilidad: ~a~%" prefijo))
            (error (e)
              (setf bien nil)
              (format t "~&FALLO AL GENERAR ~a: ~a~%" prefijo e))))))
    bien))

(defun regenerar-portabilidad (directorio encargos)
  "Genera en DIRECTORIO a partir de archivos de datos. ENCARGOS es una lista
   de (PREFIJO ARCHIVO NUEVO-PREFIJO): los datos de ARCHIVO, que tienen que
   ser de la descripcion de PREFIJO, generan los artefactos de NUEVO-PREFIJO.
   Devuelve NIL si alguno fallo."
  (let ((+salida+ (uiop:ensure-directory-pathname directorio))
        (bien t)
        (casos (casos-de-portabilidad)))
    (loop for (prefijo archivo nuevo) in encargos
          for caso = (find prefijo casos :key #'first :test #'string=)
          do (handler-case
                 (multiple-value-bind (datos con-parametros)
                     (portabilidad:leer-datos-neutrales (second caso) archivo)
                   (generar con-parametros datos nuevo)
                   (format t "~&Regenerado: ~a~%" nuevo))
               (error (e)
                 (setf bien nil)
                 (format t "~&FALLO AL REGENERAR ~a desde ~a: ~a~%" nuevo archivo e))))
    bien))
