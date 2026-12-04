#!/bin/sh
# Prueba la entrevista en la terminal: cuentas tu situacion con tus
# palabras, contestas unas preguntas y sale la hoja (Excel, pagina web y
# texto).
#
#   ./probar.sh                       escribes la descripcion aqui mismo
#   ./probar.sh DESCRIPCION.txt       la descripcion esta en un archivo
#   ./probar.sh DESCRIPCION.txt CARPETA
#
# Los resultados quedan en CARPETA (por defecto ./resultado/): la
# descripcion en el lenguaje (.lisp), la conversacion (.json) y, en
# CARPETA/salida/, el .xlsx, el .html y el .txt.
#
# Necesita sbcl, python3 con openpyxl y llama-server (llama.cpp). La
# primera vez descarga el modelo (unos 2 GB) de Hugging Face y construye el
# validador del lenguaje; las siguientes, arranca en segundos. Los dos se
# guardan en ~/.cache/horario-entrevista/.
#
# Variables opcionales:
#   MODELO       un archivo .gguf propio, en vez del publicado
#   NLBENCH_LLM  un servidor del modelo ya encendido (p. ej.
#                http://127.0.0.1:8080); si se da, no se arranca otro
#   HILOS        hilos de CPU para el modelo (por defecto 4)
set -e

# El modelo publicado: repositorio de Hugging Face, archivo y su sha256.
REPOSITORIO="Dayan03/Qwen3.5-2B-entrevista-GGUF"
ARCHIVO="Qwen3.5-2B-entrevista-Q8_0.gguf"
SHA256="6db3789f79224b02154927e64f916236cd07d127db9260c2f0acec24e05cd30a"
PUERTO="${PUERTO:-8089}"
HILOS="${HILOS:-4}"
AQUI="$(cd "$(dirname "$0")" && pwd)"
HORARIO="$(cd "$AQUI/.." && pwd)"
SISTEMA="$AQUI/sistema"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/horario-entrevista"
CARPETA="$(mkdir -p "${2:-resultado}" && cd "${2:-resultado}" && pwd)"

falta () { echo "Falta $1. $2" >&2; exit 1; }
command -v sbcl >/dev/null || falta sbcl "Instalalo con el gestor de paquetes (p. ej. apt install sbcl)."
command -v python3 >/dev/null || falta python3 ""
python3 -c 'import openpyxl' 2>/dev/null || falta openpyxl "Instalalo con: pip install openpyxl"

# --- 1. El validador del lenguaje: una imagen de SBCL, construida una vez ---
# Se reconstruye si cambio el lenguaje o el validador.
VALIDADOR="$CACHE/validar"
mkdir -p "$CACHE"
if [ ! -x "$VALIDADOR" ] || [ -n "$(find "$HORARIO/nucleo" "$HORARIO/lenguaje" "$HORARIO/analisis" \
     "$SISTEMA" -name '*.lisp' -newer "$VALIDADOR" 2>/dev/null | head -1)" ]; then
  echo "Construyendo el validador del lenguaje (solo la primera vez)..."
  sbcl --noinform --non-interactive --no-userinit \
    --load "$SISTEMA/construir-validador.lisp" "$HORARIO" "$VALIDADOR" >"$CACHE/construir.log" 2>&1 ||
    { echo "No se pudo construir el validador; mira $CACHE/construir.log" >&2; exit 1; }
fi

# --- 2. El modelo: si no hay uno encendido, se arranca y se apaga al salir ---
if [ -z "$NLBENCH_LLM" ]; then
  command -v llama-server >/dev/null ||
    falta llama-server "Descarga llama.cpp de https://github.com/ggml-org/llama.cpp/releases y pon su carpeta en el PATH."
  NLBENCH_LLM="http://127.0.0.1:$PUERTO"
  MODELO="${MODELO:-$(python3 "$AQUI/descargar_modelo.py" "$REPOSITORIO" "$ARCHIVO" "$SHA256" "$CACHE")}"
  echo "Arrancando el modelo..."
  llama-server -m "$MODELO" -c 8192 -t "$HILOS" --parallel 1 \
    --host 127.0.0.1 --port "$PUERTO" >"$CACHE/servidor.log" 2>&1 &
  SERVIDOR=$!
  trap 'kill $SERVIDOR 2>/dev/null' EXIT INT TERM
  # Espera a que cargue (unos segundos; hasta 10 minutos en una maquina lenta).
  python3 - "$NLBENCH_LLM" "$SERVIDOR" <<'PY' || { echo "El modelo no arranco; mira $CACHE/servidor.log" >&2; exit 1; }
import os, sys, time, urllib.request
base, pid = sys.argv[1], int(sys.argv[2])
for i in range(600):
    try:
        with urllib.request.urlopen(base + '/health', timeout=5) as r:
            if r.status == 200:
                sys.exit(0)
    except Exception:
        pass
    try:
        os.kill(pid, 0)
    except OSError:
        sys.exit(1)
    if i and i % 60 == 0:
        print('  ...sigue preparandose (%d min)' % (i // 60), flush=True)
    time.sleep(1)
sys.exit(1)
PY
fi
export NLBENCH_LLM NLBENCH_VALIDADOR="$VALIDADOR"
# Las opciones con las que se midio el sistema, mas la confirmacion con
# ejemplos: lo que entra en la hoja es solo lo que el usuario vio funcionar.
export NLBENCH_OPCIONES="${NLBENCH_OPCIONES:-arbol,corto,juez,confirmar}"

# --- 3. La descripcion: de un archivo o escrita aqui ---
if [ -n "$1" ]; then
  DESCRIPCION="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
else
  DESCRIPCION="$CARPETA/descripcion.txt"
  echo
  echo "Cuenta con tus palabras que quieres llevar en la hoja: que listas hay,"
  echo "que se escribe, que se calcula y de que tiene que avisar."
  echo "Cuando termines, deja una linea vacia y pulsa Enter."
  : >"$DESCRIPCION"
  while IFS= read -r linea && [ -n "$linea" ]; do
    printf '%s\n' "$linea" >>"$DESCRIPCION"
  done
  [ -s "$DESCRIPCION" ] || { echo "No escribiste nada." >&2; exit 1; }
fi

# --- 4. La entrevista ---
python3 "$SISTEMA/entrevista_humana.py" "$DESCRIPCION" "$CARPETA"
NOMBRE="$(basename "$DESCRIPCION" .txt)"
[ -f "$CARPETA/$NOMBRE.lisp" ] || { echo "La entrevista no produjo ninguna descripcion." >&2; exit 1; }

# --- 5. Exportar: Excel, pagina web y texto ---
echo
echo "Generando la hoja..."
SITUACION="$(python3 "$AQUI/preparar_exportacion.py" "$CARPETA/$NOMBRE.lisp" "$CARPETA/$NOMBRE-exportar.lisp")"
( cd "$CARPETA" && "$HORARIO/tutoriales/situaciones/generar.sh" "$NOMBRE-exportar.lisp" "$SITUACION" datos-vacios \
    >"$CARPETA/exportar.log" 2>&1 ) ||
  { echo "No se pudo generar la hoja; mira $CARPETA/exportar.log" >&2; exit 1; }
echo "Listo. Abre estos archivos:"
ls "$CARPETA/salida/" | sed "s|^|  $CARPETA/salida/|"
