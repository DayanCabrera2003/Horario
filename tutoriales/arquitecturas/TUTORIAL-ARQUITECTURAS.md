---
title: "Tutorial 2: añadir tu propia arquitectura de salida"
subtitle: "Una salida a Org-mode, construida en seis lecciones usando solo el protocolo"
author: Dayan Cabrera
date: noviembre de 2026
lang: es
---

# Antes de empezar

Hoy hay tres arquitecturas: texto plano, hoja de cálculo y página web.
Ninguna sabe que las otras existen. Este tutorial enseña a añadir una cuarta
**sin tocar el núcleo, el lenguaje ni las otras tres**: solo con el
**protocolo**, que es el contrato de extensión.

La arquitectura que se construye produce un documento de **Org-mode**. Se
eligió porque es el camino natural hacia la de Emacs: tablas que Emacs sabe
alinear y, en la lección 6, recalcular.

Cada lección es un archivo completo (`org-1.lisp` a `org-6.lisp`) que añade
una sola idea al anterior. Están en la carpeta `tutoriales/arquitecturas/`
del repositorio, junto a este PDF (el último, completo, también en el
apéndice del final), con tres ayudas:

- **`probar.sh`** carga una arquitectura y la ejecuta sobre las
  descripciones del repositorio.
- **`banco.lisp`** es lo que usa `probar.sh` por dentro. No hace falta tocarlo.
- **`comprobar_formulas.py`** comprueba las fórmulas de la lección 6.

Todo se probó el 3 de noviembre de 2026 contra `Horario` en `main`
(`f0962e6`). Las seis lecciones cargan y generan. La versión final materializa
sin fallos las 6 descripciones del corpus y los 12 casos de robustez, con 0
rechazos. Sus fórmulas se comprobaron contra el evaluador del núcleo (lección
6). **Lo único que no se probó es abrir el resultado en Emacs**: la máquina
donde se escribió no lo tiene instalado.

## Lo que hace falta

- **SBCL** y el repositorio `Horario` clonado, en cualquier carpeta. El guion
  encuentra el resto del repositorio solo.
- Nada más: el núcleo y el protocolo no dependen de ninguna biblioteca.

## Cómo se prueba cada lección

```sh
cd Horario/tutoriales/arquitecturas
./probar.sh org-1.lisp                  # con plan-del-grupo
./probar.sh org-1.lisp departamento     # con otra descripcion del corpus
./probar.sh org-6.lisp todas            # las 18, con un resumen por cada una
```

Escribe el resultado en `salida/NOMBRE.org` e imprime el **informe de
conformidad**.

# Lo que hay que saber del sistema, en una página

Una descripción pasa por seis fases. Las cuatro primeras son del núcleo y no
saben que existe ninguna arquitectura. Las dos últimas son de cada
arquitectura:

```
  descripcion (.lisp)
    (1) lectura  (2) construccion  (3) resolucion  (4) comprobacion
  == situacion resuelta ==            <- lo que recibe tu arquitectura
    (5) planificacion   (6) emision   <- lo que escribes tu
```

Tu arquitectura recibe tres cosas, y ninguna habla de celdas ni de columnas:

| Qué | Qué es | Cómo se lee |
|---|---|---|
| La **situación** | Colecciones, campos, marcas, vistas | `nucleo:colecciones`, `nucleo:campos`, `nucleo:vistas`... |
| Los **datos** | Las filas de cada colección | Con un *entorno*: `nucleo:hacer-entorno` |
| El **evaluador** | El significado del lenguaje | `nucleo:valor-de-campo`, `nucleo:texto-de-estado`... |

El evaluador es la pieza clave. **Dice qué vale cada campo, qué marca dispara
y qué filas presenta cada vista.** Una arquitectura que le pregunta a él no
tiene que reimplementar el lenguaje, y lo que escribe significa lo mismo que
el Excel y la página.

Y una arquitectura tiene que responder con honestidad a lo que se le pide. De
eso se encarga el informe de conformidad (lección 3).

# Lección 1: el esqueleto

Una arquitectura es **una clase y unos métodos**. La mínima:

