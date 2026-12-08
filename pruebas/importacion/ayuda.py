"""Lo que comparten las pruebas del importador.

Pone materializador/ en la ruta de importacion, como cuando se llama a
importar_tabla.py desde la terminal, y da las rutas de los datos de prueba.
"""

import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
HORARIO = AQUI.parent.parent
MATERIALIZADOR = HORARIO / "materializador"
sys.path.insert(0, str(MATERIALIZADOR))

ESQUEMAS = AQUI / "esquemas"
TABLAS = AQUI / "tablas"
ESPERADO = AQUI / "esperado"


def esquema(nombre):
    """El esquema de prueba NOMBRE (esquemas/NOMBRE.json)."""
    return json.loads((ESQUEMAS / (nombre + ".json")).read_text(encoding="utf-8"))


def esperado(nombre):
    """El formato neutral esperado NOMBRE (esperado/NOMBRE.json)."""
    return json.loads((ESPERADO / (nombre + ".json")).read_text(encoding="utf-8"))
