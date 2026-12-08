;;;; Dos vistas de lista sobre la misma coleccion, y solo una de entrada.
;;;;
;;;; La hoja de calculo deja escribir solo en la hoja de datos de la
;;;; coleccion (la de su vista de entrada); la otra vista sale como hoja
;;;; derivada de solo lectura. La pagina dibujaba las dos tablas con
;;;; controles, como si las dos fueran de entrada. La coleccion crece y la
;;;; vista de consulta va agrupada, para que se vea tambien que el boton de
;;;; anadir fila solo esta en la tabla de datos.

(in-package #:situacion.casos)

(defsituacion caso-dos-vistas (:etiqueta "Profesores por colectivo")
  (coleccion profesores
    (:etiqueta "Profesores")
    (:clave nombre)
    (:crece)
    (campo nombre    :rol fijo    :etiqueta "Profesor")
    (campo colectivo :rol entrada :etiqueta "Colectivo"
           :dominio (uno-de "Estadistica" "Numerica")))
  (vista consulta :de profesores :etiqueta "Profesores (consulta)"
         :agrupada-por colectivo)
  (vista editar   :de profesores :entrada t :etiqueta "Profesores (editar)"))

(defparameter datos-de-dos-vistas
  (datos (list "profesores"
               (fila "nombre" "Rosa" "colectivo" "Numerica")
               (fila "nombre" "Pedro" "colectivo" "Estadistica"))))

(registrar-caso "caso-dos-vistas" caso-dos-vistas datos-de-dos-vistas)
