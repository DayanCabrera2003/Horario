;;;; Leccion 3: marcas y parametros.

(in-package #:situacion.casos)

(defsituacion carga (:etiqueta "Carga docente del departamento")

  ;; Un parametro es un valor suelto. Con :rol entrada se puede cambiar en
  ;; el documento y todo lo que lo usa se recalcula.
  (parametro tope :tipo entero :valor 18 :rol entrada :etiqueta "Tope de horas")

  (coleccion profesores
    (:etiqueta "Profesores")
    (:clave nombre)
    (campo nombre    :rol fijo :etiqueta "Profesor")
    (campo categoria :rol fijo :etiqueta "Categoria")
    (campo clases    :rol entrada :tipo entero :etiqueta "Horas de clase")
    (campo tutorias  :rol entrada :tipo entero :etiqueta "Horas de tutoria")
    (campo total     :rol derivado :tipo entero :etiqueta "Total"
           (+ (de fila clases) (de fila tutorias))))

  ;; Una marca dice QUE significa un estado. El color lo pone cada salida.
  (marca pasa-del-tope
    :cuando    (> (de fila total) (parametro tope))
    :sobre     (nombre total)              ; que celdas se senalan
    :severidad problema                    ; informativa, advertencia o problema
    :leyenda   "El profesor pasa del tope de horas"
    :explica   (texto "Pasa del tope por " (- (de fila total) (parametro tope))
                      (plural (- (de fila total) (parametro tope)) " hora" " horas")))

  (marca sin-tutorias
    :cuando    (vacio? (de fila tutorias))
    :sobre     (tutorias)
    :severidad advertencia
    :explica   "Falta escribir las horas de tutoria")

  (vista lista :de profesores :entrada t :etiqueta "Profesores del departamento"))

(defparameter datos-de-carga
  (datos (list "profesores"
               (fila "nombre" "Rosa Perez" "categoria" "Titular"   "clases" 10 "tutorias" 4)
               (fila "nombre" "Julio Diaz" "categoria" "Auxiliar"  "clases" 14 "tutorias" 6)
               (fila "nombre" "Marta Gil"  "categoria" "Asistente" "clases" 8))))
