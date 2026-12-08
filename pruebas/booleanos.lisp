;;;; Pruebas de como se escriben los booleanos en los datos.
;;;;
;;;; Un booleano del lenguaje es la cadena "si" o la cadena "no". Quien
;;;; escribe los datos a mano pone con toda naturalidad "No", "Sí" o "SI", y
;;;; hasta ahora eso caia fuera del dominio implicito (uno-de "si" "no") y la
;;;; pagina decia "no esta en la lista" sin mas explicacion. Estas pruebas
;;;; fijan que:
;;;;
;;;;   - las variantes de mayusculas y tilde se convierten en "si" y "no" al
;;;;     cargar los datos, de modo que el evaluador y las tres arquitecturas
;;;;     ven exactamente lo mismo que con los valores canonicos;
;;;;   - un valor que no es ninguna variante admitida es un error al generar,
;;;;     que dice coleccion, fila, campo, valor recibido y valores admitidos;
;;;;   - la pagina normaliza igual lo que el usuario teclea;
;;;;   - el libro lee como "si" un "SI" o un "Sí" tecleados en la celda.
;;;;
;;;; Que todo eso de el valor correcto en un navegador y en LibreOffice lo
;;;; comprueba ./demostrar-robustez.sh con el caso de los socios.

(in-package #:situacion.pruebas)

(situacion.lenguaje:defsituacion booleanos-escritos (:etiqueta "Booleanos escritos")
  (coleccion socios
    (:etiqueta "Socios")
    (:clave nombre)
    (campo nombre :rol fijo :etiqueta "Nombre")
    (campo becado :rol fijo :tipo booleano :etiqueta "Becado")
    (campo pertenece :rol entrada :tipo booleano :etiqueta "Pertenece")
    (campo cuota :rol derivado :tipo entero :etiqueta "Cuota"
           (si (de fila pertenece) (si (de fila becado) 5 10) 0))
    (campo activo :rol derivado :tipo booleano :etiqueta "Activo"
           (= (de fila pertenece) t)))
  (marca becado-sin-pertenecer
    :en socios
    :cuando (y (de fila becado) (no (de fila pertenece)))
    :sobre (pertenece)
    :severidad advertencia
    :explica "Becado que no pertenece")
  (vista v :de socios :entrada t :etiqueta "Socios"))

(defun situacion-de-booleanos ()
  (situacion.lenguaje:situacion-llamada "BOOLEANOS-ESCRITOS"))

(defun datos-de-socios (filas)
  "FILAS, cada una (NOMBRE BECADO PERTENECE), como datos de SOCIOS."
  (list (cons (nucleo:nombrar "socios")
              (loop for (nombre becado pertenece) in filas
                    collect (list (cons (nucleo:nombrar "nombre") nombre)
                                  (cons (nucleo:nombrar "becado") becado)
                                  (cons (nucleo:nombrar "pertenece") pertenece))))))

(defparameter *socios-con-variantes*
  '(("Ana" "Sí" "No") ("Beto" "NO" "SI") ("Carla" "sí" " no ") ("Dani" "No" "SÍ")
    ("Eva" "si" "no") ("Fede" nil "Si")))

(defparameter *socios-canonicos*
  '(("Ana" "si" "no") ("Beto" "no" "si") ("Carla" "si" "no") ("Dani" "no" "si")
    ("Eva" "si" "no") ("Fede" nil "si")))

