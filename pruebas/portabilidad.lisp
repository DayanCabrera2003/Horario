;;;; Pruebas de la portabilidad entre materializaciones.
;;;;
;;;; El formato neutral lleva los datos de un documento a otro: el libro los
;;;; devuelve, la pagina los descarga, y con ellos se genera de nuevo. Aqui
;;;; se prueba la parte de Lisp: el lector y el escritor de JSON, la ida y
;;;; vuelta de los datos de todo el corpus y los casos, la huella, los
;;;; errores, lo que dicen los informes de las tres arquitecturas, la
;;;; descripcion que el libro lleva dentro y la que lleva la pagina. La ida y
;;;; vuelta con un libro y una pagina de verdad, editados, la hace
;;;; ./demostrar-portabilidad.sh.

(in-package #:situacion.pruebas)

(defun neutral-en-texto (situacion datos)
  "Los datos de SITUACION en el formato neutral, como texto."
  (portabilidad:json-a-cadena (portabilidad:datos-a-neutral situacion datos)))

(defun neutral-cambiado (situacion datos clave valor)
  "El arbol neutral de SITUACION con CLAVE de primer nivel cambiada a VALOR."
  (let ((arbol (portabilidad:datos-a-neutral situacion datos)))
    (portabilidad:objeto
     (loop for (k . v) in (portabilidad:objeto-pares arbol)
           collect (cons k (if (string= k clave) valor v))))))

(defmacro falla-con-datos-ajenos (forma)
  "Cierto si FORMA falla con PORTABILIDAD:DATOS-AJENOS."
  `(handler-case (progn ,forma nil)
     (portabilidad:datos-ajenos () t)))

(defun notas () (situacion.lenguaje:situacion-llamada "CASO-NOTAS"))
(defun datos-notas () (datos-del-caso "DATOS-DE-NOTAS"))

(definir-prueba json-ida-y-vuelta
    "Portabilidad: el JSON propio lee y vuelve a escribir lo mismo"
  (let* ((texto "{\"a\": [1, -2.5, 3e2, true, false, null, [], {}],
                  \"b\": \"comillas \\\" barra \\\\ salto \\n tilde \\u00e1 \\ud83d\\ude00\"}")
         (arbol (portabilidad:leer-json texto))
         (otra-vez (portabilidad:leer-json (portabilidad:json-a-cadena arbol))))
    (comprobar (equal (portabilidad:json-a-cadena arbol)
                      (portabilidad:json-a-cadena otra-vez))
               "escribir y volver a leer no da lo mismo")
    (comprobar (equalp (portabilidad:valor-en arbol "a")
                       (vector 1 -2.5d0 300d0 :verdadero :falso :nulo #() (portabilidad:objeto)))
               "el arreglo no se leyo bien: ~s" (portabilidad:valor-en arbol "a"))
    (comprobar (string= (portabilidad:valor-en arbol "b")
                        (format nil "comillas \" barra \\ salto ~% tilde ~a ~a"
                                (code-char #xe1) (code-char #x1f600)))
               "la cadena con escapes no se leyo bien: ~s" (portabilidad:valor-en arbol "b"))))

(definir-prueba json-mal-formado-falla
    "Portabilidad: un JSON mal escrito es un error que lo dice"
  (dolist (texto '("{\"a\": }" "[1, 2" "{\"a\": 1} sobra" "\"sin cerrar" "{a: 1}"))
    (comprobar (handler-case (progn (portabilidad:leer-json texto) nil)
                 (portabilidad:json-mal-formado () t))
               "~s tendria que fallar" texto)))

(definir-prueba datos-neutrales-ida-y-vuelta
    "Portabilidad: los datos del corpus y los casos van al formato neutral y vuelven iguales"
  (dolist (caso (situaciones-de-conformidad))
    (destructuring-bind (nombre situacion datos) caso
      (let ((texto (neutral-en-texto situacion datos)))
        (multiple-value-bind (vuelta con-parametros)
            (portabilidad:neutral-a-datos situacion (portabilidad:leer-json texto))
          (comprobar (string= texto (neutral-en-texto con-parametros vuelta))
                     "~a no vuelve igual del formato neutral" nombre))))))

(definir-prueba datos-neutrales-solo-lo-que-se-escribe
    "Portabilidad: viajan los campos fijos y de entrada y los parametros de entrada; lo derivado no"
  (let* ((arbol (portabilidad:datos-a-neutral (notas) (datos-notas)))
         (fila (aref (portabilidad:valor-en (portabilidad:valor-en arbol "colecciones")
                                            "estudiantes")
                     0))
         (claves (mapcar #'car (portabilidad:objeto-pares fila)))
         (parametros (mapcar #'car (portabilidad:objeto-pares
                                    (portabilidad:valor-en arbol "parametros")))))
    (comprobar (subsetp '("n1" "n2" "n3" "entrega") claves :test #'string=)
               "faltan campos de entrada en la fila: ~s" claves)
    (comprobar (not (member "nota" claves :test #'string=))
               "la nota es derivada y no tiene que viajar: ~s" claves)
    (comprobar (equal parametros '("aprobado"))
               "solo viaja la nota para aprobar, que es de entrada: ~s" parametros)))

(definir-prueba huella-solo-depende-de-la-forma
    "Portabilidad: la huella resume colecciones, campos que se escriben y parametros de entrada"
  (let ((forma (protocolo::forma-de-los-datos (notas)))
        (huellas (mapcar (lambda (c) (protocolo:huella-de-los-datos (second c)))
                         (situaciones-de-conformidad))))
    (comprobar (search ";f:entrega:fecha" forma) "la forma tiene que llevar la entrega: ~a" forma)
    (comprobar (not (search ";f:nota:" forma)) "la forma no puede llevar la nota derivada: ~a" forma)
    (comprobar (not (search "hoy" forma)) "la forma no puede llevar el parametro fijo: ~a" forma)
    (comprobar (= (length huellas) (length (remove-duplicates huellas :test #'string=)))
               "dos descripciones distintas comparten huella: ~s" huellas)
    ;; Cambiar el valor de un parametro no cambia la forma.
    (comprobar (string= (protocolo:huella-de-los-datos (notas))
                        (protocolo:huella-de-los-datos
                         (portabilidad:situacion-con-parametros
                          (notas) (list (cons (first (protocolo:parametros-que-viajan (notas)))
                                              70)))))
               "la huella no puede depender del valor de un parametro")))

(definir-prueba datos-neutrales-errores
    "Portabilidad: huella ajena, parametro fijo, coleccion o campo desconocidos se rechazan"
  (let ((s (notas)) (d (datos-notas)))
    (comprobar (falla-con-datos-ajenos
                (portabilidad:neutral-a-datos s (neutral-cambiado s d "huella" "00000000")))
               "unos datos con otra huella tienen que rechazarse")
    (comprobar (falla-con-datos-ajenos
                (portabilidad:neutral-a-datos
                 s (neutral-cambiado s d "parametros"
                                     (portabilidad:objeto (list (cons "hoy" "2026-01-01"))))))
               "un parametro fijo en los datos tiene que rechazarse")
    (comprobar (falla-con-datos-ajenos
                (portabilidad:neutral-a-datos
                 s (neutral-cambiado s d "colecciones"
                                     (portabilidad:objeto (list (cons "estudiantes" #())
                                                                (cons "otra" #()))))))
               "una coleccion que la situacion no declara tiene que rechazarse")
    (comprobar (falla-con-datos-ajenos
                (portabilidad:neutral-a-datos
                 s (neutral-cambiado s d "colecciones"
                                     (portabilidad:objeto
                                      (list (cons "estudiantes"
                                                  (vector (portabilidad:objeto
                                                           (list (cons "nota" 7))))))))))
               "un campo derivado en una fila tiene que rechazarse")))

(definir-prueba datos-neutrales-traen-el-parametro
    "Portabilidad: el valor de un parametro de entrada vuelve a la situacion sin tocar la original"
  (let* ((s (notas))
         (arbol (neutral-cambiado s (datos-notas) "parametros"
                                  (portabilidad:objeto (list (cons "aprobado" 70))))))
    (multiple-value-bind (datos con-parametros) (portabilidad:neutral-a-datos s arbol)
      (declare (ignore datos))
      (comprobar (eql 70 (nucleo:valor (nucleo:parametro-llamado con-parametros
                                                                  (nucleo:nombrar "aprobado"))))
                 "la situacion devuelta tiene que traer la nota para aprobar en 70")
      (comprobar (eql 60 (nucleo:valor (nucleo:parametro-llamado s (nucleo:nombrar "aprobado"))))
                 "la situacion original no puede cambiar"))))

(definir-prueba devolucion-en-los-informes
    "Portabilidad: la pagina cumple devolver los datos, el libro lo emula y el texto lo rechaza"
  (dolist (par (arquitecturas-disponibles))
    (multiple-value-bind (salida informe) (materializar-en-cadena (cdr par) (notas) (datos-notas))
      (declare (ignore salida))
      (let ((entrada (find 'protocolo:con-devolucion-de-datos
                           (protocolo:entradas-del-informe informe)
                           :key #'protocolo:entrada-de-informe-capacidad))
            (esperada (cdr (assoc (car par) '(("web" . :cumple) ("excel" . :emula)
                                               ("texto" . :rechaza))
                                  :test #'string=))))
        (comprobar (and entrada (eq (protocolo:entrada-de-informe-respuesta entrada) esperada))
                   "~a tiene que responder ~(~a~) a con-devolucion-de-datos" (car par) esperada)))))

(definir-prueba devolucion-en-el-plano-del-libro
    "Portabilidad: el plano dice donde esta cada dato, la rejilla de entrada y el parametro incluidos"
  (let* ((saul (dato (plano-del-saul) "devolucion"))
         (horario (find "casillas" (lista-del-plano (dato saul "colecciones"))
                        :key (lambda (c) (dato c "coleccion")) :test #'string=))
         (con-rejilla (remove-if-not (lambda (c) (dato c "rejilla"))
                                     (lista-del-plano (dato horario "campos"))))
         (notas (dato (plano-de-notas) "devolucion"))
         (aprobado (first (lista-del-plano (dato notas "parametros")))))
    (comprobar (string= (dato saul "huella")
                        (protocolo:huella-de-los-datos
                         (situacion.lenguaje:situacion-llamada "HORARIO-SAUL")))
               "el plano tiene que llevar la huella de su descripcion")
    (comprobar con-rejilla "en el Saul la asignatura se escribe en la rejilla y el plano no lo dice")
    (dolist (campo con-rejilla)
      (comprobar (and (= (length (dato campo "rejilla")) (dato horario "filas"))
                      (every #'identity (dato campo "rejilla")))
                 "cada fila del horario tiene que tener su casilla en la rejilla"))
    (comprobar (and aprobado (string= (dato aprobado "hoja") "Parametros")
                    (string= (dato aprobado "celda") "B4"))
               "la nota para aprobar esta en Parametros!B4: ~s" aprobado)))

(definir-prueba devolucion-en-la-pagina
    "Portabilidad: la pagina lleva la huella, guarda tras cada cambio y recupera antes de dibujar"
  (let ((html (materializar-en-cadena (situacion.web:hacer-web) (notas) (datos-notas))))
    (comprobar (search (format nil "huella: \"~a\"" (protocolo:huella-de-los-datos (notas))) html)
               "la pagina tiene que llevar la huella de su descripcion")
    (comprobar (search "guardarCambios();" html)
               "la pagina tiene que guardar tras cada cambio")
    (comprobar (search (format nil "iniciarGuardado();~%construir();") html)
               "la pagina tiene que recuperar lo guardado antes de dibujar")))
