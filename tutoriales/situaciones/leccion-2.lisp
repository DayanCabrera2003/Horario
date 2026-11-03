;;;; Leccion 2: lo que escribe el usuario y lo que se calcula solo.

(in-package #:situacion.casos)

(defsituacion carga (:etiqueta "Carga docente del departamento")
  (coleccion profesores
    (:etiqueta "Profesores")
    (:clave nombre)
    (campo nombre    :rol fijo :etiqueta "Profesor")
    (campo categoria :rol fijo :etiqueta "Categoria")
    ;; :rol entrada = casilla editable en el Excel y en la pagina.
    (campo clases    :rol entrada :tipo entero :etiqueta "Horas de clase")
    (campo tutorias  :rol entrada :tipo entero :etiqueta "Horas de tutoria")
    ;; :rol derivado = se calcula con la expresion del final.
    ;; (de fila X) lee el campo X de la misma fila.
    (campo total     :rol derivado :tipo entero :etiqueta "Total"
           (+ (de fila clases) (de fila tutorias))))

  ;; :entrada t = en esta vista se puede escribir.
  (vista lista :de profesores :entrada t :etiqueta "Profesores del departamento"))

(defparameter datos-de-carga
  (datos (list "profesores"
               (fila "nombre" "Rosa Perez" "categoria" "Titular"   "clases" 10 "tutorias" 4)
               (fila "nombre" "Julio Diaz" "categoria" "Auxiliar"  "clases" 14 "tutorias" 6)
               (fila "nombre" "Marta Gil"  "categoria" "Asistente" "clases" 8))))