```lisp
(defpackage #:mi-org
  (:use #:common-lisp)
  (:export #:org))

(in-package #:mi-org)

(defclass org (protocolo:arquitectura)
  ()
  (:documentation "Salida a un documento de Org-mode."))

(defmethod protocolo:materializar ((a org) situacion datos destino)
  (declare (ignore datos))
  (protocolo:con-informe (a)
    (dolist (r (protocolo:requerimientos situacion))
      (destructuring-bind (capacidad nodo detalle) r
        (protocolo:requerir a capacidad nodo :detalle detalle)))
    (with-open-file (flujo destino :direction :output :if-exists :supersede)
      (format flujo "#+title: ~a~%" (nucleo:etiqueta situacion)))
    destino))
```

- **`protocolo:materializar`** es el punto de entrada: recibe la situación,
  los datos y dónde escribir.
- **`protocolo:con-informe`** abre el informe de conformidad y lo devuelve al
  final.
- **`protocolo:requerimientos`** lee la descripción y dice qué necesita: "esta
  colección crece", "este campo lo escribe el usuario", "esta marca señala un
  estado". **`protocolo:requerir`** pregunta a la arquitectura, una por una, si
  sabe hacerlo.

El paquete solo usa `common-lisp`. El protocolo y el núcleo se llaman con su
prefijo (`protocolo:`, `nucleo:`), para que se vea de dónde viene cada cosa.
El paquete **no puede usar el del lenguaje** (`situacion.lenguaje`), porque
una arquitectura no debe saber cómo se escriben las descripciones. Las tres
arquitecturas del repositorio lo tienen prohibido, y una prueba lo comprueba.

```
$ ./probar.sh org-1.lisp
  rechaza  con-crecimiento        org no declara que hacer sin con-crecimiento.
  rechaza  con-entrada            org no declara que hacer sin con-entrada.
  rechaza  con-derivacion-viva    org no declara que hacer sin con-derivacion-viva.
  rechaza  con-marcado-visual     org no declara que hacer sin con-marcado-visual.
  rechaza  con-marcado-textual    org no declara que hacer sin con-marcado-textual.
  0 nativas, 0 emuladas, 0 degradadas, 5 rechazadas
```

Todo sale rechazado, y es lo correcto. La arquitectura no ha declarado saber
hacer nada, y **callar no puede significar "algo saldrá"**: por defecto, lo
que no se declara se rechaza.

# Lección 2: escribir los datos

Se escribe una sección de Org por colección, con su tabla. Los valores los da
el evaluador:

```lisp
    (let ((entorno (nucleo:hacer-entorno situacion datos)))
      ...
        (dolist (coleccion (nucleo:colecciones situacion))
          (escribir-coleccion coleccion entorno flujo)))

(defun escribir-coleccion (coleccion entorno flujo)
  (let ((campos (nucleo:campos coleccion)))
    (format flujo "* ~a~%~%" (nucleo:etiqueta coleccion))
    (escribir-fila flujo (mapcar #'nucleo:etiqueta campos))
    (format flujo "|-~%")
    (dolist (fila (nucleo:filas-de entorno (nucleo:nombre coleccion)))
      (escribir-fila flujo
                     (loop for campo in campos
                           collect (celda (nucleo:valor-de-campo
                                           entorno fila (nucleo:nombre campo))))))
    (terpri flujo)))
```

- **`nucleo:hacer-entorno`** junta la situación con sus datos.
- **`nucleo:filas-de`** da las filas de una colección.
- **`nucleo:valor-de-campo`** da el valor de un campo en una fila, **también
  si es derivado**: el evaluador lo calcula.
- **`nucleo:como-texto`** (dentro de `celda`) escribe un valor como lo
  escriben las demás arquitecturas: números, fechas, el vacío.

```
* Asignaturas

| Abrev | Asignatura | Frec | Asignadas | Faltan |
|-
| AL | Algebra Lineal | 3 | 3 | 0 |
| AM | Analisis Matematico | 2 | 3 | -1 |
...
```

La columna `Faltan` es derivada y sale bien calculada sin haber escrito una
sola línea de cálculo. En Emacs, `TAB` dentro de la tabla la alinea.

# Lección 3: declarar lo que se sabe hacer

Aquí está la idea central del protocolo. Una arquitectura no hereda de
`arquitectura` a secas, sino de las **capacidades** que cumple. Cada una es una
promesa: "esto lo hago tal cual".

```lisp
(defclass org (protocolo:con-busqueda-por-clave     ; traer un dato de otra tabla
               protocolo:con-orden-declarado        ; filas en el :orden declarado
               protocolo:con-conteo-de-distintos    ; cuantas-distintas
               protocolo:con-validacion-de-forma)   ; fechas y horas bien escritas
  ()
  (:documentation "Salida a un documento de Org-mode."))
```

