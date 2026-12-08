;;;; El esquema de los datos de una situacion, para quien los importa.
;;;;
;;;; Una sola responsabilidad: escribir en un archivo JSON lo que un programa
;;;; de fuera necesita saber para convertir unas tablas (una hoja de calculo,
;;;; unos CSV) en el formato neutral de los datos de una situacion, sin saber
;;;; leer Lisp. Lo usa materializador/importar_tabla.py.
;;;;
;;;; Que dice el esquema:
;;;;
;;;;   - el nombre de la situacion, la huella de la forma de sus datos y el
;;;;     nombre y la version del formato neutral, para que el importador los
;;;;     copie tal cual en el archivo que produce;
;;;;   - de cada parametro de entrada, su nombre, su etiqueta, su tipo y su
;;;;     valor en la descripcion (el que se usa si las tablas no traen otro);
;;;;   - de cada coleccion que viaja, su nombre, su etiqueta, su clave, si
;;;;     crece, y de cada campo que viaja su nombre, su etiqueta, su tipo y su
;;;;     rol. Ademas, el nombre y la etiqueta de sus campos derivados: no
;;;;     viajan, pero una hoja de calculo de verdad suele traer esas columnas
;;;;     (un total, una suma) y el importador las reconoce para saltarlas en
;;;;     vez de tomarlas por columnas desconocidas.
;;;;
;;;; Que viaja y la huella no se deciden aqui: se piden al protocolo
;;;; (protocolo/devolucion.lisp), que es la regla que comparten todas las
;;;; arquitecturas. Asi un archivo importado de unos CSV es indistinguible de
;;;; uno devuelto por el Excel o por la pagina.
;;;;
;;;; Se reutiliza el serializador JSON de la arquitectura de Excel, como hace
;;;; el resto de la demostracion: no es una dependencia del nucleo, solo una
;;;; comodidad.

(in-package #:situacion.demostracion)

(defun texto-o-nulo (valor)
  "VALOR tal cual si es una cadena; NIL (null en JSON) si no lo hay."
  (and (stringp valor) (plusp (length valor)) valor))

(defun esquema-de-campo (campo)
  "Lo que el importador necesita de un campo que viaja."
  (list (cons "nombre" (protocolo:nombre-de-dato (nucleo:nombre campo)))
        (cons "etiqueta" (texto-o-nulo (nucleo:etiqueta campo)))
        (cons "tipo" (string-downcase (symbol-name (or (nucleo:tipo campo) :texto))))
        (cons "rol" (string-downcase (symbol-name (nucleo:rol campo))))))

(defun esquema-de-derivado (campo)
  "De un campo derivado basta con reconocer su columna: nombre y etiqueta."
  (list (cons "nombre" (protocolo:nombre-de-dato (nucleo:nombre campo)))
        (cons "etiqueta" (texto-o-nulo (nucleo:etiqueta campo)))))

(defun esquema-de-coleccion (coleccion)
  "Lo que el importador necesita de una coleccion que viaja."
  (list (cons "nombre" (protocolo:nombre-de-dato (nucleo:nombre coleccion)))
        (cons "etiqueta" (texto-o-nulo (nucleo:etiqueta coleccion)))
        (cons "clave" (situacion.excel::lista
                       (mapcar #'protocolo:nombre-de-dato (nucleo:clave coleccion))))
        (cons "crece" (if (eq (nucleo:crecimiento coleccion) :crece) t :false))
        (cons "campos" (situacion.excel::lista
                        (mapcar #'esquema-de-campo
                                (protocolo:campos-que-viajan coleccion))))
        (cons "derivados" (situacion.excel::lista
                           (mapcar #'esquema-de-derivado
                                   (nucleo:campos-de-rol coleccion :derivado))))))

(defun esquema-de-parametro (parametro)
  "Lo que el importador necesita de un parametro de entrada."
  (list (cons "nombre" (protocolo:nombre-de-dato (nucleo:nombre parametro)))
        (cons "etiqueta" (texto-o-nulo (nucleo:etiqueta parametro)))
        (cons "tipo" (string-downcase (symbol-name (or (nucleo:tipo parametro) :texto))))
        (cons "valor" (nucleo:valor parametro))))

(defun esquema-de-los-datos (situacion)
  "El esquema de SITUACION como arbol que entiende el serializador JSON."
  (list (cons "formato" protocolo:+formato-de-datos+)
        (cons "version" protocolo:+version-de-datos+)
        (cons "situacion" (protocolo:nombre-de-dato (nucleo:nombre situacion)))
        (cons "huella" (protocolo:huella-de-los-datos situacion))
        (cons "parametros" (situacion.excel::lista
                            (mapcar #'esquema-de-parametro
                                    (protocolo:parametros-que-viajan situacion))))
        (cons "colecciones" (situacion.excel::lista
                             (mapcar #'esquema-de-coleccion
                                     (protocolo:colecciones-que-viajan situacion))))))

(defun escribir-esquema-de-datos (situacion destino)
  "Escribe en DESTINO (una ruta o un flujo) el esquema de los datos de
   SITUACION. Devuelve DESTINO."
  (situacion.excel::escribir-plano (esquema-de-los-datos situacion) destino))
