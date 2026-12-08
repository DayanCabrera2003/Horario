;;;; Los datos de una situacion en el formato neutral, y de vuelta.
;;;;
;;;; El formato neutral es un objeto de JSON con lo que se escribe en un
;;;; documento: las filas de cada coleccion que viaja, con sus campos fijos y
;;;; de entrada, y los valores de los parametros de entrada. Que viaja lo
;;;; decide el protocolo (protocolo/devolucion.lisp); aqui solo se escribe y
;;;; se lee. Ejemplo, la carga docente de la leccion 4 del tutorial:
;;;;
;;;;   {"formato": "datos-de-situacion", "version": 1,
;;;;    "situacion": "carga", "huella": "5d1c09e2",
;;;;    "parametros": {"tope": 18},
;;;;    "colecciones": {
;;;;      "profesores": [{"nombre": "Rosa Perez", "categoria": "Titular",
;;;;                      "tutorias": 4}, ...],
;;;;      "asignaciones": [...]}}
;;;;
;;;; Cada valor va como lo representa el nucleo: un numero como numero, una
;;;; fecha como "AAAA-MM-DD", una hora como "HH:MM", un booleano como "si" o
;;;; "no", y un vacio como null. Cada fila lleva todos los campos que viajan,
;;;; vacios incluidos, en el orden de declaracion; las filas van en el orden
;;;; del documento, que es el del nucleo.
;;;;
;;;; Al leer se comprueba todo lo que puede hacer que unos datos se carguen
;;;; mal sin que nadie lo note: que el archivo sea de este formato, que su
;;;; huella sea la de la descripcion, que no falte ni sobre ninguna
;;;; coleccion, campo o parametro. Un fallo es un DATOS-AJENOS con un mensaje
;;;; que dice que esta mal, para quien genera desde la terminal.

