"""Votacion: pedir la misma lista varias veces y quedarse con la mayoria.

Una sola responsabilidad: llamar varias veces a una pregunta cuya respuesta
es una lista de elementos con nombre (listas, datos) y devolver los que
aparecen en la mayoria de las respuestas, en el orden de la primera. La
primera respuesta es la voraz (temperatura 0) y las demas, con temperatura
0,7 y semillas fijas, para que la corrida sea reproducible.
"""

from collections import Counter

import ficha
import llm

VECES = 4
TEMPERATURA = 0.7


def votar(mensajes, esquema, clave_lista, max_tokens, veces=VECES):
    """La respuesta de la primera llamada, con CLAVE_LISTA votada entre VECES."""
    respuestas = [llm.rellenar(mensajes, esquema, max_tokens) or {}]
    for k in range(1, veces):
        respuestas.append(llm.rellenar(mensajes, esquema, max_tokens, TEMPERATURA, semilla=1000 + k) or {})

    def nombre(x):
        return ficha.slug(x.get('nombre') or x.get('etiqueta'), 'x')
    votos = Counter(n for r in respuestas for n in {nombre(x) for x in r.get(clave_lista) or []})
    minimo = veces // 2 + 1 if veces > 2 else 1
    vistos, elegidos = set(), []
    for r in respuestas:
        for x in r.get(clave_lista) or []:
            n = nombre(x)
            if votos[n] >= minimo and n not in vistos:
                vistos.add(n)
                elegidos.append(x)
    base = dict(respuestas[0])
    base[clave_lista] = elegidos or (respuestas[0].get(clave_lista) or [])
    return base
