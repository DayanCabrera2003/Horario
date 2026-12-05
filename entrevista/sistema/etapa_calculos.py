"""Etapa 4: como se calcula cada dato que se calcula.

Una sola responsabilidad: recorrer los datos con rol "derivado" y resolver
cada uno como pieza (piezas.py). El orden importa: primero los de las listas
normales y al final los del resumen general, que suelen usar los anteriores.
"""

import piezas


def resolver(f, descripcion, usuario, preguntas, umbral=piezas.UMBRAL):
    listas = sorted(f['listas'], key=lambda l: bool(l.get('resumen')))
    for l in listas:
        for d in l['datos']:
            if d['rol'] != 'derivado':
                continue
            pieza = {'tipo': 'calculo', 'lista': l['nombre'], 'dato': d['nombre'],
                     'etiqueta': d['etiqueta'], 'cita': d.get('cita', '')}
            d['calculo'] = piezas.resolver(f, descripcion, pieza, usuario, preguntas, umbral)
