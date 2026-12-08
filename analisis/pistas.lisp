;;;; Pistas para los mensajes del analisis.
;;;;
;;;; Una sola responsabilidad: escribir la parte de un mensaje que dice que
;;;; se quiso escribir cuando se nombra algo que no existe ("la coleccion
;;;; profesores no tiene un campo nombr. Quisiste decir nombre?"). El
;;;; parecido lo decide el nucleo (nucleo/parecidos.lisp); aqui solo se
;;;; redacta.

(in-package #:situacion.analisis)

(defun quisiste-decir (escrito candidatos)
  "Una linea \"Quisiste decir X?\" si alguno de CANDIDATOS se parece a
   ESCRITO, empezando con salto de linea para ir al final de un mensaje; si
   no, la cadena vacia. CANDIDATOS son nombres (simbolos)."
  (let ((parecido (nucleo:nombre-parecido escrito candidatos)))
    (if parecido
        (format nil "~%Quisiste decir ~(~a~)?" parecido)
        "")))

(defun nombres-de (nodos)
  "Los nombres de NODOS (colecciones, campos, vistas, marcas...)."
  (mapcar #'nucleo:nombre nodos))
