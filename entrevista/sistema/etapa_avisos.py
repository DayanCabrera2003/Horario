"""Etapa 5: los avisos.

Una sola responsabilidad: preguntar que avisos pide la persona (en que lista,
sobre que datos, con que gravedad y mensaje, y la frase que lo justifica),
pasarle la propuesta al usuario, y resolver la condicion de cada uno como
pieza (piezas.py).
"""

import contexto
import ficha
import llm
import piezas

GRAVEDADES = ['informativa', 'advertencia', 'problema']

PREGUNTA = """Listas y datos:
%s

Pregunta: ¿qué avisos pide la persona? Un aviso señala algo de una fila cuando se cumple una condición. Para cada uno da la lista, en palabras cuándo se cumple, los datos de esa lista que se señalan, la gravedad (informativa si es solo para que se sepa, advertencia si hay que mirarlo, problema si es grave), el mensaje y la frase de la persona que lo justifica. Si no pide ninguno, la lista va vacía. Responde en JSON."""


def _esquema(f):
    datos = sorted({d['nombre'] for l in f['listas'] for d in l['datos']}) or ['']
    return {'type': 'object', 'required': ['avisos'], 'properties': {'avisos': {
        'type': 'array', 'maxItems': 8, 'items': {
            'type': 'object',
            'properties': {
                'lista': {'enum': [l['nombre'] for l in f['listas']]},
                'cuando': {'type': 'string', 'maxLength': 120},
                'datos': {'type': 'array', 'minItems': 1, 'maxItems': 4,
                                    'items': {'enum': datos}},
                'gravedad': {'enum': GRAVEDADES},
                'mensaje': {'type': 'string', 'maxLength': 80},
                'cita': {'type': 'string', 'maxLength': 100}},
            'required': ['lista', 'cuando', 'datos', 'gravedad', 'mensaje', 'cita']}}}}


def _nuevo(f, lista, cuando, campos, gravedad, mensaje, cita):
    l = ficha.lista(f, lista)
    nombres = [d['nombre'] for d in l['datos']]
    campos = [c for c in campos if c in nombres] or nombres[:1]
    nombre = ficha.unico(ficha.slug(' '.join(str(mensaje or cuando).split()[:4]), 'aviso'),
                         {a['nombre'] for a in f['avisos']} | set(nombres))
    return {'nombre': nombre, 'lista': lista, 'cuando': cuando, 'campos': campos,
            'gravedad': gravedad if gravedad in GRAVEDADES else 'advertencia',
            'mensaje': mensaje or cuando, 'cita': cita or '', 'condicion': None}


def proponer(f, descripcion):
    if not f['listas']:
        return
    r = llm.rellenar(contexto.mensajes(descripcion, PREGUNTA % ficha.resumen(f)), _esquema(f), 900) or {}
    for a in r.get('avisos') or []:
        if ficha.lista(f, a.get('lista')):
            f['avisos'].append(_nuevo(f, a['lista'], a.get('cuando', ''), a.get('datos', []),
                                      a.get('gravedad'), a.get('mensaje', ''), a.get('cita', '')))


def confirmar(f, usuario, preguntas):
    respuesta = usuario.confirmar_avisos([(a['nombre'], a['lista'], a['mensaje']) for a in f['avisos']])
    if respuesta is None:
        return
    preguntas.append({'etapa': 'avisos', 'respuesta': respuesta})
    quitar = set(respuesta.get('quitar', []))
    f['avisos'] = [a for a in f['avisos'] if a['nombre'] not in quitar]
    for x in respuesta.get('anadir', []):
        if ficha.lista(f, x['lista']):
            f['avisos'].append(_nuevo(f, x['lista'], x['texto'], x.get('datos', []),
                                      x.get('gravedad'), x['texto'], x['texto']))


def resolver(f, descripcion, usuario, preguntas, umbral=piezas.UMBRAL):
    for a in f['avisos']:
        pieza = {'tipo': 'condicion', 'lista': a['lista'], 'nombre': a['nombre'],
                 'mensaje': a['mensaje'], 'cuando': a['cuando'], 'cita': a['cita']}
        a['condicion'] = piezas.resolver(f, descripcion, pieza, usuario, preguntas, umbral)
