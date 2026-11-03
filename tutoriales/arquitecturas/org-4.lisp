;;;; Leccion 4: las marcas.
;;;;
;;;; Una marca declara un significado y una severidad, nunca un color. Org
;;;; no tiene colores por celda, asi que escribe el estado en palabras, en
;;;; una columna. Es lo que hace tambien el texto plano.

(defpackage #:mi-org
  (:use #:common-lisp)
  (:export #:org))

(in-package #:mi-org)

;;; Una arquitectura no hereda de ARQUITECTURA directamente, sino de las
;;; CAPACIDADES que cumple. Cada una es una promesa: "esto lo hago tal cual".
;;; Estas cuatro las da hechas el evaluador del nucleo al generar, asi que
;;; se cumplen sin esfuerzo.
(defclass org (protocolo:con-busqueda-por-clave     ; traer un dato de otra tabla
               protocolo:con-orden-declarado        ; filas en el :orden declarado
               protocolo:con-conteo-de-distintos    ; cuantas-distintas
               protocolo:con-validacion-de-forma    ; fechas y horas bien escritas
               ;; Nuevo: la explicacion de cada marca se escribe tal cual.
               protocolo:con-marcado-textual)
  ()
  (:documentation "Salida a un documento de Org-mode."))

;;; Lo que NO se declara llega aqui. Para cada capacidad que falta hay que
;;; responder una de tres cosas, con una nota que lo explique:
;;;
;;;   :EMULA    no la tengo, pero la fabrico de otra forma;
;;;   :DEGRADA  hago una version mas pobre que sigue sirviendo;
;;;   :RECHAZA  no hay version honesta: fingirla seria mentir.
;;;
;;; La regla para elegir: se degrada si el resultado sigue sirviendo para lo
;;; mismo; se rechaza si pareceria correcto y no lo seria.
(defmethod protocolo:resolver-carencia ((a org) capacidad nodo)
  (declare (ignore nodo))
  (case capacidad
    (protocolo:con-derivacion-viva
     (values :degrada "los valores se calculan al generar; Org no los recalcula"))
    (protocolo:con-entrada
     (values :degrada "se escribe el valor actual; editarlo no cambia nada mas"))
    (protocolo:con-crecimiento
     (values :degrada "se escribe lo que hay; para anadir filas hay que regenerar"))
    (protocolo:con-dominio-de-entrada
     (values :degrada "los valores admitidos no se comprueban"))
    (protocolo:con-relacion-uno-a-muchos
     (values :degrada "se escribe cuantas filas relacionadas hay, no cuales"))
    ;; Nuevo: sin color, el estado va en palabras en su propia columna.
    (protocolo:con-marcado-visual
     (values :degrada "el estado se escribe en una columna, sin color"))
    (protocolo:con-navegacion
     (values :emula "cada vista es una cabecera de Org"))
    ;; Lo que todavia no se ha hecho se rechaza: el informe lo dice, y la
    ;; arquitectura no finge.
    (t (values :rechaza
               (format nil "org todavia no sabe hacer ~(~a~)" capacidad)))))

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
    (escribir-fila flujo (append (mapcar #'nucleo:etiqueta campos) (list "Estado")))
    (format flujo "|-~%")
    ;; Una fila de la tabla por cada fila de la coleccion.
    (dolist (fila (nucleo:filas-de entorno (nucleo:nombre coleccion)))
      (escribir-fila flujo
                     (append
                      (loop for campo in campos
                            collect (celda (nucleo:valor-de-campo
                                            entorno fila (nucleo:nombre campo))))
                      ;; El nucleo da el texto del estado ya hecho: la
                      ;; explicacion de cada marca que dispara en esta fila.
                      ;; Es el mismo texto que escriben el Excel y la pagina.
                      (list (nucleo:texto-de-estado entorno fila)))))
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
