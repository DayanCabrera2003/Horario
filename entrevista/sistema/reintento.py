"""Candidatas de segunda vuelta para una pieza que se iba a perder.

Una sola responsabilidad: cuando el usuario rechaza todas las candidatas de
un calculo o de una condicion (o el arbol no llega a construir ninguna),
pedir unas cuantas mas antes de rendirse. Se rellena otra vez el formulario
de la pieza, pero en vez de quedarse en cada menu con la opcion mas probable
se sortea entre las opciones segun sus probabilidades (con temperatura), y
los valores escritos se piden con temperatura y semilla. Es lo que en la
literatura de texto a SQL con modelos pequenos se llama "best-of-N con
verificador": varias muestras y un filtro barato antes del juez.

Filtro: se tiran las repetidas, las que no se pueden leer y las que comparan
algo consigo mismo. No se compila cada una aqui: compilar exige la ficha
entera, y el armado (verificar.py) ya prueba las candidatas en orden.

Se enciende con la opcion "reintento" (opciones.py).
"""

import random

import sexp
import verificar

MUESTRAS = 4
TEMPERATURA = 0.7


def sortear(probs, azar, temperatura=TEMPERATURA):
    """El indice de una opcion, sorteado con pesos p^(1/T)."""
    pesos = [max(p, 0.0) ** (1.0 / temperatura) for p in probs]
    if sum(pesos) <= 0:
        return max(range(len(probs)), key=lambda k: probs[k])
    return azar.choices(range(len(probs)), weights=pesos)[0]


def _legible(expr):
    try:
        return bool(sexp.leer_todas(expr))
    except sexp.ErrorDeLectura:
        return False


def candidatas(formulario, f, descripcion, pieza, ident, frase, ya):
    """Hasta MUESTRAS candidatas nuevas para PIEZA con la plantilla IDENT.

    FORMULARIO es piezas.formulario (se recibe para no importar piezas, que
    importa este modulo). YA son las expresiones ya vistas; se actualiza.
    """
    res = []
    for semilla in range(1, MUESTRAS + 1):
        c = formulario(f, descripcion, pieza, ident, frase, azar=random.Random(semilla))
        if not c or not c['expr'] or c['expr'] in ya:
            continue
        ya.add(c['expr'])
        if _legible(c['expr']) and not verificar.tautologica(c['expr']):
            c['reintento'] = semilla
            res.append(c)
    return res
