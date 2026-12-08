;;;; Exportar una situacion en un solo paso.
;;;;
;;;; Para ver una situacion propia hacen falta cuatro cosas: materializar el
;;;; texto, materializar la pagina, materializar el plano del libro y pasarle
;;;; ese plano a Python para que escriba el .xlsx. EXPORTAR hace las cuatro de
;;;; una vez, desde el mismo SBCL, y no deja nada intermedio en la carpeta de
;;;; salida: el plano se escribe en un archivo temporal que se borra al
;;;; terminar.
;;;;
;;;; A diferencia de GENERAR, no escribe los oraculos de verificacion
;;;; (-esperado, -cruces, -vistas): esos los usan los verificadores del
;;;; repositorio, no quien quiere ver su situacion.
;;;;
;;;; EXPORTAR-ARCHIVO es la misma operacion a partir del archivo de la
;;;; descripcion. La usan quienes no estan dentro de un REPL: el comando de
;;;; Emacs y cualquier guion que lance sbcl aparte.

(in-package #:situacion.demostracion)

;;; --- El materializador de Python ---

(define-condition materializador-no-disponible (error)
  ((motivo :initarg :motivo :reader motivo-de-materializador))
  (:report (lambda (condicion flujo)
             (format flujo "No se puede escribir el libro de Excel: ~a"
                     (motivo-de-materializador condicion))))
  (:documentation
   "Falta python3 o falta openpyxl. Se senala antes de generar nada, para no
    dejar una exportacion a medias."))

(defun guion-del-materializador ()
  "La ruta de materializador/materializar.py dentro del repositorio cargado.
   Se calcula a partir de donde ASDF encontro el sistema, asi que no depende
   de la carpeta desde donde se llame."
  (asdf:system-relative-pathname "situacion" "materializador/materializar.py"))

(defun comprobar-materializador ()
  "Comprueba que hay python3 y que tiene openpyxl. Si no, senala
   MATERIALIZADOR-NO-DISPONIBLE con lo que hay que hacer."
  (let ((codigo
          (handler-case
              (nth-value 2 (uiop:run-program '("python3" "-c" "import openpyxl")
                                             :output nil :error-output nil
                                             :ignore-error-status t))
            (error ()
              (error 'materializador-no-disponible
                     :motivo "no se encontro el programa python3. Instala Python 3.")))))
    (unless (eql codigo 0)
      (error 'materializador-no-disponible
             :motivo "python3 no tiene la biblioteca openpyxl. Instalala con
  pip install openpyxl   (o el paquete python3-openpyxl de tu sistema)."))))

(defun escribir-libro (plano libro)
  "Convierte el plano PLANO en el libro LIBRO llamando al materializador.
   Si Python falla, senala un error con lo que Python escribio."
  (multiple-value-bind (salida errores codigo)
      (uiop:run-program (list "python3"
                              (uiop:native-namestring (guion-del-materializador))
                              (uiop:native-namestring plano)
                              (uiop:native-namestring libro))
                        :output nil :error-output :string
                        :ignore-error-status t)
    (declare (ignore salida))
    (unless (eql codigo 0)
      (error "El materializador de Python fallo al escribir ~a:~%~a"
             (uiop:native-namestring libro) errores))))

;;; --- Rutas y nombres ---

(defun carpeta-absoluta (carpeta)
  "CARPETA como directorio absoluto. Una ruta relativa se lee desde la
   carpeta de trabajo del Lisp (la que cambia ,cd en SLIME o Sly)."
  (let ((directorio (uiop:ensure-directory-pathname carpeta)))
    (if (uiop:absolute-pathname-p directorio)
        directorio
        (uiop:merge-pathnames*
         directorio
         (if (uiop:absolute-pathname-p *default-pathname-defaults*)
             *default-pathname-defaults*
             (uiop:getcwd))))))

(defun buscar-variable (nombre)
  "El valor de la variable llamada NOMBRE (un texto). Se busca primero en
   SITUACION.CASOS, que es el paquete de las descripciones propias, y luego
   en el paquete actual."
  (let ((simbolo (loop for paquete in (list (find-package '#:situacion.casos)
                                            *package*)
                       for encontrado = (and paquete
                                             (find-symbol (string-upcase nombre)
                                                          paquete))
                       when (and encontrado (boundp encontrado))
                         return encontrado)))
    (unless simbolo
      (error "No hay ninguna variable llamada ~a. Revisa el nombre: es lo que
va despues de DEFSITUACION o de DEFPARAMETER." nombre))
    (symbol-value simbolo)))

(defun resolver (designador)
  "Acepta el objeto, el simbolo de la variable o su nombre en texto. Con el
   simbolo o el nombre se lee el valor en el momento de la llamada, asi que
   tras volver a evaluar un DEFSITUACION se usa la version nueva."
  (typecase designador
    (string (buscar-variable designador))
    ((and symbol (not null))
     (if (boundp designador)
         (symbol-value designador)
         (buscar-variable (symbol-name designador))))
    (t designador)))

;;; --- La exportacion ---

(defun exportar (situacion datos &key (en "salida/") nombre abrir)
  "Escribe el texto (.txt), la pagina (.html) y el libro (.xlsx) de
   SITUACION con DATOS en la carpeta EN, e imprime el analisis, los informes
   de conformidad y las rutas. Devuelve la lista de las tres rutas.

   SITUACION y DATOS pueden ser los valores, los simbolos de sus variables
   ('carga) o sus nombres (\"carga\"). NOMBRE es el prefijo de los archivos;
   por omision, el nombre de la situacion. Con ABRIR, abre la pagina con
   xdg-open al terminar.

   Ejemplo:  (exportar carga datos-de-carga :en \"salida/\")"
  (let* ((situacion (resolver situacion))
         (datos (resolver datos)))
    (unless (typep situacion 'nucleo:situacion)
      (error "~s no es una situacion. El primer argumento es lo que va despues
de DEFSITUACION." situacion))
    (comprobar-materializador)
    (let* ((carpeta (ensure-directories-exist (carpeta-absoluta en)))
           (prefijo (or nombre (string-downcase
                                (symbol-name (nucleo:nombre situacion)))))
           (texto (merge-pathnames (format nil "~a.txt" prefijo) carpeta))
           (pagina (merge-pathnames (format nil "~a.html" prefijo) carpeta))
           (libro (merge-pathnames (format nil "~a.xlsx" prefijo) carpeta))
           (informes '()))
      (format t "~&~a~%~a~%~a~%" (make-string 70 :initial-element #\=)
              (nucleo:etiqueta situacion) (make-string 70 :initial-element #\=))
      ;; El analisis no depende del destino. Sus avisos se ensenan, pero no
      ;; detienen la exportacion; un error de verdad ya salta al cargar.
      (let ((problemas (nth-value 1 (analisis:analizar situacion))))
        (if problemas
            (format t "~&Analisis: ~d aviso(s)~%~a" (length problemas)
                    (analisis:informe-de-problemas problemas))
            (format t "~&Analisis: sin problemas.~%")))
      (push (nth-value 1 (protocolo:materializar (situacion.texto:hacer-texto)
                                                 situacion datos texto))
            informes)
      (push (nth-value 1 (protocolo:materializar (situacion.web:hacer-web)
                                                 situacion datos pagina))
            informes)
      ;; El plano solo existe mientras Python lo lee.
      (uiop:with-temporary-file (:pathname plano :type "json")
        (push (nth-value 1 (protocolo:materializar (situacion.excel:hacer-excel)
                                                   situacion datos plano))
              informes)
        (escribir-libro plano libro))
      (format t "~%")
      (dolist (informe (reverse informes))
        (protocolo:escribir-informe informe)
        (format t "~%"))
      (let ((rutas (list texto pagina libro)))
        (format t "Generado:~%~{  ~a~%~}" (mapcar #'uiop:native-namestring rutas))
        (when abrir
          (uiop:launch-program (list "xdg-open" (uiop:native-namestring pagina))
                               :output nil :error-output nil))
        rutas))))

(defun exportar-archivo (archivo situacion datos &key (en "salida/") abrir)
  "Carga ARCHIVO y exporta la situacion y los datos que se llaman SITUACION
   y DATOS (textos, como en generar.sh). Si algo falla -un error en la
   descripcion, un nombre que no existe, falta Python- escribe solo el
   mensaje, sin la traza, y devuelve NIL. Si todo va bien devuelve las rutas.

   Es la entrada para quien llama desde fuera de un REPL, como el comando
   situacion-generar de Emacs."
  (handler-case
      (progn
        (load archivo)
        (exportar situacion datos :en en :abrir abrir))
    (error (e)
      ;; Va a la salida normal y no a la de errores para que tambien lo
      ;; recoja el REPL de Emacs, que solo captura la normal.
      (format t "~&~%ERROR:~%~a~%" e)
      nil)))
