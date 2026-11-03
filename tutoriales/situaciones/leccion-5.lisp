;;;; Leccion 5: varias formas de ver los mismos datos.

(in-package #:situacion.casos)

(defsituacion carga (:etiqueta "Carga docente del departamento")
  (parametro tope :tipo entero :valor 18 :rol entrada :etiqueta "Tope de horas")

  (coleccion profesores
    (:etiqueta "Profesores")
    (:clave nombre)
    (campo nombre    :rol fijo :etiqueta "Profesor")
    (campo categoria :rol fijo :etiqueta "Categoria")
    ;; Ahora las horas de clase no se escriben: se suman de la otra tabla.
    ;; Dentro de :donde, un nombre suelto (profesor) es un campo de la fila
    ;; de ASIGNACIONES que se esta mirando; (de fila nombre) es el de este
    ;; profesor.
    (campo clases    :rol derivado :tipo entero :etiqueta "Horas de clase"
           (suma horas de asignaciones :donde (= profesor (de fila nombre))))
    (campo grupos    :rol derivado :tipo entero :etiqueta "Grupos"
           (cuantas asignaciones :donde (= profesor (de fila nombre))))
    (campo tutorias  :rol entrada :tipo entero :etiqueta "Horas de tutoria")
    (campo total     :rol derivado :tipo entero :etiqueta "Total"
           (+ (de fila clases) (de fila tutorias))))

  (coleccion asignaciones
    (:etiqueta "Asignaciones")
    (:clave asignatura grupo)            ; clave compuesta: dos campos
    (:crece)                             ; se le pueden anadir filas
    (campo asignatura :rol fijo :etiqueta "Asignatura")
    (campo grupo      :rol fijo :etiqueta "Grupo")
    (campo horas      :rol fijo :tipo entero :etiqueta "Horas")
    ;; :dominio = desplegable con los valores admitidos.
    (campo profesor   :rol entrada :etiqueta "Profesor"
           :dominio (los nombre de profesores))
    ;; Buscar un dato en otra tabla: la fila de PROFESORES cuyo nombre es
    ;; el profesor de esta asignacion, y de ella, la categoria.
    (campo categoria  :rol derivado :etiqueta "Categoria del profesor"
           (el categoria de (la-fila-de profesores :donde (= nombre (de fila profesor)))
               :si-no "")))

  (marca pasa-del-tope
    :en        profesores
    :cuando    (> (de fila total) (parametro tope))
    :sobre     (nombre total)
    :severidad problema
    :leyenda   "El profesor pasa del tope de horas"
    :explica   (texto "Pasa del tope por " (- (de fila total) (parametro tope))
                      (plural (- (de fila total) (parametro tope)) " hora" " horas")))

  (marca sin-profesor
    :en        asignaciones
    :cuando    (vacio? (de fila profesor))
    :sobre     (asignatura grupo profesor)
    :severidad advertencia
    :explica   "Falta asignar profesor")

  (vista lista :de profesores :entrada t :etiqueta "Profesores")
  (vista reparto :de asignaciones :entrada t :etiqueta "Reparto de asignaturas")

  ;; La misma tabla, con una cabecera por profesor.
  (vista por-profesor :de asignaciones :etiqueta "Lo que da cada profesor"
                      :agrupada-por profesor)

  ;; La misma tabla como rejilla: asignaturas en las filas, grupos en las
  ;; columnas, y en cada casilla el profesor. Se puede escribir en ella.
  ;; Cada casilla es UNA fila de asignaciones: la clave (asignatura grupo)
  ;; son justo los dos ejes.
  (vista rejilla :de asignaciones :entrada t :etiqueta "Quien da que"
                 :filas    asignatura
                 :columnas (grupo :dominio (uno-de "C111" "C112"))
                 :muestra  profesor))

(defparameter datos-de-carga
  (datos (list "profesores"
               (fila "nombre" "Rosa Perez" "categoria" "Titular"   "tutorias" 4)
               (fila "nombre" "Julio Diaz" "categoria" "Auxiliar"  "tutorias" 6)
               (fila "nombre" "Marta Gil"  "categoria" "Asistente"))
         (list "asignaciones"
               (fila "asignatura" "Algebra"   "grupo" "C111" "horas" 6 "profesor" "Rosa Perez")
               (fila "asignatura" "Algebra"   "grupo" "C112" "horas" 6 "profesor" "Julio Diaz")
               (fila "asignatura" "Analisis"  "grupo" "C111" "horas" 8 "profesor" "Julio Diaz")
               (fila "asignatura" "Analisis"  "grupo" "C112" "horas" 8 "profesor" "Marta Gil")
               (fila "asignatura" "Logica"    "grupo" "C111" "horas" 4))))
