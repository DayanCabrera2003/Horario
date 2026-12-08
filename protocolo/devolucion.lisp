;;;; Que viaja cuando un documento devuelve sus datos.
;;;;
;;;; Una sola responsabilidad: decir, de una situacion, que parte de sus datos
;;;; forma el formato neutral, y con que huella se reconoce. Es la regla que
;;;; comparten todas las arquitecturas que cumplen o emulan
;;;; CON-DEVOLUCION-DE-DATOS: si cada una decidiera por su cuenta que campos
;;;; devuelve, los datos de una no se podrian cargar en otra, que es justo
;;;; para lo que existe la capacidad.
;;;;
;;;; LO QUE VIAJA
;;;;
;;;;   - De cada coleccion que no se deriva de otra, sus campos fijos y de
;;;;     entrada: los fijos vienen en los datos (y en una coleccion que crece
;;;;     los escribe el usuario en cada fila nueva), los de entrada los
;;;;     escribe el usuario. Los derivados no viajan: se recalculan siempre, y
;;;;     si viajaran habria dos verdades, la del archivo y la de la formula.
;;;;   - Los parametros de entrada. Uno fijo es parte de la descripcion.
;;;;
;;;; LA HUELLA
;;;;
;;;; Un resumen de la FORMA de los datos: el nombre de la situacion, las
;;;; colecciones que viajan con sus campos y sus tipos, y los parametros de
;;;; entrada con sus tipos. Cambia si y solo si cambia lo que unos datos
;;;; tienen que traer para encajar: anadir un campo derivado, una marca o una
;;;; vista no la cambia, y los datos viejos siguen sirviendo; anadir o
;;;; renombrar un campo de entrada si. La calcula solo esta funcion, al
;;;; generar; los documentos la llevan escrita y la copian al devolver.
;;;;
;;;; El formato (el JSON, su lectura y su escritura) vive en el sistema
;;;; situacion/portabilidad. Aqui solo esta lo que una arquitectura necesita
;;;; saber para emitir un documento capaz de devolver sus datos.

(in-package #:situacion.protocolo)

(defparameter +formato-de-datos+ "datos-de-situacion"
  "Como se llama el formato neutral. Va en cada archivo de datos, y es la
   marca por la que se reconoce uno.")

(defparameter +version-de-datos+ 1
  "La version del formato neutral. Sube si cambia su forma.")

(defun derivada-de-otra-p (coleccion)
  "Cierto si las filas de COLECCION se calculan a partir de otra coleccion
   (:UNA-FILA-POR) o son la unica fila de un resumen (:UNA-SOLA-FILA). Esas
   no se escriben en ningun sitio, y no viajan."
  (and (consp (nucleo:origen coleccion))
       (member (first (nucleo:origen coleccion)) '(:una-fila-por :una-sola-fila))
       t))

(defun colecciones-que-viajan (situacion)
  "Las colecciones de SITUACION cuyas filas forman parte de los datos, en
   orden de declaracion."
  (remove-if #'derivada-de-otra-p (nucleo:colecciones situacion)))

(defun campos-que-viajan (coleccion)
  "Los campos fijos y de entrada de COLECCION, en orden de declaracion."
  (remove :derivado (nucleo:campos coleccion) :key #'nucleo:rol))

(defun parametros-que-viajan (situacion)
  "Los parametros de entrada de SITUACION, en orden de declaracion."
  (remove-if-not (lambda (p) (eq (nucleo:rol p) :entrada))
                 (nucleo:parametros situacion)))

(defun algo-que-devolver-p (situacion)
  "Cierto si en un documento de SITUACION se puede escribir algo: un campo
   de entrada, una fila nueva de una coleccion que crece o un parametro de
   entrada. Una descripcion de solo lectura no tiene nada que devolver, y
   no pide CON-DEVOLUCION-DE-DATOS."
  (and (or (some (lambda (c) (or (nucleo:campos-de-rol c :entrada)
                                 (eq (nucleo:crecimiento c) :crece)))
                 (colecciones-que-viajan situacion))
           (parametros-que-viajan situacion))
       t))

(defun nombre-de-dato (simbolo)
  "Como se escribe en el formato neutral el nombre de una coleccion, un
   campo o un parametro: en minusculas, como lo escriben el plano del libro
   y la pagina."
  (string-downcase (symbol-name simbolo)))

(defun forma-de-los-datos (situacion)
  "El texto canonico que resume la forma de los datos de SITUACION: lo que
   la huella resume. Cada pieza va con su nombre y su tipo, separadas por
   signos que no pueden aparecer en un nombre del lenguaje."
  (with-output-to-string (s)
    (format s "situacion=~a" (nombre-de-dato (nucleo:nombre situacion)))
    (dolist (p (parametros-que-viajan situacion))
      (format s ";p:~a:~(~a~)" (nombre-de-dato (nucleo:nombre p))
              (or (nucleo:tipo p) :texto)))
    (dolist (c (colecciones-que-viajan situacion))
      (format s ";c:~a" (nombre-de-dato (nucleo:nombre c)))
      (dolist (campo (campos-que-viajan c))
        (format s ";f:~a:~(~a~)" (nombre-de-dato (nucleo:nombre campo))
                (or (nucleo:tipo campo) :texto))))))

(defun huella-de-los-datos (situacion)
  "La huella de la forma de los datos de SITUACION: ocho cifras
   hexadecimales, el FNV-1a de 32 bits de FORMA-DE-LOS-DATOS.

   No es una firma criptografica ni lo pretende: sirve para que un documento
   reconozca unos datos que no son de su descripcion, no para protegerse de
   nadie."
  (let ((h #x811c9dc5))
    (loop for c across (forma-de-los-datos situacion)
          do (setf h (logand #xffffffff (* (logxor h (char-code c)) #x01000193))))
    (format nil "~(~8,'0x~)" h)))
