;;;; El evaluador de referencia.
;;;;
;;;; Dada una situacion y unos datos, calcula los valores derivados y dice
;;;; que marcas disparan.
;;;;
;;;; POR QUE ESTA PIEZA ES MAS IMPORTANTE DE LO QUE PARECE
;;;;
;;;; Su justificacion inmediata es mecanica: una arquitectura con derivaciones
;;;; congeladas -un documento impreso, una pagina estatica- necesita que
;;;; alguien evalue las expresiones antes de escribirlas, y ese alguien no
;;;; puede ser un backend, porque entonces cada uno tendria su propia
;;;; semantica.
;;;;
;;;; Pero trae otras tres cosas:
;;;;
;;;;   1. Es la definicion de que significa el lenguaje. La semantica deja de
;;;;      ser "lo que haga la hoja de calculo" y pasa a estar escrita en un
;;;;      sitio. Toda arquitectura tiene que coincidir con el, y eso es
;;;;      comprobable.
;;;;
;;;;   2. Es un oraculo que no depende de ningun destino. Se puede probar una
;;;;      busqueda por clave, un cuantificador o un conteo de distintos sin
;;;;      generar ningun archivo y sin tener ningun backend escrito. Eso
;;;;      permite desarrollar y probar el algebra de expresion entera antes
;;;;      de que exista la primera arquitectura, que es exactamente lo
;;;;      contrario de lo que hicieron las tres tesis anteriores.
;;;;
;;;;   3. Cierra el lazo de la verificacion desde el primer dia: el evaluador
;;;;      da el valor esperado y la suite de conformidad comprueba que cada
;;;;      arquitectura da el mismo.

(in-package #:situacion.nucleo)

(define-condition error-de-evaluacion (error)
  ((mensaje :initarg :mensaje :reader mensaje-de-error))
  (:report (lambda (c s) (format s "~a" (mensaje-de-error c)))))

(defun fallar (formato &rest argumentos)
  (error 'error-de-evaluacion :mensaje (apply #'format nil formato argumentos)))

;;; ---------------------------------------------------------------------
;;; Filas y entorno
;;; ---------------------------------------------------------------------

