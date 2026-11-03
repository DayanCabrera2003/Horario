;;;; El banco de pruebas de los tutoriales de arquitectura.
;;;;
;;;; No es parte de la arquitectura: es lo que la ejecuta. Busca la clase
;;;; ORG en el paquete MI-ORG, la materializa con una o con todas las
;;;; descripciones del corpus y escribe el informe de conformidad.

(defpackage #:banco
  (:use #:common-lisp)
  (:export #:probar))

(in-package #:banco)

(defparameter +corpus+
  '(("plan-del-grupo"    "PLAN-DEL-GRUPO"    "DATOS-DEL-PLAN")
    ("defensas-de-tesis" "DEFENSAS-DE-TESIS" "DATOS-DE-LAS-DEFENSAS")
    ("horario-del-grupo" "HORARIO-DEL-GRUPO" "DATOS-DEL-HORARIO")
    ("departamento"      "DEPARTAMENTO"      "DATOS-DEL-DEPARTAMENTO")
    ("horario-saul"      "HORARIO-SAUL"      "DATOS-DEL-SAUL")
    ("seder"             "SEDER"             "DATOS-DEL-SEDER"))
  "Las seis descripciones del corpus: (PREFIJO SITUACION DATOS).")

(defun simbolo (nombre paquete)
  (symbol-value (find-symbol nombre paquete)))

(defun todas-las-descripciones ()
  "Las seis del corpus y los casos de robustez, como (PREFIJO SITUACION DATOS)."
  (append
   (loop for (prefijo s d) in +corpus+
         collect (list prefijo (simbolo s '#:situacion.corpus)
                       (simbolo d '#:situacion.corpus)))
   (loop for caso in (simbolo "*CASOS*" '#:situacion.casos)
         collect (list (first caso) (second caso) (third caso)))))

(defun arquitectura ()
  (make-instance (find-symbol "ORG" '#:mi-org)))

(defun una (prefijo situacion datos salida &key (informe t))
  "Materializa una descripcion. Devuelve el informe, o NIL si fallo."
  (let ((destino (merge-pathnames (format nil "~a.org" prefijo) salida)))
    (handler-case
        (multiple-value-bind (d inf)
            (protocolo:materializar (arquitectura) situacion datos destino)
          (declare (ignore d))
          (when informe
            (format t "~&Escrito ~a~%~%" destino)
            (protocolo:escribir-informe inf))
          inf)
      (error (e)
        (format t "~&FALLO ~a: ~a~%" prefijo e)
        nil))))

(defun probar (que salida)
  (if (string-equal que "todas")
      (let ((fallos 0))
        (dolist (d (todas-las-descripciones))
          (destructuring-bind (prefijo s datos) d
            (let ((inf (una prefijo s datos salida :informe nil)))
              (if inf
                  (let ((r (protocolo:resumen-de-informe inf)))
                    (format t "~&  ok    ~22a ~2d cumple, ~2d emula, ~2d degrada, ~2d rechaza~%"
                            prefijo
                            (cdr (assoc :cumple r)) (cdr (assoc :emula r))
                            (cdr (assoc :degrada r)) (cdr (assoc :rechaza r))))
                  (incf fallos)))))
        (format t "~&~%~d descripciones, ~d fallos~%"
                (length (todas-las-descripciones)) fallos))
      (let ((d (or (find que (todas-las-descripciones) :key #'first :test #'string-equal)
                   (error "No hay ninguna descripcion llamada ~a" que))))
        (apply #'una (append d (list salida))))))