Estas cuatro se cumplen gratis, porque las resuelve el evaluador al generar.
Lo que **no** se declara llega a **`protocolo:resolver-carencia`**, que tiene
que contestar una de tres cosas, con una nota:

| Respuesta | Cuándo |
|---|---|
| `:emula` | No la tengo, pero la fabrico de otra forma |
| `:degrada` | Hago una versión más pobre **que sigue sirviendo para lo mismo** |
| `:rechaza` | No hay versión honesta: fingirla sería mentir |

La regla para elegir: **se degrada si el resultado sigue sirviendo; se
rechaza si parecería correcto y no lo sería.** Un documento que aparenta
admitir entrada y no la admite es peor que un error.

```lisp
(defmethod protocolo:resolver-carencia ((a org) capacidad nodo)
  (declare (ignore nodo))
  (case capacidad
    (protocolo:con-derivacion-viva
     (values :degrada "los valores se calculan al generar; Org no los recalcula"))
    (protocolo:con-entrada
     (values :degrada "se escribe el valor actual; editarlo no cambia nada mas"))
    (protocolo:con-crecimiento
     (values :degrada "se escribe lo que hay; para anadir filas hay que regenerar"))
    (protocolo:con-dominio-de-entrada
     (values :degrada "los valores admitidos no se comprueban"))
    (protocolo:con-relacion-uno-a-muchos
     (values :degrada "se escribe cuantas filas relacionadas hay, no cuales"))
    (protocolo:con-navegacion
     (values :emula "cada vista es una cabecera de Org"))
    (t (values :rechaza
               (format nil "org todavia no sabe hacer ~(~a~)" capacidad)))))
```

```
$ ./probar.sh org-3.lisp departamento
  degrada  con-crecimiento            se escribe lo que hay; para anadir filas hay que regenerar
  degrada  con-derivacion-viva        los valores se calculan al generar; Org no los recalcula
  ...
  cumple   con-busqueda-por-clave     hay que traer un dato de profesores a partir de una clave
  rechaza  con-marcado-visual         org todavia no sabe hacer con-marcado-visual
  rechaza  con-marcado-textual        org todavia no sabe hacer con-marcado-textual
  emula    con-navegacion             cada vista es una cabecera de Org
  3 nativas, 1 emuladas, 5 degradadas, 2 rechazadas
```

El informe dice, capacidad por capacidad, qué hace la arquitectura y a qué
coste. Eso es lo que convierte "mi arquitectura funciona" en algo
comprobable. Las capacidades que existen hoy son veinte; la lista está en
`protocolo/paquete.lisp` y cada una está explicada en
`protocolo/capacidades.lisp`.

# Lección 4: las marcas

Una marca declara un significado y una severidad, **nunca un color**. Org no
tiene colores por celda, así que el estado se escribe en palabras, en una
columna:

```lisp
(defclass org (...
               protocolo:con-marcado-textual)   ; nuevo
  ...)

    ;; en resolver-carencia:
    (protocolo:con-marcado-visual
     (values :degrada "el estado se escribe en una columna, sin color"))

    ;; en cada fila de la tabla, una celda mas:
    (list (nucleo:texto-de-estado entorno fila))
```

**`nucleo:texto-de-estado`** da el texto ya hecho: la explicación de cada
marca que dispara en la fila. Es el mismo texto que escriben el Excel y la
página.

```
| Abrev | Asignatura | Frec | Asignadas | Faltan | Estado |
|-
| AL | Algebra Lineal | 3 | 3 | 0 | completa |
| AM | Analisis Matematico | 2 | 3 | -1 | Sobra 1 turno |
| ICD | Introduccion a Ciencia de Datos | 2 | 1 | 1 | Falta 1 turno |
```

Una arquitectura de Emacs de verdad podría **cumplir** el marcado visual con
*faces* o con *overlays*: cada severidad tendría su cara. Bastaría con
declarar `protocolo:con-marcado-visual` y pintar en vez de escribir. Para
saber qué celdas pinta cada marca está `nucleo:campos-marcados`.

# Lección 5: las vistas

Hasta ahora se escribía una tabla por colección. Pero lo que la descripción
pide enseñar son sus **vistas**: listas, listas agrupadas, rejillas, vistas
partidas en secciones. El núcleo ya sabe qué filas presenta cada vista y en
qué orden. La arquitectura solo decide cómo dibujarlas.

