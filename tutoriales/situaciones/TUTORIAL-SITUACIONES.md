---
title: "Tutorial 1: describir tus propias situaciones"
subtitle: "De una tabla vacía a un libro de Excel y una página web, en seis lecciones"
author: Dayan Cabrera
date: noviembre de 2026
lang: es
---

# Antes de empezar

Este tutorial enseña a escribir una situación propia en el lenguaje y a sacar
de ella el Excel, la página web y el texto. Va por lecciones cortas. Cada una
parte de la anterior y añade una sola idea, y cada lección es un archivo
completo que se puede ejecutar tal cual.

El ejemplo que crece a lo largo del tutorial es la **carga docente de un
departamento**: profesores, asignaturas, quién da qué y quién pasa del tope de
horas.

Los archivos `leccion-N.lisp` y el guion `generar.sh` están en la carpeta
`tutoriales/situaciones/` del repositorio, junto a este PDF, y también
completos en el apéndice del final. Se probaron el 3 de noviembre de 2026
contra `Horario` en `main` (`f0962e6`): generan sin errores, y las lecciones
3 y 5 se comprobaron además con los verificadores del repositorio.
LibreOffice recalculó el libro, Node ejecutó la página y se leyó el texto, y
los tres coinciden con el evaluador del núcleo. Los pasos para arrancar y
exportar desde SBCL se probaron el 4 de diciembre de 2026 en un clon nuevo
(`80c0ff1`).

La lección 1 recorre el camino completo, de abrir SBCL a tener los archivos
terminados. Las demás lecciones solo cambian la descripción: se cargan y se
exportan igual.

## Lo que hace falta

- **SBCL** (Common Lisp). No hace falta Quicklisp.
- **Python 3 con openpyxl** (`pip install openpyxl`), para convertir el plano del
  libro en un `.xlsx` de verdad.
- El repositorio `Horario` clonado, en cualquier carpeta.

# Lección 1: una tabla con datos fijos

Esta lección tiene tres pasos: poner el sistema en marcha, escribir la
descripción y exportarla. Los pasos 1 y 3 son iguales en todas las lecciones.

## Paso 1: poner el sistema en marcha

Abre una terminal **en la carpeta del repositorio** y arranca SBCL desde ahí:

```sh
cd Horario
sbcl
```

Trabajar desde esa carpeta importa porque las rutas de los pasos siguientes,
como `tutoriales/...` y `salida/...`, se leen a partir de ella.

En el prompt de SBCL (`*`) se escriben tres cosas, una vez por sesión:

```lisp
;; 1. Cargar ASDF, el sistema de construccion de Common Lisp.
(require :asdf)

;; 2. Decirle a ASDF donde esta el repositorio: la carpeta actual.
(push (uiop:getcwd) asdf:*central-registry*)

;; 3. Cargar el lenguaje, el analisis y las tres salidas.
(asdf:load-system :situacion/demostracion)
```

La tercera línea compila todo la primera vez y tarda un poco. Saca muchas
líneas que empiezan por `;` y algún `STYLE-WARNING`, y eso es normal. Las
siguientes veces usa lo ya compilado y tarda un par de segundos. Termina
cuando vuelve a salir el `*` y la última respuesta es `T`.

`situacion/demostracion` carga lo necesario de una vez: el lenguaje
(`defsituacion`, `campo`...), el análisis que revisa la descripción y las tres
salidas (texto, página web y libro de Excel). Los sistemas sueltos están en
`situacion.asd`, en la raíz del repositorio.

Si usas Emacs con SLIME o Sly, lo único que cambia es la carpeta: el Lisp
arranca donde arranque Emacs. Antes del paso 2, ve a la carpeta del
repositorio con `,cd` en el REPL, o pon en el paso 2 la ruta completa:
`(push #p"/ruta/a/Horario/" asdf:*central-registry*)`.

## Paso 2: la descripción

