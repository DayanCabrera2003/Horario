"""Etapa 2: los datos de cada lista.

Una sola responsabilidad: por cada lista, preguntar que datos tiene cada
fila, y despues, en una pregunta aparte, que datos que se calculan faltan
(el banco anterior mostro que es justo lo que se pierde cuando se pregunta
todo junto). Limpiar y pasarle la propuesta al usuario.
"""

import contexto
import ficha
import llm
import opciones
import votacion

# Sin cita: con el 2B a 8 fichas/s, citar cada dato costaba casi un minuto
# por lista en la prueba de humo, y los datos no la necesitan.
_DATO = {
    'type': 'object',
    'properties': {'nombre': {'type': 'string', 'maxLength': 30},
                   'etiqueta': {'type': 'string', 'maxLength': 50}},
    'required': ['nombre', 'etiqueta'],
}
ESQUEMA_DATOS = {'type': 'object', 'required': ['datos'], 'properties': {
    'datos': {'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': _DATO}}}
ESQUEMA_CALCULADOS = {'type': 'object', 'required': ['faltan'], 'properties': {
    'faltan': {'type': 'array', 'maxItems': 6, 'items': _DATO}}}

PREGUNTA_DATOS = """Listas: %s.
Pregunta: ¿qué datos tiene cada fila de la lista "%s"? Incluye los que se saben de antemano, los que escribe el usuario y los que se calculan. Los valores de ejemplo no son datos. Para cada dato da un nombre corto en minúsculas y la etiqueta que verá la persona. Responde en JSON."""

PREGUNTA_DATOS_RESUMEN = """Listas: %s.
Pregunta: la lista "%s" es un resumen general de una sola fila. ¿Qué totales o cifras de todo pide la persona? Para cada uno da un nombre corto en minúsculas y la etiqueta. Responde en JSON."""

PREGUNTA_CALCULADOS = """Listas: %s.
La lista "%s" tiene estos datos: %s.
Pregunta: ¿falta algún dato de "%s" que salga de una cuenta, una suma, un conteo, una comparación o de buscarlo en otra lista? Solo los que falten en la lista de arriba. Si no falta ninguno, la lista va vacía. Responde en JSON."""


def _limpiar(propuestos, l, existentes):
    usados = set(existentes)
    res = []
    for x in propuestos:
        nombre = ficha.slug(x.get('nombre') or x.get('etiqueta'), 'dato')
        if nombre in usados or nombre in ficha.PROHIBIDAS:
            continue
        usados.add(nombre)
        res.append({'nombre': nombre, 'etiqueta': x.get('etiqueta') or nombre,
                    'cita': x.get('cita', ''), 'rol': None, 'tipo': 'texto',
                    'dominio': None, 'calculo': None})
    return res


def proponer(f, descripcion, l):
    """Rellena los datos de la lista L (un elemento de f['listas'])."""
    nombres = ', '.join(x['nombre'] for x in f['listas'])
    pregunta = (PREGUNTA_DATOS_RESUMEN if l.get('resumen') else PREGUNTA_DATOS) % (nombres, l['nombre'])
    if opciones.activa('votacion'):
        r = votacion.votar(contexto.mensajes(descripcion, pregunta), ESQUEMA_DATOS, 'datos', 900)
    else:
        r = llm.rellenar(contexto.mensajes(descripcion, pregunta), ESQUEMA_DATOS, 900) or {}
    l['datos'] = _limpiar(r.get('datos') or [], l, [])
    if l.get('resumen'):
        return
    pregunta = PREGUNTA_CALCULADOS % (nombres, l['nombre'],
                                      ', '.join(d['nombre'] for d in l['datos']) or '(ninguno)',
                                      l['nombre'])
    r = llm.rellenar(contexto.mensajes(descripcion, pregunta), ESQUEMA_CALCULADOS, 500) or {}
    nuevos = _limpiar(r.get('faltan') or [], l, [d['nombre'] for d in l['datos']])
    for d in nuevos:
        # Lo que sale de esta pregunta se calcula: la etapa 3 lo confirma.
        d['sugerido'] = 'derivado'
    l['datos'] += nuevos


def confirmar(f, l, usuario, preguntas):
    respuesta = usuario.confirmar_datos(l['nombre'], [(d['nombre'], d['etiqueta']) for d in l['datos']])
    if respuesta is None:
        return
    preguntas.append({'etapa': 'datos', 'lista': l['nombre'], 'respuesta': respuesta})
    quitar = set(respuesta.get('quitar', []))
    l['datos'] = [d for d in l['datos'] if d['nombre'] not in quitar]
    l['datos'] += _limpiar([{'nombre': e, 'etiqueta': e} for e in respuesta.get('anadir', [])],
                           l, [d['nombre'] for d in l['datos']])
