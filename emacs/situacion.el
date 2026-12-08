;;; situacion.el --- Generar los productos de una situacion desde Emacs  -*- lexical-binding: t; -*-

;;; Commentary:

;; Un solo comando, M-x situacion-generar, que desde el buffer del archivo
;; de una situacion escribe el texto (.txt), la pagina (.html) y el libro
;; (.xlsx) y ensena el informe en el buffer *situacion*.
;;
;; Instalacion, en el init de Emacs:
;;
;;   (load "/ruta/a/Horario/emacs/situacion.el")
;;
;; Uso: abrir el archivo .lisp de la situacion y M-x situacion-generar.
;; Los nombres de la situacion y de los datos se toman del propio archivo
;; (lo que va despues de DEFSITUACION y del DEFPARAMETER de los datos). Si
;; hay mas de uno, o ninguno, se preguntan. Con C-u delante se preguntan
;; siempre. Los archivos quedan en salida/, junto al archivo de la
;; situacion.
;;
;; Si hay un REPL de SLIME o de Sly conectado, se usa ese Lisp: la primera
;; vez carga el sistema y las siguientes es inmediato. Si no, se lanza un
;; sbcl aparte que carga el sistema, genera y termina.
;;
;; Por debajo llama a SITUACION.DEMOSTRACION:EXPORTAR-ARCHIVO, la misma
;; funcion que se puede usar desde el prompt de SBCL.

;;; Code:

;; seq-filter y seq-difference vienen de seq; string-empty-p, en Emacs
;; anteriores al 29, de subr-x.
(require 'seq)
(require 'subr-x)

(defgroup situacion nil
  "Generar los productos de una situacion del lenguaje situacion."
  :group 'tools
  :prefix "situacion-")

(defconst situacion--raiz-por-omision
  (when load-file-name
    (file-name-directory
     (directory-file-name (file-name-directory load-file-name))))
  "La carpeta del repositorio: la que contiene la carpeta emacs/ de donde
se cargo este archivo.")

(defcustom situacion-raiz situacion--raiz-por-omision
  "Carpeta del repositorio Horario, la que contiene arrancar.lisp."
  :type 'directory)

(defcustom situacion-sbcl "sbcl"
  "Programa de SBCL que se lanza cuando no hay un REPL conectado."
  :type 'string)

(defcustom situacion-carpeta-salida "salida/"
  "Carpeta donde quedan los archivos, relativa a la del archivo de la
situacion."
  :type 'string)

(defcustom situacion-abrir-pagina nil
  "Si no es nil, al terminar se abre la pagina con xdg-open."
  :type 'boolean)

(defconst situacion--nombre-del-buffer "*situacion*"
  "Buffer donde se ensena el informe.")

;; SLIME y Sly son opcionales: estas declaraciones solo evitan los avisos
;; del compilador cuando no estan instalados.
(declare-function slime-connected-p "slime")
(declare-function slime-eval-async "slime")
(declare-function sly-connected-p "sly")
(declare-function sly-eval-async "sly")

;;; --- Leer los nombres del archivo ---

(defun situacion--nombres-tras (cabeza)
  "Los nombres que siguen a (CABEZA en el buffer, fuera de comentarios y
textos, en el orden en que aparecen."
  (let ((patron (concat "(" (regexp-quote cabeza) "[ \t\n]+\\([^ \t\n()]+\\)"))
        (nombres '()))
    (save-excursion
      (save-restriction
        (widen)
        (goto-char (point-min))
        (while (re-search-forward patron nil t)
          ;; La posicion 8 de syntax-ppss dice si estamos en un comentario
          ;; o un texto; ahi un "(defsituacion" no cuenta.
          (unless (nth 8 (syntax-ppss (match-beginning 0)))
            (push (match-string-no-properties 1) nombres)))))
    (nreverse nombres)))

(defun situacion--elegir (pregunta candidatos preguntar)
  "Devuelve el unico de CANDIDATOS o, si hay varios, ninguno o PREGUNTAR no
es nil, lo pregunta con PREGUNTA ofreciendo el primero."
  (if (and (= (length candidatos) 1) (not preguntar))
      (car candidatos)
    (let ((elegido (completing-read
                    (if candidatos
                        (format "%s (por omision %s): " pregunta (car candidatos))
                      (format "%s: " pregunta))
                    candidatos nil nil nil nil (car candidatos))))
      (if (string-empty-p elegido)
          (user-error "Hace falta un nombre")
        elegido))))

(defun situacion--datos-candidatos ()
  "Los DEFPARAMETER del buffer, con los que se llaman datos-... primero.
Si solo hay uno que empiece por datos, solo ese."
  (let* ((todos (situacion--nombres-tras "defparameter"))
         (de-datos (seq-filter (lambda (n) (string-prefix-p "datos" (downcase n)))
                               todos)))
    (if (= (length de-datos) 1)
        de-datos
      (append de-datos (seq-difference todos de-datos)))))

;;; --- La llamada al Lisp ---

(defun situacion--forma (archivo situacion datos salida)
  "El texto de la llamada a EXPORTAR-ARCHIVO. Solo usa simbolos de
COMMON-LISP, para que se pueda leer aunque el sistema no este cargado
todavia; el sistema se carga dentro de la propia llamada si hace falta.
Devuelve verdadero si todo fue bien."
  (format (concat "(cl:progn"
                  " (cl:unless (cl:find-package \"SITUACION.DEMOSTRACION\")"
                  "   (cl:load %S))"
                  " (cl:funcall (cl:intern \"EXPORTAR-ARCHIVO\" \"SITUACION.DEMOSTRACION\")"
                  "   %S %S %S :en %S :abrir %s))")
          (expand-file-name "arrancar.lisp" situacion-raiz)
          archivo situacion datos salida
          (if situacion-abrir-pagina "cl:t" "cl:nil")))

(defun situacion--buffer-limpio (titulo)
  "Vacia el buffer del informe, escribe TITULO y lo ensena."
  (let ((buffer (get-buffer-create situacion--nombre-del-buffer)))
    (with-current-buffer buffer
      (special-mode)
      (let ((inhibit-read-only t))
        (erase-buffer)
        (insert titulo "\n\n")))
    (display-buffer buffer)
    buffer))

(defun situacion--quitar-ruido (buffer)
  "Borra de BUFFER las lineas de compilacion de SBCL, las que empiezan por
punto y coma: la primera vez que se carga el sistema son cientos."
  (when (buffer-live-p buffer)
    (with-current-buffer buffer
      (let ((inhibit-read-only t))
        (save-excursion
          (goto-char (point-min))
          (flush-lines "^;"))))))

(defun situacion--con-repl (conector buffer forma)
  "Evalua FORMA en el REPL conectado y pone en BUFFER lo que escribio.
CONECTOR es slime o sly."
  (let ((al-terminar
         (lambda (resultado)
           (when (buffer-live-p buffer)
             (with-current-buffer buffer
               (let ((inhibit-read-only t))
                 (goto-char (point-max))
                 (insert (car resultado))))
             (situacion--quitar-ruido buffer)
             (message (if (equal (cadr resultado) "NIL")
                          "situacion: hubo un error, mira %s"
                        "situacion: generado, informe en %s")
                      situacion--nombre-del-buffer)))))
    (if (eq conector 'slime)
        (slime-eval-async `(swank:eval-and-grab-output ,forma) al-terminar)
      (sly-eval-async `(slynk:eval-and-grab-output ,forma) al-terminar))))

(defun situacion--con-proceso (buffer forma)
  "Lanza un sbcl aparte que carga el sistema, evalua FORMA y termina. Lo
que escribe va a BUFFER. Sale con codigo 1 si FORMA devuelve NIL."
  (let ((anterior (get-buffer-process buffer)))
    (when anterior (delete-process anterior)))
  (make-process
   :name "situacion"
   :buffer buffer
   :connection-type 'pipe
   :command (list situacion-sbcl "--noinform" "--disable-debugger" "--no-userinit"
                  "--load" (expand-file-name "arrancar.lisp" situacion-raiz)
                  "--eval" (format "(cl:unless %s (sb-ext:exit :code 1))" forma)
                  "--quit")
   ;; El buffer es de solo lectura (special-mode): el filtro escribe con
   ;; permiso, siempre al final.
   :filter (lambda (proceso texto)
             (when (buffer-live-p (process-buffer proceso))
               (with-current-buffer (process-buffer proceso)
                 (let ((inhibit-read-only t))
                   (save-excursion
                     (goto-char (point-max))
                     (insert texto))))))
   :sentinel (lambda (proceso _evento)
               (when (memq (process-status proceso) '(exit signal))
                 (situacion--quitar-ruido (process-buffer proceso))
                 (message (if (zerop (process-exit-status proceso))
                              "situacion: generado, informe en %s"
                            "situacion: hubo un error, mira %s")
                          situacion--nombre-del-buffer)))))

;;; --- El comando ---

;;;###autoload
(defun situacion-generar (&optional preguntar)
  "Genera el .txt, el .html y el .xlsx de la situacion del buffer actual.
Los nombres de la situacion y de los datos se leen del archivo; con
PREGUNTAR (C-u) se preguntan siempre. Guarda el buffer antes de generar."
  (interactive "P")
  (unless buffer-file-name
    (user-error "Este buffer no es un archivo; abre el .lisp de la situacion"))
  (unless (and situacion-raiz
               (file-exists-p (expand-file-name "arrancar.lisp" situacion-raiz)))
    (user-error "No encuentro arrancar.lisp; pon en situacion-raiz la carpeta Horario"))
  (let* ((situacion (situacion--elegir "Situacion"
                                       (situacion--nombres-tras "defsituacion")
                                       preguntar))
         (datos (situacion--elegir "Datos" (situacion--datos-candidatos) preguntar))
         (archivo (expand-file-name buffer-file-name))
         (salida (file-name-as-directory
                  (expand-file-name situacion-carpeta-salida
                                    (file-name-directory archivo))))
         (forma (situacion--forma archivo situacion datos salida)))
    (when (buffer-modified-p) (save-buffer))
    (let ((buffer (situacion--buffer-limpio
                   (format "Generando %s con %s en %s ..." situacion datos salida))))
      (cond
       ((and (fboundp 'slime-connected-p) (slime-connected-p))
        (situacion--con-repl 'slime buffer forma))
       ((and (fboundp 'sly-connected-p) (sly-connected-p))
        (situacion--con-repl 'sly buffer forma))
       (t
        (situacion--con-proceso buffer forma))))))

(provide 'situacion)

;;; situacion.el ends here
