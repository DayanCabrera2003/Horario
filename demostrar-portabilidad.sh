#!/bin/sh
# Prueba de portabilidad: los datos pasan de un documento a otro.
#
# Sobre las descripciones del corpus y los casos de pruebas/casos/ en las que
# se puede escribir algo:
#
#   1. Se generan el libro y la pagina, y los datos originales en el formato
#      neutral (Lisp).
#   2. Se eligen unas ediciones como las de un usuario y lo que tendrian que
#      dar (ediciones_portabilidad.py).
#   3. Libro: se escriben con openpyxl, se devuelven los datos
#      (devolver_datos.py), se pasa el libro por LibreOffice y se devuelven
#      otra vez; los dos tienen que ser lo esperado (sonda_devolucion.py).
#   4. Pagina: en Chromium se escribe lo mismo, se recarga, se vuelve a los
#      originales, se carga lo que devolvio el libro y se rechaza un archivo
#      ajeno (sonda-portabilidad.js).
#   5. Vuelta: se regenera con lo que devolvio el libro, con lo que descargo
#      la pagina y con lo esperado. El evaluador tiene que decir lo mismo de
#      los tres, la pagina nueva (la del libro) se verifica contra el
#      evaluador con Node y en Chromium, y el libro nuevo (el de la pagina)
#      con LibreOffice.
#
# Todo queda en salida/portabilidad/. Sale con codigo 1 si algo no coincide.
set -e
cd "$(dirname "$0")"

D=salida/portabilidad
rm -rf "$D"
mkdir -p "$D"
fallos=0

cargar_sistema='(require :asdf)'
registro='(asdf:initialize-source-registry
            (list :source-registry (list :directory (uiop:getcwd))
                  :inherit-configuration))'
sistema='(handler-bind ((warning (function muffle-warning)))
           (asdf:load-system :situacion/demostracion))'

echo "Se generan los documentos y sus datos originales."
sbcl --noinform --disable-debugger --no-userinit \
  --eval "$cargar_sistema" --eval "$registro" --eval "$sistema" \
  --eval "(uiop:quit (if (situacion.demostracion:preparar-portabilidad \"$D/\") 0 1))" \
  > "$D/generacion.crudo" 2>/dev/null || fallos=1
grep -v '^;' "$D/generacion.crudo" > "$D/generacion.log"
rm -f "$D/generacion.crudo"
grep -E '^FALLO' "$D/generacion.log" || true
casos=$(sed -n 's/^Portabilidad: //p' "$D/generacion.log")

echo
echo "Libro: se edita con openpyxl, devuelve sus datos, y otra vez tras LibreOffice."
for f in $casos; do
  python3 materializador/materializar.py "$D/$f-plano.json" "$D/$f.xlsx" > /dev/null || fallos=1
  python3 materializador/ediciones_portabilidad.py "$D/$f-datos.json" "$D/$f.xlsx" \
          "$D/$f-ediciones.json" || { fallos=1; continue; }
  python3 -c 'import json, sys
e = json.load(open(sys.argv[1], encoding="utf-8"))
json.dump(e["esperado"], open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)' \
          "$D/$f-ediciones.json" "$D/$f-esperado-datos.json"
  python3 materializador/sonda_devolucion.py "$D/$f.xlsx" "$D/$f-datos.json" \
          "$D/$f-ediciones.json" "$D/$f-desde-excel.json" || fallos=1
done

echo
echo "Pagina: se edita en Chromium, se recarga, vuelve a los originales, carga lo"
echo "que devolvio el libro y rechaza un archivo de otra descripcion."
. materializador/navegador.sh
navegador=0
if arrancar_navegador; then
  navegador=1
  for f in $casos; do
    [ -f "$D/$f-desde-excel.json" ] || continue
    node materializador/sonda-portabilidad.js "$PUERTO_NAVEGADOR" "$D/$f.html" \
         "$D/$f-datos.json" "$D/$f-ediciones.json" "$D/$f-desde-excel.json" \
         "$D/$f-desde-web.json" || fallos=1
  done
else
  echo "  (no hay Chromium; la sonda de la pagina se salta)"
fi

echo
echo "Vuelta: se regenera con lo que devolvio el libro, con lo que descargo la"
echo "pagina y con lo esperado."
encargos=""
for f in $casos; do
  for origen in excel web; do
    [ -f "$D/$f-desde-$origen.json" ] && \
      encargos="$encargos (\"$f\" \"$D/$f-desde-$origen.json\" \"$f-desde-$origen\")"
  done
  [ -f "$D/$f-esperado-datos.json" ] && \
    encargos="$encargos (\"$f\" \"$D/$f-esperado-datos.json\" \"$f-desde-esperado\")"
done
sbcl --noinform --disable-debugger --no-userinit \
  --eval "$cargar_sistema" --eval "$registro" --eval "$sistema" \
  --eval "(uiop:quit (if (situacion.demostracion:regenerar-portabilidad \"$D/\" '($encargos)) 0 1))" \
  > "$D/regeneracion.crudo" 2>/dev/null || fallos=1
grep -v '^;' "$D/regeneracion.crudo" > "$D/regeneracion.log"
rm -f "$D/regeneracion.crudo"
grep -E '^FALLO' "$D/regeneracion.log" || true

for f in $casos; do
  # El evaluador dice lo mismo con los datos devueltos que con los esperados.
  for origen in excel web; do
    [ -f "$D/$f-desde-$origen-esperado.json" ] || continue
    iguales=1
    for oraculo in esperado cruces vistas; do
      cmp -s "$D/$f-desde-$origen-$oraculo.json" "$D/$f-desde-esperado-$oraculo.json" || iguales=0
    done
    if [ "$iguales" = 1 ]; then
      echo "  ok   $f: con los datos de $origen el evaluador da lo mismo que con los esperados"
    else
      echo "FALLA  $f: con los datos de $origen el evaluador no da lo mismo que con los esperados"
      fallos=1
    fi
  done
  # La pagina regenerada con lo que devolvio el libro, contra el evaluador.
  if [ -f "$D/$f-desde-excel.html" ]; then
    node materializador/verificar-web.js "$D/$f-desde-excel.html" \
         "$D/$f-desde-excel-esperado.json" || fallos=1
    if [ "$navegador" = 1 ]; then
      node materializador/verificar-dom.js "$PUERTO_NAVEGADOR" "$D/$f-desde-excel.html" \
           "$D/$f-desde-excel-esperado.json" "$D/$f-desde-excel-vistas.json" \
           "$D/$f-desde-excel-cruces.json" || fallos=1
    fi
  fi
  # El libro regenerado con lo que descargo la pagina, contra el evaluador.
  if [ -f "$D/$f-desde-web-plano.json" ]; then
    python3 materializador/materializar.py "$D/$f-desde-web-plano.json" \
            "$D/$f-desde-web.xlsx" > /dev/null || fallos=1
    python3 materializador/verificar.py "$D/$f-desde-web-plano.json" \
            "$D/$f-desde-web-esperado.json" "$D/$f-desde-web.xlsx" \
            "$D/$f-desde-web-cruces.json" "$D/$f-desde-web-vistas.json" || fallos=1
  fi
done
[ "$navegador" = 1 ] && cerrar_navegador

echo
if [ "$fallos" = "0" ]; then
  echo "Portabilidad: los datos van y vuelven entre el libro y la pagina sin perderse."
else
  echo "Portabilidad: hay discrepancias. Ver arriba y $D/."
  exit 1
fi
