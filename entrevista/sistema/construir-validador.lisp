;;;; Construye el ejecutable del validador.
;;;;
;;;; Uso: sbcl --non-interactive --load construir-validador.lisp RAIZ SALIDA
;;;; RAIZ es la carpeta del repositorio Horario; SALIDA, el ejecutable. Carga
;;;; solo el lenguaje, el analisis y los paquetes de casos y corpus (para que
;;;; los modelos escriban en un paquete que ya usa el lenguaje), y guarda una
;;;; imagen para que cada validacion arranque en una fraccion de segundo.

(require :asdf)

(let* ((argumentos (uiop:command-line-arguments))
       (raiz (uiop:ensure-directory-pathname (first argumentos)))
       (salida (second argumentos)))
  (asdf:initialize-source-registry
   (list :source-registry (list :directory raiz) :ignore-inherited-configuration))
  (asdf:load-system "situacion/lenguaje")
  (asdf:load-system "situacion/analisis")
  (asdf:load-system "situacion/casos")
  (let ((aqui (or *load-truename* *default-pathname-defaults*)))
    (load (merge-pathnames "validador.lisp" aqui))
    (load (merge-pathnames "evaluar-ejemplos.lisp" aqui)))
  (sb-ext:save-lisp-and-die salida
                            :executable t
                            :toplevel (intern "PRINCIPAL" "NLBENCH")))
