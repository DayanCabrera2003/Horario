;;;; La arquitectura de hoja de calculo.
;;;;
;;;; Cumple de forma nativa lo que una hoja de calculo es -rejilla, entrada,
;;;; recalculo, color, busqueda- y emula lo demas: el crecimiento, el conteo
;;;; de distintos, la relacion uno a muchos, la tabla cruzada, la particion y
;;;; el filtro de una vista, la casilla en conflicto y la agrupacion. Casi
;;;; todo eso lo emula con maquinaria que en una pagina web no haria ninguna
;;;; falta.
;;;;
;;;; Esa inversion es el mejor argumento disponible de que la jerarquia de
;;;; capacidades no es decorativa: NO HAY UNA ARQUITECTURA QUE PUEDA MAS Y
;;;; OTRAS QUE PUEDAN MENOS. Cada una puede cosas distintas.

(defpackage #:situacion.excel
  (:use #:common-lisp)
  (:documentation "Arquitectura de salida a hoja de calculo.")
  (:export #:excel #:hacer-excel #:plan-de-excel #:escribir-plano
           #:reserva-de-relacion #:vistas-en-archivo))

(in-package #:situacion.excel)

(defclass excel (protocolo:con-rejilla
                 protocolo:con-busqueda-por-clave
                 protocolo:con-derivacion-viva
                 protocolo:con-entrada
                 protocolo:con-dominio-de-entrada
                 protocolo:con-orden-declarado
                 protocolo:con-marcado-visual
                 protocolo:con-marcado-textual
                 protocolo:con-navegacion)
  ((reserva-minima :accessor reserva-minima :initarg :reserva-minima
                   :initform 20
                   :documentation
                   "Filas en blanco que se reservan como minimo a una
                    coleccion que crece. Viene del corpus: con pocos datos,
                    reservar un porcentaje se queda en nada.")
   (reserva-de-relacion :accessor reserva-de-relacion :initarg :reserva-de-relacion
                        :initform 5
                        :documentation
                        "Filas que se reservan por fila padre para una
                         relacion uno-a-muchos (H4). Mas bajo que
                         RESERVA-MINIMA a proposito: una relacion como
                         'asignaturas que da un profesor' rara vez pasa de
                         un punado, a diferencia de una coleccion que crece
                         todo el curso.")
   (vistas-en-archivo :accessor vistas-en-archivo :initarg :vistas-en-archivo
                      :initform '()
                      :documentation
                      "Nombres de vista, ya normalizados con NUCLEO:NOMBRAR
                       (vease HACER-EXCEL), que en vez de salir como pestana
                       del libro principal se reparten en un .xlsx
                       independiente por seccion. Vacio por defecto: sin
                       esto, nada cambia respecto a hoy.

                       Solo tiene sentido para una vista PARTICIONADA -una
                       que declara :SECCIONES-: es la seccion la que decide
                       cuantos archivos salen y como se llaman. El nombre de
                       una vista sin :SECCIONES puesto aqui no se rechaza,
                       pero su unico cruce sale con SECCION en NIL y
                       RUTA-DE-ARCHIVO (excel/particion-en-archivo.lisp)
                       produce un nombre de archivo raro en vez de uno por
                       seccion."))
  (:documentation
   "Salida a un libro de hoja de calculo.

    No hereda de CON-CRECIMIENTO ni de CON-CONTEO-DE-DISTINTOS a proposito:
    no los tiene. Los emula, y el informe de conformidad lo dice."))

(defun hacer-excel (&key (reserva-minima 20) (reserva-de-relacion 5)
                         (vistas-en-archivo '()))
  ;; RESERVA-DE-RELACION es la capacidad del bloque legible de cada fila
  ;; padre (excel/relacion.lisp): CELDAS-DE-AVISOS-LEGIBLES escribe el aviso
  ;; de desborde en (+ FILA-CABECERA CAPACIDAD). Con CAPACIDAD 0 esa celda
  ;; es la misma FILA-CABECERA donde ya se escribio la clave del padre -dos
  ;; entradas "celda" distintas para la misma direccion en el plano-, y con
  ;; CAPACIDAD negativa cae en el bloque de OTRA fila padre. Ninguno de los
  ;; dos casos falla con un error claro si no se comprueba aqui: se valida
  ;; donde se establece, antes de que llegue nunca a CAPACIDAD-DE-DETALLE.
  (unless (plusp reserva-de-relacion)
    (error "RESERVA-DE-RELACION tiene que ser un entero positivo -es~@
            cuantas lineas se reservan por fila padre en el bloque legible-~@
            y no ~a." reserva-de-relacion))
  (make-instance 'excel :reserva-minima reserva-minima
                        :reserva-de-relacion reserva-de-relacion
                        ;; NUCLEO:NOMBRE de una vista ya paso por
                        ;; NUCLEO:NOMBRAR (LENGUAJE:NORMALIZAR, al expandir
                        ;; la macro VISTA), asi que compararlo por EQL con lo
                        ;; que aqui llega tal cual -un simbolo leido en el
                        ;; paquete de quien llame a HACER-EXCEL, casi nunca
                        ;; el mismo paquete- no encontraria nunca nada.
                        ;; Normalizar aqui, una sola vez, es lo que permite
                        ;; que PLANIFICAR-CRUCES compare con MEMBER a secas.
                        :vistas-en-archivo (mapcar #'nucleo:nombrar vistas-en-archivo)))

(defvar *situacion* nil
  "La situacion que se esta materializando. La necesita RESOLVER-CARENCIA
   para saber si una vista es la de datos de su coleccion o una derivada.")

(defmethod protocolo:resolver-carencia ((a excel) capacidad nodo)
  (case capacidad

    (protocolo:con-particion-de-vista
     ;; Dos formas de particion, y las dos se cuentan en la MISMA nota:
     ;; CON-DERIVACION-VIVA no llega nunca aqui para distinguirla como caso
     ;; aparte, porque esta arquitectura la cumple a nivel de clase (esta en
     ;; su lista de superclases) y RESOLVER-CARENCIA no se llama para una
     ;; capacidad que ya se cumple.
     (if (and (typep nodo 'nucleo:vista)
              (member (nucleo:nombre nodo) (vistas-en-archivo a)))
         (values :emula
                 "se reparte en un archivo .xlsx independiente por seccion,
                  sin pestana en el libro principal. Cada archivo lleva los
                  valores ya calculados, no formulas: es una foto fija del
                  momento de generar, no un instrumento de captura. Limite:
                  el conjunto de archivos se fija al generar; una seccion
                  nueva necesita regenerar.")
         (values :emula
                 "cada seccion sale como una pestana propia, y el conjunto de
                  pestanas se fija AL GENERAR leyendo los datos. La clave compuesta
                  de la hoja de origen lleva el campo de particion delante, para
                  que la busqueda no cruce secciones.
                  Limite: si manana aparece un grupo nuevo, no aparece una pestana
                  para el; hay que volver a generar el libro. Es el mismo coste que
                  la tabla cruzada, y por la misma razon: lo que depende del
                  contenido mueve el direccionamiento entero.")))
    (protocolo:con-casilla-en-conflicto
     (values :emula
             "la casilla pregunta primero cuantas filas cumplen su clave. Con
              dos escribe las dos, A / B; con mas, las dos primeras y cuantas
              mas hay: A / B (+1).
              Limite: no puede escribirlas todas. Concatenar un numero
              variable de valores necesita formulas matriciales, y esas no se
              comportan igual en Excel que en LibreOffice Calc, asi que la
              unica salida portable es decir que hay mas. Lo que no hace, y
              es lo que importa, es ensenar una como si fuera la unica."))

    (protocolo:con-filtro-de-vista
     (values :emula
             "las pestanas y los ejes se eligen AL GENERAR entre las filas
              que cumplen la condicion; lo que hay en cada casilla si vuelve
              a preguntarla, asi que una fila que deja de cumplirla sale de
              su casilla. Limite: una fila que empieza a cumplirla con una
              seccion o un valor de eje que no existian no aparece hasta que
              se regenere el libro. Es el mismo coste que la particion y que
              la tabla cruzada, y por la misma razon: lo que depende del
              contenido mueve el direccionamiento entero."))

    (protocolo:con-agrupacion-en-vista
     (if (and *situacion* (typep nodo 'nucleo:vista)
              (vista-derivada-p *situacion* nodo))
         (values :emula
                 "la vista sale en una hoja derivada de solo lectura, con las
                  filas ordenadas por grupo y una cabecera por grupo, cada celda
                  apuntando a la hoja de datos. Limite: el orden y las
                  cabeceras se fijan AL GENERAR; si una fila cambia de grupo,
                  sus valores se ponen al dia pero no se mueve de sitio.")
         (values :degrada
             "las filas salen en el orden de la coleccion, sin cabecera por
              grupo. La tabla es correcta -son las mismas filas- y solo pierde
              legibilidad, que es lo que distingue degradar de rechazar.
              Aqui cuesta lo que en los otros dos destinos es gratis, y la
              razon merece decirse: en una pagina o en un informe de texto
              agrupar es solo el orden en que se DIBUJAN las filas, y el dato
              no se mueve. En una rejilla la posicion de la fila ES el dato:
              reordenarla cambiaria lo que significan ANTERIOR y SIGUIENTE, e
              intercalar cabeceras correria las filas fuera de los rangos.")))

    (protocolo:con-crecimiento
     (values :emula
             (format nil
                     "~d filas de reserva, con sus campos fijos y de entrada~@
                      desbloqueados, y un rango que se dimensiona con lo~@
                      escrito. Limite comprobado en el corpus: no admite huecos~@
                      en medio del listado, porque el conteo de celdas no vacias~@
                      no distingue una fila en blanco de una fila ausente y la~@
                      ultima entrada se queda fuera del rango."
                     (reserva-minima a))))

    (protocolo:con-tabla-cruzada
     (values :emula
             "los dos ejes se leen de los datos y se fijan AL GENERAR, y se
              anade a la hoja de origen una columna de clave compuesta para
              poder buscar por dos criterios con INDICE y COINCIDIR, que es
              la pareja portable entre Excel y LibreOffice Calc.
              Limite: si manana aparece un valor nuevo en cualquiera de los
              dos ejes, no aparece una fila ni una columna para el; hay que
              volver a generar el libro. Un eje con dominio escrito con
              uno-de sale completo desde el principio; uno leido de otra
              coleccion con (los ...) se fija al generar, como los demas."))

    (protocolo:con-agrupacion
     (values :emula
             "las filas se calculan al generar y quedan fijas. Si despues
              aparece un valor nuevo en la coleccion de origen, no aparece
              una fila para el: aunque el origen crezca (filas de reserva),
              la derivada no gana filas hasta regenerar el libro."))

    (protocolo:con-conteo-de-distintos
     ;; Sin filtro, el rodeo plano (columna auxiliar que marca la primera
     ;; aparicion) cuenta sobre toda la coleccion, que es lo que se pide.
     ;; Con :DONDE ya no: el rodeo no sabe aplicar el filtro, y fingir un
     ;; SUMPRODUCT que lo ignora devolveria un numero que no es el que pide
     ;; la descripcion -exactamente el caso que hay que rechazar, no emular.
     (if (and (typep nodo 'nucleo:agregado) (nucleo:condicion nodo))
         (values :rechaza
                 "el conteo de valores distintos CON FILTRO (:DONDE) no tiene
                  formula portable entre Excel y LibreOffice Calc sin
                  funciones dinamicas: el rodeo plano que emula el conteo sin
                  filtro cuenta sobre toda la columna y no sabe aplicar el
                  :DONDE, asi que el numero que saldria no seria el que pide
                  la descripcion.")
         (values :emula
                 "columna auxiliar que marca la primera aparicion de cada valor y
                  se suma. El recuento condicional no sabe contar unicos, y las
                  formulas matriciales no se comportan igual en Excel que en
                  LibreOffice Calc, asi que el rodeo plano es el unico portable.")))

    (protocolo:con-relacion-uno-a-muchos
     (values :emula
             (format nil "hoja auxiliar con clave numerada y ~d lineas~@
                          reservadas por fila padre. Limite: mas de ~:*~d~@
                          relacionadas no caben; la ultima linea avisa~@
                          cuantas sobran."
                     (reserva-de-relacion a))))

    (protocolo:con-derivacion-por-consulta
     (values :degrada "las derivaciones son vivas, que es mas de lo que se pide"))

    (protocolo:con-devolucion-de-datos
     (values :emula
             "el libro no sabe exportarse solo: lleva una hoja oculta que dice
              donde esta cada dato (excel/devolucion.lisp), y
              materializador/devolver_datos.py la lee y escribe los datos.
              Limite: hace falta ese programa; de una coleccion que crece
              solo cuentan las filas de reserva con algo escrito; una formula
              tecleada en una celda de entrada se lee por su ultimo valor
              calculado; y si se renombran o se mueven hojas o columnas, la
              hoja oculta deja de apuntar bien."))

    (protocolo:con-validacion-de-forma
     (values :degrada
             "la hoja de calculo no valida la forma de una fecha o una hora:
              FECHANUMERO y HORANUMERO aceptan formas mas laxas que el
              chequeo AAAA-MM-DD y HH:MM del nucleo, y fingir que coinciden
              seria dar por correcto lo que no lo es. La marca se genera y
              nunca se dispara; el valor mal escrito si se senala en la
              pagina y en el evaluador."))

    (t (values :rechaza
               (format nil "la hoja de calculo no tiene ~(~a~) ni forma de~@
                            emularla de manera honesta~@[ (~a)~]"
                       capacidad
                       (when (typep nodo 'nucleo:nodo)
                         (ignore-errors (nucleo:nombre nodo))))))))
