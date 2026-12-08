"""Convierte un plano de libro en un archivo .xlsx.

Este programa no sabe nada del dominio. No conoce profesores, ni defensas, ni
asignaturas: conoce celdas, formulas, estilos y rangos. Todo el trabajo
semantico ya lo hizo la arquitectura de Excel, en Lisp.

POR QUE EXISTE ESTE ARCHIVO

Porque no hay ninguna libreria de Common Lisp capaz de escribir xlsx con
formulas, formato condicional, validacion de datos, rangos nombrados y
proteccion de celdas. Escribir un emisor OOXML desde cero son semanas de
trabajo que no aportan nada a la pregunta de la tesis, y reintroducirian bugs
que el corpus ya resolvio contra el usuario real.

POR QUE ESTO NO ES EL ERROR DE LA TESIS DE 2026

Alli el JSON con formulas de Excel era el PUNTO DE EXTENSION: el sitio por
donde, segun aquel trabajo, iba a entrar un backend HTML. Por eso la
afirmacion era falsa: lo que ese JSON lleva no es una descripcion del calculo,
es el calculo ya compilado a Excel.

Aqui el punto de extension es el protocolo, que esta cuatro fases mas arriba.
El plano vive dentro de una arquitectura concreta, por debajo de ese punto, y
ninguna otra arquitectura lo toca: la web y el texto plano emiten
directamente, sin intermediario. La asimetria la causa que un .xlsx sea un
contenedor binario comprimido, que es un hecho mecanico y no semantico.

Uso:
    python3 materializar.py <plano.json> <salida.xlsx>
"""

import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

# El plano trae las celdas ya bloqueadas por defecto; solo hay que abrir las
# que el rol de campo declaro editables. En OOXML toda celda nace bloqueada y
# ese atributo no hace nada hasta que la hoja se protege.
DESBLOQUEADA = Protection(locked=False)

FUENTE_ENCABEZADO = Font(bold=True, color="FFFFFF")
RELLENO_ENCABEZADO = PatternFill("solid", fgColor="44546A")
LADO_FINO = Side(style="thin", color="BFBFBF")
BORDE = Border(left=LADO_FINO, right=LADO_FINO, top=LADO_FINO, bottom=LADO_FINO)
RELLENO_DE_GRUPO = PatternFill("solid", fgColor="EEF2F8")


def materializar(plano, destino):
    """Construye el libro descrito por el plano y lo guarda en destino."""
    libro = Workbook()
    libro.remove(libro.active)

    usados = set()
    for hoja_plan in plano["hojas"]:
        hoja = libro.create_sheet(_nombre_comprobado(hoja_plan["nombre"], usados))
        if hoja_plan.get("oculta"):
            hoja.sheet_state = "hidden"
        _escribir_encabezados(hoja, hoja_plan)
        _escribir_celdas(hoja, hoja_plan)
        _escribir_formulas(hoja, hoja_plan)
        _aplicar_formatos_condicionales(hoja, hoja_plan)
        _aplicar_validaciones(hoja, hoja_plan)
        _aplicar_formatos_de_celda(hoja, hoja_plan)
        _escribir_leyenda(hoja, hoja_plan)
        _resaltar_filas_de_grupo(hoja, hoja_plan)
        _aplicar_presentacion(hoja, hoja_plan)
        _proteger(hoja, hoja_plan)
        _registrar_rangos(libro, hoja, hoja_plan)
    if plano.get("devolucion"):
        _escribir_devolucion(libro, plano["devolucion"], usados)

    libro.save(destino)
    return destino


class NombreDeHojaInvalido(ValueError):
    """El plano trae un nombre de hoja que el formato no admite."""


def _nombre_comprobado(nombre, usados):
    """Comprueba que NOMBRE es un nombre de hoja admisible y no repetido.

    Aqui no se arregla nada. El nombre lo decide la arquitectura de Excel
    (excel/nombres.lisp), y es el mismo que citan las formulas: si este
    programa lo recortara o lo cambiara, las formulas apuntarian a una hoja
    que no existe. Eso paso con "Dias que asisten los contratados" hasta el
    2026-10-17. Un nombre invalido es un fallo del plano, y se dice."""
    problema = None
    if not nombre:
        problema = "esta vacio"
    elif len(nombre) > 31:
        problema = "tiene mas de 31 caracteres"
    elif any(c in nombre for c in "[]:*?/\\"):
        problema = "lleva un signo que el formato prohibe"
    elif nombre[0] == "'" or nombre[-1] == "'":
        problema = "empieza o acaba por apostrofo"
    elif nombre.lower() in usados:
        problema = "se repite"
    if problema:
        raise NombreDeHojaInvalido(
            "El plano trae la hoja {!r}, cuyo nombre {}.".format(nombre, problema))
    usados.add(nombre.lower())
    return nombre


def _escribir_encabezados(hoja, plan):
    for item in plan.get("encabezados") or []:
        celda = hoja[item["celda"]]
        celda.value = item["texto"]
        celda.font = FUENTE_ENCABEZADO
        celda.fill = RELLENO_ENCABEZADO
        celda.alignment = Alignment(horizontal="center", vertical="center")
    titulo = hoja["A1"]
    titulo.value = plan.get("titulo") or plan["nombre"]
    titulo.font = Font(bold=True, size=13)


