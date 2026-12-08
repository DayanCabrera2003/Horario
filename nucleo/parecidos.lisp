;;;; Nombres parecidos.
;;;;
;;;; Una sola responsabilidad: dado un nombre mal escrito y los que si
;;;; existen, decir cual se quiso escribir, si alguno se le parece lo
;;;; bastante. Lo usan los mensajes de error del lenguaje, del analisis y de
;;;; la carga de datos: "la coleccion profesores no tiene un campo nombr"
;;;; ayuda mas si termina en "quisiste decir nombre?".
;;;;
;;;; Esta en el nucleo porque esas tres capas dependen de el y de nada
;;;; comun mas. No sabe nada del dominio: compara textos.

(in-package #:situacion.nucleo)

(defun texto-comparable (nombre)
  "NOMBRE (simbolo o cadena) en minusculas, para comparar sin mayusculas."
  (string-downcase (if (symbolp nombre) (symbol-name nombre) (princ-to-string nombre))))

(defun distancia-de-edicion (a b)
  "Cuantas letras hay que poner, quitar o cambiar para pasar de A a B
   (distancia de Levenshtein). A y B son cadenas."
  (let* ((n (length b))
         (anterior (make-array (1+ n)))
         (actual (make-array (1+ n))))
    (dotimes (j (1+ n)) (setf (aref anterior j) j))
    (dotimes (i (length a) (aref anterior n))
      (setf (aref actual 0) (1+ i))
      (dotimes (j n)
        (setf (aref actual (1+ j))
              (min (1+ (aref anterior (1+ j)))
                   (1+ (aref actual j))
                   (+ (aref anterior j)
                      (if (char= (char a i) (char b j)) 0 1)))))
      (rotatef anterior actual))))

(defun nombre-parecido (escrito candidatos)
  "El elemento de CANDIDATOS que mas se parece a ESCRITO, o NIL si ninguno
   se le parece lo bastante para sugerirlo.

   Lo bastante: que difiera en a lo sumo un tercio de sus letras (al menos
   una), o que uno empiece por el otro y el mas corto tenga tres letras o
   mas (AGRUPADA por AGRUPADA-POR). Un candidato identico no se sugiere:
   si estuviera bien escrito no habria error."
  (let ((e (texto-comparable escrito))
        (mejor nil)
        (mejor-distancia nil))
    (dolist (c candidatos mejor)
      (let* ((t-c (texto-comparable c))
             (d (distancia-de-edicion e t-c))
             (prefijo (and (>= (min (length e) (length t-c)) 3)
                           (or (eql 0 (search e t-c)) (eql 0 (search t-c e))))))
        (when (and (plusp d)
                   (or prefijo (<= d (max 1 (floor (length t-c) 3))))
                   (or (null mejor-distancia) (< d mejor-distancia)))
          (setf mejor c mejor-distancia d))))))
