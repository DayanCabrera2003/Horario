;;;; Un lector y un escritor de JSON minimos y propios.
;;;;
;;;; El sistema arranca con un SBCL recien instalado y sin librerias, y asi
;;;; tiene que seguir: por eso no se usa ninguna biblioteca de JSON. El
;;;; formato neutral lo escriben Python (desde la hoja de calculo) y
;;;; JavaScript (desde la pagina), y JSON es lo unico que saben escribir los
;;;; tres.
;;;;
;;;; COMO SE REPRESENTA CADA COSA EN LISP
;;;;
;;;;   objeto     una estructura OBJETO con sus pares (clave . valor) en el
;;;;              orden del archivo; las claves son cadenas
;;;;   arreglo    un vector
;;;;   cadena     una cadena
;;;;   numero     un entero, o un doble si lleva parte decimal o exponente
;;;;   true       :VERDADERO
;;;;   false      :FALSO
;;;;   null       :NULO
;;;;
;;;; No se usa NIL para nada: en Common Lisp NIL es a la vez la lista vacia,
;;;; el falso y el nulo, y en JSON son tres cosas distintas. Con un simbolo
;;;; para cada una, leer y volver a escribir un archivo da el mismo archivo.

(in-package #:situacion.portabilidad)

(defstruct (objeto (:constructor objeto (&optional pares)))
  "Un objeto de JSON. PARES es una lista de (CLAVE . VALOR) en orden."
  (pares '() :type list))

(defun valor-en (objeto clave &optional por-defecto)
  "El valor de CLAVE en OBJETO, o POR-DEFECTO si no esta. El segundo valor
   dice si estaba."
  (let ((par (assoc clave (objeto-pares objeto) :test #'string=)))
    (if par (values (cdr par) t) (values por-defecto nil))))

(define-condition json-mal-formado (error)
  ((mensaje :initarg :mensaje :reader mensaje-json)
   (posicion :initarg :posicion :reader posicion-json))
  (:report (lambda (c s)
             (format s "El archivo no es JSON valido (caracter ~d): ~a"
                     (posicion-json c) (mensaje-json c)))))

;;; ---------------------------------------------------------------------
;;; Lectura
;;; ---------------------------------------------------------------------

(defvar *texto* ""
  "El texto que se esta leyendo.")

(defvar *pos* 0
  "Por donde va la lectura dentro de *TEXTO*.")

(defun fallar-json (formato &rest argumentos)
  (error 'json-mal-formado :posicion *pos*
                           :mensaje (apply #'format nil formato argumentos)))

(defun saltar-blancos ()
  (loop while (and (< *pos* (length *texto*))
                   (member (char *texto* *pos*) '(#\Space #\Tab #\Newline #\Return)))
        do (incf *pos*)))

(defun mirar ()
  "El caracter siguiente sin consumirlo, o NIL al final."
  (saltar-blancos)
  (and (< *pos* (length *texto*)) (char *texto* *pos*)))

(defun esperar (caracter)
  (unless (eql (mirar) caracter)
    (fallar-json "se esperaba ~s" (string caracter)))
  (incf *pos*))

(defun leer-palabra (palabra valor)
  "Consume PALABRA (true, false, null) y devuelve VALOR."
  (let ((fin (+ *pos* (length palabra))))
    (unless (and (<= fin (length *texto*))
                 (string= palabra *texto* :start2 *pos* :end2 fin))
      (fallar-json "se esperaba ~a" palabra))
    (setf *pos* fin)
    valor))

(defun leer-valor ()
  (let ((c (mirar)))
    (case c
      ((nil) (fallar-json "el texto se acaba antes de tiempo"))
      (#\{ (leer-objeto))
      (#\[ (leer-arreglo))
      (#\" (leer-cadena))
      (#\t (leer-palabra "true" :verdadero))
      (#\f (leer-palabra "false" :falso))
      (#\n (leer-palabra "null" :nulo))
      (t (if (or (digit-char-p c) (char= c #\-))
             (leer-numero)
             (fallar-json "no se esperaba ~s" (string c)))))))

(defun leer-objeto ()
  (esperar #\{)
  (let ((pares '()))
    (unless (eql (mirar) #\})
      (loop
        (unless (eql (mirar) #\") (fallar-json "la clave de un objeto tiene que ser una cadena"))
        (let ((clave (leer-cadena)))
          (esperar #\:)
          (push (cons clave (leer-valor)) pares))
        (if (eql (mirar) #\,) (incf *pos*) (return))))
    (esperar #\})
    (objeto (nreverse pares))))

(defun leer-arreglo ()
  (esperar #\[)
  (let ((elementos '()))
    (unless (eql (mirar) #\])
      (loop
        (push (leer-valor) elementos)
        (if (eql (mirar) #\,) (incf *pos*) (return))))
    (esperar #\])
    (coerce (nreverse elementos) 'simple-vector)))

(defun leer-cuatro-hexadecimales ()
  (let ((fin (+ *pos* 4)))
    (when (> fin (length *texto*)) (fallar-json "escape \\u incompleto"))
    (prog1 (or (parse-integer *texto* :start *pos* :end fin :radix 16 :junk-allowed nil)
               (fallar-json "escape \\u mal escrito"))
      (setf *pos* fin))))

(defun leer-cadena ()
  (esperar #\")
  (with-output-to-string (s)
    (loop
      (when (>= *pos* (length *texto*)) (fallar-json "una cadena sin cerrar"))
      (let ((c (char *texto* *pos*)))
        (incf *pos*)
        (case c
          (#\" (return))
          (#\\
           (when (>= *pos* (length *texto*)) (fallar-json "escape sin terminar"))
           (let ((e (char *texto* *pos*)))
             (incf *pos*)
             (case e
               (#\" (write-char #\" s))
               (#\\ (write-char #\\ s))
               (#\/ (write-char #\/ s))
               (#\b (write-char (code-char 8) s))
               (#\f (write-char (code-char 12) s))
               (#\n (write-char #\Newline s))
               (#\r (write-char #\Return s))
               (#\t (write-char #\Tab s))
               (#\u
                (let ((codigo (leer-cuatro-hexadecimales)))
                  ;; Un caracter fuera del plano basico llega partido en dos
                  ;; mitades (pares sustitutos), como lo escribe JavaScript.
                  (when (and (<= #xd800 codigo #xdbff)
                             (< (+ *pos* 1) (length *texto*))
                             (char= (char *texto* *pos*) #\\)
                             (char= (char *texto* (1+ *pos*)) #\u))
                    (incf *pos* 2)
                    (let ((baja (leer-cuatro-hexadecimales)))
                      (setf codigo (+ #x10000 (ash (- codigo #xd800) 10) (- baja #xdc00)))))
                  (write-char (code-char codigo) s)))
               (t (fallar-json "escape desconocido \\~a" e)))))
          (t (write-char c s)))))))

(defun leer-numero ()
  "Un numero: entero si no lleva punto ni exponente, doble si los lleva. El
   doble se lee con el lector de Lisp sobre el texto ya comprobado, con
   doble precision, para que 0.1 sea el mismo doble que en Python y en
   JavaScript."
  (let ((inicio *pos*))
    (when (eql (char *texto* *pos*) #\-) (incf *pos*))
    (flet ((digitos ()
             (let ((desde *pos*))
               (loop while (and (< *pos* (length *texto*))
                                (digit-char-p (char *texto* *pos*)))
                     do (incf *pos*))
               (when (= desde *pos*) (fallar-json "un numero sin cifras")))))
      (digitos)
      (let ((decimal nil))
        (when (and (< *pos* (length *texto*)) (char= (char *texto* *pos*) #\.))
          (setf decimal t) (incf *pos*) (digitos))
        (when (and (< *pos* (length *texto*)) (char-equal (char *texto* *pos*) #\e))
          (setf decimal t) (incf *pos*)
          (when (and (< *pos* (length *texto*)) (member (char *texto* *pos*) '(#\+ #\-)))
            (incf *pos*))
          (digitos))
        (let ((escrito (subseq *texto* inicio *pos*)))
          (if decimal
              (let ((*read-default-float-format* 'double-float))
                (coerce (let ((*read-eval* nil)) (read-from-string escrito)) 'double-float))
              (parse-integer escrito)))))))

(defun leer-json (texto)
  "El valor de JSON escrito en TEXTO. Falla con JSON-MAL-FORMADO si no lo es,
   o si despues del valor queda algo mas que blancos."
  (let ((*texto* texto) (*pos* 0))
    ;; Una marca de orden de bytes al principio (la escriben algunos
    ;; editores de Windows) no es parte del valor.
    (when (and (plusp (length texto)) (char= (char texto 0) (code-char #xfeff)))
      (setf *pos* 1))
    (let ((valor (leer-valor)))
      (when (mirar) (fallar-json "sobra texto despues del valor"))
      valor)))

(defun leer-json-de-archivo (ruta)
  "El valor de JSON del archivo RUTA, leido como UTF-8."
  (with-open-file (flujo ruta :external-format :utf-8)
    (let ((texto (make-string (file-length flujo))))
      (leer-json (subseq texto 0 (read-sequence texto flujo))))))

;;; ---------------------------------------------------------------------
;;; Escritura
;;; ---------------------------------------------------------------------

(defun escribir-cadena (cadena flujo)
  (write-char #\" flujo)
  (loop for c across cadena
        do (case c
             (#\" (write-string "\\\"" flujo))
             (#\\ (write-string "\\\\" flujo))
             (#\Newline (write-string "\\n" flujo))
             (#\Return (write-string "\\r" flujo))
             (#\Tab (write-string "\\t" flujo))
             (t (if (< (char-code c) 32)
                    (format flujo "\\u~4,'0x" (char-code c))
                    (write-char c flujo)))))
  (write-char #\" flujo))

(defun escribir-json (valor flujo &optional (sangria 0))
  "Escribe VALOR en FLUJO como JSON, con un objeto o un arreglo por linea
   de profundidad. Una fila de datos (un objeto que solo lleva valores
   simples) va en una sola linea: asi un archivo de datos se lee como una
   tabla."
  (let ((margen (make-string (* 2 sangria) :initial-element #\Space)))
    (flet ((simple-p (v) (not (or (objeto-p v) (and (vectorp v) (not (stringp v)))))))
      (cond
        ((eq valor :nulo) (write-string "null" flujo))
        ((eq valor :verdadero) (write-string "true" flujo))
        ((eq valor :falso) (write-string "false" flujo))
        ((stringp valor) (escribir-cadena valor flujo))
        ((realp valor) (write-string (nucleo:escritura-de-numero valor) flujo))
        ((objeto-p valor)
         (let ((pares (objeto-pares valor)))
           (cond ((null pares) (write-string "{}" flujo))
                 ((every (lambda (p) (simple-p (cdr p))) pares)
                  (write-char #\{ flujo)
                  (loop for (clave . v) in pares
                        for primera = t then nil
                        do (unless primera (write-string ", " flujo))
                           (escribir-cadena clave flujo)
                           (write-string ": " flujo)
                           (escribir-json v flujo))
                  (write-char #\} flujo))
                 (t
                  (format flujo "{~%")
                  (loop for (clave . v) in pares
                        for primera = t then nil
                        do (unless primera (format flujo ",~%"))
                           (format flujo "~a  " margen)
                           (escribir-cadena clave flujo)
                           (write-string ": " flujo)
                           (escribir-json v flujo (1+ sangria)))
                  (format flujo "~%~a}" margen)))))
        ((vectorp valor)
         (if (zerop (length valor))
             (write-string "[]" flujo)
             (progn
               (format flujo "[~%")
               (loop for v across valor
                     for primera = t then nil
                     do (unless primera (format flujo ",~%"))
                        (format flujo "~a  " margen)
                        (escribir-json v flujo (1+ sangria)))
               (format flujo "~%~a]" margen))))
        (t (error "No se sabe escribir en JSON el valor ~s" valor))))))

(defun json-a-cadena (valor)
  "VALOR escrito como JSON, en una cadena."
  (with-output-to-string (s) (escribir-json valor s)))
