"""Una tabla leida de un CSV o de una hoja de un libro, todavia en bruto.

No sabe nada de la situacion: tiene un nombre (el del archivo o el de la
hoja), sus cabeceras y sus filas de celdas tal como venian. Los lectores
(tabla_csv.py, tabla_xlsx.py) la llenan; conversion.py la interpreta.
"""

from dataclasses import dataclass, field


@dataclass
class Celda:
    """Un valor tal como vino y el sitio de donde vino.

    En un CSV el valor es siempre una cadena; en un libro puede ser tambien
    un numero, una fecha, una hora o un booleano, porque la hoja de calculo
    ya sabe que es."""

    valor: object
    lugar: object


@dataclass
class Tabla:
    """Lo leido de un CSV o de una hoja.

    nombre:    el nombre del archivo sin extension, o el de la hoja.
    lugar:     donde esta la tabla, sin fila ni columna.
    cabeceras: una Celda por columna, con lo escrito en la primera fila.
    filas:     (numero de fila, lista de Celdas), una por fila con algo
               escrito; las filas del todo vacias no se guardan."""

    nombre: str
    lugar: object
    cabeceras: list = field(default_factory=list)
    filas: list = field(default_factory=list)


def vacio(valor):
    """Cierto si VALOR no tiene nada: None o una cadena de solo espacios."""
    return valor is None or (isinstance(valor, str) and not valor.strip())
