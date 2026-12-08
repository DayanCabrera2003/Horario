;;;; Los booleanos del lenguaje.
;;;;
;;;; DECISION (plan aprobado PLAN-TIPOS-FECHA-HORA-BOOLEANO.md, seccion 3, y
;;;; robustez del 2026-10-17): un valor booleano se representa como la cadena
;;;; "si" o la cadena "no". No como T y NIL de Common Lisp -NIL ya significa
;;;; "sin escribir"-, ni como VERDADERO y FALSO de la hoja de calculo, ni como
;;;; true y false de JavaScript.
;;;;
;;;; Antes cada destino escribia su propia palabra: un campo derivado que era
;;;; una comparacion valia "" en el texto plano, FALSE en la hoja de calculo y
;;;; false en la pagina, que ademas lo ensenaba crudo, en ingles.
;;;;
;;;; Aqui viven las tres piezas que necesita cualquier arquitectura:
;;;;
;;;;   EXPRESION-BOOLEANA-P  si una expresion da, por su forma, verdadero o
;;;;                         falso: una comparacion, Y, O, NO, VACIO?, EXISTE,
;;;;                         COMPARTEN. Se sabe sin evaluar nada.
;;;;   CAMPO-BOOLEANO-P      si un campo derivado vale "si" o "no": porque su
;;;;                         expresion es booleana o porque declara :TIPO
;;;;                         BOOLEANO.
;;;;   VERDADERO-P           cuando un valor cuenta como verdadero en una
;;;;                         condicion: T, "si", o un numero distinto de cero.
;;;;                         Asi un campo que vale "no" es falso al usarlo en
;;;;                         un SI o en el :CUANDO de una marca.
;;;;
;;;; Y las que necesita la carga de los datos:
;;;;
;;;;   BOOLEANO-CANONICO     "si" o "no" a partir de como lo escribio una
;;;;                         persona: "Sí", "SI", "No", "NO"... Una variante
;;;;                         de mayusculas o de tilde no cambia lo que se
;;;;                         quiso decir, y antes caia fuera del dominio
;;;;                         implicito (uno-de "si" "no") con un "no esta en
;;;;                         la lista" que no explicaba nada.
;;;;   NORMALIZAR-BOOLEANOS  los booleanos de una fila de datos, ya canonicos.
;;;;
;;;; DECISION: solo se aceptan variantes de "si" y "no". No se aceptan
;;;; "verdadero"/"falso" ni "true"/"false": el lenguaje eligio "si" y "no"
;;;; porque es lo que escribe y lee quien usa la hoja, y es lo unico que
;;;; ofrecen el desplegable del libro y las sugerencias de la pagina. Aceptar
;;;; otras palabras al cargar haria que unos datos validos no se pudieran
;;;; volver a teclear igual en el libro, y abriria la puerta a "1", "x" o
;;;; "ok". Mayusculas y tilde, en cambio, son la misma palabra.

(in-package #:situacion.nucleo)

(defparameter +operadores-booleanos+ '("=" "/=" "<" "<=" ">" ">=" "Y" "O" "NO")
  "Los operadores cuyo resultado es verdadero o falso, por nombre.")

(defun expresion-booleana-p (e)
  "Cierto si E, por su forma, da verdadero o falso."
  (typecase e
    (aplicacion (and (member (symbol-name (operador e)) +operadores-booleanos+
                             :test #'string=)
                     t))
    ((or sin-escribir existe comparten) t)
    ;; FORMA-INVALIDA se define despues (nucleo/forma.lisp); se reconoce por
    ;; su nombre de clase para no depender del orden de carga.
    (t (and (eq (type-of e) 'forma-invalida) t))))

(defun campo-booleano-p (campo)
  "Cierto si CAMPO es derivado y vale \"si\" o \"no\"."
  (and (eq (rol campo) :derivado)
       (expresion campo)
       (or (eq (tipo campo) :booleano)
           (expresion-booleana-p (expresion campo)))))

(defun verdadero-p (valor)
  "Si VALOR cuenta como verdadero en una condicion."
  (cond ((null valor) nil)
        ((eq valor t) t)
        ((stringp valor) (string= valor "si"))
        ((realp valor) (/= valor 0))
        (t t)))

(defun como-booleano (valor)
  "VALOR como \"si\" o \"no\"."
  (if (verdadero-p valor) "si" "no"))

;;; ---------------------------------------------------------------------
;;; Los booleanos que escribe una persona
;;; ---------------------------------------------------------------------

(defparameter +booleanos-canonicos+ '("si" "no")
  "Las dos unicas maneras canonicas de escribir un booleano.")

(defparameter +blancos+
  (list #\Space #\Tab #\Newline #\Return (code-char #xA0))
  "Los blancos que se quitan alrededor de un booleano escrito: el espacio,
   el tabulador, los saltos de linea y el espacio duro que deja a veces
   copiar de un documento.")

(defun sin-tilde (cadena)
  "CADENA con la i y la o acentuadas (en minuscula o mayuscula, o seguidas
   del acento suelto de la forma descompuesta) convertidas en i y o. Son las
   unicas vocales de \"si\" y \"no\"; las demas letras no importan aqui."
  (with-output-to-string (s)
    (loop for c across cadena
          do (case (char-code c)
               ((#xED #xCD) (write-char #\i s))
               ((#xF3 #xD3) (write-char #\o s))
               ;; El acento agudo suelto que sigue a la letra en la forma
               ;; descompuesta: se quita y la letra queda sin tilde.
               (#x301 nil)
               (t (write-char c s))))))

(defun booleano-canonico (valor)
  "\"si\" o \"no\" si VALOR es una manera admitida de escribirlos, o NIL.

   Se admite \"si\" y \"no\" con cualquier mezcla de mayusculas, con o sin
   tilde y con espacios alrededor: \"Sí\", \"SI\", \" No \". El
   verdadero de Lisp (T) es \"si\", como en NORMALIZAR-VALOR."
  (cond ((eq valor t) "si")
        ((stringp valor)
         (find (string-downcase (sin-tilde (string-trim +blancos+ valor)))
               +booleanos-canonicos+ :test #'string=))
        (t nil)))

(defun campo-de-booleano-escrito-p (campo)
  "Cierto si CAMPO es :TIPO BOOLEANO y su valor viene de los datos (no es
   derivado)."
  (and (eq (tipo campo) :booleano)
       (not (eq (rol campo) :derivado))))

(defun normalizar-booleanos (coleccion alist)
  "La fila de datos ALIST de COLECCION con cada booleano escrito ya como
   \"si\" o \"no\". Lo que no es una variante admitida se deja tal cual."
  (loop for (nombre . valor) in alist
        for campo = (campo-llamado coleccion nombre)
        collect (cons nombre
                      (or (and campo (campo-de-booleano-escrito-p campo)
                               (booleano-canonico valor))
                          valor))))