```lisp
(in-package #:situacion.casos)

(defsituacion carga (:etiqueta "Carga docente del departamento")

  ;; Una coleccion es una tabla. Cada fila es un profesor.
  (coleccion profesores
    (:etiqueta "Profesores")
    (:clave nombre)                      ; lo que identifica una fila
    (campo nombre    :rol fijo :etiqueta "Profesor")
    (campo categoria :rol fijo :etiqueta "Categoria"))

  ;; Una vista dice que se ensena y como.
  (vista lista :de profesores :etiqueta "Profesores del departamento"))

;; Los datos: una lista por coleccion, una FILA por renglon.
(defparameter datos-de-carga
  (datos (list "profesores"
               (fila "nombre" "Rosa Perez"   "categoria" "Titular")
               (fila "nombre" "Julio Diaz"   "categoria" "Auxiliar")
               (fila "nombre" "Marta Gil"    "categoria" "Asistente"))))
```

Las cuatro piezas que aparecen siempre:

- **`defsituacion`** envuelve todo y le da un título.
- **`coleccion`** es una tabla de datos. `:clave` dice qué campo identifica
  cada fila; puede ser más de uno.
- **`campo`** es una columna. `:etiqueta` es lo que se ve en la cabecera.
  `:rol fijo` quiere decir que el valor viene en los datos y nadie lo toca.
- **`vista`** es lo que se enseña. Sin vista, la tabla existe, pero no se
  presenta como tal.

La descripción y los datos van separados a propósito: la misma descripción
sirve para el departamento de este año y el del que viene.

La primera línea, `(in-package #:situacion.casos)`, hace falta para poder usar
`datos` y `fila`. Se pone siempre igual.

Resultado en texto:

```
Profesores del departamento
  Profesor    Categoria  Estado
  ----------  ---------  ------
  Rosa Perez  Titular
  Julio Diaz  Auxiliar
  Marta Gil   Asistente
```

La columna `Estado` sale vacía. Se llena en la lección 3.

## Paso 3: cargarla y exportarla

Para usar la descripción hay que cargar su archivo y pasar al paquete
`situacion.casos`, donde quedan `carga` y `datos-de-carga`:

```lisp
(load "tutoriales/situaciones/leccion-1.lisp")
(in-package #:situacion.casos)
```

El prompt sigue siendo `*`. Antes de exportar conviene pedir la revisión:

```lisp
(analisis:analizar carga)
```

Si la descripción está bien, responde con la situación (`#<SITUACION...>`) y
`NIL`, que quiere decir "ningún problema". Si tiene un error, lo dice en
palabras (lección 6).

Ahora se exporta. Cada salida es una **arquitectura**, y todas se usan igual:
`protocolo:materializar` recibe la arquitectura, la situación, los datos y el
archivo donde escribir.

```lisp
;; La carpeta de salida, por si no existe.
(ensure-directories-exist "salida/")

;; Texto: un .txt para leer en la terminal.
(protocolo:materializar (situacion.texto:hacer-texto)
                        carga datos-de-carga "salida/carga.txt")

;; Pagina web: un .html que se abre con el navegador.
(protocolo:materializar (situacion.web:hacer-web)
                        carga datos-de-carga "salida/carga.html")

;; Excel, primera mitad: el plano del libro, en JSON.
(protocolo:materializar (situacion.excel:hacer-excel)
                        carga datos-de-carga "salida/carga-plano.json")
```

**El Excel se hace en dos pasos.** El Lisp no escribe el `.xlsx` directamente.
Escribe un **plano**, un JSON que dice qué va en cada celda: fórmulas,
desplegables, colores y protección. Un programa en Python lo convierte en el
libro. Desde **otra terminal**, también en la carpeta `Horario`:

```sh
python3 materializador/materializar.py salida/carga-plano.json salida/carga.xlsx
```

También se puede llamar desde el mismo SBCL, sin cambiar de terminal:

```lisp
(uiop:run-program '("python3" "materializador/materializar.py"
                    "salida/carga-plano.json" "salida/carga.xlsx")
                  :output t :error-output t)
```

En los dos casos responde `Escrito salida/carga.xlsx`. Hace falta openpyxl
(ver "Lo que hace falta").

Al final quedan en `Horario/salida/`:

