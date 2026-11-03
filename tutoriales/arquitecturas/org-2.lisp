;;;; Leccion 2: escribir los datos.
;;;;
;;;; La arquitectura no calcula nada por su cuenta: le pide los valores al
;;;; evaluador de referencia del nucleo. Asi lo que escribe significa
;;;; exactamente lo mismo que el Excel y la pagina, sin reimplementar el
;;;; lenguaje.

(defpackage #:mi-org
  (:use #:common-lisp)
  (:export #:org))

(in-package #:mi-org)

(defclass org (protocolo:arquitectura)
  ()
  (:documentation "Salida a un documento de Org-mode."))

(defmethod protocolo:materializar ((a org) situacion datos destino)
  (protocolo:con-informe (a)
    (dolist (r (protocolo:requerimientos situacion))
      (destructuring-bind (capacidad nodo detalle) r
        (protocolo:requerir a capacidad nodo :detalle detalle)))
    ;; El ENTORNO son los datos cargados en la situacion. Con el se le
    ;; pregunta al nucleo el valor de cualquier campo de cualquier fila.
    (let ((entorno (nucleo:hacer-entorno situacion datos)))
      (with-open-file (flujo destino :direction :output :if-exists :supersede)
        (format flujo "#+title: ~a~%~%" (nucleo:etiqueta situacion))
        ;; Una seccion de Org por coleccion, con su tabla.
        (dolist (coleccion (nucleo:colecciones situacion))
          (escribir-coleccion coleccion entorno flujo))))
    destino))

(defun escribir-coleccion (coleccion entorno flujo)
  "Una cabecera de Org y debajo la tabla de COLECCION."
  (let ((campos (nucleo:campos coleccion)))
    (format flujo "* ~a~%~%" (nucleo:etiqueta coleccion))
    ;; La fila de cabecera y la raya que Org pone debajo.
    (escribir-fila flujo (mapcar #'nucleo:etiqueta campos))
    (format flujo "|-~%")
    ;; Una fila de la tabla por cada fila de la coleccion.
    (dolist (fila (nucleo:filas-de entorno (nucleo:nombre coleccion)))
      (escribir-fila flujo
                     (loop for campo in campos
                           collect (celda (nucleo:valor-de-campo
                                           entorno fila (nucleo:nombre campo))))))
    (terpri flujo)))

(defun celda (valor)
  "Como se escribe un valor en una celda.

   Una relacion uno a muchos llega como lista de filas: se escribe cuantas
   son. Todo lo demas, con NUCLEO:COMO-TEXTO, que sabe escribir numeros,
   fechas y el vacio igual que las otras arquitecturas."
  (if (and (consp valor) (typep (first valor) 'nucleo:fila))
      (format nil "~d" (length valor))
      (nucleo:como-texto valor)))

(defun escribir-fila (flujo celdas)
  "Una fila de tabla de Org. Org alinea las columnas solo, con TAB."
  (format flujo "|~{ ~a |~}~%"
          ;; Una barra dentro de un valor romperia la tabla.
          (mapcar (lambda (c) (substitute #\/ #\| c)) celdas)))
