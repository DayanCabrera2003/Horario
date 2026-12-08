"""Pruebas del importador entero: de tablas de verdad al formato neutral.

Los CSV de la carga docente estan en tablas/carga/ y lo que tienen que dar,
en esperado/carga.json: los datos de la leccion 4 del tutorial
(datos-de-carga), escritos en hojas como las escribiria alguien. Los libros
.xlsx se construyen en cada prueba con openpyxl, con los tipos de verdad
(una fecha como fecha, una hora como hora), para no guardar binarios.
"""

import datetime
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

import ayuda
from importar_tabla import importar
from importacion.problemas import ErrorDeImportacion

CARGA = [ayuda.TABLAS / "carga" / "profesores.csv",
         ayuda.TABLAS / "carga" / "Asignaciones.csv"]


class ConCarpeta(unittest.TestCase):
    """Una carpeta temporal por prueba, para escribir tablas y libros."""

    def setUp(self):
        self._carpeta = tempfile.TemporaryDirectory()
        self.carpeta = Path(self._carpeta.name)

    def tearDown(self):
        self._carpeta.cleanup()

    def csv(self, nombre, texto, codificacion="utf-8"):
        ruta = self.carpeta / nombre
        ruta.write_bytes(texto.encode(codificacion))
        return ruta

    def errores(self, esquema, rutas):
        """Los errores de importar RUTAS; falla si la importacion pasa."""
        with self.assertRaises(ErrorDeImportacion) as e:
            importar(esquema, rutas)
        return e.exception.errores

    def assertError(self, errores, *trozos):
        """Que algun error contenga todos los TROZOS."""
        self.assertTrue(any(all(t in e for t in trozos) for e in errores),
                        "ningun error contiene {}:\n{}".format(trozos, "\n".join(errores)))