def _escribir_celdas(hoja, plan):
    """Los valores escritos. Son datos, nunca formulas: un texto que empieza
    por "=" se escribe como texto y con el prefijo de comilla, igual que los
    que empiezan por "+", "-" o "@", para que al editarlo no se convierta en
    formula. Antes "=1+1" se guardaba como formula y valia 2."""
    for item in plan.get("celdas") or []:
        celda = hoja[item["celda"]]
        valor = item["valor"]
        celda.value = valor
        if isinstance(valor, str):
            celda.data_type = "s"
            if valor[:1] in ("=", "+", "-", "@"):
                celda.quotePrefix = True


def _escribir_formulas(hoja, plan):
    """Las formulas van tambien en las filas de reserva.

    Si no, la primera fila que escriba el usuario no calcularia nada. Es una
    de las cosas que el corpus aprendio por las malas.
    """
    for item in plan.get("formulas") or []:
        hoja[item["celda"]] = item["formula"]


def _aplicar_formatos_condicionales(hoja, plan):
    """Una regla por marca. El color viene del plano, que lo saco de la
    severidad; la marca no conoce ningun color."""
    for item in plan.get("formatos_condicionales") or []:
        relleno = PatternFill("solid", fgColor=item["relleno"])
        regla = FormulaRule(formula=[item["formula"]], fill=relleno, stopIfTrue=False)
        for rango in item["rango"].split():
            hoja.conditional_formatting.add(rango, regla)


FORMATOS_DE_CELDA = {"fecha": "YYYY-MM-DD", "hora": "HH:MM"}


def formato_de_numero(item):
    """El formato de numero de una entrada de formatos_de_celda: el de fecha
    u hora, o el de N decimales fijos ("0.00"; "0" con 0 decimales) que
    declara un campo con :DECIMALES (fase 2, hueco C6)."""
    if item["formato"] == "decimales":
        n = item["decimales"]
        return "0." + "0" * n if n > 0 else "0"
    return FORMATOS_DE_CELDA[item["formato"]]


def _aplicar_formatos_de_celda(hoja, plan):
    """El formato de las columnas que lo declaran. Solo cambia como se ve un
    numero: el valor de la celda es el mismo, y un texto sigue siendo texto."""
    for item in plan.get("formatos_de_celda") or []:
        formato = formato_de_numero(item)
        minc, minr, maxc, maxr = range_boundaries(item["rango"])
        for fila in hoja.iter_rows(min_row=minr, max_row=maxr, min_col=minc, max_col=maxc):
            for celda in fila:
                celda.number_format = formato


def _aplicar_validaciones(hoja, plan):
    """El desplegable de cada campo con dominio.

    `bloquea` sale de :AL-VIOLAR. Cuando es falso se usa un aviso informativo,
    que avisa y deja seguir: es lo que hacen los libros del corpus, y es una
    decision del dominio, no de Excel.
    """
    for item in plan.get("validaciones") or []:
        formula = item.get("lista")
        if not formula:
            continue
        dv = DataValidation(
            type="list",
            formula1=formula,
            allow_blank=True,
            showErrorMessage=True,
            errorStyle="stop" if item.get("bloquea") else "information",
            error="Ese valor no esta en la lista.",
            errorTitle="Valor fuera del dominio",
        )
        hoja.add_data_validation(dv)
        dv.add(item["rango"])


def _escribir_leyenda(hoja, plan):
    """Que significa cada color, escrito. Un color sin explicacion es medio
    concepto."""
    leyenda = plan.get("leyenda") or []
    if not leyenda:
        return
    fila = plan["fila_primera"] + plan["capacidad"] + 1
    hoja.cell(row=fila, column=1, value="Leyenda").font = Font(bold=True)
    for i, item in enumerate(leyenda, start=1):
        muestra = hoja.cell(row=fila + i, column=1)
        muestra.fill = PatternFill("solid", fgColor=item["relleno"])
        muestra.border = BORDE
        hoja.cell(row=fila + i, column=2, value=item["texto"])


def _resaltar_filas_de_grupo(hoja, plan):
    """Las cabeceras de grupo de una hoja derivada, en negrita y con fondo."""
    for fila in plan.get("filas_de_grupo") or []:
        celda = hoja.cell(row=fila, column=1)
        celda.font = Font(bold=True)
        celda.fill = RELLENO_DE_GRUPO