(defclass fila ()
  ((coleccion :accessor coleccion :initarg :coleccion)
   (valores :accessor valores :initarg :valores
            :documentation "Tabla de nombre de campo a valor.")
   (indice :accessor indice :initarg :indice :initform 0
           :documentation
           "Posicion dentro de la coleccion, ya ordenada si declara orden.
            Es interno del evaluador y no sale de aqui: sirve para VECINO y
            para nada mas."))
  (:documentation "Una fila con sus valores."))

(defun hacer-fila (coleccion valores &optional (indice 0))
  (make-instance 'fila :coleccion coleccion :valores valores :indice indice))

(defclass entorno ()
  ((situacion :accessor situacion :initarg :situacion)
   (tablas :accessor tablas :initarg :tablas
           :documentation "Tabla de nombre de coleccion a lista de filas.")
   (en-curso :accessor en-curso :initform '()
             :documentation
             "Derivaciones que se estan calculando, para detectar ciclos en
              tiempo de evaluacion. El analisis ya los detecta antes, pero
              una descripcion construida a mano puede saltarselo."))
  (:documentation "Los datos sobre los que se evalua una situacion."))

(defun filas-de (entorno nombre-de-coleccion)
  (gethash nombre-de-coleccion (tablas entorno)))

(defun hacer-entorno (situacion datos)
  "Construye el entorno. DATOS es una lista de (NOMBRE-COLECCION . FILAS),
   donde cada fila es una lista asociativa de campo a valor.

   Las colecciones que declaran orden se ordenan aqui, y es el unico sitio
   donde se hace: a partir de este punto, la fila siguiente es la siguiente
   de la lista, sin que nadie tenga que volver a pensar en el orden."
  (comprobar-datos situacion datos)
  (let ((tablas (make-hash-table :test #'eq))
        (entorno nil))
    (setf entorno (make-instance 'entorno :situacion situacion :tablas tablas))
    ;; Las colecciones declaradas primero: las derivadas salen de ellas.
    (dolist (coleccion (append (remove-if #'derivada-p (colecciones situacion))
                               (remove-if-not #'derivada-p (colecciones situacion))))
      (let* ((crudas (if (derivada-p coleccion)
                         (filas-derivadas coleccion entorno)
                         (cdr (assoc (nombre coleccion) datos))))
             (filas (loop for cruda in crudas
                          collect (hacer-fila coleccion
                                              (tabla-de-valores
                                               ;; "Sí" o "NO" en un booleano
                                               ;; pasan a ser "si" y "no" aqui,
                                               ;; para todos (nucleo/booleanos.lisp).
                                               (normalizar-booleanos
                                                coleccion (normalizar-valores cruda)))))))
        ;; ORDEN son nombres de campo, no objetos: se guardan asi porque
        ;; el lenguaje lo escribe como simbolo y resolverlo a objeto seria
        ;; trabajo del analisis, no del evaluador.
        (when (orden coleccion)
          (setf filas (ordenar-filas filas (orden coleccion))))
        (loop for f in filas for i from 0 do (setf (indice f) i))
        (setf (gethash (nombre coleccion) tablas) filas)))
    entorno))

(defun comprobar-datos (situacion datos)
  "Falla con un mensaje claro si DATOS traen algo que SITUACION no declara.

   Antes se buscaba cada coleccion con ASSOC y lo que no casaba se tiraba en
   silencio: un error al escribir el nombre de una coleccion o de un campo
   dejaba la tabla vacia y todo seguia en verde. Asi se pudrieron los
   experimentos de exploracion/, que internaban los nombres en otro paquete
   y llevaban semanas generando tablas vacias sin que nadie lo viera."
  (dolist (par datos)
    (let* ((nombre (car par))
           (coleccion (coleccion-llamada situacion nombre)))
      (unless coleccion
        (fallar "Los datos traen la coleccion ~(~a~), y la situacion ~(~a~) no declara~@
                 ninguna con ese nombre.~@[ Quisiste decir ~(~a~)?~]~@
                 Declara: ~{~(~a~)~^, ~}."
                nombre (nombre situacion)
                (nombre-parecido nombre (mapcar #'nombre (colecciones situacion)))
                (mapcar #'nombre (colecciones situacion))))
      (when (and (derivada-p coleccion) (some #'identity (cdr par)))
        (fallar "Los datos traen filas para la coleccion ~a, que se deriva de~@
                 otra (~s) y no admite datos escritos."
                nombre (origen coleccion)))
      (dolist (fila (cdr par))
        (dolist (dato fila)
          (let ((campo (campo-llamado coleccion (car dato))))
            (cond ((null campo)
                   (fallar "Una fila de ~(~a~) trae el campo ~(~a~), que la coleccion no~@
                            declara.~@[ Quisiste decir ~(~a~)?~]~@
                            Declara: ~{~(~a~)~^, ~}.~@
                            Corrige el nombre en la fila de los datos, o declara el campo en~@
                            la coleccion: (campo ~(~a~) :rol fijo)."
                           nombre (car dato)
                           (nombre-parecido (car dato) (mapcar #'nombre (campos coleccion)))
                           (mapcar #'nombre (campos coleccion)) (car dato)))
                  ((eq (rol campo) :derivado)
                   (fallar "Una fila de ~(~a~) trae un valor para ~(~a~), que es derivado:~@
                            se calcula, no se escribe. Quita ese valor de la fila."
                           nombre (car dato)))
                  ;; Un booleano solo admite variantes de "si" y "no". Es
                  ;; un error al generar, y no una marca como la de una
                  ;; fecha mal escrita, porque estos datos los escribe el
                  ;; autor de la descripcion: lo que teclea despues el
                  ;; usuario ya lo senala el dominio implicito del campo.
                  ((not (booleano-admitido-p campo (cdr dato)))
                   (fallar "~a" (explicar-booleano-mal-escrito
                                 coleccion fila (1+ (position fila (cdr par)))
                                 campo (cdr dato)))))))))))

(defun derivada-p (coleccion)
  "Cierto si las filas de COLECCION salen de otra coleccion en vez de
   declararse a mano."
  (and (consp (origen coleccion))
       (member (first (origen coleccion)) '(:una-fila-por :una-sola-fila))))

(defun filas-derivadas (coleccion entorno)
  "Las filas de una coleccion que se agrupa, o la unica de un resumen.

   (:UNA-FILA-POR campo :DE coleccion) produce una fila por cada valor
   distinto que toma ese campo, en el orden en que aparecen. Es la agrupacion
   que faltaba: \"una fila por proveedor\", \"una fila por partida\".

   (:UNA-SOLA-FILA) produce exactamente una, sin ningun campo escrito. Sirve
   para las afirmaciones que son de la situacion entera y no de ninguna fila:
   el total general, si el almacen esta vacio. Antes habia que inventarse una
   coleccion de una fila que en el problema no existe."
  (destructuring-bind (clase &rest resto) (origen coleccion)
    (ecase clase
      (:una-sola-fila (list '()))
      (:una-fila-por
       (destructuring-bind (campo de fuente) resto
         (declare (ignore de))
         (let* ((filas (gethash fuente (tablas entorno)))
                (valores (remove-duplicates
                          (remove-if #'vacio-p
                                     (mapcar (lambda (f) (gethash campo (valores f)))
                                             filas))
                          :test #'iguales-p :from-end t))
                ;; El valor de cada grupo va en el campo que se llama igual
                ;; que el de origen. El analisis exige que exista; hasta el
                ;; 2026-10-18, si no existia, iba al primer campo de la
                ;; coleccion, fuera cual fuera (fase 2, hueco C8).
                (destino (if (campo-llamado coleccion campo)
                             campo
                             (fallar "~a se agrupa por ~a y no tiene un campo con ese nombre"
                                     (nombre coleccion) campo))))
           (mapcar (lambda (v) (list (cons destino v))) valores)))))))

(defun normalizar-valor (valor)
  "VALOR tal como lo usa el evaluador: un numero como entero o doble, y el
   verdadero de Lisp (T) como la cadena \"si\", que es como el lenguaje
   representa un booleano (nucleo/booleanos.lisp)."
  (cond ((eq valor t) "si")
        ((numberp valor) (normalizar-numero valor))
        (t valor)))

(defun normalizar-valores (alist)
  "Los valores de una fila de datos, normalizados con NORMALIZAR-VALOR."
  (loop for (campo . valor) in alist collect (cons campo (normalizar-valor valor))))

(defun tabla-de-valores (alist)
  (let ((tabla (make-hash-table :test #'eq)))
    (loop for (campo . valor) in alist do (setf (gethash campo tabla) valor))
    tabla))

(defun ordenar-filas (filas campos)
  "FILAS ordenadas por CAMPOS: por el primero y, a igualdad, por el
   siguiente. La ordenacion es estable: dos filas iguales en todos los
   campos conservan el orden de los datos."
  (stable-sort (copy-list filas)
               (lambda (a b)
                 (loop for campo in campos
                       for va = (gethash campo (valores a))
                       for vb = (gethash campo (valores b))
                       do (cond ((menor-p va vb) (return t))
                                ((menor-p vb va) (return nil)))
                       finally (return nil)))))

(defun menor-p (a b)
  (cond ((and (realp a) (realp b)) (< a b))
        ;; Las fechas y las horas se ordenan por su valor, no por su texto.
        ;; Da igual en ISO, pero no en cuanto alguien escriba \"9:00\".
        ((and (stringp a) (stringp b)
              (or (and (fecha-como-numero a) (fecha-como-numero b))
                  (and (hora-como-numero a) (hora-como-numero b))))
         (< (como-numero a) (como-numero b)))
        ((and (stringp a) (stringp b)) (string< a b))
        ((null a) (not (null b)))
        (t nil)))

;;; ---------------------------------------------------------------------
;;; Coercion
;;;
;;; Un campo sin rellenar vale NIL o cadena vacia. Se normaliza aqui y en un
;;; solo sitio, para que el resto del evaluador no tenga que acordarse.
;;; ---------------------------------------------------------------------

(defun vacio-p (valor)
  (or (null valor) (and (stringp valor) (string= valor ""))))

(defun como-numero (valor)
  "El valor como numero, para aritmetica y comparacion.

   Las fechas en ISO y las horas en HH:MM se convierten a un numero que
   respeta su orden. Sin esto, \"existencias a fecha de corte\" y \"turnos
   antes de las diez\" -las dos preguntas mas normales de media docena de
   dominios- no se pueden escribir, porque comparar sus cadenas revienta.

   Es coercion, no un tipo de fecha de verdad: no hay aritmetica de
   calendario. Sumar un dia a una fecha sigue sin poder decirse."
  (cond ((realp valor) (normalizar-numero valor))
        ((vacio-p valor) 0)
        ((stringp valor)
         (or (fecha-como-numero valor)
             (hora-como-numero valor)
             (let ((leido (let ((*read-default-float-format* 'double-float)
                                (*read-eval* nil))
                            (ignore-errors (read-from-string valor)))))
               (if (realp leido) (normalizar-numero leido) 0))))
        (t 0)))

(defun digitos-p (cadena desde hasta)
  (and (<= hasta (length cadena))
       (loop for i from desde below hasta always (digit-char-p (char cadena i)))))

(defun fecha-como-numero (cadena)
  "AAAA-MM-DD como dias desde una epoca arbitraria, o NIL si no lo es.

   La epoca da igual: lo unico que importa es que el orden se respete y que
   la resta de dos fechas de dias."
  (when (and (= 10 (length cadena))
             (char= (char cadena 4) #\-) (char= (char cadena 7) #\-)
             (digitos-p cadena 0 4) (digitos-p cadena 5 7) (digitos-p cadena 8 10))
    (let ((anio (parse-integer cadena :start 0 :end 4))
          (mes (parse-integer cadena :start 5 :end 7))
          (dia (parse-integer cadena :start 8 :end 10)))
      (when (and (<= 1 mes 12) (<= 1 dia 31))
        ;; Formula de dia juliano, que ordena bien y resta bien sin necesitar
        ;; tablas de meses ni casos de bisiesto.
        (let* ((a (floor (- 14 mes) 12))
               (y (+ anio 4800 (- a)))
               (m (+ mes (* 12 a) -3)))
          (+ dia (floor (+ (* 153 m) 2) 5) (* 365 y) (floor y 4)
             (- (floor y 100)) (floor y 400) -32045))))))

(defun hora-como-numero (cadena)
  "HH:MM como minutos desde medianoche, o NIL si no lo es."
  (when (and (= 5 (length cadena)) (char= (char cadena 2) #\:)
             (digitos-p cadena 0 2) (digitos-p cadena 3 5))
    (let ((h (parse-integer cadena :start 0 :end 2))
          (m (parse-integer cadena :start 3 :end 5)))
      (when (and (<= 0 h 23) (<= 0 m 59)) (+ (* 60 h) m)))))

(defun como-texto (valor)
  "VALOR escrito para que lo lea una persona. Los numeros, con la regla de
   presentacion de nucleo/numeros.lisp; el verdadero de Lisp, \"si\"."
  (cond ((null valor) "")
        ((stringp valor) valor)
        ((realp valor) (texto-de-numero valor))
        ((eq valor t) "si")
        (t (princ-to-string valor))))

(defun iguales-p (a b)
  (cond ((eq a t) (iguales-p "si" b))
        ((eq b t) (iguales-p a "si"))
        ((and (realp a) (realp b)) (= a b))
        ((and (vacio-p a) (vacio-p b)) t)
        ((or (vacio-p a) (vacio-p b)) nil)
        ((and (stringp a) (stringp b)) (string= a b))
        (t (equal a b))))

;;; ---------------------------------------------------------------------
;;; Valor de un campo, con memorizacion y deteccion de ciclos
;;; ---------------------------------------------------------------------

(defun valor-de-campo (entorno fila nombre-de-campo)
  "El valor de NOMBRE-DE-CAMPO en FILA, calculandolo si es derivado."
  (let* ((coleccion (coleccion fila))
         (campo (campo-llamado coleccion nombre-de-campo)))
    (unless campo
      (fallar "La coleccion ~a no tiene un campo llamado ~a"
              (nombre coleccion) nombre-de-campo))
    (multiple-value-bind (valor presente) (gethash nombre-de-campo (valores fila))
      (cond
        ;; Ya calculado o escrito.
        ((and presente (not (eq valor :calculando))) valor)
        ;; Ciclo.
        ((eq valor :calculando)
         (fallar "El campo derivado ~a.~a depende de si mismo"
                 (nombre coleccion) nombre-de-campo))
        ;; Derivado: se calcula y se memoriza.
        ((eq (rol campo) :derivado)
         (setf (gethash nombre-de-campo (valores fila)) :calculando)
         (let* ((ambito (hacer-ambito :ligaduras (list (cons (nombrar "fila") coleccion))
                                      :actual 'fila))
                (crudo (evaluar (expresion campo) ambito entorno
                                (list (cons (nombrar "fila") fila))))
                ;; Un campo booleano vale "si" o "no", y cualquier numero es
                ;; entero o doble: es lo que escriben las tres arquitecturas.
                (resultado (if (campo-booleano-p campo)
                               (como-booleano crudo)
                               (normalizar-valor crudo))))
           (setf (gethash nombre-de-campo (valores fila)) resultado)
           resultado))
        ;; Fijo o de entrada sin rellenar.
        (t nil)))))

;;; ---------------------------------------------------------------------
;;; Evaluacion de expresiones
;;; ---------------------------------------------------------------------

(defgeneric evaluar (expresion ambito entorno ligaduras)
  (:documentation
   "El valor de EXPRESION.

      AMBITO     que variables de fila hay ligadas y sobre que coleccion.
      ENTORNO    los datos.
      LIGADURAS  lista asociativa de variable a fila concreta.

    AMBITO dice de que coleccion es cada variable; LIGADURAS dice a que fila
    apunta ahora mismo. El primero es estatico y lo comparte con el analisis
    y con los backends; el segundo solo existe mientras se evalua."))

(defun fila-ligada (ligaduras variable)
  (or (cdr (assoc variable ligaduras))
      (fallar "La variable de fila ~a no esta ligada" variable)))

(defmethod evaluar ((e literal) ambito entorno ligaduras)
  (declare (ignore ambito entorno ligaduras))
  (let ((v (valor e)))
    (if (numberp v) (normalizar-numero v) v)))

(defmethod evaluar ((e ref-parametro) ambito entorno ligaduras)
  (declare (ignore ambito ligaduras))
  (let ((p (parametro-llamado (situacion entorno) (nombre e))))
    (unless p (fallar "No hay ningun parametro llamado ~a" (nombre e)))
    (normalizar-valor (valor p))))

(defmethod evaluar ((e ref-valor) ambito entorno ligaduras)
  (declare (ignore ambito entorno))
  (let ((par (assoc (nombre e) ligaduras)))
    (unless par (fallar "La variable ~a no esta ligada" (nombre e)))
    (cdr par)))

(defmethod evaluar ((e ref-campo) ambito entorno ligaduras)
  (declare (ignore ambito))
  (valor-de-campo entorno (fila-ligada ligaduras (variable e)) (campo e)))

(defmethod evaluar ((e aplicacion) ambito entorno ligaduras)
  (let ((valores (mapcar (lambda (a) (evaluar a ambito entorno ligaduras))
                         (argumentos e))))
    (aplicar-operador (operador e) valores)))

(defun aplicar-operador (operador valores)
  "Aplica un operador aritmetico, de comparacion o logico.

   Se compara por NOMBRE y no por identidad de simbolo. Los operadores los
   escribe quien redacta la descripcion, asi que viven en el paquete de los
   nombres de usuario; compararlos con los simbolos del nucleo fallaria en
   cuanto alguien describiera una situacion desde su propio paquete, que es
   justo lo que un lenguaje interno no debe exigir."
  (flet ((n (v) (como-numero v))
         (es (nombre) (string= (symbol-name operador) nombre)))
    (cond
      ((es "+") (reduce #'+ (mapcar #'n valores)))
      ((es "-") (if (rest valores)
                    (reduce #'- (mapcar #'n valores))
                    (- (n (first valores)))))
      ((es "*") (reduce #'* (mapcar #'n valores)))
      ;; La division da siempre un doble, nunca un racional: 157/3 tiene que
      ;; ser 52.333333333333336, que es lo que da la hoja de calculo y la
      ;; pagina. Dividir por cero da vacio.
      ((es "/") (let ((divisor (n (second valores))))
                  (if (zerop divisor)
                      nil
                      (/ (coerce (n (first valores)) 'double-float) divisor))))
      ((es "=") (iguales-p (first valores) (second valores)))
      ((es "/=") (not (iguales-p (first valores) (second valores))))
      ((es "<") (< (n (first valores)) (n (second valores))))
      ((es "<=") (<= (n (first valores)) (n (second valores))))
      ((es ">") (> (n (first valores)) (n (second valores))))
      ((es ">=") (>= (n (first valores)) (n (second valores))))
      ((es "Y") (every #'verdadero-p valores))
      ((es "O") (and (some #'verdadero-p valores) t))
      ((es "NO") (not (verdadero-p (first valores))))
      ;; (redondear E N): el valor redondeado a N decimales (nucleo/numeros.lisp).
      ((es "REDONDEAR") (redondear-a-decimales (first valores) (n (second valores))))
      (t (fallar "Operador desconocido: ~a" operador)))))

(defmethod evaluar ((e condicional) ambito entorno ligaduras)
  (if (verdadero-p (evaluar (prueba e) ambito entorno ligaduras))
      (evaluar (entonces e) ambito entorno ligaduras)
      (evaluar (si-no e) ambito entorno ligaduras)))

(defmethod evaluar ((e sin-escribir) ambito entorno ligaduras)
  (vacio-p (evaluar (argumento e) ambito entorno ligaduras)))

(defmethod evaluar ((e concatenacion) ambito entorno ligaduras)
  (apply #'concatenate 'string
         (mapcar (lambda (p) (como-texto (evaluar p ambito entorno ligaduras)))
                 (partes e))))

(defmethod evaluar ((e concordancia) ambito entorno ligaduras)
  (let ((n (como-numero (evaluar (cantidad e) ambito entorno ligaduras))))
    (como-texto (evaluar (if (= n 1) (singular e) (plural e))
                         ambito entorno ligaduras))))

(defun filas-que-cumplen (e-coleccion e-variable e-condicion ambito entorno ligaduras)
  "Las filas de la coleccion que cumplen la condicion, con la variable ligada."
  (let* ((situacion (situacion entorno))
         (coleccion (coleccion-llamada situacion e-coleccion)))
    (unless coleccion (fallar "No hay ninguna coleccion llamada ~a" e-coleccion))
    (let ((interno (if e-variable
                       (ambito-extendido ambito e-variable coleccion)
                       ambito)))
      (remove-if-not
       (lambda (f)
         (or (null e-condicion)
             (verdadero-p (evaluar e-condicion interno entorno
                                   (cons (cons e-variable f) ligaduras)))))
       (filas-de entorno e-coleccion)))))

(defmethod evaluar ((e conjunto) ambito entorno ligaduras)
  (let ((filas (filas-que-cumplen (coleccion e) (variable e) (condicion e)
                                  ambito entorno ligaduras)))
    (remove-duplicates
     (remove-if #'vacio-p
                (mapcar (lambda (f) (valor-de-campo entorno f (campo e))) filas))
     :test #'iguales-p :from-end t)))

(defmethod evaluar ((e enumeracion) ambito entorno ligaduras)
  (declare (ignore ambito entorno ligaduras))
  (valores e))

(defmethod evaluar ((e relacionadas) ambito entorno ligaduras)
  "Las filas relacionadas, en el orden en que esten.

   Devuelve filas, no valores: quien las quiera mostrar decide que campos
   saca. Es lo que permite que una pagina las liste enteras y una hoja de
   calculo saque solo las que le quepan."
  (filas-que-cumplen (coleccion e) (variable e) (condicion e)
                     ambito entorno ligaduras))

(defmethod evaluar ((e agregado) ambito entorno ligaduras)
  (let* ((filas (filas-que-cumplen (coleccion e) (variable e) (condicion e)
                                   ambito entorno ligaduras))
         (valores (when (campo e)
                    (mapcar (lambda (f) (valor-de-campo entorno f (campo e)))
                            filas))))
    (ecase (operacion e)
      (:cuantas (length filas))
      (:suma (reduce #'+ (mapcar #'como-numero valores) :initial-value 0))
      (:minimo (let ((n (mapcar #'como-numero valores)))
                 (if n (reduce #'min n) nil)))
      (:maximo (let ((n (mapcar #'como-numero valores)))
                 (if n (reduce #'max n) nil)))
      (:distintas (length (remove-duplicates (remove-if #'vacio-p valores)
                                             :test #'iguales-p))))))

(defmethod evaluar ((e busqueda) ambito entorno ligaduras)
  (first (filas-que-cumplen (coleccion e) (variable e) (condicion e)
                            ambito entorno ligaduras)))

(defmethod evaluar ((e proyeccion) ambito entorno ligaduras)
  (let ((f (evaluar (sobre e) ambito entorno ligaduras)))
    (if f
        (valor-de-campo entorno f (campo e))
        (if (por-defecto e)
            (evaluar (por-defecto e) ambito entorno ligaduras)
            nil))))

(defmethod evaluar ((e existe) ambito entorno ligaduras)
  (let* ((situacion (situacion entorno))
         (coleccion (coleccion-llamada situacion (coleccion e)))
         (interno (ambito-extendido ambito (variable e) coleccion))
         (excluida (when (distinta-de e) (fila-ligada ligaduras (distinta-de e)))))
    (unless coleccion (fallar "No hay ninguna coleccion llamada ~a" (coleccion e)))
    (some (lambda (f)
            (and (not (eq f excluida))
                 (verdadero-p (evaluar (condicion e) interno entorno
                                       (cons (cons (variable e) f) ligaduras)))))
          (filas-de entorno (coleccion e)))))

(defmethod evaluar ((e comparten) ambito entorno ligaduras)
  (declare (ignore ambito))
  (let ((a (fila-ligada ligaduras (variable-a e)))
        (b (fila-ligada ligaduras (variable-b e))))
    (let ((valores-a (remove-if #'vacio-p
                                (mapcar (lambda (c) (valor-de-campo entorno a c))
                                        (campos e))))
          (valores-b (remove-if #'vacio-p
                                (mapcar (lambda (c) (valor-de-campo entorno b c))
                                        (campos e)))))
      (and (intersection valores-a valores-b :test #'iguales-p) t))))

(defmethod evaluar ((e vecino) ambito entorno ligaduras)
  (let* ((f (fila-ligada ligaduras (variable e)))
         (coleccion (coleccion f))
         (todas (filas-de entorno (nombre coleccion)))
         (i (indice f))
         (j (if (eq (direccion e) :anterior) (1- i) (1+ i))))
    (unless (orden coleccion)
      (fallar "No se puede hablar de la fila ~(~a~) de ~a: no declara orden"
              (direccion e) (nombre coleccion)))
    (when (and (>= j 0) (< j (length todas)))
      (let ((contigua (nth j todas)))
        ;; Con :MISMO, la contigua solo cuenta si es del mismo grupo; si no,
        ;; no hay fila, como antes de la primera o despues de la ultima.
        (when (every (lambda (campo) (iguales-p (valor-de-campo entorno f campo)
                                                (valor-de-campo entorno contigua campo)))
                     (mismos e))
          contigua)))))

;;; Una referencia a campo sobre una expresion VECINO se escribe como
;;; (DE (ANTERIOR FILA) CAMPO). El lenguaje lo traduce a una PROYECCION cuyo
;;; SOBRE es el nodo VECINO, asi que aqui no hace falta nada mas: PROYECCION
;;; ya sabe que hacer cuando la fila no existe, que es justo el caso de la
;;; primera y la ultima.

;;; ---------------------------------------------------------------------
;;; Marcas
;;; ---------------------------------------------------------------------

(defun ligaduras-de-marca (marca fila &optional campo valor)
  "Las ligaduras con que se evalua MARCA en FILA: la fila, y si la marca es
   :POR-CAMPO, su variable con VALOR, el del campo CAMPO."
  (append (when (and (por-campo marca) campo)
            (list (cons (por-campo marca) valor)))
          (list (cons (nombrar "fila") fila))))

(defun cumple-marca-p (entorno fila marca &optional campo)
  "Cierto si la condicion de MARCA se cumple en FILA; para una marca
   :POR-CAMPO, con su variable ligada al valor de CAMPO."
  (let ((ambito (hacer-ambito :ligaduras (list (cons (nombrar "fila") (coleccion fila)))
                              :actual 'fila)))
    (verdadero-p (evaluar (condicion marca) ambito entorno
                          (ligaduras-de-marca marca fila campo
                                              (and campo (valor-de-campo entorno fila campo)))))))

(defun campos-marcados (entorno fila marca)
  "Los campos de FILA que senala MARCA, en el orden de su :SOBRE.

   Una marca normal senala todo su :SOBRE si su condicion se cumple, o
   nada. Una marca :POR-CAMPO evalua la condicion una vez por campo, con su
   variable ligada al valor de ese campo, y senala solo los campos donde se
   cumple (fase 2, hueco C7)."
  (cond ((not (marca-aplica-p marca (coleccion fila))) '())
        ((por-campo marca)
         (remove-if-not (lambda (campo) (cumple-marca-p entorno fila marca campo))
                        (alcance marca)))
        ((cumple-marca-p entorno fila marca) (copy-list (alcance marca)))
        (t '())))

(defun marcas-que-disparan (entorno fila)
  "Las marcas de la situacion que se cumplen en FILA: las que senalan algun
   campo. Para una marca :POR-CAMPO, basta con que se cumpla en uno.

   Solo se evaluan las marcas cuyo alcance pertenece a la coleccion de la
   fila: una marca senala campos de una coleccion concreta."
  (remove-if-not (lambda (m) (campos-marcados entorno fila m))
                 (marcas (situacion entorno))))

(defun marca-aplica-p (marca coleccion)
  (if (coleccion marca)
      (eq (coleccion marca) (nombre coleccion))
      (every (lambda (c) (campo-llamado coleccion c)) (alcance marca))))

(defun evaluar-en-fila (entorno fila expresion)
  "El valor de EXPRESION con FILA ligada a la variable de fila.

   Es lo que hace falta para evaluar cualquier cosa que el autor escribio
   pensando en una fila concreta -la condicion de una marca, el filtro de una
   vista- sin que cada arquitectura tenga que rehacer el ambito por su cuenta.
   Que este aqui y no en cada backend es lo que garantiza que las tres
   pregunten lo mismo."
  (when expresion
    (let ((ambito (hacer-ambito :ligaduras (list (cons (nombrar "fila")
                                                       (coleccion fila)))
                                :actual 'fila)))
      (evaluar expresion ambito entorno (list (cons (nombrar "fila") fila))))))

(defun cumple-en-fila (entorno fila condicion)
  "Si CONDICION, evaluada con FILA ligada, cuenta como verdadera. Es lo que
   preguntan el filtro de una vista y cualquier otra condicion por fila."
  (verdadero-p (evaluar-en-fila entorno fila condicion)))

(defun explicacion-de-marca (entorno fila marca &optional campo)
  "El texto de la explicacion de MARCA en FILA, o NIL si no tiene. Para una
   marca :POR-CAMPO, con su variable ligada al valor de CAMPO."
  (when (explicacion marca)
    (let ((ambito (hacer-ambito :ligaduras (list (cons 'fila (coleccion fila)))
                                :actual 'fila)))
      (como-texto (evaluar (explicacion marca) ambito entorno
                           (ligaduras-de-marca marca fila campo
                                               (and campo
                                                    (valor-de-campo entorno fila campo))))))))

(defun nombre-legible-de-marca (marca)
  "El nombre de MARCA para leerlo: en minusculas y con espacios en vez de
   guiones. Es lo que se escribe cuando la marca no trae explicacion."
  (string-downcase (substitute #\Space #\- (symbol-name (nombre marca)))))

(defun texto-de-estado (entorno fila)
  "El estado de FILA en palabras: la explicacion de cada marca que dispara,
   o su nombre si no trae explicacion, separadas por punto y coma.

   Es lo que escriben las tres arquitecturas en su columna de estado, y lo
   que el oraculo dice que tienen que escribir."
  (format nil "~{~a~^; ~}"
          (loop for m in (marcas-que-disparan entorno fila)
                ;; Una marca :POR-CAMPO da una explicacion por cada campo que
                ;; senala, en el orden de su :SOBRE; las demas, una.
                append (loop for campo in (if (por-campo m)
                                              (campos-marcados entorno fila m)
                                              (list nil))
                             collect (or (explicacion-de-marca entorno fila m campo)
                                         (nombre-legible-de-marca m))))))

;;; ---------------------------------------------------------------------
;;; Evaluacion completa
;;; ---------------------------------------------------------------------

(defun evaluar-situacion (situacion datos)
  "Calcula todo. Devuelve una lista de (NOMBRE-COLECCION FILAS...), donde
   cada fila es (VALORES . MARCAS): una lista asociativa de campo a valor ya
   calculado, y los nombres de las marcas que disparan.

   Es la forma en que una arquitectura con derivaciones congeladas obtiene lo
   que tiene que escribir, y es tambien lo que la suite de conformidad usa
   como valor esperado."
  (let ((entorno (hacer-entorno situacion datos)))
    (loop for coleccion in (colecciones situacion)
          collect
          (cons (nombre coleccion)
                (loop for fila in (filas-de entorno (nombre coleccion))
                      collect
                      (cons (loop for campo in (campos coleccion)
                                  collect (cons (nombre campo)
                                                (valor-de-campo entorno fila
                                                                (nombre campo))))
                            (mapcar #'nombre (marcas-que-disparan entorno fila))))))))
