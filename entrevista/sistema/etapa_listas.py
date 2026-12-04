"""Etapa 1: las listas y los numeros fijos.

Una sola responsabilidad: preguntar al modelo que listas hay (con la frase
que justifica cada una) y que constantes con nombre se mencionan, limpiar lo
que conteste, y pasarle la propuesta al usuario para que quite o anada.
"""

import contexto
import ficha
import llm
import opciones
import votacion

_TEXTO = {'type': 'string', 'maxLength': 80}
_CITA = {'type': 'string', 'maxLength': 100}

ESQUEMA_LISTAS = {
    'type': 'object',
    'properties': {
        'titulo': _TEXTO,
        'listas': {'type': 'array', 'minItems': 1, 'maxItems': 6, 'items': {
            'type': 'object',
            'properties': {'nombre': {'type': 'string', 'maxLength': 30}, 'etiqueta': _TEXTO,
                           'resumen': {'type': 'boolean'}, 'cita': _CITA},
            'required': ['nombre', 'etiqueta', 'resumen', 'cita']}}},
    'required': ['titulo', 'listas'],
}

ESQUEMA_CONSTANTES = {
    'type': 'object',
    'properties': {'constantes': {'type': 'array', 'maxItems': 4, 'items': {
        'type': 'object',
        'properties': {'nombre': {'type': 'string', 'maxLength': 30}, 'etiqueta': _TEXTO,
                       'valor': {'type': 'number'}, 'editable': {'type': 'boolean'},
                       'cita': _CITA},
        'required': ['nombre', 'etiqueta', 'valor', 'editable', 'cita']}}},
    'required': ['constantes'],
}

PREGUNTA_LISTAS = """Pregunta: ¿qué listas hacen falta? Una por cada cosa de la que hay varias filas. Añade un resumen general solo si se piden totales de todo. Para cada lista da un nombre corto en minúsculas, la etiqueta que verá la persona, si es el resumen general, y la frase de la persona que la justifica. Responde en JSON."""

PREGUNTA_CONSTANTES = """Listas: %s.
Pregunta: ¿menciona la persona números fijos con nombre, como un tope, un presupuesto, un mínimo o los puntos por victoria? No cuentes los valores que se escriben en la hoja. Para cada uno da un nombre corto, la etiqueta, el valor, si la persona dice que se puede cambiar, y la frase que lo justifica. Si no hay ninguno, la lista va vacía. Responde en JSON."""


PALABRAS_DE_RESUMEN = ('resumen', 'total', 'general', 'global', 'balance', 'cifras')


def _aparece(valor, descripcion):
    """Cierto si el numero VALOR esta escrito en la descripcion."""
    import re
    texto = ('%g' % valor).replace('.', '[.,]')
    return re.search(r'(?<![0-9])%s(?![0-9])' % texto, descripcion) is not None


def proponer(descripcion):
    """La ficha con las listas y las constantes que propone el modelo."""
    if opciones.activa('votacion'):
        r = votacion.votar(contexto.mensajes(descripcion, PREGUNTA_LISTAS), ESQUEMA_LISTAS, 'listas', 700)
    else:
        r = llm.rellenar(contexto.mensajes(descripcion, PREGUNTA_LISTAS), ESQUEMA_LISTAS, 700) or {}
    f = ficha.nueva(r.get('titulo') or 'Situación')
    usados = set()
    for x in r.get('listas') or []:
        nombre = ficha.slug(x.get('nombre') or x.get('etiqueta'), 'lista')
        if nombre in ficha.PROHIBIDAS or nombre in usados:
            continue
        usados.add(nombre)
        texto = ' '.join(str(x.get(k, '')) for k in ('nombre', 'etiqueta', 'cita')).lower()
        resumen = bool(x.get('resumen')) and any(p in texto for p in PALABRAS_DE_RESUMEN)
        f['listas'].append({'nombre': nombre, 'etiqueta': x.get('etiqueta') or nombre,
                            'resumen': resumen, 'cita': x.get('cita', ''), 'datos': []})
    k = llm.rellenar(contexto.mensajes(descripcion, PREGUNTA_CONSTANTES
                                       % ', '.join(l['nombre'] for l in f['listas'])),
                     ESQUEMA_CONSTANTES, 400) or {}
    for c in k.get('constantes') or []:
        # Un numero fijo tiene que aparecer escrito en la descripcion: el
        # modelo proponia datos de las listas como constantes de valor 0.
        if isinstance(c.get('valor'), (int, float)) and _aparece(c['valor'], descripcion):
            nombre = ficha.unico(ficha.slug(c.get('nombre'), 'constante'),
                                 {x['nombre'] for x in f['constantes']})
            f['constantes'].append({'nombre': nombre, 'etiqueta': c.get('etiqueta') or nombre,
                                    'valor': c['valor'], 'editable': bool(c.get('editable'))})
    return f


def confirmar(f, usuario, preguntas):
    """Le ensena las listas al usuario y aplica lo que quite o anada."""
    respuesta = usuario.confirmar_listas([(l['nombre'], l['etiqueta'], l['resumen']) for l in f['listas']])
    if respuesta is None:
        return
    preguntas.append({'etapa': 'listas', 'respuesta': respuesta})
    quitar = set(respuesta.get('quitar', []))
    f['listas'] = [l for l in f['listas'] if l['nombre'] not in quitar]
    for l in f['listas']:
        if l['nombre'] in respuesta.get('resumen', {}):
            l['resumen'] = respuesta['resumen'][l['nombre']]
    usados = {l['nombre'] for l in f['listas']}
    for etiqueta, es_resumen in respuesta.get('anadir', []):
        nombre = ficha.unico(ficha.slug(etiqueta, 'lista'), usados)
        usados.add(nombre)
        f['listas'].append({'nombre': nombre, 'etiqueta': etiqueta, 'resumen': es_resumen,
                            'cita': '', 'datos': []})
