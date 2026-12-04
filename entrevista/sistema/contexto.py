"""El contexto comun de todas las preguntas al modelo.

Una sola responsabilidad: armar los mensajes de cada llamada siempre en el
mismo orden, [instrucciones y ejemplo resuelto][lo que cuenta la persona]
[la pregunta de la etapa], para que el servidor reutilice la cache de lo
comun: las instrucciones son las mismas en todos los casos y la descripcion
es la misma en todas las preguntas de un caso. Solo la pregunta final cambia.
"""

import opciones

SISTEMA = """Ayudas a preparar una hoja de cálculo a partir de lo que cuenta una persona. Se trabaja por pasos y en cada paso se te hace una sola pregunta. Contesta solo eso, en el formato que se pide, y no inventes nada que la persona no diga.

Palabras que se usan:
- Lista: cada cosa de la que hay varias filas (carros, cargas, estudiantes). Un resumen general (totales de todo) es una lista aparte de una sola fila.
- Dato: cada columna de una lista. Los valores de ejemplo no son datos: si se dice "las salas Norte, Sur y Este", la lista es salas, con un dato "nombre", y Norte, Sur y Este son filas.
- De dónde sale un dato: se sabe de antemano, lo escribe el usuario en la hoja, o se calcula a partir de otros datos.
- Aviso: algo que hay que señalar cuando pasa. Un aviso no es una lista ni un dato.

Ejemplo resuelto. La persona cuenta: "Controlo el combustible de los carros. De cada carro sé la chapa y cuántos litros puede gastar al mes. Cada carga tiene un número, la chapa (que se escoge de los carros) y los litros, que se escriben al cargar. Por carro quiero los litros gastados y cuántas cargas lleva, y que sea un problema si pasa de su límite. Y un resumen con el total de litros."
- Listas: carros, cargas, resumen (resumen general).
- Datos de carros: chapa, limite, gastado, cargas. Datos de cargas: numero, chapa, litros. Datos de resumen: total.
- De dónde sale: chapa y limite se saben; numero se sabe; chapa de cargas y litros los escribe el usuario; gastado, cargas y total se calculan.
- Cálculos: gastado = la suma de litros de las cargas de este carro; cargas = cuántas cargas tiene este carro; total = la suma de litros de todas las cargas.
- Avisos: en carros, cuando gastado es mayor que limite, gravedad problema, mensaje "Pasa del límite".
- Cómo se ve: carros como lista; cargas como lista donde se escribe; resumen como lista."""


# Sin el ejemplo resuelto (opcion "corto"): el modelo ajustado ya sabe el
# formato de cada pregunta, y el ejemplo le hacia copiar sus nombres.
SISTEMA_CORTO = """Ayudas a preparar una hoja de cálculo a partir de lo que cuenta una persona. Se trabaja por pasos y en cada paso se te hace una sola pregunta. Contesta solo eso, en el formato que se pide, y no inventes nada que la persona no diga.

Palabras que se usan:
- Lista: cada cosa de la que hay varias filas. Un resumen general (totales de todo) es una lista aparte de una sola fila.
- Dato: cada columna de una lista. Los valores de ejemplo no son datos: si la persona nombra algunos casos concretos, esos son filas, no listas ni datos.
- De dónde sale un dato: se sabe de antemano, lo escribe el usuario en la hoja, o se calcula a partir de otros datos.
- Aviso: algo que hay que señalar cuando pasa. Un aviso no es una lista ni un dato."""


# Ejemplos parecidos al caso en curso (ejemplos.py), si estan encendidos.
# Van despues de las instrucciones, que son las mismas en todos los casos, y
# antes de la descripcion: se procesan una vez por caso.
EJEMPLOS_DEL_CASO = ''


def mensajes(descripcion, pregunta):
    base = SISTEMA_CORTO if opciones.activa('corto') else SISTEMA
    sistema = base + ('\n\n' + EJEMPLOS_DEL_CASO if EJEMPLOS_DEL_CASO else '')
    return [{'role': 'system', 'content': sistema},
            {'role': 'user', 'content': 'Lo que cuenta la persona:\n"""\n%s\n"""\n\n%s'
             % (descripcion.strip(), pregunta)}]