```lisp
        (dolist (vista (nucleo:vistas situacion))
          (if (nucleo:cruzada-p vista)
              (escribir-cruzada situacion vista entorno flujo)
              (escribir-coleccion (nucleo:coleccion-llamada situacion (nucleo:fuente vista))
                                  entorno flujo
                                  (nucleo:etiqueta vista)
                                  (nucleo:agrupacion vista))))
        (dolist (coleccion (nucleo:colecciones-sin-vista-de-lista situacion))
          (escribir-coleccion coleccion entorno flujo (nucleo:etiqueta coleccion) nil))
```

Las funciones del núcleo que hacen el trabajo:

| Función | Qué da |
|---|---|
| `nucleo:filas-en-orden-de-presentacion` | El orden de las filas y dónde empieza cada grupo (`:agrupada-por`) |
| `nucleo:valores-de-eje` | Los valores de las filas o columnas de una rejilla, en orden |
| `nucleo:secciones-de-vista` | Los valores por los que se parte la vista (`:secciones`) |
| `nucleo:filas-que-presenta` | Las filas que pasan el filtro `:donde` de la vista |
| `nucleo:aviso-fuera-de-dominio` | El aviso ya redactado si un dato cae fuera del dominio de un eje |

Con eso se declaran cinco capacidades más: `con-tabla-cruzada`,
`con-particion-de-vista`, `con-agrupacion-en-vista`, `con-filtro-de-vista` y
`con-casilla-en-conflicto`. Si dos filas caen en la misma casilla, se escriben
las dos separadas por `/`: el choque se enseña en vez de esconderse.

```
$ ./probar.sh org-5.lisp horario-del-grupo

* Horario semanal

| Turno | lunes | martes | miercoles |
|-
| T1 | AL | AL | AL |
| T2 | L | IP | AL |
| T3 |  | AM |  |
```

Desde esta lección la arquitectura ya no rechaza nada en ninguna de las 18
descripciones:

```
$ ./probar.sh org-5.lisp todas
  ok    plan-del-grupo          2 cumple,  0 emula,  4 degrada,  0 rechaza
  ok    horario-saul           26 cumple,  1 emula,  5 degrada,  0 rechaza
  ...
18 descripciones, 0 fallos
```

# Lección 6: recálculo vivo con fórmulas de Org

Org sabe recalcular una tabla. Una línea `#+TBLFM:` debajo dice cómo se
calcula cada columna, y `C-u C-c C-c` dentro de la tabla lo recalcula. Si la
expresión de cada campo derivado se traduce a esa fórmula, editar una entrada
en Emacs recalcula lo derivado: eso es **derivación viva**.

La traducción se hace con otra operación del protocolo,
**`protocolo:emitir-expresion`**, especializada **por arquitectura y por tipo
de nodo**:

```lisp
(defmethod protocolo:emitir-expresion ((a org) e ambito coleccion)
  "Cualquier nodo que no tenga un metodo mas concreto: sin traduccion."
  (error 'sin-traduccion))

(defmethod protocolo:emitir-expresion ((a org) (e nucleo:ref-campo) ambito coleccion)
  "(de fila X) es la columna de X en la misma fila: $N."
  (let ((campo (nucleo:campo-llamado coleccion (nucleo:campo e))))
    (if (and campo (string= (symbol-name (nucleo:variable e)) "FILA"))
        (format nil "$~d" (columna campo coleccion))
        (error 'sin-traduccion))))

(defmethod protocolo:emitir-expresion ((a org) (e nucleo:aplicacion) ambito coleccion)
  "+ - * entre las traducciones de los argumentos."
  (let ((op (symbol-name (nucleo:operador e))))
    (if (member op '("+" "-" "*") :test #'string=)
        (format nil (concatenate 'string "(~{~a~^" op "~})")
                (mapcar (lambda (x) (protocolo:emitir-expresion a x ambito coleccion))
                        (nucleo:argumentos e)))
        (error 'sin-traduccion))))
```

Hay también un método para los números (`nucleo:literal`) y otro para los
parámetros fijos (`nucleo:ref-parametro`). El último argumento es el **plan**:
lo que la arquitectura necesita para saber dónde está cada cosa. Aquí basta la
colección, para saber en qué columna está cada campo. El plan es de la
arquitectura y **el núcleo nunca lo mira**. Por eso en el núcleo no hay ni una
letra de columna, y por eso Excel puede tener sus `A1:B7` y Org sus `$5` sin
que ninguno sepa del otro.

