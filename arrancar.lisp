;;;; Arranque en una linea.
;;;;
;;;; Desde el prompt de SBCL, en cualquier carpeta:
;;;;
;;;;   (load "/ruta/a/Horario/arrancar.lisp")
;;;;
;;;; o al lanzar SBCL:
;;;;
;;;;   sbcl --load /ruta/a/Horario/arrancar.lisp
;;;;
;;;; Deja cargados el lenguaje, el analisis y las tres salidas, y pasa al
;;;; paquete SITUACION.CASOS, donde viven las descripciones propias. Ahi se
;;;; puede escribir directamente:
;;;;
;;;;   (load "tutoriales/situaciones/leccion-1.lisp")
;;;;   (exportar carga datos-de-carga)
;;;;
;;;; Hace lo mismo que el paso 1 de la leccion 1 del tutorial, sin tener que
;;;; escribir la configuracion de ASDF ni estar en la carpeta del repositorio.

(require :asdf)

;;; ASDF busca el sistema en la carpeta donde esta este archivo, y la pone
;;; delante de cualquier otra configuracion. Asi se carga siempre el codigo
;;; de esta copia del repositorio aunque haya otras en la maquina.
(let ((raiz (uiop:pathname-directory-pathname (or *load-truename* *load-pathname*))))
  (asdf:initialize-source-registry
   (list :source-registry (list :directory raiz) :inherit-configuration)))

;;; La primera vez compila todo y tarda; los avisos de compilacion no le
;;; dicen nada a quien solo quiere usar el lenguaje, asi que se callan.
(handler-bind ((warning #'muffle-warning))
  (asdf:load-system :situacion/demostracion))

;;; EXPORTAR se usa desde SITUACION.CASOS sin prefijo. Solo se importa si el
;;; nombre esta libre, para no pisar nada que el usuario haya definido.
(let ((existente (find-symbol "EXPORTAR" '#:situacion.casos)))
  (when (or (null existente)
            (eq existente 'situacion.demostracion:exportar))
    (import 'situacion.demostracion:exportar '#:situacion.casos)))

;;; LOAD devuelve *PACKAGE* a su valor anterior al terminar, asi que un
;;; IN-PACKAGE aqui no duraria. En el REPL de SBCL se cambia el paquete
;;; justo antes de leer la siguiente linea, una sola vez. En SLIME o Sly el
;;; paquete del REPL lo lleva Emacs: alli se cambia con ,in-package.
(if (or (find-package '#:swank) (find-package '#:slynk))
    (format t "~&Listo. Para usar las descripciones: ,in-package situacion.casos~%")
    (let ((leer-original sb-int:*repl-read-form-fun*))
      (setf sb-int:*repl-read-form-fun*
            (lambda (entrada salida)
              (setf sb-int:*repl-read-form-fun* leer-original
                    *package* (find-package '#:situacion.casos))
              (funcall leer-original entrada salida)))
      (format t "~&Listo. Paquete: SITUACION.CASOS. Prueba:
  (load \"~atutoriales/situaciones/leccion-1.lisp\")
  (exportar carga datos-de-carga)~%"
              (uiop:native-namestring (asdf:system-source-directory "situacion")))))
