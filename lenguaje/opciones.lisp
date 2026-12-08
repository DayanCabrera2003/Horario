;;;; Lo que admite cada declaracion, y los errores al escribirlo mal.
;;;;
;;;; Una sola responsabilidad: rechazar, con un mensaje que diga donde esta y
;;;; que se quiso escribir, una opcion que no existe en la declaracion donde
;;;; esta (:rol en una vista), un valor que esa opcion no admite
;;;; (:rol entradas), una clausula que una coleccion no conoce
;;;; ((:etiquetas ...)) o una forma que una situacion no conoce
;;;; ((colecion ...)).
;;;;
;;;; Hasta el 2026-12-08 una opcion desconocida se ignoraba en silencio: un
;;;; usuario escribio :rol entrada en una vista, en vez de :entrada t, y la
;;;; vista salio de solo lectura sin una palabra. Lo mismo con :rol entradas
;;;; en un campo, que quedaba con un rol que ninguna arquitectura conoce.
;;;; Nada de lo que era valido deja de serlo: solo se rechaza lo que antes
;;;; se tiraba.

(in-package #:situacion.lenguaje)

(defvar *situacion-que-se-compila* nil
  "El nombre de la situacion que se esta compilando, para que un error diga
   en cual esta. Lo liga DEFSITUACION.")

(defun lugar-de-compilacion ()
  "Donde se esta compilando, para empezar un mensaje con el:
   \"En la situacion carga, la vista lista\". Sin situacion (al compilar una
   forma suelta, como hacen las pruebas), solo la segunda parte, con
   mayuscula."
  (let ((donde (or *donde-se-compila* "la descripcion")))
    (if *situacion-que-se-compila*
        (format nil "En la situacion ~(~a~), ~a" *situacion-que-se-compila* donde)
        (format nil "~:@(~a~)~a" (subseq donde 0 1) (subseq donde 1)))))

;;; ---------------------------------------------------------------------
;;; Lo que admite cada declaracion
;;; ---------------------------------------------------------------------

(defparameter +opciones-admitidas+
  '((campo :rol :tipo :etiqueta :dominio :al-violar :opcional :decimales)
    (vista :de :etiqueta :entrada :secciones :agrupada-por :donde :unica-salvo
           :filas :columnas :muestra)
    (marca :cuando :sobre :en :severidad :explica :leyenda :por-campo)
    (parametro :tipo :valor :rol :etiqueta))
  "Las opciones de cada declaracion, en el orden en que se suelen escribir.")

