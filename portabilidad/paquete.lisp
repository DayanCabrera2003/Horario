;;;; Paquete de la portabilidad entre materializaciones.
;;;;
;;;; Los datos de una situacion, escritos en un archivo: el formato neutral.
;;;; Es lo que permite llevar el trabajo de un documento a otro. Se escribe
;;;; en la hoja de calculo, la hoja de calculo devuelve sus datos en este
;;;; formato, y con ellos se genera la pagina; o al reves.
;;;;
;;;; Aqui viven dos cosas, cada una en su archivo:
;;;;
;;;;   json.lisp              un lector y un escritor de JSON minimos y
;;;;                          propios: el sistema no tiene dependencias.
;;;;   datos-neutrales.lisp   de los datos de una situacion al arbol del
;;;;                          formato neutral, y de vuelta, con sus
;;;;                          comprobaciones.
;;;;
;;;; Lo que viaja y la huella no se deciden aqui sino en el protocolo
;;;; (protocolo/devolucion.lisp), porque las arquitecturas lo necesitan para
;;;; emitir y una arquitectura solo ve el protocolo. Este sistema depende del
;;;; nucleo y del protocolo, y ninguna arquitectura depende de el: lo usan la
;;;; demostracion, las pruebas y quien quiera generar desde un archivo de
;;;; datos.

(defpackage #:situacion.portabilidad
  (:use #:common-lisp)
  (:nicknames #:portabilidad)
  (:documentation
   "El formato neutral de los datos de una situacion: escribirlo, leerlo y
    convertirlo en los datos que recibe MATERIALIZAR.")
  (:export
   ;; JSON
   #:leer-json #:leer-json-de-archivo #:escribir-json #:json-a-cadena
   #:json-mal-formado #:objeto #:objeto-p #:objeto-pares #:valor-en
   ;; El formato neutral
   #:datos-a-neutral #:escribir-datos-neutrales
   #:neutral-a-datos #:leer-datos-neutrales
   #:situacion-con-parametros
   #:datos-ajenos))