class CargaDesdeCsv(ConCarpeta):
    def test_csv_con_bom_y_punto_y_coma_y_sin_bom_y_coma(self):
        """profesores.csv: BOM, ';', fin de linea CRLF, etiquetas con tildes,
        una columna calculada, una fila en blanco y espacios. Asignaciones.csv:
        sin BOM, ',', nombres de campo, coma decimal y una celda vacia."""
        datos, informe = importar(ayuda.esquema("carga"), CARGA)
        self.assertEqual(datos, ayuda.esperado("carga"))
        self.assertEqual(len(informe.avisos), 2)
        self.assertError(informe.avisos, "profesores.csv", "columna 4", '"Total"', "calculado")

    def test_el_programa_escribe_el_mismo_json(self):
        salida = self.carpeta / "carga-datos.json"
        esquema = ayuda.ESQUEMAS / "carga.json"
        r = subprocess.run([sys.executable, str(ayuda.MATERIALIZADOR / "importar_tabla.py"),
                            str(esquema), str(salida)] + [str(c) for c in CARGA],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(salida.read_text(encoding="utf-8")),
                         ayuda.esperado("carga"))

    def test_con_errores_el_programa_no_escribe_nada(self):
        mala = self.csv("asignaciones.csv", "asignatura,grupo,horas\nAlgebra,C111,seis\n")
        salida = self.carpeta / "carga-datos.json"
        r = subprocess.run([sys.executable, str(ayuda.MATERIALIZADOR / "importar_tabla.py"),
                            str(ayuda.ESQUEMAS / "carga.json"), str(salida),
                            str(CARGA[0]), str(mala)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(salida.exists())
        self.assertIn('asignaciones.csv, fila 2, columna 3 ("horas"): "seis"', r.stderr)

    def test_parametros_desde_una_tabla(self):
        parametros = self.csv("Parametros.csv", "parametro;valor\nTope de horas;20\n")
        datos, _ = importar(ayuda.esquema("carga"), CARGA + [parametros])
        self.assertEqual(datos["parametros"], {"tope": 20})

    def test_sin_tabla_de_parametros_valen_los_de_la_descripcion(self):
        datos, _ = importar(ayuda.esquema("carga"), CARGA)
        self.assertEqual(datos["parametros"], {"tope": 18})

    def test_una_columna_que_falta_queda_vacia_con_aviso(self):
        sin_tutorias = self.csv("profesores.csv", "nombre,categoria\nRosa Perez,Titular\n")
        datos, informe = importar(ayuda.esquema("carga"), [sin_tutorias, CARGA[1]])
        self.assertEqual(datos["colecciones"]["profesores"],
                         [{"nombre": "Rosa Perez", "categoria": "Titular", "tutorias": None}])
        self.assertError(informe.avisos, '"Horas de tutoria" o "tutorias"', "queda vacio")


class Errores(ConCarpeta):
    def test_columna_desconocida(self):
        mala = self.csv("asignaciones.csv", "asignatura,grupo,horas,profe\nAlgebra,C111,6,Rosa Perez\n")
        self.assertError(self.errores(ayuda.esquema("carga"), [CARGA[0], mala]),
                         "asignaciones.csv", "fila 1", "columna 4", '"profe"',
                         "columna desconocida", '"profesor"')

    def test_clave_ausente(self):
        mala = self.csv("asignaciones.csv", "asignatura,grupo,horas\nAlgebra,,6\n")
        self.assertError(self.errores(ayuda.esquema("carga"), [CARGA[0], mala]),
                         "asignaciones.csv", "fila 2", "falta la clave", '"grupo"')

    def test_columna_de_la_clave_ausente(self):
        mala = self.csv("asignaciones.csv", "asignatura,horas\nAlgebra,6\n")
        self.assertError(self.errores(ayuda.esquema("carga"), [CARGA[0], mala]),
                         "asignaciones.csv", "falta la columna de la clave", '"grupo"')

    def test_clave_repetida(self):
        mala = self.csv("asignaciones.csv",
                        "asignatura,grupo,horas\nAlgebra,C111,6\nLogica,C111,4\nAlgebra,C111,8\n")
        self.assertError(self.errores(ayuda.esquema("carga"), [CARGA[0], mala]),
                         "asignaciones.csv", "fila 4", "clave repetida (Algebra, C111)",
                         "fila 2")

    def test_la_clave_distingue_mayusculas_como_el_nucleo(self):
        bien = self.csv("asignaciones.csv", "asignatura,grupo,horas\nAlgebra,C111,6\nalgebra,C111,6\n")
        datos, _ = importar(ayuda.esquema("carga"), [CARGA[0], bien])
        self.assertEqual(len(datos["colecciones"]["asignaciones"]), 2)

    def test_valor_que_no_encaja(self):
        mala = self.csv("profesores.csv", "nombre;tutorias\nRosa Perez;cuatro\n")
        self.assertError(self.errores(ayuda.esquema("carga"), [mala, CARGA[1]]),
                         "profesores.csv", "fila 2", "columna 2", '"tutorias"', '"cuatro"',
                         "numero entero")

    def test_se_dicen_todos_los_errores_a_la_vez(self):
        mala = self.csv("asignaciones.csv",
                        "asignatura,grupo,horas,profe\nAlgebra,C111,seis\n,C112,6\n")
        self.assertEqual(len(self.errores(ayuda.esquema("carga"), [CARGA[0], mala])), 3)

    def test_coleccion_desconocida(self):
        otra = self.csv("aulas.csv", "aula\nA1\n")
        self.assertError(self.errores(ayuda.esquema("carga"), CARGA + [otra]),
                         "aulas.csv", 'ninguna coleccion que se llame "aulas"',
                         '"profesores"', '"asignaciones"')

    def test_coleccion_que_falta(self):
        self.assertError(self.errores(ayuda.esquema("carga"), CARGA[:1]),
                         "falta la coleccion", '"asignaciones"')

    def test_coleccion_repetida(self):
        otra = self.csv("PROFESORES.csv", "nombre\nAna\n")
        self.assertError(self.errores(ayuda.esquema("carga"), CARGA + [otra]),
                         "PROFESORES.csv", "ya venia en profesores.csv")

    def test_datos_en_columna_sin_cabecera(self):
        mala = self.csv("profesores.csv", "nombre;categoria\nRosa Perez;Titular;4\n")
        self.assertError(self.errores(ayuda.esquema("carga"), [mala, CARGA[1]]),
                         "profesores.csv", "fila 2", "columna 3", "sin cabecera")

    def test_csv_que_no_es_utf8(self):
        latin = self.csv("profesores.csv", "nombre;categoria\nRosa Pérez;Titular\n", "latin-1")
        self.assertError(self.errores(ayuda.esquema("carga"), [latin, CARGA[1]]),
                         "profesores.csv", "UTF-8")

    def test_parametro_desconocido(self):
        parametros = self.csv("parametros.csv", "parametro,valor\nlimite,20\n")
        self.assertError(self.errores(ayuda.esquema("carga"), CARGA + [parametros]),
                         "parametros.csv", "fila 2", '"limite"', '"tope"')


class LibroXlsx(ConCarpeta):
    def libro(self, hojas):
        """Un .xlsx con HOJAS: lista de (titulo, filas, estado)."""
        libro = Workbook()
        libro.remove(libro.active)
        for titulo, filas, estado in hojas:
            hoja = libro.create_sheet(titulo)
            hoja.sheet_state = estado
            for fila in filas:
                hoja.append(fila)
        ruta = self.carpeta / "reservas.xlsx"
        libro.save(ruta)
        return ruta

    def test_tipos_de_verdad_de_una_hoja_de_calculo(self):
        ruta = self.libro([
            ("Reservas de salas",
             [["Día", "Hora", "Sala", "Asistentes", "Coste por persona", "Confirmada", "Coste total"],
              [datetime.datetime(2026, 10, 9), datetime.time(9, 0), "Sala Azul", 12, 2.5, True, 30],
              ["10/10/2026", "8:30", "Sala Verde", 6.0, "3,75", "no", None],
              [None, None, None, None, None, None, None],
              [datetime.date(2026, 10, 11), datetime.time(14, 0), 101, None, None, None, None]],
             "visible"),
            ("Parametros", [["parametro", "valor"], ["Fecha de hoy", datetime.datetime(2026, 10, 20)]],
             "visible"),
            ("Listas", [["no", "se", "lee"]], "hidden"),
        ])
        datos, informe = importar(ayuda.esquema("tipos"), [ruta])
        self.assertEqual(datos, {
            "formato": "datos-de-situacion", "version": 1,
            "situacion": "reservas", "huella": "0a1b2c3d",
            "parametros": {"hoy": "2026-10-20", "margen": 1.5},
            "colecciones": {"reservas": [
                {"dia": "2026-10-09", "hora": "09:00", "sala": "Sala Azul",
                 "asistentes": 12, "coste": 2.5, "confirmada": "si"},
                {"dia": "2026-10-10", "hora": "08:30", "sala": "Sala Verde",
                 "asistentes": 6, "coste": 3.75, "confirmada": "no"},
                {"dia": "2026-10-11", "hora": "14:00", "sala": "101",
                 "asistentes": None, "coste": None, "confirmada": None},
            ]},
        })
        self.assertError(informe.avisos, 'hoja "Listas"', "oculta")
        self.assertError(informe.avisos, '"Coste total"', "calculado")

    def test_error_en_un_libro_dice_hoja_fila_y_letra_de_columna(self):
        ruta = self.libro([("reservas", [["dia", "hora", "sala", "confirmada"],
                                         ["2026-10-09", "9:00", "A", "quizas"]], "visible")])
        self.assertError(self.errores(ayuda.esquema("tipos"), [ruta]),
                         'reservas.xlsx, hoja "reservas", fila 2, columna D ("confirmada")',
                         '"quizas"', '"si" o "no"')

    def test_formula_sin_valor_calculado(self):
        ruta = self.libro([("reservas", [["dia", "hora", "sala", "asistentes"],
                                         ["2026-10-09", "9:00", "A", "=2+3"]], "visible")])
        self.assertError(self.errores(ayuda.esquema("tipos"), [ruta]),
                         'hoja "reservas", fila 2, columna D', "formula sin valor calculado")


if __name__ == "__main__":
    unittest.main()