(definir-prueba booleanos-variantes-admitidas
    "Booleanos: si y no con cualquier mayuscula y con o sin tilde son si y no"
  (dolist (par '(("si" . "si") ("Si" . "si") ("SI" . "si") ("sí" . "si") ("Sí" . "si")
                 ("SÍ" . "si") ("sI" . "si") (" Sí " . "si")
                 ("no" . "no") ("No" . "no") ("NO" . "no") ("nO" . "no") ("no " . "no")
                 ("nó" . "no")))
    (comprobar (equal (nucleo:booleano-canonico (car par)) (cdr par))
               "~s tendria que leerse como ~s, no como ~s"
               (car par) (cdr par) (nucleo:booleano-canonico (car par))))
  ;; La i con tilde escrita como i mas el acento suelto (forma descompuesta).
  (comprobar (equal (nucleo:booleano-canonico
                     (coerce (list #\S #\i (code-char #x301)) 'string))
                    "si")
             "la tilde descompuesta tambien es un si")
  (comprobar (equal (nucleo:booleano-canonico t) "si") "T es si, como siempre")
  (dolist (otro '("quizas" "s" "n" "sii" "sì" "true" "false" "verdadero" "1" ""))
    (comprobar (null (nucleo:booleano-canonico otro))
               "~s no es una manera admitida de escribir un booleano" otro)))

(definir-prueba booleanos-se-normalizan-al-cargar
    "Booleanos: los datos con No, Sí, SI llegan al evaluador como no y si"
  (let* ((entorno (nucleo:hacer-entorno (situacion-de-booleanos)
                                        (datos-de-socios *socios-con-variantes*)))
         (filas (nucleo:filas-de entorno (nucleo:nombrar "socios"))))
    (loop for fila in filas
          for (nombre becado pertenece) in *socios-canonicos*
          do (comprobar (equal (gethash (nucleo:nombrar "becado") (nucleo:valores fila)) becado)
                        "~a: becado tendria que ser ~s y es ~s" nombre becado
                        (gethash (nucleo:nombrar "becado") (nucleo:valores fila)))
             (comprobar (equal (gethash (nucleo:nombrar "pertenece") (nucleo:valores fila))
                               pertenece)
                        "~a: pertenece tendria que ser ~s y es ~s" nombre pertenece
                        (gethash (nucleo:nombrar "pertenece") (nucleo:valores fila))))))

(definir-prueba booleanos-variantes-dan-lo-mismo-en-todas-partes
    "Booleanos: con No y Sí el evaluador y las tres arquitecturas dan lo mismo que con no y si"
  (let ((s (situacion-de-booleanos))
        (variantes (datos-de-socios *socios-con-variantes*))
        (canonicos (datos-de-socios *socios-canonicos*)))
    (comprobar (equal (nucleo:evaluar-situacion s variantes)
                      (nucleo:evaluar-situacion s canonicos))
               "el evaluador da otra cosa con las variantes")
    (dolist (par (arquitecturas-disponibles))
      (comprobar (string= (materializar-en-cadena (cdr par) s variantes)
                          (materializar-en-cadena (cdr par) s canonicos))
                 "~a materializa otra cosa con las variantes" (car par)))))

(defun mensaje-al-cargar (situacion datos)
  "El mensaje del error del nucleo al cargar DATOS, o NIL si no falla."
  (handler-case (progn (nucleo:hacer-entorno situacion datos) nil)
    (nucleo:error-de-evaluacion (e) (princ-to-string e))))

(definir-prueba booleanos-valor-invalido-es-un-error-claro
    "Booleanos: un valor que no es si ni no falla al generar diciendo donde y que se admite"
  (let ((mensaje (mensaje-al-cargar (situacion-de-booleanos)
                                    (datos-de-socios '(("Ana" "si" "no")
                                                       ("Beto" "no" "quizas"))))))
    (comprobar mensaje "un booleano \"quizas\" tendria que ser un error al cargar")
    (when mensaje
      (dolist (trozo '("socios" "Beto" "pertenece" "\"quizas\"" "\"si\"" "\"no\""))
        (comprobar (search trozo mensaje)
                   "el mensaje tiene que nombrar ~a: ~a" trozo mensaje))
      (comprobar (not (search "Ana" mensaje))
                 "el mensaje tiene que senalar la fila mala, no otra: ~a" mensaje)))
  ;; Tambien en un campo fijo, y tambien con un valor que no es cadena.
  (comprobar (mensaje-al-cargar (situacion-de-booleanos)
                                (datos-de-socios '(("Ana" 1 "si"))))
             "un 1 en un booleano fijo tendria que ser un error al cargar")
  ;; Y se ve igual al materializar en cualquier arquitectura.
  (dolist (par (arquitecturas-disponibles))
    (comprobar (handler-case
                   (progn (materializar-en-cadena (cdr par) (situacion-de-booleanos)
                                                  (datos-de-socios '(("Ana" "talvez" "si"))))
                          nil)
                 (nucleo:error-de-evaluacion () t))
               "~a tendria que negarse a generar con un booleano mal escrito" (car par))))

(definir-prueba booleanos-la-pagina-normaliza-lo-tecleado
    "Booleanos: la pagina convierte Sí o NO tecleados en si y no"
  (let ((html (materializar-en-cadena (situacion.web:hacer-web) (situacion-de-booleanos)
                                      (datos-de-socios *socios-canonicos*))))
    (comprobar (search "function NORMBOOL(" html) "la pagina no sabe normalizar un booleano")
    (comprobar (search "NORMBOOL(v)" html)
               "la pagina no normaliza lo que se teclea en una casilla booleana")))

(definir-prueba booleanos-el-libro-lee-lo-tecleado
    "Booleanos: en el libro, un SI o un Sí tecleados cuentan como si en un SI, al comparar con T y al contar"
  (let* ((plano (plano-de (situacion-de-booleanos) (datos-de-socios *socios-canonicos*)))
         (formulas (formulas-de-la-hoja (hoja-de-coleccion plano "socios"))))
    ;; La cuota es un SI sobre pertenece, y activo compara pertenece con T:
    ;; las dos tienen que pasar por la lectura tolerante, no por EXACT a secas.
    (comprobar (search "LOWER(TRIM(" formulas)
               "las formulas tienen que leer el booleano sin mayusculas ni espacios: ~a"
               formulas)
    (comprobar (search (format nil "\"s~a\"" (code-char #xED)) formulas)
               "las formulas tienen que aceptar tambien el si con tilde: ~a" formulas)
    (comprobar (not (search "EXACT($C4,\"si\")" formulas))
               "comparar con T no puede ser un EXACT contra \"si\": ~a" formulas)))
