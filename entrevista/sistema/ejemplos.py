"""Ejemplos resueltos parecidos al caso, sacados del conjunto de entrenamiento.

Una sola responsabilidad: dada una descripcion, encontrar los casos de
entrenamiento mas parecidos (TF-IDF con coseno, sin modelo) y escribir su
solucion como la veria el modelo en cada etapa: listas, datos con su origen,
calculos y avisos leidos en espanol (verbalizador.py) y vistas. Nunca se usan
casos de desarrollo ni de examen: vienen de otro conjunto de dominios.
"""

import json
import math
import os
import re
import unicodedata
from collections import Counter

import estructura
import sexp
import verbalizador

RUTA = os.environ.get('NLBENCH_EJEMPLOS', '/opt/datos/entrenamiento.jsonl')
ORIGEN = {'fijo': 'se sabe', 'entrada': 'lo escribe el usuario', 'derivado': 'se calcula'}
_VACIAS = set('de la el los las un una y o a en que se por con para del al lo su sus es si no me mi le'.split())
_banco = None


def _palabras(texto):
    t = unicodedata.normalize('NFKD', texto.lower()).encode('ascii', 'ignore').decode()
    return [p for p in re.findall(r'[a-z]{3,}', t) if p not in _VACIAS]


def _cargar():
    global _banco
    if _banco is None:
        casos = [json.loads(l) for l in open(RUTA, encoding='utf-8')] if os.path.exists(RUTA) else []
        df = Counter(p for c in casos for p in set(_palabras(c['descripcion'])))
        n = max(len(casos), 1)
        idf = {p: math.log(n / (1 + v)) + 1 for p, v in df.items()}
        vectores = []
        for c in casos:
            tf = Counter(_palabras(c['descripcion']))
            v = {p: k * idf[p] for p, k in tf.items()}
            vectores.append((v, math.sqrt(sum(x * x for x in v.values())) or 1.0))
        _banco = (casos, vectores, idf)
    return _banco


def parecidos(descripcion, n=2):
    casos, vectores, idf = _cargar()
    tf = Counter(_palabras(descripcion))
    q = {p: k * idf.get(p, 1.0) for p, k in tf.items()}
    nq = math.sqrt(sum(x * x for x in q.values())) or 1.0
    puntos = [(sum(q.get(p, 0) * x for p, x in v.items()) / (nq * nv), i) for i, (v, nv) in enumerate(vectores)]
    return [casos[i] for _, i in sorted(puntos, reverse=True)[:n]]


def solucion_en_texto(caso):
    """La solucion de CASO, etapa por etapa, en espanol."""
    s = estructura.estructura(sexp.leer_todas(caso['lisp'])[0])
    f = {'listas': [{'nombre': c['nombre'], 'etiqueta': c['etiqueta'] or c['nombre'],
                     'datos': [{'nombre': x['nombre'], 'etiqueta': x['etiqueta'] or x['nombre']} for x in c['campos']]}
                    for c in s['colecciones']],
         'constantes': [{'nombre': p['nombre'], 'etiqueta': p['nombre'], 'valor': p['valor']} for p in s['parametros']]}
    lineas = ['- Listas: ' + ', '.join('%s%s' % (c['nombre'], ' (resumen general)' if c['derivada'] else '')
                                       for c in s['colecciones']) + '.']
    for c in s['colecciones']:
        lineas.append('- Datos de %s: %s.' % (c['nombre'], ', '.join('%s (%s)' % (x['nombre'], ORIGEN.get(x['rol'], x['rol']))
                                                                     for x in c['campos'])))
    if s['parametros']:
        lineas.append('- Números fijos: ' + ', '.join('%s = %s' % (p['nombre'], p['valor']) for p in s['parametros']) + '.')
    for c in s['colecciones']:
        for x in c['campos']:
            if x['rol'] == 'derivado' and x['expresion'] is not None:
                lineas.append('- Cálculo de %s en %s: %s.' % (x['nombre'], c['nombre'],
                                                              verbalizador.leer(x['expresion'], f, c['nombre'])))
    for m in s['marcas']:
        lineas.append('- Aviso en %s (%s), "%s": cuando %s.' % (m['en'], m['severidad'], m.get('explica_texto', ''),
                                                                verbalizador.leer(m['cuando'], f, m['en'])))
    vistas = ['%s como %s' % (v['de'], 'cuadrícula' if v['cruzada'] else 'lista agrupada' if v['agrupada'] else 'lista')
              for v in s['vistas']]
    lineas.append('- Cómo se ve: ' + '; '.join(vistas) + '.')
    return '\n'.join(lineas)


def texto_de_ejemplos(descripcion, n=2, largo=900):
    """El bloque de ejemplos para el prompt de sistema, o '' si no hay banco."""
    casos = parecidos(descripcion, n)
    if not casos:
        return ''
    partes = []
    for c in casos:
        d = c['descripcion'] if len(c['descripcion']) <= largo else c['descripcion'][:largo] + '…'
        partes.append('Caso parecido ya resuelto. La persona cuenta: "%s"\n%s' % (d, solucion_en_texto(c)))
    return '\n\n'.join(partes)
