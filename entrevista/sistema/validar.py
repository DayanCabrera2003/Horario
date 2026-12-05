"""Llamada al validador de Lisp desde Python.

Una sola responsabilidad: escribir un texto a un archivo temporal, pasarlo
por el ejecutable construido con construir-validador.lisp y devolver su
veredicto como diccionario.
"""

import json
import os
import subprocess
import tempfile

VALIDADOR = os.environ.get('NLBENCH_VALIDADOR', '/opt/nlbench/validar')


def validar(texto):
    """Veredicto del validador sobre TEXTO: {'etapa', 'mensajes', 'avisos'}."""
    with tempfile.NamedTemporaryFile('w', suffix='.lisp', delete=False,
                                     encoding='utf-8') as f:
        f.write(texto)
        ruta = f.name
    try:
        r = subprocess.run([VALIDADOR, ruta], capture_output=True, text=True, timeout=30)
        linea = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''
        return json.loads(linea)
    except subprocess.TimeoutExpired:
        return {'etapa': 'interno', 'mensajes': ['El validador tardo mas de 30 s'], 'avisos': []}
    except (json.JSONDecodeError, IndexError):
        return {'etapa': 'interno', 'mensajes': [r.stderr[-500:]], 'avisos': []}
    finally:
        os.unlink(ruta)


def mensaje_legible(veredicto):
    """Los mensajes del validador sin los prefijos de paquete de Lisp."""
    texto = ' '.join(veredicto.get('mensajes', []))
    return texto.replace('SITUACION.CASOS::', '').replace('NLBENCH-CANDIDATO', 'la situacion')