Ahora la clase **declara** `protocolo:con-derivacion-viva`. Pero no todo se
puede traducir: una búsqueda en otra tabla, por ejemplo, no tiene fórmula en
Org. Para esos campos, el informe se corrige **campo a campo** con
**`protocolo:rebajar-en-informe`**:

```lisp
(protocolo:rebajar-en-informe
 'protocolo:con-derivacion-viva
 (format nil "~(~a~) se recalcula al editar" (nucleo:nombre campo))
 :degrada
 (format nil "~(~a~) se calcula al generar y no se recalcula" (nucleo:nombre campo)))
```

```
$ ./probar.sh org-6.lisp

| Abrev | Asignatura | Frec | Asignadas | Faltan | Estado |
|-
| AL | Algebra Lineal | 3 | 3 | 0 | completa |
...
#+TBLFM: $5=($3-$4);N

  emula    con-entrada            se edita la celda en Emacs y C-u C-c C-c recalcula;
                                  nada protege las celdas fijas
  cumple   con-derivacion-viva    faltan se recalcula al editar
  degrada  con-marcado-visual     el estado se escribe en una columna, sin color,
                                  y no se recalcula
```

El `;N` le dice a Org que trate como 0 lo que no sea un número, que es lo que
hace el evaluador con un vacío en una suma.

**Cómo se comprobó sin Emacs.** `comprobar_formulas.py` lee cada `.org`,
recalcula cada fórmula con la misma regla que Org con `;N` y la compara con el
valor que escribió el evaluador. Sobre las 18 descripciones salen 7 fórmulas
y 58 celdas recalculadas, con 0 discrepancias. Eso prueba que la traducción
calcula lo mismo que el núcleo. **Lo que no prueba es que Org-mode se comporte
exactamente así**: falta abrirlo en Emacs y pulsar `C-u C-c C-c`.

# Lo que se aprendió, en una tabla

| Pieza del protocolo | Para qué | Lección |
|---|---|---|
| `defclass` con capacidades | Declarar lo que se cumple tal cual | 1, 3 |
| `materializar` | Punto de entrada | 1 |
| `con-informe`, `requerimientos`, `requerir` | El informe de conformidad | 1 |
| `resolver-carencia` | Qué se hace con lo que no se cumple | 3 |
| `rebajar-en-informe` | Corregir el informe para un nodo concreto | 6 |
| `emitir-expresion` | Traducir el cálculo al lenguaje del destino | 6 |

El protocolo tiene otras operaciones que esta arquitectura no necesitó:
`planificar`, `planificar-coleccion`, `planificar-campo`, `planificar-vista`,
`emitir`, `emitir-marca`, `emitir-entrada`, `emitir-vista` y
`nivel-de-recalculo`. Sirven para separar la planificación (decidir dónde va
cada cosa) de la emisión (escribirla), que es lo que hace la arquitectura de
Excel. Todas están documentadas en `protocolo/genericas.lisp`.

# Para seguir: hacia la arquitectura de Emacs

Lo que le falta a esta salida para ser una arquitectura de Emacs completa, de
lo más fácil a lo más difícil:

1. **Abrirla en Emacs** y comprobar que `C-u C-c C-c` recalcula como dice la
   lección 6.
2. **Marcado visual con *faces*.** Declarar `con-marcado-visual` y pintar las
   celdas que da `nucleo:campos-marcados`, según la severidad.
3. **Que las marcas se recalculen.** Hoy el estado se calcula al generar.
   Habría que traducir las condiciones de las marcas, igual que la lección 6
   traduce los campos.
4. **Dominios de entrada.** Un `completing-read` con los valores admitidos
   en vez de escribir a mano.
5. **Búsquedas y agregados vivos.** `suma`, `cuantas` y `la-fila-de` sobre
   otra tabla. Org lo permite con referencias remotas (`remote(nombre,...)`).

Para ver cómo lo resolvieron las otras arquitecturas:

- `texto/`: la más pequeña (unas 400 líneas). Es lo más parecido a esta.
- `web/expresiones.lisp`: `emitir-expresion` completo, nodo por nodo, hacia
  JavaScript.
- `excel/formula.lisp`, `excel/agregados.lisp`, `excel/busqueda.lisp`: el
  mismo trabajo hacia fórmulas de hoja de cálculo, que es lo más parecido a
  las fórmulas de Org.
