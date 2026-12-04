;;;; Validador del banco de modelos pequenos.
;;;;
;;;; Recibe la ruta de un archivo con lo que escribio un modelo y dice hasta
;;;; donde llega: si se lee como Lisp, si es una forma DEFSITUACION, si el
;;;; compilador del lenguaje la acepta, si el analisis estatico no encuentra
;;;; errores y si el evaluador de referencia la evalua sin datos. Escribe una
;;;; sola linea de JSON en la salida estandar.
;;;;
;;;; Solo se evalua la forma DEFSITUACION, nunca otra cosa que el modelo haya
;;;; escrito, y se lee con *READ-EVAL* apagado para que "#." no ejecute nada.

(defpackage #:nlbench
  (:use #:common-lisp)
  (:export #:validar #:principal))

(in-package #:nlbench)

(defun json-texto (s)
  "S como cadena de JSON, con las comillas y los controles escapados."
  (with-output-to-string (o)
    (write-char #\" o)
    (loop for c across s
          do (case c
               (#\" (write-string "\\\"" o))
               (#\\ (write-string "\\\\" o))
               (#\Newline (write-string "\\n" o))
               (#\Tab (write-string "\\t" o))
               (#\Return (write-string "\\r" o))
               (t (if (< (char-code c) 32)
                      (format o "\\u~4,'0x" (char-code c))
                      (write-char c o)))))
    (write-char #\" o)))

(defun responder (etapa &key mensajes avisos (evalua nil evalua-p))
  "Escribe el veredicto como una linea de JSON."
  (format t "{\"etapa\":~a,\"mensajes\":[~{~a~^,~}],\"avisos\":[~{~a~^,~}]~@[,\"evalua\":~a~]}~%"
          (json-texto etapa)
          (mapcar #'json-texto mensajes)
          (mapcar #'json-texto avisos)
          (when evalua-p (if evalua "true" "false")))
  (finish-output))

(defun mensaje (condicion)
  "El texto de una condicion, sin que un REPORT roto tumbe el validador."
  (handler-case (princ-to-string condicion)
    (error () (format nil "~a" (type-of condicion)))))

(defun leer-formas (texto)
  "Todas las formas de TEXTO, leidas en el paquete de los casos."
  (let ((*package* (find-package '#:situacion.casos))
        (*read-eval* nil))
    (with-input-from-string (s texto)
      (loop for forma = (read s nil s)
            until (eq forma s)
            collect forma))))

(defun defsituacion-p (forma)
  (and (consp forma) (symbolp (car forma))
       (string= (symbol-name (car forma)) "DEFSITUACION")))

(defun validar (ruta)
  "Valida el archivo RUTA y escribe el veredicto."
  (let* ((texto (uiop:read-file-string ruta))
         (formas (handler-case (leer-formas texto)
                   (error (e) (return-from validar
                                (responder "lectura" :mensajes (list (mensaje e)))))))
         (forma (find-if #'defsituacion-p formas))
         (nombre (intern "NLBENCH-CANDIDATO" '#:situacion.casos))
         (avisos '()))
    (unless (and forma (consp (cdr forma)) (symbolp (second forma)))
      (return-from validar
        (responder "forma" :mensajes (list "No hay una forma (defsituacion NOMBRE ...)."))))
    (setf forma (list* (first forma) nombre (cddr forma)))
    ;; Compilar: la expansion de la macro construye el arbol del nucleo.
    (handler-case
        (handler-bind ((warning (lambda (w)
                                  (push (mensaje w) avisos)
                                  (muffle-warning w))))
          (eval forma))
      (error (e) (return-from validar
                   (responder "compilacion" :mensajes (list (mensaje e))
                                            :avisos (reverse avisos)))))
    (let ((situacion (symbol-value nombre)))
      ;; Analisis estatico, sin abortar: se quieren todos los problemas.
      (multiple-value-bind (s problemas)
          (handler-case (analisis:analizar situacion :estricto nil)
            (error (e) (return-from validar
                         (responder "analisis" :mensajes (list (mensaje e))
                                               :avisos (reverse avisos)))))
        (declare (ignore s))
        (let ((errores (loop for p in problemas
                             when (eq (analisis:gravedad-de-problema p) :error)
                               collect (analisis:texto-de-problema p)))
              (leves (loop for p in problemas
                           unless (eq (analisis:gravedad-de-problema p) :error)
                             collect (analisis:texto-de-problema p))))
          (when errores
            (return-from validar
              (responder "analisis" :mensajes errores
                                    :avisos (append (reverse avisos) leves))))
          ;; Evaluar sin datos: atrapa expresiones que compilan pero no corren.
          (let ((evalua (handler-case (progn (nucleo:evaluar-situacion situacion nil) t)
                          (error (e) (push (format nil "Evaluacion sin datos: ~a" (mensaje e))
                                           avisos)
                            nil))))
            (responder "ok" :avisos (append (reverse avisos) leves) :evalua evalua)))))))

(defun principal ()
  "Punto de entrada del ejecutable. Con un argumento valida ese archivo; con
   dos, evalua la descripcion del primero sobre los datos del segundo
   (evaluar-ejemplos.lisp)."
  (let ((ruta (second sb-ext:*posix-argv*))
        (datos (third sb-ext:*posix-argv*)))
    (handler-case (if datos (evaluar-ejemplos ruta datos) (validar ruta))
      (error (e) (responder "interno" :mensajes (list (mensaje e)))))
    (sb-ext:exit :code 0 :abort t)))
