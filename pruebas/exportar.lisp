;;;; Pruebas de la exportacion en un paso.
;;;;
;;;; EXPORTAR tiene que dejar en la carpeta pedida el texto, la pagina y el
;;;; libro, y nada mas: ni el plano ni los oraculos. El libro lo escribe
;;;; Python de verdad, asi que la prueba necesita python3 con openpyxl, igual
;;;; que el resto de la cadena del Excel.

(in-package #:situacion.pruebas)

(defun carpeta-temporal-de-exportacion ()
  "Una carpeta nueva y vacia dentro del directorio temporal."
  (uiop:ensure-directory-pathname
   (merge-pathnames (format nil "situacion-exportar-~d-~d"
                            (get-universal-time) (random 1000000))
                    (uiop:temporary-directory))))

(defun libro-valido-p (libro)
  "Verdadero si openpyxl abre LIBRO y tiene al menos una hoja."
  (eql 0 (nth-value 2 (uiop:run-program
                       (list "python3" "-c"
                             "import sys, openpyxl; sys.exit(0 if openpyxl.load_workbook(sys.argv[1]).sheetnames else 1)"
                             (uiop:native-namestring libro))
                       :output nil :error-output nil :ignore-error-status t))))

(defun nombres-en (carpeta)
  "Los nombres de los archivos de CARPETA, ordenados."
  (sort (mapcar #'file-namestring (uiop:directory-files carpeta)) #'string<))

(definir-prueba exportar-escribe-los-tres-y-nada-mas
    "Exportar: una llamada deja .txt, .html y un .xlsx valido, sin intermedios"
  (let ((carpeta (carpeta-temporal-de-exportacion)))
    (unwind-protect
         (let ((rutas (let ((*standard-output* (make-broadcast-stream)))
                        (situacion.demostracion:exportar
                         (situacion.lenguaje:situacion-llamada "CASO-COMPRAS")
                         (datos-del-caso "DATOS-DE-COMPRAS")
                         :en carpeta))))
           (comprobar (= 3 (length rutas)) "devuelve las tres rutas")
           (comprobar (every #'probe-file rutas) "las tres rutas existen")
           (comprobar (equal (nombres-en carpeta)
                             '("caso-compras.html" "caso-compras.txt" "caso-compras.xlsx"))
                      "la carpeta tiene ~s" (nombres-en carpeta))
           (comprobar (libro-valido-p (third rutas))
                      "openpyxl abre el libro"))
      (uiop:delete-directory-tree carpeta :validate t :if-does-not-exist :ignore))))

(definir-prueba exportar-acepta-nombres
    "Exportar: la situacion y los datos se pueden dar por su nombre"
  (let ((carpeta (carpeta-temporal-de-exportacion)))
    (unwind-protect
         (let ((*standard-output* (make-broadcast-stream)))
           (situacion.demostracion:exportar "caso-notas" "datos-de-notas"
                                            :en carpeta :nombre "notas")
           (comprobar (equal (nombres-en carpeta)
                             '("notas.html" "notas.txt" "notas.xlsx"))
                      "la carpeta tiene ~s" (nombres-en carpeta)))
      (uiop:delete-directory-tree carpeta :validate t :if-does-not-exist :ignore))))
