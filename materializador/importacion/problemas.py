"""Donde esta un dato y que le pasa.

Un error de importacion sirve solo si dice donde mirar: el archivo, la hoja
si es un libro, la fila tal como la numera la hoja de calculo y la columna
con su cabecera. Por eso cada celda leida lleva su Lugar, y cada problema
se escribe a partir de el.

Los errores no paran la importacion en el primero: se reunen todos en un
Informe y se dicen juntos, para que quien corrige la hoja lo haga de una
vez y no a fuerza de volver a probar.
"""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Lugar:
    """Donde esta algo: un archivo, una hoja de el, una fila y una columna.

    La fila es la de la hoja de calculo (la de las cabeceras es la 1). La
    columna es la letra en un libro y el numero en un CSV; la cabecera es lo
    que alguien escribio arriba de ella."""

    archivo: str
    hoja: str = None
    fila: int = None
    columna: str = None
    cabecera: str = None

    def en_fila(self, fila):
        """El mismo lugar en otra fila."""
        return replace(self, fila=fila)

    def en_columna(self, columna, cabecera):
        """El mismo lugar en otra columna."""
        return replace(self, columna=columna, cabecera=cabecera)

    def __str__(self):
        partes = [self.archivo]
        if self.hoja is not None:
            partes.append('hoja "{}"'.format(self.hoja))
        if self.fila is not None:
            partes.append("fila {}".format(self.fila))
        if self.columna is not None:
            columna = "columna {}".format(self.columna)
            if self.cabecera:
                columna += ' ("{}")'.format(self.cabecera)
            partes.append(columna)
        return ", ".join(partes)


class ErrorDeImportacion(Exception):
    """La importacion no puede terminar. Lleva todos los problemas hallados."""

    def __init__(self, errores):
        self.errores = list(errores)
        super().__init__("\n".join(self.errores))


class Informe:
    """Los errores y los avisos de una importacion.

    Un error impide producir el archivo; un aviso no (una columna calculada
    que se salta, una columna que falta y queda vacia), pero se dice."""

    def __init__(self):
        self.errores = []
        self.avisos = []

    def error(self, lugar, mensaje):
        self.errores.append("{}: {}".format(lugar, mensaje))

    def aviso(self, lugar, mensaje):
        self.avisos.append("{}: {}".format(lugar, mensaje))

    def comprobar(self):
        """Lanza ErrorDeImportacion si hubo algun error."""
        if self.errores:
            raise ErrorDeImportacion(self.errores)