def _aplicar_presentacion(hoja, plan):
    primera, ultima = plan["fila_primera"], plan["fila_primera"] + plan["capacidad"] - 1
    encabezado = plan["fila_encabezado"]
    n_columnas = len(plan.get("encabezados") or []) or 1

    for fila in hoja.iter_rows(min_row=encabezado, max_row=ultima,
                               min_col=1, max_col=n_columnas):
        for celda in fila:
            celda.border = BORDE

    # Los anchos los calcula la arquitectura sobre las etiquetas y los
    # valores (excel/presentacion.lisp). Antes se median aqui sobre el texto
    # de la celda, que en una columna calculada es la formula: todas salian
    # al tope aunque valieran "no". Solo las hojas sin anchos en el plano
    # caen en la medida de lo escrito.
    anchos = plan.get("anchos") or {}
    for col in range(1, n_columnas + 1):
        letra = get_column_letter(col)
        if letra in anchos:
            hoja.column_dimensions[letra].width = anchos[letra]
            continue
        ancho = max(
            [len(str(hoja.cell(row=r, column=col).value or ""))
             for r in range(encabezado, min(ultima, primera + 30) + 1)
             if not str(hoja.cell(row=r, column=col).value or "").startswith("=")]
            + [10]
        )
        hoja.column_dimensions[letra].width = min(ancho + 3, 40)
    for letra, ancho in anchos.items():
        hoja.column_dimensions[letra].width = ancho

    # Las columnas auxiliares (claves compuestas, primera aparicion, nivel de
    # las marcas) no son para leer.
    for letra in plan.get("columnas_ocultas") or []:
        hoja.column_dimensions[letra].hidden = True

    # Una pagina de ancho, apaisada si la hoja es ancha: una rejilla de cinco
    # dias no puede imprimirse con un dia por pagina.
    impresion = plan.get("impresion")
    if impresion:
        if impresion.get("horizontal"):
            hoja.page_setup.orientation = "landscape"
        if impresion.get("ajustar_ancho"):
            hoja.sheet_properties.pageSetUpPr.fitToPage = True
            hoja.page_setup.fitToWidth = 1
            hoja.page_setup.fitToHeight = 0

    # Inmoviliza el encabezado para que no se pierda al bajar.
    hoja.freeze_panes = hoja.cell(row=primera, column=1)
    if plan.get("color_pestana"):
        hoja.sheet_properties.tabColor = plan["color_pestana"]


def _proteger(hoja, plan):
    """Bloquea todo menos lo que el rol de campo declaro editable.

    Sin contrasena a proposito: el objetivo es evitar que se borre una formula
    sin querer, no proteger secretos.
    """
    editables = plan.get("editables") or []
    for rango in editables:
        minc, minr, maxc, maxr = range_boundaries(rango)
        for fila in hoja.iter_rows(min_row=minr, max_row=maxr,
                                   min_col=minc, max_col=maxc):
            for celda in fila:
                celda.protection = DESBLOQUEADA
    hoja.protection.sheet = True
    hoja.protection.autoFilter = False


def _registrar_rangos(libro, hoja, plan):
    """Los rangos con nombre, tal como los trae el plano: su referencia ya
    cita la hoja por su nombre definitivo."""
    for item in plan.get("rangos_nombrados") or []:
        libro.defined_names.add(DefinedName(item["nombre"], attr_text=item["referencia"]))


# La hoja oculta que dice donde esta cada dato, para devolverlos
# (materializador/devolver_datos.py). Se reconoce por la marca de su primera
# celda, no por el nombre: el nombre solo se elige para que no choque con el
# de una hoja de la descripcion.
NOMBRE_DE_DEVOLUCION = "Datos para devolver"
MARCA_DE_DEVOLUCION = "datos-de-situacion"
TROZO_DE_DEVOLUCION = 30000


def _escribir_devolucion(libro, devolucion, usados):
    """La hoja oculta de la devolucion: la marca en A1 y, desde A2, el JSON
    de la entrada "devolucion" del plano partido en trozos, porque una celda
    no admite mas de 32767 caracteres.

    Lisp ya escribe ese JSON (es parte del plano) y Python ya sabe leerlo:
    una celda de texto partida en trozos evita inventar un formato de celdas."""
    nombre, n = NOMBRE_DE_DEVOLUCION, 1
    while nombre.lower() in usados:
        n += 1
        nombre = "{} {}".format(NOMBRE_DE_DEVOLUCION, n)
    usados.add(nombre.lower())
    hoja = libro.create_sheet(nombre)
    hoja.sheet_state = "hidden"
    hoja["A1"] = MARCA_DE_DEVOLUCION
    texto = json.dumps(devolucion, ensure_ascii=False)
    for fila, trozo in enumerate(_trozos(texto), start=2):
        celda = hoja.cell(row=fila, column=1)
        celda.value = trozo
        celda.data_type = "s"
    hoja.protection.sheet = True


def _trozos(texto):
    """TEXTO partido en trozos de como mucho TROZO_DE_DEVOLUCION caracteres.
    Ningun trozo empieza por "#" ni por "E": un texto que empezara como
    "#N/A" o "Err:" pareceria un error de formula a quien recorre el libro
    buscandolos (verificar_errores.py)."""
    inicio = 0
    while inicio < len(texto):
        fin = min(inicio + TROZO_DE_DEVOLUCION, len(texto))
        while fin < len(texto) and texto[fin] in "#E":
            fin -= 1
        yield texto[inicio:fin]
        inicio = fin


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    plano = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    destino = materializar(plano, argv[2])
    print("Escrito {}".format(destino))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
