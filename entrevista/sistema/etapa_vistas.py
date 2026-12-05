"""Etapa 6: como se quiere ver cada lista.

Una sola responsabilidad: preguntar, por cada lista, de que formas se quiere
ver (lista, agrupada por un dato o cuadricula), con los nombres de los datos
cerrados por el esquema. Toda lista queda con al menos una vista.
"""

import contexto
import ficha
import llm

PREGUNTA = """Listas y datos:
%s

Pregunta: ¿cómo quiere ver la persona la lista "%s"? Puede ser una lista simple, una lista agrupada por un dato, o una cuadrícula (un dato en las filas, otro en las columnas y otro en cada casilla, y si se pide, una cuadrícula por cada valor de otro dato). Puede pedir más de una forma. Si no dice nada, es una lista simple. Responde en JSON."""


def _esquema(l):
    datos = [d['nombre'] for d in l['datos']]
    opcional = {'enum': datos + ['']}
    return {'type': 'object', 'required': ['formas'], 'properties': {'formas': {
        'type': 'array', 'minItems': 1, 'maxItems': 3, 'items': {
            'type': 'object',
            'properties': {'forma': {'enum': ['lista simple', 'agrupada', 'cuadrícula']},
                           'etiqueta': {'type': 'string', 'maxLength': 60},
                           'agrupar_por': opcional, 'filas': opcional, 'columnas': opcional,
                           'muestra': opcional, 'una_por': opcional},
            'required': ['forma', 'etiqueta', 'agrupar_por', 'filas', 'columnas', 'muestra', 'una_por']}}}}


def proponer(f, descripcion):
    for l in f['listas']:
        if not l['datos']:
            continue
        r = llm.rellenar(contexto.mensajes(descripcion, PREGUNTA % (ficha.resumen(f), l['nombre'])),
                         _esquema(l), 500) or {}
        formas = r.get('formas') or [{'forma': 'lista simple', 'etiqueta': l['etiqueta']}]
        for x in formas:
            tipo = {'lista simple': 'lista', 'agrupada': 'agrupada', 'cuadrícula': 'cuadricula'}.get(
                x.get('forma'), 'lista')
            f['vistas'].append({'lista': l['nombre'], 'tipo': tipo,
                                'etiqueta': x.get('etiqueta') or l['etiqueta'],
                                'agrupar_por': x.get('agrupar_por') or '', 'filas': x.get('filas') or '',
                                'columnas': x.get('columnas') or '', 'muestra': x.get('muestra') or '',
                                'una_por': x.get('una_por') or ''})
