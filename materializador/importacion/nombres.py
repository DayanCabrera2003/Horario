"""Reconocer una coleccion, un campo o un parametro por como lo llamo alguien.

Quien tiene los datos en una hoja de calculo pone de cabecera lo que ve en
el documento generado ("Horas de tutoria"), o el nombre del campo en la
descripcion (tutorias), o algo entre medias ("horas_de_tutoria"). Se
aceptan las dos cosas, el nombre y la etiqueta, comparadas sin distinguir
mayusculas, tildes ni la forma de separar palabras (espacio, guion, guion
bajo). Lo mismo para el nombre de un archivo o de una hoja frente a una
coleccion.

Si una cabecera puede ser dos cosas a la vez (la etiqueta de un campo es el
nombre de otro), no se elige: es un error, y quien importa la desambigua
poniendo el nombre del campo.
"""

import re
import unicodedata


def normalizar(texto):
    """TEXTO sin tildes, en minusculas, con espacios, guiones y guiones
    bajos reducidos a un solo espacio y sin espacios en los extremos."""
    if texto is None:
        return ""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", str(texto))
                         if not unicodedata.combining(c))
    return re.sub(r"[\s_\-]+", " ", sin_tildes).strip().casefold()


def nombres_de(elemento):
    """Las formas normalizadas por las que se reconoce ELEMENTO (un dict del
    esquema con "nombre" y quiza "etiqueta")."""
    formas = {normalizar(elemento["nombre"])}
    if elemento.get("etiqueta"):
        formas.add(normalizar(elemento["etiqueta"]))
    return formas


def como_se_llama(elemento):
    """Como decirle al usuario por que nombres se reconoce ELEMENTO."""
    if elemento.get("etiqueta") and normalizar(elemento["etiqueta"]) != normalizar(elemento["nombre"]):
        return '"{}" o "{}"'.format(elemento["etiqueta"], elemento["nombre"])
    return '"{}"'.format(elemento["nombre"])


def buscar(texto, elementos):
    """Los ELEMENTOS que se llaman TEXTO, por nombre o por etiqueta.

    Si TEXTO es exactamente el nombre de uno, gana ese aunque sea la
    etiqueta de otro: el nombre es inequivoco por construccion (la
    descripcion no deja repetirlo), y asi siempre hay una manera de
    desambiguar."""
    forma = normalizar(texto)
    por_nombre = [e for e in elementos if normalizar(e["nombre"]) == forma]
    if por_nombre:
        return por_nombre
    return [e for e in elementos if forma in nombres_de(e)]
