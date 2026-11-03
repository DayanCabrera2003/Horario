;;;; Leccion 1: una tabla con datos fijos.

(in-package #:situacion.casos)

(defsituacion carga (:etiqueta "Carga docente del departamento")

  ;; Una coleccion es una tabla. Cada fila es un profesor.
  (coleccion profesores
    (:etiqueta "Profesores")
    (:clave nombre)                      ; lo que identifica una fila
    (campo nombre    :rol fijo :etiqueta "Profesor")
    (campo categoria :rol fijo :etiqueta "Categoria"))

  ;; Una vista dice que se ensena y como.
  (vista lista :de profesores :etiqueta "Profesores del departamento"))

;; Los datos: una lista por coleccion, una FILA por renglon.
(defparameter datos-de-carga
  (datos (list "profesores"
               (fila "nombre" "Rosa Perez"   "categoria" "Titular")
               (fila "nombre" "Julio Diaz"   "categoria" "Auxiliar")
               (fila "nombre" "Marta Gil"    "categoria" "Asistente"))))
