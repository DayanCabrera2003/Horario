;;;; Nombres repetidos en una situacion.
;;;;
;;;; Una sola responsabilidad: rechazar dos colecciones o dos vistas con el
;;;; mismo nombre. Las marcas no se miran: el lenguaje crea las de forma
;;;; invalida de fechas y horas con el nombre del campo, y dos colecciones
;;;; pueden tener un campo FECHA cada una.
;;;;
;;;; Hasta el 2026-12-08 se aceptaban sin decir nada. Con dos vistas
;;;; iguales, la segunda tapaba a la primera en todo lo que busca una vista
;;;; por su nombre, y que se viera una u otra dependia del orden en que
;;;; estaban escritas: el error tipico de copiar una vista para hacer otra y
;;;; olvidar cambiarle el nombre.

(in-package #:situacion.analisis)

(defun repetidos (nombres)
  "Los elementos de NOMBRES que aparecen mas de una vez, cada uno una vez,
   en el orden de su primera aparicion."
  (let ((vistos '()) (repetidos '()))
    (dolist (n nombres (nreverse repetidos))
      (if (member n vistos)
          (pushnew n repetidos)
          (push n vistos)))))

(defun comprobar-nombres-repetidos (situacion)
  "Anota un error por cada nombre de coleccion o de vista que SITUACION
   declara mas de una vez."
  (loop for (que nodos) in (list (list "colecciones" (nucleo:colecciones situacion))
                                 (list "vistas" (nucleo:vistas situacion)))
        do (dolist (nombre (repetidos (nombres-de nodos)))
             (anotar :error "Hay ~d ~a llamadas ~(~a~).~@
                             Cada una necesita su propio nombre: si copiaste una para hacer~@
                             otra, cambiale el nombre a la copia."
                     (count nombre (nombres-de nodos)) que nombre))))
