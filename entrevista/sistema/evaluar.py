"""Llamada al evaluador de ejemplos de Lisp desde Python.

Una sola responsabilidad: escribir una descripcion y unos datos a archivos
temporales, pasarlos por el validador en modo evaluacion
(evaluar-ejemplos.lisp) y devolver lo que calcula el nucleo, con la misma
forma para cualquier lista:

  {lista: [{'valores': {dato: valor}, 'avisos': [nombre, ...]}, ...]}

o None si la descripcion no compila o no se puede evaluar con esos datos.
"""

import json
import os
import subprocess
import tempfile

import filas_de_ejemplo
from validar import VALIDADOR


def _temporal(texto, sufijo):
    with tempfile.NamedTemporaryFile('w', suffix=sufijo, delete=False, encoding='utf-8') as f:
        f.write(texto)
        return f.name


def evaluar(texto, datos):
    """Lo que calcula el nucleo para la descripcion TEXTO con DATOS ({lista: [fila]})."""
    ruta = _temporal(texto, '.lisp')
    ruta_datos = _temporal(filas_de_ejemplo.como_lisp(datos), '.lisp')
    try:
        r = subprocess.run([VALIDADOR, ruta, ruta_datos], capture_output=True, text=True, timeout=30)
        lineas = r.stdout.strip().splitlines()
        respuesta = json.loads(lineas[-1]) if lineas else {}
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None
    finally:
        os.unlink(ruta)
        os.unlink(ruta_datos)
    if respuesta.get('etapa') != 'ok':
        return None
    return {x['lista']: x['filas'] for x in respuesta['listas']}