| Archivo | Qué es |
|---|---|
| `carga.txt` | El contenido sin nada vivo, para leer en la terminal |
| `carga.html` | La página: se escribe en una casilla y todo se recalcula |
| `carga.xlsx` | El libro: fórmulas vivas, desplegables, colores, celdas protegidas |
| `carga-plano.json` | El plano del libro. Ya no hace falta y se puede borrar |

**El informe de conformidad.** `materializar` devuelve dos cosas: dónde
escribió y un informe que dice qué pudo hacer esa salida tal cual (`cumple`),
qué imitó (`emula`), qué hizo a medias (`degrada`) y qué no pudo hacer
(`rechaza`). En el REPL el informe sale en crudo. Para leerlo en tabla:

```lisp
(protocolo:escribir-informe
  (nth-value 1 (protocolo:materializar (situacion.texto:hacer-texto)
                                       carga datos-de-carga "salida/carga.txt")))
```

```
Informe de conformidad        Arquitectura: texto
--------------------------------------------------------------------
  degrada  con-entrada                  se escribe el valor actual; el documento no es editable
  ...
```

El texto, por ejemplo, "degrada" la entrada, porque un `.txt` no se puede
editar.

**Para la lección siguiente** no hace falta salir de SBCL ni repetir el
paso 1. Se escribe `(load ...)` con el archivo nuevo y se exporta igual. Si se
corrige un archivo, basta con volver a cargarlo.

## Los atajos: todo de una vez

Cuando ya se entiende cada paso, hay tres atajos. Los tres hacen el análisis,
escriben `carga.txt`, `carga.html` y `carga.xlsx` (Python incluido, sin dejar
archivos intermedios) y enseñan los informes. Si la descripción tiene un
error, escriben solo el mensaje, con lo que hay que hacer, y no generan nada.

**Desde SBCL.** El paso 1 se reduce a una línea, desde cualquier carpeta:

```lisp
(load "/ruta/a/Horario/arrancar.lisp")
```

Deja el sistema cargado y el prompt ya en `situacion.casos`. Después, cargar
y exportar son dos líneas (fuera de la carpeta `Horario`, con la ruta
completa que escribe `arrancar.lisp` al terminar):

```lisp
(load "tutoriales/situaciones/leccion-1.lisp")
(exportar carga datos-de-carga)
```

Deja los archivos en `salida/`. Si falta `python3` u openpyxl lo dice antes
de generar nada. Admite `:en "otra-carpeta/"`, `:nombre "otro"` y
`:abrir t`, que abre la página al terminar. Tras corregir el archivo, basta
con repetir las dos líneas.

**Desde Emacs.** Con `(load "/ruta/a/Horario/emacs/situacion.el")` en el
init, `M-x situacion-generar` hace lo mismo con el archivo del buffer: toma
los nombres de `defsituacion` y del `defparameter` de los datos (si hay
dudas, los pregunta; con `C-u`, siempre), usa el REPL de SLIME o Sly si está
conectado o un `sbcl` aparte si no, deja los archivos en `salida/` junto al
archivo y enseña el informe en el buffer `*situacion*`. En SLIME o Sly, tras
`arrancar.lisp`, el paquete se cambia con `,in-package situacion.casos`.

**Desde la terminal**, sin abrir SBCL:

```sh
cd Horario/tutoriales/situaciones
./generar.sh leccion-1.lisp carga datos-de-carga
```

Los tres argumentos son el archivo, el nombre de la situación (lo que va
después de `defsituacion`) y el nombre de los datos (lo que va después de
`defparameter`). Deja los archivos en `./salida/`, dentro de la carpeta desde
donde se llama.

### Los datos fuera del archivo

El tercer argumento de `generar.sh` también puede ser un archivo de datos
`.json`. Sirve para tres cosas:

