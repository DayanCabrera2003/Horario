;;;; Socios de un club: booleanos escritos como los escribe una persona.
;;;; Ejercita: :tipo booleano fijo y de entrada con los datos escritos "Sí",
;;;; "NO", "sí", " no " o "SI" en vez de "si" y "no"; un booleano en un SI,
;;;; comparado con T, contado con :donde y negado en una marca. Los datos se
;;;; normalizan al cargar, asi que las tres arquitecturas tienen que dar lo
;;;; mismo que el evaluador. ./demostrar-robustez.sh teclea ademas "SÍ" y
;;;; "Sí" en el libro y en la pagina para ver que se leen como "si".
(in-package #:situacion.casos)

(defsituacion caso-socios (:etiqueta "Socios del club")
  (coleccion socios
    (:etiqueta "Socios")
    (:clave nombre)
    (:orden nombre)
    (campo nombre    :rol fijo :etiqueta "Nombre")
    (campo becado    :rol fijo :tipo booleano :etiqueta "Becado")
    (campo pertenece :rol entrada :tipo booleano :etiqueta "Pertenece")
    (campo cuota     :rol derivado :tipo entero :etiqueta "Cuota"
           (si (de fila pertenece) (si (de fila becado) 5 10) 0))
    (campo activo    :rol derivado :tipo booleano :etiqueta "Activo"
           (= (de fila pertenece) t)))

  (coleccion resumen
    (:una-sola-fila)
    (:etiqueta "Resumen")
    (campo miembros :rol derivado :tipo entero :etiqueta "Miembros"
           (cuantas socios :donde (= pertenece t)))
    (campo recaudado :rol derivado :tipo entero :etiqueta "Recaudado"
           (suma cuota de socios)))

  (marca becado-sin-pertenecer
    :en socios
    :cuando (y (de fila becado) (no (de fila pertenece)))
    :sobre (pertenece)
    :severidad advertencia
    :explica "Becado que no pertenece al club")

  (vista lista :de socios :entrada t :etiqueta "Socios")
  (vista res :de resumen :etiqueta "Resumen"))

(defparameter datos-de-socios
  (datos (list "socios"
               (fila "nombre" "Ana" "becado" "Sí" "pertenece" "No")
               (fila "nombre" "Beto" "becado" "NO" "pertenece" "SI")
               (fila "nombre" "Carla" "becado" "sí" "pertenece" " no ")
               (fila "nombre" "Dani" "becado" nil "pertenece" "Sí")
               (fila "nombre" "Eva" "becado" "si" "pertenece" "si"))
         (list "resumen" (fila))))

(registrar-caso "caso-socios" caso-socios datos-de-socios)
