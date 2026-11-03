#!/bin/sh
# Construye los PDF de los dos tutoriales a partir de sus .md. Cada PDF
# lleva al final, como apendice, los archivos completos de su carpeta.
#
# Requiere pandoc y xelatex. Solo hace falta si se cambia un .md: los PDF
# ya estan generados en cada carpeta.
set -e
cd "$(dirname "$0")"
mkdir -p .obra

cat > .obra/cabecera.tex <<'TEX'
\usepackage{fvextra}
\DefineVerbatimEnvironment{Highlighting}{Verbatim}{breaklines,breakanywhere,commandchars=\\\{\}}
\fvset{breaklines,breakanywhere}
TEX

apendice () {
  # $1 carpeta, resto: archivos a listar
  carpeta=$1; shift
  printf '\n\n# Apéndice: los archivos completos\n\n'
  printf 'Son los mismos que hay en `tutoriales/%s/`.\n' "$carpeta"
  for f in "$@"; do
    case "$f" in
      *.lisp) lang=commonlisp ;;
      *.sh)   lang=sh ;;
      *.py)   lang=python ;;
    esac
    printf '\n## `%s`\n\n```%s\n' "$f" "$lang"
    cat "$carpeta/$f"
    printf '```\n'
  done
}

pdf () {
  # $1 entrada .md (con apendice ya pegado), $2 salida .pdf
  pandoc "$1" --from markdown+smart+pipe_tables --pdf-engine=xelatex \
    --highlight-style=tango --toc --toc-depth=1 \
    -V lang=es -V geometry:margin=2.2cm -V fontsize=11pt -V colorlinks=true \
    -H .obra/cabecera.tex -o "$2"
}

{ cat situaciones/TUTORIAL-SITUACIONES.md
  apendice situaciones generar.sh leccion-1.lisp leccion-2.lisp leccion-3.lisp \
           leccion-4.lisp leccion-5.lisp
} > .obra/tutorial-1.md
pdf .obra/tutorial-1.md "situaciones/Tutorial 1 - Situaciones propias.pdf"

{ cat arquitecturas/TUTORIAL-ARQUITECTURAS.md
  apendice arquitecturas probar.sh banco.lisp org-6.lisp comprobar_formulas.py
} > .obra/tutorial-2.md
pdf .obra/tutorial-2.md "arquitecturas/Tutorial 2 - Arquitectura propia.pdf"

rm -rf .obra
ls -la */*.pdf