(defparameter +confusiones+
  '((vista :rol
     "En una vista no se escribe :rol. Para que se pueda escribir en ella se
pone :entrada t; :rol es de los campos (:rol entrada en cada campo que
escribe el usuario).")
    (campo :entrada
     "En un campo se escribe :rol entrada; :entrada t es de las vistas.")
    (campo :clave
     "La clave es de la coleccion, no de un campo: se escribe (:clave CAMPO ...)
dentro de la coleccion, antes de los campos.")
    (campo :orden
     "El orden es de la coleccion, no de un campo: se escribe (:orden CAMPO ...)
dentro de la coleccion, antes de los campos.")
    (campo :formula
     "La expresion de un campo derivado va suelta al final, sin palabra clave:
(campo total :rol derivado :tipo entero (+ (de fila a) (de fila b))).")
    (campo :valor
     "El valor de un campo no va en la descripcion: viene en los datos (fijo),
lo escribe el usuario (entrada) o se calcula (derivado, con su expresion
suelta al final).")
    (vista :en
     "En una vista la coleccion que se ensena se dice con :de, no con :en.")
    (vista :coleccion
     "En una vista la coleccion que se ensena se dice con :de.")
    (marca :de
     "En una marca la coleccion se dice con :en, no con :de.")
    (marca :coleccion
     "En una marca la coleccion se dice con :en."))
  "Opciones que se ponen en una declaracion porque existen en otra, con la
   explicacion de que se quiso escribir. Son las confusiones que se han visto
   o que el tutorial invita a cometer.")

(defparameter +valores-admitidos+
  '((campo :rol (fijo entrada derivado)
     "fijo (viene en los datos), entrada (lo escribe el usuario) y derivado
(se calcula con la expresion que va al final)")
    (campo :tipo (texto entero numero fecha hora booleano) nil)
    (campo :al-violar (advertir impedir)
     "advertir (se marca pero se acepta) e impedir (no se deja escribir)")
    (parametro :rol (fijo entrada)
     "fijo (no se cambia en el documento) y entrada (el usuario lo cambia)")
    (parametro :tipo (texto entero numero fecha hora booleano) nil))
  "Los valores que admiten las opciones que se escriben con una palabra
   suelta, con una explicacion de cada uno cuando ayuda.")

(defparameter +clausulas-de-coleccion+
  '(:etiqueta :clave :orden :crece :datos :una-fila-por :una-sola-fila)
  "Las clausulas entre parentesis que admite una coleccion, ademas de sus
   campos.")

(defparameter +formas-de-situacion+
  '(parametro coleccion marca vista)
  "Las formas que admite el cuerpo de DEFSITUACION.")

(defun nombre-de-declaracion (declaracion)
  "Como se nombra DECLARACION en plural: \"las vistas\", \"los campos\"."
  (ecase declaracion
    (campo "los campos") (vista "las vistas") (marca "las marcas")
    (parametro "los parametros")))

(defun regla-de (tabla declaracion clave)
  "La entrada de TABLA cuyas dos primeras posiciones son DECLARACION y
   CLAVE, o NIL."
  (find-if (lambda (r) (and (eq (first r) declaracion) (eq (second r) clave))) tabla))

(defun paquete-de-lo-escrito (forma)
  "El paquete del primer nombre propio de FORMA (ni palabra clave ni de
   Common Lisp), o el paquete en curso si no tiene ninguno. Es el paquete
   del archivo del usuario: con el en curso, sus nombres se escriben sin
   prefijo."
  (labels ((buscar (x)
             (cond ((and x (symbolp x) (not (keywordp x))
                         (symbol-package x)
                         (not (eq (symbol-package x) (find-package :common-lisp))))
                    (symbol-package x))
                   ((consp x) (or (buscar (car x)) (buscar (cdr x)))))))
    (or (buscar forma) *package*)))

(defun como-se-escribio (forma)
  "FORMA en texto, como la escribio el usuario: en minusculas y sin prefijo
   de paquete. El texto se hace al senalar el error, porque el mensaje se
   escribe despues, con otro paquete en curso."
  (let ((*print-case* :downcase)
        (*package* (paquete-de-lo-escrito forma)))
    (prin1-to-string forma)))

(defun valor-admitido-p (valor admitidos)
  "Cierto si VALOR, escrito como palabra suelta, es uno de ADMITIDOS. Se
   compara por nombre porque el usuario escribe en su propio paquete."
  (and (symbolp valor)
       (member (symbol-name valor) admitidos :key #'symbol-name :test #'string=)))

;;; ---------------------------------------------------------------------
;;; Los errores
;;; ---------------------------------------------------------------------

(defun error-de-opcion-desconocida (declaracion clave)
  "Falla diciendo que CLAVE no es una opcion de DECLARACION, que se quiso
   escribir y cuales hay."
  (let* ((admitidas (rest (assoc declaracion +opciones-admitidas+)))
         (confusion (third (regla-de +confusiones+ declaracion clave)))
         (parecida (unless confusion (nucleo:nombre-parecido clave admitidas))))
    (error "~a tiene ~(~s~), que no es una opcion de ~a.~%~
            ~@[~a~%~]~
            ~@[Quisiste decir ~(~s~)?~%~]~
            Las opciones de ~a son: ~(~{~s~^ ~}~)."
           (lugar-de-compilacion) clave (nombre-de-declaracion declaracion)
           confusion parecida
           (nombre-de-declaracion declaracion) admitidas)))

(defun error-de-valor-no-admitido (clave valor regla)
  "Falla diciendo que VALOR no es uno de los que admite CLAVE segun REGLA,
   una entrada de +VALORES-ADMITIDOS+."
  (destructuring-bind (declaracion clave* admitidos explicacion) regla
    (declare (ignore declaracion clave*))
    (error "~a tiene ~(~s~) ~a, y ~(~s~) no admite ese valor.~%~
            ~@[Quisiste decir ~(~a~)?~%~]~
            Los valores de ~(~s~) son: ~a."
           (lugar-de-compilacion) clave (como-se-escribio valor) clave
           (nucleo:nombre-parecido valor admitidos)
           clave (or explicacion (format nil "~(~{~a~^, ~}~)" admitidos)))))

(defun comprobar-opciones (declaracion opciones)
  "Falla si OPCIONES, los pares clave-valor de una DECLARACION (CAMPO,
   VISTA, MARCA o PARAMETRO), traen una clave que la declaracion no admite,
   o un valor que su opcion no admite. El mensaje dice donde, que se quiso
   escribir si es una confusion conocida o un nombre parecido, y que
   opciones o valores hay."
  (let ((admitidas (rest (assoc declaracion +opciones-admitidas+))))
    (loop for (clave valor) on opciones by #'cddr
          do (unless (member clave admitidas)
               (error-de-opcion-desconocida declaracion clave))
             (let ((regla (regla-de +valores-admitidos+ declaracion clave)))
               (when (and regla valor (not (valor-admitido-p valor (third regla))))
                 (error-de-valor-no-admitido clave valor regla))))))

(defun error-de-clausula-de-coleccion (forma coleccion)
  "Falla diciendo que FORMA no es una clausula ni un campo de COLECCION, con
   la clausula o la palabra CAMPO que se quiso escribir si se parece."
  (let* ((cabeza (if (consp forma) (first forma) forma))
         (parecida (and (symbolp cabeza)
                        (if (keywordp cabeza)
                            (nucleo:nombre-parecido cabeza +clausulas-de-coleccion+)
                            (nucleo:nombre-parecido cabeza '(campo))))))
    (error "En ~:[~*~;la situacion ~(~a~), ~]la coleccion ~(~a~) no se entiende ~a.~%~
            ~@[Quisiste decir ~a?~%~]~
            Dentro de una coleccion van campos, (campo NOMBRE :rol ...), y estas~@
            clausulas: ~(~{(~s ...)~^ ~}~)."
           *situacion-que-se-compila* *situacion-que-se-compila* coleccion
           (como-se-escribio forma)
           (and parecida
                (format nil "~(~:[~;:~]~a~)" (keywordp parecida) (symbol-name parecida)))
           +clausulas-de-coleccion+)))

(defun error-de-forma-de-situacion (forma situacion)
  "Falla diciendo que FORMA no es una de las que admite el cuerpo de la
   SITUACION, con la que se quiso escribir si se parece."
  (let* ((cabeza (if (consp forma) (first forma) forma))
         (parecida (and (symbolp cabeza)
                        (nucleo:nombre-parecido cabeza +formas-de-situacion+))))
    (error "En la situacion ~(~a~) no se entiende ~a.~%~
            ~@[Quisiste decir ~(~a~)?~%~]~
            Dentro de DEFSITUACION van, en cualquier orden: ~(~{(~a ...)~^ ~}~)."
           situacion
           (if (consp forma)
               (format nil "(~a ...)" (como-se-escribio cabeza))
               (como-se-escribio forma))
           parecida +formas-de-situacion+)))
