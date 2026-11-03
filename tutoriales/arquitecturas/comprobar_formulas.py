"""Comprueba las formulas #+TBLFM de los .org generados sin Emacs.

Para cada tabla con formulas, recalcula cada columna con la misma regla que
Org con el modificador ;N (lo que no es numero vale 0) y compara con el valor
que escribio la arquitectura, que viene del evaluador de referencia.

Uso: python3 comprobar_formulas.py salida/*.org
"""
import re
import sys


def numero(texto):
    """El valor de una celda para ;N: su numero, o 0."""
    try:
        return float(texto)
    except ValueError:
        return 0.0


def comprobar(ruta):
    lineas = open(ruta, encoding="utf-8").read().split("\n")
    formulas = comparadas = fallos = 0
    for i, linea in enumerate(lineas):
        if not linea.startswith("#+TBLFM:"):
            continue
        # Las filas de datos de la tabla de encima: desde la raya hasta aqui.
        j = i - 1
        filas = []
        while j >= 0 and lineas[j].startswith("|") and not lineas[j].startswith("|-"):
            filas.insert(0, [c.strip() for c in lineas[j].strip("|").split("|")])
            j -= 1
        for formula in linea[len("#+TBLFM:"):].strip().split("::"):
            formulas += 1
            destino, expresion = formula.split(";")[0].split("=", 1)
            col = int(destino[1:]) - 1
            for fila in filas:
                python = re.sub(r"\$(\d+)",
                                lambda m: repr(numero(fila[int(m.group(1)) - 1])),
                                expresion)
                calculado = eval(python)
                escrito = fila[col]
                comparadas += 1
                # Un vacio del evaluador es 0 para Org con ;N.
                if abs(calculado - numero(escrito)) > 1e-9:
                    fallos += 1
                    print(f"  FALLO {ruta}: {formula} da {calculado}, "
                          f"el evaluador escribio {escrito!r} en {fila}")
    return formulas, comparadas, fallos


total = [0, 0, 0]
for ruta in sys.argv[1:]:
    for k, v in enumerate(comprobar(ruta)):
        total[k] += v
print(f"{total[0]} formulas, {total[1]} celdas recalculadas, {total[2]} discrepancias")
sys.exit(1 if total[2] else 0)
