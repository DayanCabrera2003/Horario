# Tutoriales

Dos tutoriales por lecciones, cada uno con su PDF y con los archivos de cada
lección listos para ejecutar.

| Tutorial | Qué enseña | Empieza por |
|---|---|---|
| [`situaciones/`](situaciones/) | Describir una situación propia en el lenguaje y sacar de ella el Excel, la página web y el texto | `Tutorial 1 - Situaciones propias.pdf` |
| [`arquitecturas/`](arquitecturas/) | Añadir una arquitectura de salida propia usando solo el protocolo: una salida a Org-mode, camino a la de Emacs | `Tutorial 2 - Arquitectura propia.pdf` |

Los guiones encuentran el repositorio solos, así que basta con clonarlo:

```sh
cd tutoriales/situaciones
./generar.sh leccion-1.lisp carga datos-de-carga     # deja salida/carga.xlsx, .html y .txt

cd ../arquitecturas
./probar.sh org-6.lisp                                # deja salida/plan-del-grupo.org
./probar.sh org-6.lisp todas                          # las 18 descripciones del repositorio
```

Hace falta SBCL. Para el `.xlsx` del primer tutorial, además, Python con
openpyxl.

`construir.sh` regenera los PDF a partir de los `.md` (pandoc y xelatex).
Solo hace falta si se cambia el texto.
