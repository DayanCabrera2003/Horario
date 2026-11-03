;;;; Leccion 6: derivacion viva con formulas de tabla de Org.
;;;;
;;;; Org sabe recalcular una tabla: una linea #+TBLFM debajo de ella dice
;;;; como se calcula cada columna, y C-u C-c C-c en la tabla lo recalcula.
;;;; Aqui se traduce la expresion de cada campo derivado a esa formula,
;;;; especializando PROTOCOLO:EMITIR-EXPRESION por tipo de nodo.
;;;;
;;;; Solo se traduce lo sencillo: numeros, campos de la misma fila,
;;;; parametros fijos y + - *. Lo demas se queda con el valor calculado al
;;;; generar, y el informe lo dice campo por campo.

(defpackage #:mi-org
  (:use #:common-lisp)
  (:export #:org))

(in-package #:mi-org)

;;; Va antes de todo lo que la usa: si no, SBCL compilaria el LET que la
;;; liga como una variable local.
(defvar *situacion* nil
  "La situacion que se esta materializando. La necesita la traduccion de un
   parametro, que vive en la situacion y no en la coleccion.")

;;; Una arquitectura no hereda de ARQUITECTURA directamente, sino de las
;;; CAPACIDADES que cumple. Cada una es una promesa: "esto lo hago tal cual".
;;; Estas cuatro las da hechas el evaluador del nucleo al generar, asi que
;;; se cumplen sin esfuerzo.
(defclass org (protocolo:con-derivacion-viva       ; Nuevo: #+TBLFM
               protocolo:con-busqueda-por-clave     ; traer un dato de otra tabla
               protocolo:con-orden-declarado        ; filas en el :orden declarado
               protocolo:con-conteo-de-distintos    ; cuantas-distintas
               protocolo:con-validacion-de-forma    ; fechas y horas bien escritas
               protocolo:con-marcado-textual
               ;; Nuevo: las cinco capacidades de las vistas.
               protocolo:con-tabla-cruzada          ; rejilla filas x columnas
               protocolo:con-particion-de-vista     ; :secciones
               protocolo:con-agrupacion-en-vista    ; :agrupada-por
               protocolo:con-filtro-de-vista        ; :donde de una vista
               protocolo:con-casilla-en-conflicto)  ; dos filas en una casilla
  ()
  (:documentation "Salida a un documento de Org-mode."))

;;; Lo que NO se declara llega aqui. Para cada capacidad que falta hay que
;;; responder una de tres cosas, con una nota que lo explique:
;;;
;;;   :EMULA    no la tengo, pero la fabrico de otra forma;
;;;   :DEGRADA  hago una version mas pobre que sigue sirviendo;
;;;   :RECHAZA  no hay version honesta: fingirla seria mentir.
;;;
;;; La regla para elegir: se degrada si el resultado sigue sirviendo para lo
;;; mismo; se rechaza si pareceria correcto y no lo seria.
(defmethod protocolo:resolver-carencia ((a org) capacidad nodo)
  (declare (ignore nodo))
  (case capacidad
    ;; Ahora editar SI cambia algo: las columnas con formula se recalculan.
    ;; Pero nada impide editar tambien las celdas fijas, asi que se emula.
    (protocolo:con-entrada
     (values :emula "se edita la celda en Emacs y C-u C-c C-c recalcula; nada protege las celdas fijas"))
    (protocolo:con-crecimiento
     (values :degrada "se escribe lo que hay; para anadir filas hay que regenerar"))
    (protocolo:con-dominio-de-entrada
     (values :degrada "los valores admitidos no se comprueban"))
    (protocolo:con-relacion-uno-a-muchos
     (values :degrada "se escribe cuantas filas relacionadas hay, no cuales"))
    ;; Nuevo: una coleccion derivada (:una-fila-por) se calcula al generar.
    (protocolo:con-agrupacion
     (values :emula "las filas se calculan al generar; si aparece un valor nuevo, hay que regenerar"))
    (protocolo:con-marcado-visual
     (values :degrada "el estado se escribe en una columna, sin color, y no se recalcula"))
    (protocolo:con-navegacion
     (values :emula "cada vista es una cabecera de Org"))
    ;; Lo que todavia no se ha hecho se rechaza: el informe lo dice, y la
    ;; arquitectura no finge.
    (t (values :rechaza
               (format nil "org todavia no sabe hacer ~(~a~)" capacidad)))))

(defmethod protocolo:materializar ((a org) situacion datos destino)
  (protocolo:con-informe (a)
    (dolist (r (protocolo:requerimientos situacion))
      (destructuring-bind (capacidad nodo detalle) r
        (protocolo:requerir a capacidad nodo :detalle detalle)))
    ;; El ENTORNO son los datos cargados en la situacion. Con el se le
    ;; pregunta al nucleo el valor de cualquier campo de cualquier fila.
    (let ((entorno (nucleo:hacer-entorno situacion datos))
          (*situacion* situacion))
      (with-open-file (flujo destino :direction :output :if-exists :supersede)
        (format flujo "#+title: ~a~%~%" (nucleo:etiqueta situacion))
        ;; Una cabecera de Org por vista, en el orden en que se declararon.
        (dolist (vista (nucleo:vistas situacion))
          (if (nucleo:cruzada-p vista)
              (escribir-cruzada situacion vista entorno flujo)
              (escribir-coleccion (nucleo:coleccion-llamada situacion (nucleo:fuente vista))
                                  entorno flujo
                                  (nucleo:etiqueta vista)
                                  (nucleo:agrupacion vista))))
        ;; Y las colecciones que ninguna vista de lista ensena: sus datos
        ;; tienen que estar en algun sitio.
        (dolist (coleccion (nucleo:colecciones-sin-vista-de-lista situacion))
          (escribir-coleccion coleccion entorno flujo
                              (nucleo:etiqueta coleccion) nil))))
    destino))

(defun escribir-coleccion (coleccion entorno flujo titulo agrupacion)
  "Una cabecera de Org con TITULO y debajo la tabla de COLECCION. Si
   AGRUPACION es un campo, cada grupo lleva una fila de cabecera."
  (let ((campos (nucleo:campos coleccion))
        (filas (nucleo:filas-de entorno (nucleo:nombre coleccion))))
    (format flujo "* ~a~%~%" titulo)
    ;; La fila de cabecera y la raya que Org pone debajo.
    (escribir-fila flujo (append (mapcar #'nucleo:etiqueta campos) (list "Estado")))
    (format flujo "|-~%")
    ;; El nucleo dice en que orden se presentan las filas y donde empieza
    ;; cada grupo: una lista de (INDICE . CABECERA), con CABECERA en NIL si
    ;; la fila no abre grupo.
    (loop for (indice . cabecera)
            in (nucleo:filas-en-orden-de-presentacion
                entorno (nucleo:nombre coleccion) agrupacion)
          for fila = (nth indice filas)
          do (when cabecera
               ;; Una fila con el valor del grupo y una raya debajo.
               (escribir-fila flujo (list (nucleo:como-texto cabecera)))
               (format flujo "|-~%"))
             (escribir-fila flujo
                     (append
                      (loop for campo in campos
                            collect (celda (nucleo:valor-de-campo
                                            entorno fila (nucleo:nombre campo))))
                      ;; El nucleo da el texto del estado ya hecho: la
                      ;; explicacion de cada marca que dispara en esta fila.
                      ;; Es el mismo texto que escriben el Excel y la pagina.
                      (list (nucleo:texto-de-estado entorno fila)))))
    (escribir-formulas coleccion agrupacion flujo)
    (terpri flujo)))

;;; ---------------------------------------------------------------------
;;; Las formulas
;;; ---------------------------------------------------------------------

(defun escribir-formulas (coleccion agrupacion flujo)
  "La linea #+TBLFM de la tabla de COLECCION: una formula por cada campo
   derivado que se sabe traducir. Los que no, se anotan en el informe como
   degradados.

   Una tabla agrupada no lleva formulas: sus filas de cabecera de grupo
   tambien son filas de la tabla, y una formula de columna las pisaria."
  (let ((formulas '()))
    (dolist (campo (nucleo:campos coleccion))
      (when (eq (nucleo:rol campo) :derivado)
        (let ((traduccion (and (null agrupacion)
                               (traducir (nucleo:expresion campo) coleccion))))
          (if traduccion
              (push (format nil "$~d=~a;N" (columna campo coleccion) traduccion)
                    formulas)
              ;; El informe dijo "cumple" para este campo al principio,
              ;; porque la clase declara CON-DERIVACION-VIVA. Aqui se
              ;; corrige para ESTE campo. El texto que se busca es el que
              ;; escribio PROTOCOLO:REQUERIMIENTOS.
              (protocolo:rebajar-en-informe
               'protocolo:con-derivacion-viva
               (format nil "~(~a~) se recalcula al editar" (nucleo:nombre campo))
               :degrada
               (format nil "~(~a~) se calcula al generar y no se recalcula"
                       (nucleo:nombre campo)))))))
    (when formulas
      (format flujo "#+TBLFM: ~{~a~^::~}~%" (nreverse formulas)))))

(defun columna (campo coleccion)
  "En que columna de la tabla de Org esta CAMPO: $1, $2..."
  (1+ (position campo (nucleo:campos coleccion))))

(defun traducir (expresion coleccion)
  "EXPRESION como formula de Org, o NIL si no se sabe traducir."
  (handler-case (protocolo:emitir-expresion (make-instance 'org) expresion
                                            nil coleccion)
    (sin-traduccion () nil)))

(define-condition sin-traduccion (error) ()
  (:documentation "Esta expresion no tiene formula en Org."))

;;; EMITIR-EXPRESION es una operacion del protocolo: se especializa por la
;;; arquitectura Y por el tipo de nodo. El ultimo argumento es el PLAN: lo
;;; que la arquitectura necesita para direccionar. Aqui basta la coleccion,
;;; para saber en que columna esta cada campo. El nucleo nunca lo mira.

(defmethod protocolo:emitir-expresion ((a org) e ambito coleccion)
  "Cualquier nodo que no tenga un metodo mas concreto: sin traduccion."
  (declare (ignore e ambito coleccion))
  (error 'sin-traduccion))

(defmethod protocolo:emitir-expresion ((a org) (e nucleo:literal) ambito coleccion)
  "Un numero se escribe tal cual."
  (declare (ignore ambito coleccion))
  (if (realp (nucleo:valor e))
      (nucleo:como-texto (nucleo:valor e))
      (error 'sin-traduccion)))

(defmethod protocolo:emitir-expresion ((a org) (e nucleo:ref-campo) ambito coleccion)
  "(de fila X) es la columna de X en la misma fila: $N."
  (declare (ignore ambito))
  (let ((campo (nucleo:campo-llamado coleccion (nucleo:campo e))))
    ;; Solo la fila actual. (de otra X) hablaria de otra fila.
    (if (and campo (string= (symbol-name (nucleo:variable e)) "FILA"))
        (format nil "$~d" (columna campo coleccion))
        (error 'sin-traduccion))))

(defmethod protocolo:emitir-expresion ((a org) (e nucleo:ref-parametro) ambito coleccion)
  "Un parametro fijo es una constante: se copia su valor. Uno de entrada
   lo cambia el usuario, y Org no tiene donde guardarlo: sin traduccion."
  (declare (ignore ambito))
  (let ((p (find (nucleo:nombre e) (nucleo:parametros *situacion*)
                 :key #'nucleo:nombre)))
    (if (and p (eq (nucleo:rol p) :fijo) (realp (nucleo:valor p)))
        (nucleo:como-texto (nucleo:valor p))
        (error 'sin-traduccion))))

(defmethod protocolo:emitir-expresion ((a org) (e nucleo:aplicacion) ambito coleccion)
  "+ - * entre las traducciones de los argumentos. La division no: el
   evaluador da vacio al dividir por cero, y Org daria un error."
  (let ((op (symbol-name (nucleo:operador e))))
    (if (member op '("+" "-" "*") :test #'string=)
        (format nil (concatenate 'string "(~{~a~^" op "~})")
                (mapcar (lambda (x) (protocolo:emitir-expresion a x ambito coleccion))
                        (nucleo:argumentos e)))
        (error 'sin-traduccion))))

(defun escribir-cruzada (situacion vista entorno flujo)
  "Una vista cruzada: una rejilla por seccion, con los valores de un eje en
   las filas, los del otro en las columnas, y en cada casilla el campo que
   la vista :MUESTRA."
  (let* ((coleccion (nucleo:coleccion-llamada situacion (nucleo:fuente vista)))
         (eje-filas (nucleo:eje-de-filas vista))
         (eje-columnas (nucleo:eje-de-columnas vista))
         ;; Los valores de cada eje, en orden. Si la vista declara un
         ;; :dominio, salen todos aunque esten vacios.
         (filas (nucleo:valores-de-eje entorno vista eje-filas))
         (columnas (nucleo:valores-de-eje entorno vista eje-columnas))
         (campo-filas (nucleo:campo-llamado coleccion eje-filas)))
    (format flujo "* ~a~%~%" (nucleo:etiqueta vista))
    ;; (NIL) si la vista no se parte; si se parte, un valor por seccion.
    (dolist (seccion (nucleo:secciones-de-vista entorno vista))
      (when seccion
        (format flujo "** ~a~%~%" (nucleo:como-texto seccion)))
      (let ((presentes (filas-de-la-seccion entorno vista seccion)))
        (escribir-fila flujo (cons (nucleo:etiqueta campo-filas)
                                   (mapcar #'nucleo:como-texto columnas)))
        (format flujo "|-~%")
        (dolist (vf filas)
          (escribir-fila
           flujo
           (cons (nucleo:como-texto vf)
                 (loop for vc in columnas
                       collect (casilla entorno vista presentes vf vc))))))
      (terpri flujo))
    ;; Si hay datos fuera del dominio declarado de un eje, el nucleo da el
    ;; aviso ya redactado.
    (let ((aviso (nucleo:aviso-fuera-de-dominio entorno vista)))
      (when aviso (format flujo "Aviso: ~a~%~%" aviso)))))

(defun filas-de-la-seccion (entorno vista seccion)
  "Las filas que la vista presenta (ya filtradas por su :donde) y que caen
   en SECCION. Con SECCION en NIL, todas."
  (let ((filas (nucleo:filas-que-presenta entorno vista)))
    (if (null seccion)
        filas
        (remove-if-not (lambda (f)
                         (nucleo:iguales-p seccion
                                           (nucleo:valor-de-campo
                                            entorno f (nucleo:secciones vista))))
                       filas))))

(defun casilla (entorno vista filas vf vc)
  "Lo que va en la casilla (VF, VC): el campo :MUESTRA de las filas que caen
   en ella. Normalmente es una. Si son mas (la vista declaro :UNICA-SALVO y
   hay un choque), se escriben todas separadas por barras inclinadas, para
   que el choque se vea en vez de esconderlo."
  (format nil "~{~a~^ / ~}"
          (loop for f in filas
                when (and (nucleo:iguales-p vf (nucleo:valor-de-campo
                                                entorno f (nucleo:eje-de-filas vista)))
                          (nucleo:iguales-p vc (nucleo:valor-de-campo
                                                entorno f (nucleo:eje-de-columnas vista))))
                  collect (nucleo:como-texto
                           (nucleo:valor-de-campo entorno f
                                                  (nucleo:lo-que-se-muestra vista))))))

(defun celda (valor)
  "Como se escribe un valor en una celda.

   Una relacion uno a muchos llega como lista de filas: se escribe cuantas
   son. Todo lo demas, con NUCLEO:COMO-TEXTO, que sabe escribir numeros,
   fechas y el vacio igual que las otras arquitecturas."
  (if (and (consp valor) (typep (first valor) 'nucleo:fila))
      (format nil "~d" (length valor))
      (nucleo:como-texto valor)))

(defun escribir-fila (flujo celdas)
  "Una fila de tabla de Org. Org alinea las columnas solo, con TAB."
  (format flujo "|~{ ~a |~}~%"
          ;; Una barra dentro de un valor romperia la tabla.
          (mapcar (lambda (c) (substitute #\/ #\| c)) celdas)))
