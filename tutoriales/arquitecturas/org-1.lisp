;;;; Leccion 1: el esqueleto de una arquitectura.
;;;;
;;;; Una arquitectura es una clase y unos metodos. Esta todavia no sabe
;;;; hacer nada: solo escribe el titulo. Sirve para ver el informe de
;;;; conformidad de una arquitectura que no declara ninguna capacidad.

(defpackage #:mi-org
  ;; Solo Common Lisp. El protocolo y el nucleo se usan con su prefijo
  ;; (protocolo:..., nucleo:...), para que se vea de donde viene cada cosa.
  (:use #:common-lisp)
  (:export #:org))

(in-package #:mi-org)

;;; La clase. Hereda de PROTOCOLO:ARQUITECTURA, la raiz, y de nada mas:
;;; todavia no declara que sepa hacer nada.
(defclass org (protocolo:arquitectura)
  ()
  (:documentation "Salida a un documento de Org-mode."))

;;; El punto de entrada. Recibe la situacion ya comprobada, los datos y
;;; donde escribir.
(defmethod protocolo:materializar ((a org) situacion datos destino)
  (declare (ignore datos))
  ;; CON-INFORME acumula el informe de conformidad mientras dura el cuerpo
  ;; y lo devuelve como segundo valor.
  (protocolo:con-informe (a)
    ;; Primero se pide todo lo que la descripcion necesita. Cada REQUERIR
    ;; anota en el informe si la arquitectura lo cumple o, si no, que hace
    ;; en su lugar (lo decide RESOLVER-CARENCIA, leccion 3).
    (dolist (r (protocolo:requerimientos situacion))
      (destructuring-bind (capacidad nodo detalle) r
        (protocolo:requerir a capacidad nodo :detalle detalle)))
    ;; Despues se escribe el documento.
    (with-open-file (flujo destino :direction :output :if-exists :supersede)
      (format flujo "#+title: ~a~%" (nucleo:etiqueta situacion)))
    destino))