- **Seguir en la página lo que se escribió en el Excel, o al revés.** La
  página guarda sola lo que se escribe (sobrevive a recargar) y tiene botones
  para descargar sus datos, cargar un archivo y volver a los originales. Del
  libro los saca `python3 materializador/devolver_datos.py carga.xlsx
  carga-datos.json`. Con ese archivo, `./generar.sh leccion-4.lisp carga
  carga-datos.json` genera los tres documentos con lo escrito. (Solo hay
  algo que devolver si la situación tiene campos de entrada: la de la
  lección 1 no tiene, y el programa lo dice.)
- **Traer los datos de una hoja de cálculo o de CSV** en vez de escribir
  `(fila ...)` a mano: `./importar.sh leccion-4.lisp carga profesores.csv
  asignaciones.csv` escribe `salida/carga-datos.json`. Cada archivo (o cada
  hoja de un `.xlsx`) es una colección por su nombre, y la primera fila lleva
  los nombres de los campos o sus etiquetas.
- Un archivo de datos solo vale para su descripción: si es de otra, se dice y
  no se genera nada.

# Lección 2: lo que escribe el usuario y lo que se calcula solo

Cada campo tiene uno de **tres roles**:

| Rol | Quién pone el valor | En el Excel y en la página |
|---|---|---|
| `fijo` | Los datos, al generar | Celda bloqueada |
| `entrada` | El usuario | Casilla editable |
| `derivado` | Una expresión | Fórmula, celda bloqueada |

```lisp
    (campo clases    :rol entrada :tipo entero :etiqueta "Horas de clase")
    (campo tutorias  :rol entrada :tipo entero :etiqueta "Horas de tutoria")
    (campo total     :rol derivado :tipo entero :etiqueta "Total"
           (+ (de fila clases) (de fila tutorias))))

  (vista lista :de profesores :entrada t :etiqueta "Profesores del departamento"))
```

- `:tipo entero` dice que es un número. Los tipos son `texto` (el de por
  defecto), `entero`, `numero`, `fecha`, `hora` y `booleano`.
- `(de fila clases)` lee el campo `clases` **de la misma fila**. Es la forma
  de referirse a otra columna.
- `:entrada t` en la vista dice que en ella se puede escribir.

Los datos de entrada pueden venir rellenos o no. A Marta Gil le falta la
tutoría y su total sale 8, porque un vacío cuenta como 0 en una suma:

```
  Profesor    Categoria  Horas de clase  Horas de tutoria  Total
  Rosa Perez  Titular    10              4                 14
  Julio Diaz  Auxiliar   14              6                 20
  Marta Gil   Asistente  8                                 8
```

**Pruébalo:** abre `carga.html`, cambia las horas de clase de Rosa y mira el
total. En `carga.xlsx` pasa lo mismo, porque `Total` es una fórmula.

# Lección 3: marcas y parámetros

