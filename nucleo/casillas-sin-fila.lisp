;;;; Las casillas de una rejilla de entrada que no tienen fila.
;;;;
;;;; Una sola responsabilidad: decir que casillas de una rejilla de entrada
;;;; no corresponden a ninguna fila de los datos, y escribir el aviso.
;;;;
;;;; En una rejilla de entrada cada casilla escribe en una fila: la que tiene
;;;; esa seccion, ese valor de fila y ese valor de columna. Si los datos no
;;;; traen esa fila, no hay donde escribir. Pasa sobre todo con ejes de
;;;; dominio escrito, que sacan todos sus valores aparezcan o no en los
;;;; datos. Hasta el 2026-12-08 esas casillas salian vacias sin decir nada:
;;;; en la pagina no se podian editar y en el libro lo escrito no llegaba a
;;;; la hoja de datos. El tutor creyo que la rejilla estaba rota.
;;;;
;;;; Esta en el nucleo, junto a los ejes, porque depende de los datos y no de
;;;; la arquitectura: el aviso es el mismo en los tres informes.

(in-package #:situacion.nucleo)

(defparameter +ejemplos-de-casillas-sin-fila+ 3
  "Cuantas casillas sin fila se nombran en el aviso, como ejemplo.")

(defun fila-en-la-casilla-p (entorno filas pares)
  "Cierto si alguna de FILAS tiene, para cada (CAMPO . VALOR) de PARES, ese
   valor en ese campo. Compara como los ejes, con IGUALES-P."
  (some (lambda (f)
          (every (lambda (par)
                   (iguales-p (valor-de-campo entorno f (car par)) (cdr par)))
                 pares))
        filas))

(defun casillas-sin-fila (entorno vista)
  "Las casillas de la vista cruzada VISTA que no tienen fila en los datos.
   Cada una es la lista de sus (CAMPO . VALOR): seccion, si la vista se
   parte, fila y columna, en ese orden."
  (let ((filas (filas-que-presenta entorno vista))
        (valores-de-filas (valores-de-eje entorno vista (eje-de-filas vista)))
        (valores-de-columnas (valores-de-eje entorno vista (eje-de-columnas vista)))
        (sin-fila '()))
    (dolist (seccion (secciones-de-vista entorno vista) (nreverse sin-fila))
      (dolist (vf valores-de-filas)
        (dolist (vc valores-de-columnas)
          (let ((pares (append (when (secciones vista)
                                 (list (cons (secciones vista) seccion)))
                               (list (cons (eje-de-filas vista) vf)
                                     (cons (eje-de-columnas vista) vc)))))
            (unless (fila-en-la-casilla-p entorno filas pares)
              (push pares sin-fila))))))))

(defun cruce-donde-se-escribe-p (situacion vista)
  "Cierto si VISTA es una rejilla de entrada cuya casilla es un campo de
   entrada: la unica en la que una casilla sin fila es una casilla perdida.
   Si la casilla no es de entrada la rejilla es de solo lectura entera, y
   eso lo avisa el analisis."
  (let ((coleccion (coleccion-llamada situacion (fuente vista))))
    (and (es-entrada vista) (cruzada-p vista) coleccion
         (let ((campo (campo-llamado coleccion (lo-que-se-muestra vista))))
           (and campo (eq (rol campo) :entrada))))))

(defun casilla-en-palabras (coleccion pares)
  "La casilla de PARES dicha con las etiquetas de sus campos:
   \"Alumno Ana, Asignatura Logica\"."
  (format nil "~{~a~^, ~}"
          (loop for (campo . valor) in pares
                for declarado = (campo-llamado coleccion campo)
                collect (format nil "~a ~a"
                                (if declarado (etiqueta declarado)
                                    (string-downcase (symbol-name campo)))
                                (como-texto valor)))))

(defun fila-que-falta (pares)
  "La fila que habria que anadir a los datos para la casilla de PARES,
   escrita como en un archivo de datos: (fila \"alumno\" \"Ana\" ...)."
  (format nil "(fila~{ ~s ~s~})"
          (loop for (campo . valor) in pares
                append (list (string-downcase (symbol-name campo)) valor))))

(defun aviso-casillas-sin-fila (entorno vista)
  "El texto que avisa de las casillas de la rejilla de entrada VISTA que no
   tienen fila en los datos, o NIL si no hay ninguna o VISTA no es una
   rejilla donde se escribe."
  (let ((situacion (situacion entorno)))
    (when (cruce-donde-se-escribe-p situacion vista)
      (let ((sin-fila (casillas-sin-fila entorno vista))
            (coleccion (coleccion-llamada situacion (fuente vista))))
        (when sin-fila
          (format nil "En la rejilla ~a hay ~d casilla~:p sin fila en los datos de ~(~a~),~@
                       y ahi no se puede escribir: en la pagina ~a sin poder editarse~@
                       y en el libro lo escrito no llega a ninguna fila.~@
                       Por ejemplo: ~{~a~^; ~}~:[~;; ...~].~@
                       Cada casilla escribe en la fila que tiene esos valores. Para poder~@
                       escribir en ella, anade esa fila a los datos, sin nada en ~a:~@
                       ~a"
                  (etiqueta vista) (length sin-fila) (nombre coleccion)
                  (if (rest sin-fila) "salen vacias" "sale vacia")
                  (mapcar (lambda (pares) (casilla-en-palabras coleccion pares))
                          (subseq sin-fila 0 (min (length sin-fila)
                                                  +ejemplos-de-casillas-sin-fila+)))
                  (> (length sin-fila) +ejemplos-de-casillas-sin-fila+)
                  (string-downcase (symbol-name (lo-que-se-muestra vista)))
                  (fila-que-falta (first sin-fila))))))))
