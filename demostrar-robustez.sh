#!/bin/sh
# Bateria de regresion de robustez.
#
# Genera los casos de pruebas/casos/ -situaciones ajenas al corpus, con
# etiquetas, valores, numeros, fechas y vistas que el corpus nunca tuvo-, los
# materializa y los verifica contra el evaluador de referencia exactamente
# igual que ./demostrar.sh verifica el corpus. Sale con codigo 1 si algun caso
# no coincide.
#
# Uso: ./demostrar-robustez.sh [prefijo ...]   (sin argumentos, todos)
set -e
cd "$(dirname "$0")"

mkdir -p salida
generados=0
sbcl --noinform --disable-debugger --no-userinit \
  --eval '(require :asdf)' \
  --eval '(asdf:initialize-source-registry
            (list :source-registry (list :directory (uiop:getcwd))
                  :inherit-configuration))' \
  --eval '(handler-bind ((warning (function muffle-warning)))
            (asdf:load-system :situacion/demostracion))' \
  --eval '(uiop:quit (if (situacion.demostracion:generar-casos) 0 1))' \
  > salida/casos-generacion.crudo 2>/dev/null || generados=1
grep -v '^;' salida/casos-generacion.crudo > salida/casos-generacion.log
rm -f salida/casos-generacion.crudo
grep -E '^(FALLO AL GENERAR|Casos:)' salida/casos-generacion.log || true

casos="$*"
if [ -z "$casos" ]; then
  casos=$(sed -n 's/^Generado salida\/\(caso-[a-z0-9-]*\)\.txt$/\1/p' salida/casos-generacion.log)
fi

fallos=$generados
for f in $casos; do
  python3 materializador/materializar.py "salida/$f-plano.json" "salida/$f.xlsx" > /dev/null || fallos=1
  python3 materializador/verificar.py "salida/$f-plano.json" \
          "salida/$f-esperado.json" "salida/$f.xlsx" "salida/$f-cruces.json" \
          "salida/$f-vistas.json" || fallos=1
  node materializador/verificar-web.js "salida/$f.html" "salida/$f-esperado.json" || fallos=1
  python3 materializador/verificar-texto.py "salida/$f.txt" "salida/$f-esperado.json" \
          "salida/$f-vistas.json" "salida/$f-cruces.json" || fallos=1
done

# Cada pagina, en un navegador de verdad: lo que dibuja coincide con el
# evaluador, y se escribe sin perder el foco.
. materializador/navegador.sh
if arrancar_navegador; then
  for f in $casos; do
    node materializador/verificar-dom.js "$PUERTO_NAVEGADOR" "salida/$f.html" \
         "salida/$f-esperado.json" "salida/$f-vistas.json" "salida/$f-cruces.json" || fallos=1
    node materializador/sonda-foco.js "$PUERTO_NAVEGADOR" "salida/$f.html" || fallos=1
    # Solo deja escribir en las tablas donde deja escribir el libro: las
    # demas vistas de lista de una coleccion son de solo lectura.
    node materializador/sonda-solo-lectura.js "$PUERTO_NAVEGADOR" "salida/$f.html" \
         "salida/$f-plano.json" || fallos=1
    # Si el caso declara una fila nueva, se anade en la pagina y la coleccion
    # tiene que quedar reordenada y recalculada como dice el evaluador.
    if [ -f "salida/$f-fila-nueva.json" ]; then
      node materializador/sonda-orden.js "$PUERTO_NAVEGADOR" "salida/$f.html" \
           "salida/$f-fila-nueva.json" || fallos=1
    fi
  done
  cerrar_navegador
else
  echo "  (no hay Chromium; la sonda de la pagina se salta)"
fi

# Una fecha tecleada de verdad (un numero de serie) tiene que comparar igual
# que una escrita como texto: Lia entrega el 11 de octubre, despues del 10.
case " $casos " in
  *" caso-notas "*)
    python3 materializador/sonda_escritura.py salida/caso-notas.xlsx Acta \
            H4=fecha:2026-10-11 -- K4=si || fallos=1 ;;
esac

echo
if [ "$fallos" = "0" ]; then
  echo "Robustez: todos los casos coinciden en las tres arquitecturas."
else
  echo "Robustez: hay discrepancias. Ver arriba y salida/casos-generacion.log."
  exit 1
fi