(in-package #:situacion.portabilidad)

(define-condition datos-ajenos (error)
  ((mensaje :initarg :mensaje :reader mensaje-de-datos-ajenos))
  (:report (lambda (c s) (format s "~a" (mensaje-de-datos-ajenos c))))
  (:documentation
   "Unos datos que no se pueden cargar en una situacion: son de otra
    descripcion, o traen algo que ella no declara."))

(defun rechazar (formato &rest argumentos)
  (error 'datos-ajenos :mensaje (apply #'format nil formato argumentos)))

;;; ---------------------------------------------------------------------
;;; De los datos al formato neutral
;;; ---------------------------------------------------------------------

(defun valor-neutral (valor)
  "VALOR, ya normalizado por el nucleo, como valor de JSON: el vacio es
   null. Un booleano ya es \"si\" o \"no\" (NUCLEO:NORMALIZAR-VALOR)."
  (cond ((nucleo:vacio-p valor) :nulo)
        ((or (stringp valor) (realp valor)) valor)
        (t (princ-to-string valor))))

(defun fila-neutral (coleccion fila)
  "Una fila del entorno como objeto con los campos que viajan de COLECCION."
  (objeto (loop for campo in (protocolo:campos-que-viajan coleccion)
                collect (cons (protocolo:nombre-de-dato (nucleo:nombre campo))
                              (valor-neutral
                               (gethash (nucleo:nombre campo) (nucleo:valores fila)))))))

(defun datos-a-neutral (situacion datos)
  "El arbol del formato neutral con DATOS y los valores de los parametros
   de entrada de SITUACION.

   Las filas salen del entorno del nucleo y no de DATOS tal cual: asi van
   normalizadas (un T es \"si\", un flotante simple es el doble que se
   escribio) y en el orden de la coleccion, como las presentan los
   documentos."
  (let ((entorno (nucleo:hacer-entorno situacion datos)))
    (objeto
     (list (cons "formato" protocolo:+formato-de-datos+)
           (cons "version" protocolo:+version-de-datos+)
           (cons "situacion" (protocolo:nombre-de-dato (nucleo:nombre situacion)))
           (cons "huella" (protocolo:huella-de-los-datos situacion))
           (cons "parametros"
                 (objeto (loop for p in (protocolo:parametros-que-viajan situacion)
                               collect (cons (protocolo:nombre-de-dato (nucleo:nombre p))
                                             (valor-neutral
                                              (nucleo:normalizar-valor (nucleo:valor p)))))))
           (cons "colecciones"
                 (objeto (loop for c in (protocolo:colecciones-que-viajan situacion)
                               collect (cons (protocolo:nombre-de-dato (nucleo:nombre c))
                                             (coerce (loop for fila in (nucleo:filas-de
                                                                        entorno (nucleo:nombre c))
                                                           collect (fila-neutral c fila))
                                                     'simple-vector)))))))))

(defun escribir-datos-neutrales (situacion datos destino)
  "Escribe en el archivo DESTINO los datos de SITUACION en el formato
   neutral. Devuelve DESTINO."
  (with-open-file (flujo destino :direction :output :if-exists :supersede
                                 :if-does-not-exist :create :external-format :utf-8)
    (escribir-json (datos-a-neutral situacion datos) flujo)
    (terpri flujo))
  destino)

;;; ---------------------------------------------------------------------
;;; Del formato neutral a los datos
;;; ---------------------------------------------------------------------

(defun valor-de-datos (valor donde)
  "Un valor de JSON como valor de los datos, o NIL si es null. Un true o un
   false de JSON (los puede escribir quien prepare el archivo a mano) son
   \"si\" y \"no\", como el nucleo representa un booleano. DONDE dice de que
   campo es, para el mensaje."
  (cond ((eq valor :nulo) nil)
        ((eq valor :verdadero) "si")
        ((eq valor :falso) "no")
        ((or (stringp valor) (realp valor)) valor)
        (t (rechazar "El valor de ~a no es ni un texto, ni un numero, ni null." donde))))

(defun exigir-objeto (valor que)
  (unless (objeto-p valor)
    (rechazar "~a tiene que ser un objeto de JSON ({...})." que))
  valor)

(defun nombres-sobrantes (objeto validos)
  "Las claves de OBJETO que no estan en VALIDOS."
  (remove-if (lambda (clave) (member clave validos :test #'string=))
             (mapcar #'car (objeto-pares objeto))))

(defun comprobar-cabecera (situacion arbol)
  "Falla si ARBOL no es un archivo del formato neutral de SITUACION."
  (exigir-objeto arbol "El archivo de datos")
  (unless (equal (valor-en arbol "formato") protocolo:+formato-de-datos+)
    (rechazar "El archivo no es de datos de una situacion: le falta ~
               \"formato\": ~s." protocolo:+formato-de-datos+))
  (let ((version (valor-en arbol "version")))
    (unless (eql version protocolo:+version-de-datos+)
      (rechazar "El archivo es de la version ~a del formato, y aqui se lee la ~a."
                version protocolo:+version-de-datos+)))
  (let ((nombre (protocolo:nombre-de-dato (nucleo:nombre situacion)))
        (suya (protocolo:huella-de-los-datos situacion))
        (trae (valor-en arbol "huella"))
        (de (valor-en arbol "situacion")))
    (unless (equal trae suya)
      (rechazar "Estos datos son de otra descripcion: traen la huella ~a~@[ (de ~a)~] ~
                 y ~a tiene la huella ~a. La huella cambia si cambian las colecciones, ~
                 los campos que se escriben o los parametros de entrada."
                (if (stringp trae) trae "(ninguna)") (and (stringp de) de) nombre suya))))

(defun fila-de-datos (coleccion objeto donde)
  "Una fila del archivo como fila de datos: lista de (CAMPO . VALOR), sin
   los vacios. Falla si trae un campo que no viaja."
  (exigir-objeto objeto (format nil "Cada fila de ~a" donde))
  (let* ((campos (protocolo:campos-que-viajan coleccion))
         (validos (mapcar (lambda (c) (protocolo:nombre-de-dato (nucleo:nombre c))) campos))
         (sobran (nombres-sobrantes objeto validos)))
    (when sobran
      (rechazar "Una fila de ~a trae ~{~a~^, ~}, que no se escribe en esa coleccion. ~
                 Se escriben: ~{~a~^, ~}." donde sobran validos))
    (loop for campo in campos
          for nombre = (protocolo:nombre-de-dato (nucleo:nombre campo))
          for valor = (valor-de-datos (valor-en objeto nombre :nulo)
                                      (format nil "~a.~a" donde nombre))
          unless (null valor)
            collect (cons (nucleo:nombre campo) valor))))

(defun colecciones-de-datos (situacion arbol)
  "Los datos, como los recibe MATERIALIZAR, a partir de la parte
   \"colecciones\" de ARBOL."
  (let* ((colecciones (exigir-objeto (valor-en arbol "colecciones" (objeto))
                                     "\"colecciones\""))
         (que-viajan (protocolo:colecciones-que-viajan situacion))
         (validas (mapcar (lambda (c) (protocolo:nombre-de-dato (nucleo:nombre c)))
                          que-viajan))
         (sobran (nombres-sobrantes colecciones validas)))
    (when sobran
      (rechazar "El archivo trae ~{~a~^, ~}, que no es una coleccion que se escriba ~
                 en ~(~a~). Se escriben: ~{~a~^, ~}."
                sobran (nucleo:nombre situacion) validas))
    (loop for c in que-viajan
          for nombre = (protocolo:nombre-de-dato (nucleo:nombre c))
          for filas = (multiple-value-bind (v esta) (valor-en colecciones nombre)
                        (unless esta (rechazar "Al archivo le falta la coleccion ~a." nombre))
                        v)
          do (unless (and (vectorp filas) (not (stringp filas)))
               (rechazar "La coleccion ~a tiene que ser una lista de filas ([...])." nombre))
          collect (cons (nucleo:nombre c)
                        (loop for f across filas collect (fila-de-datos c f nombre))))))

(defun valores-de-parametros (situacion arbol)
  "Los valores de los parametros de ARBOL, como lista de (PARAMETRO .
   VALOR). Falla si trae uno que no es de entrada: uno fijo es parte de la
   descripcion, y cambiarlo desde un archivo de datos la cambiaria a
   escondidas."
  (let* ((parametros (exigir-objeto (valor-en arbol "parametros" (objeto)) "\"parametros\""))
         (de-entrada (protocolo:parametros-que-viajan situacion))
         (validos (mapcar (lambda (p) (protocolo:nombre-de-dato (nucleo:nombre p))) de-entrada)))
    (dolist (nombre (nombres-sobrantes parametros validos))
      (let ((p (nucleo:parametro-llamado situacion (nucleo:nombrar nombre))))
        (if p
            (rechazar "El parametro ~a es fijo: es parte de la descripcion y no se ~
                       cambia desde un archivo de datos." nombre)
            (rechazar "~(~a~) no tiene ningun parametro llamado ~a."
                      (nucleo:nombre situacion) nombre))))
    (loop for p in de-entrada
          for nombre = (protocolo:nombre-de-dato (nucleo:nombre p))
          for (valor esta) = (multiple-value-list (valor-en parametros nombre))
          when esta
            collect (cons p (valor-de-datos valor nombre)))))

(defun situacion-con-parametros (situacion valores)
  "Una copia de SITUACION en la que cada parametro de VALORES, una lista de
   (PARAMETRO . VALOR), vale VALOR. SITUACION no cambia.

   Un parametro de entrada vuelve asi con el valor que tenia en el documento:
   es lo que se escribe en la celda o el control al generar, y lo que leen
   el evaluador y los documentos nuevos."
  (if (null valores)
      situacion
      (nucleo:hacer-situacion
       :nombre (nucleo:nombre situacion)
       :etiqueta (nucleo:etiqueta situacion)
       :colecciones (nucleo:colecciones situacion)
       :marcas (nucleo:marcas situacion)
       :vistas (nucleo:vistas situacion)
       :parametros (loop for p in (nucleo:parametros situacion)
                         for par = (assoc p valores)
                         collect (if par
                                     (nucleo:hacer-parametro
                                      :nombre (nucleo:nombre p) :etiqueta (nucleo:etiqueta p)
                                      :tipo (nucleo:tipo p) :rol (nucleo:rol p)
                                      :valor (cdr par))
                                     p)))))

(defun neutral-a-datos (situacion arbol)
  "Los datos que trae ARBOL, un archivo del formato neutral ya leido, para
   SITUACION. Devuelve dos valores: los datos, como los recibe
   MATERIALIZAR, y la situacion con los parametros de entrada que trae el
   archivo (SITUACION-CON-PARAMETROS).

   Falla con DATOS-AJENOS si el archivo no es de esta descripcion o trae
   algo que ella no declara. Los datos pasan ademas por el nucleo, que
   comprueba lo suyo, antes de devolverlos."
  (comprobar-cabecera situacion arbol)
  (let* ((datos (colecciones-de-datos situacion arbol))
         (con-parametros (situacion-con-parametros
                          situacion (valores-de-parametros situacion arbol))))
    (nucleo:hacer-entorno con-parametros datos)
    (values datos con-parametros)))

(defun leer-datos-neutrales (situacion ruta)
  "Lee el archivo de datos RUTA para SITUACION. Devuelve los datos y la
   situacion con sus parametros, como NEUTRAL-A-DATOS."
  (neutral-a-datos situacion (leer-json-de-archivo ruta)))