Una **marca** nombra un estado que importa ("pasa del tope", "le falta
profesor"). Dice **qué significa**, nunca de qué color se pinta: cada salida
decide cómo enseñarlo. El Excel rellena la celda, la página le pone una clase
de color y el texto escribe la explicación en la columna `Estado`.

Un **parámetro** es un valor suelto con nombre, como un tope. Con
`:rol entrada` se puede cambiar en el documento.

```lisp
  (parametro tope :tipo entero :valor 18 :rol entrada :etiqueta "Tope de horas")

  (marca pasa-del-tope
    :cuando    (> (de fila total) (parametro tope))
    :sobre     (nombre total)              ; que celdas se senalan
    :severidad problema                    ; informativa, advertencia o problema
    :leyenda   "El profesor pasa del tope de horas"
    :explica   (texto "Pasa del tope por " (- (de fila total) (parametro tope))
                      (plural (- (de fila total) (parametro tope)) " hora" " horas")))

  (marca sin-tutorias
    :cuando    (vacio? (de fila tutorias))
    :sobre     (tutorias)
    :severidad advertencia
    :explica   "Falta escribir las horas de tutoria")
```

| Opción | Para qué |
|---|---|
| `:cuando` | La condición. Si se cumple, la fila tiene la marca |
| `:sobre` | Qué celdas de la fila se señalan |
| `:severidad` | `informativa`, `advertencia` o `problema`. De ahí sale el color |
| `:explica` | El texto que se lee en `Estado`. Puede calcular cosas |
| `:leyenda` | Una frase fija para la leyenda del libro. Hace falta cuando `:explica` cambia de una fila a otra |

`(texto ...)` pega trozos de texto y números, y `(plural n "hora" "horas")`
elige la palabra según el número. `(vacio? X)` es cierto si el usuario aún no
ha escrito nada en `X`.

```
  Profesor    ...  Total  Estado
  Rosa Perez  ...  14
  Julio Diaz  ...  20     Pasa del tope por 2 horas
  Marta Gil   ...  8      Falta escribir las horas de tutoria
```

**Pruébalo:** en la página, sube el tope a 20 y la marca de Julio desaparece.
Escribe una tutoría para Marta y desaparece la suya. En el libro, el tope está
en la hoja `Parametros`.

# Lección 4: varias tablas que se miran entre sí

Ahora las horas de clase no se escriben a mano: salen de una segunda tabla,
`asignaciones`, que dice qué profesor da cada asignatura en cada grupo.

```lisp
  (coleccion asignaciones
    (:etiqueta "Asignaciones")
    (:clave asignatura grupo)            ; clave compuesta: dos campos
    (:crece)                             ; se le pueden anadir filas
    (campo asignatura :rol fijo :etiqueta "Asignatura")
    (campo grupo      :rol fijo :etiqueta "Grupo")
    (campo horas      :rol fijo :tipo entero :etiqueta "Horas")
    (campo profesor   :rol entrada :etiqueta "Profesor"
           :dominio (los nombre de profesores))
    (campo categoria  :rol derivado :etiqueta "Categoria del profesor"
           (el categoria de (la-fila-de profesores :donde (= nombre (de fila profesor)))
               :si-no "")))
```

Y en `profesores`:

```lisp
    (campo clases :rol derivado :tipo entero :etiqueta "Horas de clase"
           (suma horas de asignaciones :donde (= profesor (de fila nombre))))
    (campo grupos :rol derivado :tipo entero :etiqueta "Grupos"
           (cuantas asignaciones :donde (= profesor (de fila nombre))))
```

Lo nuevo:

- **`:dominio`** convierte una entrada en un desplegable. `(los nombre de
  profesores)` son los nombres de la otra tabla, así que si se añade un
  profesor aparece en la lista. Para una lista escrita a mano está
  `(uno-de "C111" "C112")`.
- **`:crece`** dice que a la tabla se le añadirán filas después de generar.
  El Excel deja filas de reserva y la página pone un botón para añadir.
- **`suma`, `cuantas`, `minimo`, `maximo`** recorren otra tabla.
- **`la-fila-de` con `el`** buscan un dato en otra tabla. `:si-no` es lo que
  sale si no se encuentra.
- **La regla del `:donde`.** Dentro de un `:donde`, un nombre suelto
  (`profesor`, `nombre`) es un campo de la fila **de la otra tabla** que se
  está recorriendo. `(de fila nombre)` es un campo de **esta** fila. Así,
  `(= profesor (de fila nombre))` se lee "las asignaciones cuyo profesor es
  este profesor".
- Con dos tablas, una marca puede necesitar `:en profesores` para saber a
  cuál pertenece. Si no se pone y hay duda, el análisis lo pide.

```
Profesores
  Profesor    Categoria  Horas de clase  Grupos  Horas de tutoria  Total  Estado
  Rosa Perez  Titular    6               1       4                 10
  Julio Diaz  Auxiliar   14              2       6                 20     Pasa del tope por 2 horas
  Marta Gil   Asistente  8               1                         8

Reparto de asignaturas
  Asignatura  Grupo  Horas  Profesor    Categoria del profesor  Estado
  Algebra     C111   6      Rosa Perez  Titular
  Algebra     C112   6      Julio Diaz  Auxiliar
  Analisis    C111   8      Julio Diaz  Auxiliar
  Analisis    C112   8      Marta Gil   Asistente
  Logica      C111   4                                          Falta asignar profesor
```

**Pruébalo:** en la página, asigna Lógica a Rosa. Su total sube a 14 y su
número de grupos a 2, la marca de Lógica desaparece y su categoría se rellena
sola.

# Lección 5: varias formas de ver los mismos datos

Los datos no cambian: se añaden dos vistas más sobre `asignaciones`.

```lisp
  ;; La misma tabla, con una cabecera por profesor.
  (vista por-profesor :de asignaciones :etiqueta "Lo que da cada profesor"
                      :agrupada-por profesor)

  ;; La misma tabla como rejilla: asignaturas en las filas, grupos en las
  ;; columnas, y en cada casilla el profesor. Se puede escribir en ella.
  (vista rejilla :de asignaciones :entrada t :etiqueta "Quien da que"
                 :filas    asignatura
                 :columnas (grupo :dominio (uno-de "C111" "C112"))
                 :muestra  profesor))
```

- **`:agrupada-por`** pone una cabecera por cada valor del campo.
- **`:filas`, `:columnas` y `:muestra`** hacen una **tabla cruzada**, la
  rejilla típica de un horario (día por turno). Los datos siguen siendo una
  fila por casilla; lo único que cambia es cómo se dibujan.
- Un eje escrito como `(grupo :dominio (uno-de ...))` fija qué columnas salen
  y en qué orden, aunque alguna esté vacía.
- Cada casilla tiene que corresponder a una sola fila. Aquí se cumple porque
  la clave de `asignaciones` es justo `asignatura` más `grupo`. Si no se
  cumpliera, el análisis lo dice y propone arreglos (`:secciones` o
  `:unica-salvo`; ver la guía del lenguaje).

```
Quien da que
  Asignatura  C111        C112
  ----------  ----------  ----------
  Algebra     Rosa Perez  Julio Diaz
  Analisis    Julio Diaz  Marta Gil
  Logica
```

En el libro, cada vista es una hoja. En la página, cada vista es una
sección, con un índice arriba para saltar entre ellas. Escribir en la rejilla es escribir en `asignaciones`, así que las
otras vistas y los totales de los profesores se actualizan.

Para partir una vista en varias tablas, una por valor (un horario por
profesor, por ejemplo), está `:secciones`. `corpus/horario-saul.lisp` lo usa.

# Lección 6: cuando algo está mal

El sistema revisa la descripción **antes** de generar nada. Tres errores
típicos y lo que responde:

**Un campo mal escrito** (`tutoria` en vez de `tutorias`):

```
La descripcion tiene 1 problema:
  - El campo profesores.total: la coleccion profesores no tiene un campo tutoria.
Tiene: nombre, categoria, clases, tutorias, total.
```

**Olvidar `(de fila ...)`** (escribir `clases` a secas fuera de un `:donde`):

```
Simbolo suelto SITUACION.CASOS::CLASES en el campo total de profesores,
fuera de todo :DONDE.
Fuera de un :DONDE hay que decir de que fila se habla, con
(DE FILA SITUACION.CASOS::CLASES) o (DE OTRA SITUACION.CASOS::CLASES).
```

**Una severidad que no existe** (`grave`):

```
La marca pasa-del-tope tiene severidad grave, que no es una de las tres.
Son :INFORMATIVA, :ADVERTENCIA y :PROBLEMA.
```

**En el REPL**, un error de la descripción abre el depurador de SBCL. Se ve
así:

```
debugger invoked on a SITUACION.ANALISIS:SITUACION-INVALIDA ...:
  La descripcion tiene 1 problema:
  - El campo profesores.total: la coleccion profesores no tiene un campo tutoria.
Tiene: nombre, categoria, clases, tutorias, total.
...
restarts (invokable by number or by possibly-abbreviated name):
  0: [ABORT] Exit debugger, returning to top level.
0]
```

El mensaje es el del análisis. Para salir del depurador se escribe el número
de la opción `ABORT`, aquí `0`, y se vuelve al `*`. Luego se corrige el
archivo y se vuelve a cargar con `(load ...)`.

El análisis también rechaza las referencias a tablas que no existen, los
campos que se calculan en círculo y las rejillas cuyas casillas no
corresponden a una sola fila. La lista completa está en la sección 6 de la
guía del lenguaje.

# Resumen en una página

```lisp
(in-package #:situacion.casos)

(defsituacion NOMBRE (:etiqueta "Titulo")
  (parametro P :tipo entero :valor 10 :rol entrada :etiqueta "...")

  (coleccion TABLA
    (:etiqueta "...")
    (:clave CAMPO ...)
    (:orden CAMPO ...)                  ; opcional
    (:crece)                            ; opcional
    (campo C :rol fijo|entrada|derivado
             :tipo texto|entero|numero|fecha|hora|booleano
             :etiqueta "..."
             :dominio (uno-de ...) | (los CAMPO de TABLA)   ; solo entrada
             EXPRESION))                                  ; solo derivado

  (marca M :en TABLA :cuando COND :sobre (CAMPOS)
           :severidad informativa|advertencia|problema
           :explica (texto ...) :leyenda "...")

  (vista V :de TABLA :entrada t :etiqueta "..."
           :agrupada-por CAMPO | :secciones CAMPO
           :filas EJE :columnas EJE :muestra CAMPO))       ; rejilla

(defparameter DATOS
  (datos (list "tabla" (fila "campo" valor ...) ...)))
```

Y para usarla, desde SBCL arrancado en la carpeta `Horario`:

```lisp
(require :asdf)                                   ; una vez por sesion
(push (uiop:getcwd) asdf:*central-registry*)
(asdf:load-system :situacion/demostracion)

(load "ARCHIVO.lisp")                             ; cada vez que cambie
(in-package #:situacion.casos)
(analisis:analizar NOMBRE)
(ensure-directories-exist "salida/")
(protocolo:materializar (situacion.texto:hacer-texto) NOMBRE DATOS "salida/NOMBRE.txt")
(protocolo:materializar (situacion.web:hacer-web)     NOMBRE DATOS "salida/NOMBRE.html")
(protocolo:materializar (situacion.excel:hacer-excel) NOMBRE DATOS "salida/NOMBRE-plano.json")
```

```sh
python3 materializador/materializar.py salida/NOMBRE-plano.json salida/NOMBRE.xlsx
```

| Expresión | Qué hace |
|---|---|
| `(de fila C)` | Campo `C` de esta fila |
| `(parametro P)` | Valor del parámetro |
| `+ - * /`, `< <= > >= = /=`, `y o no` | Aritmética, comparación, lógica |
| `(si COND A B)` | `A` si se cumple, `B` si no |
| `(vacio? X)` | Nadie ha escrito en `X` |
| `(texto ...)`, `(plural N "a" "as")` | Armar mensajes |
| `(redondear X 2)` | Redondear a 2 decimales |
| `(suma C de T :donde ...)` | Suma de un campo de otra tabla |
| `(cuantas T :donde ...)` | Cuántas filas cumplen |
| `(minimo C de T ...)`, `(maximo ...)` | Mínimo y máximo |
| `(cuantas-distintas C de T ...)` | Cuántos valores distintos |
| `(el C de (la-fila-de T :donde ...) :si-no "")` | Buscar un dato |
| `(existe x :en T :donde ...)` | ¿Hay alguna fila que cumpla? |
| `(las-filas-de T :donde ...)` | Todas las filas relacionadas (uno a muchos) |
| `(de (anterior fila) C)` | La fila anterior según `:orden` |

## Para seguir

Las descripciones reales del repositorio son el mejor material para copiar,
de menos a más:

1. `corpus/plan-del-grupo.lisp`: el más corto, con marcas.
2. `corpus/horario-del-grupo.lisp`: rejilla día por turno.
3. `corpus/defensas-de-tesis.lisp`: búsquedas, y una marca que detecta a un
   profesor citado en dos sitios a la vez.
4. `corpus/departamento.lisp`: varias tablas, agregados y relación uno a
   muchos.
5. `corpus/horario-saul.lisp`: un horario real completo, por grupo, por
   profesor y por aula.

Sus resultados ya generados están en `ejemplos/resultados/`.
