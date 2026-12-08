"""Pruebas de la conversion de una celda al tipo de su campo."""

import datetime
import unittest

import ayuda  # noqa: F401  (pone materializador/ en la ruta)
from importacion.valores import convertir


class Vacios(unittest.TestCase):
    def test_vacio_y_espacios_son_null_en_todos_los_tipos(self):
        for tipo in ("texto", "entero", "numero", "fecha", "hora", "booleano"):
            for valor in (None, "", "   ", "\t"):
                self.assertIsNone(convertir(valor, tipo), (tipo, valor))


class Textos(unittest.TestCase):
    def test_quita_espacios_de_los_extremos_y_conserva_tildes(self):
        self.assertEqual(convertir("  Análisis Matemático ", "texto"), "Análisis Matemático")

    def test_un_numero_del_libro_se_escribe_sin_punto_cero(self):
        self.assertEqual(convertir(111.0, "texto"), "111")
        self.assertEqual(convertir(111, "texto"), "111")
        self.assertEqual(convertir(2.5, "texto"), "2.5")


class Numeros(unittest.TestCase):
    def test_enteros(self):
        self.assertEqual(convertir("6", "entero"), 6)
        self.assertEqual(convertir(" -3 ", "entero"), -3)
        self.assertEqual(convertir("6,0", "entero"), 6)
        self.assertEqual(convertir(6.0, "entero"), 6)

    def test_entero_con_decimales_o_texto_falla(self):
        for valor in ("6,5", 6.5, "seis", "6 horas", True):
            with self.assertRaises(ValueError, msg=repr(valor)):
                convertir(valor, "entero")

    def test_numeros_con_punto_o_coma_decimal(self):
        self.assertEqual(convertir("4.5", "numero"), 4.5)
        self.assertEqual(convertir("4,5", "numero"), 4.5)
        self.assertEqual(convertir("8", "numero"), 8)
        self.assertIsInstance(convertir("8", "numero"), int)

    def test_el_ruido_del_doble_se_quita(self):
        self.assertEqual(convertir(0.1 + 0.2, "numero"), 0.3)

    def test_numero_mal_escrito_falla(self):
        for valor in ("1.234,5", "abc", "4,5,6", False):
            with self.assertRaises(ValueError, msg=repr(valor)):
                convertir(valor, "numero")


class Fechas(unittest.TestCase):
    def test_escrituras_de_texto(self):
        for valor in ("2026-10-09", "2026/10/09", "09/10/2026", "9/10/2026", "09-10-2026"):
            self.assertEqual(convertir(valor, "fecha"), "2026-10-09", valor)

    def test_valores_del_libro(self):
        self.assertEqual(convertir(datetime.datetime(2026, 10, 9), "fecha"), "2026-10-09")
        self.assertEqual(convertir(datetime.date(2026, 10, 9), "fecha"), "2026-10-09")
        # 46304 es el numero de serie del 9 de octubre de 2026.
        self.assertEqual(convertir(46304, "fecha"), "2026-10-09")

    def test_fecha_imposible_o_texto_falla(self):
        for valor in ("2026-02-30", "mañana", "10/2026"):
            with self.assertRaises(ValueError, msg=valor):
                convertir(valor, "fecha")


class Horas(unittest.TestCase):
    def test_escrituras_de_texto(self):
        self.assertEqual(convertir("9:00", "hora"), "09:00")
        self.assertEqual(convertir("09:30", "hora"), "09:30")
        self.assertEqual(convertir("14:05:00", "hora"), "14:05")

    def test_valores_del_libro(self):
        self.assertEqual(convertir(datetime.time(8, 30), "hora"), "08:30")
        self.assertEqual(convertir(datetime.datetime(1899, 12, 30, 10, 0), "hora"), "10:00")
        self.assertEqual(convertir(0.375, "hora"), "09:00")

    def test_hora_imposible_o_con_segundos_falla(self):
        for valor in ("25:00", "9:75", "9h", "9:00:30", datetime.time(9, 0, 30)):
            with self.assertRaises(ValueError, msg=repr(valor)):
                convertir(valor, "hora")


class Booleanos(unittest.TestCase):
    def test_verdaderos(self):
        for valor in ("si", "Sí", "SI", "verdadero", "TRUE", "x", "1", True, 1):
            self.assertEqual(convertir(valor, "booleano"), "si", repr(valor))

    def test_falsos(self):
        for valor in ("no", "NO", "falso", "False", "0", False, 0):
            self.assertEqual(convertir(valor, "booleano"), "no", repr(valor))

    def test_otra_cosa_falla(self):
        for valor in ("quizas", 2):
            with self.assertRaises(ValueError, msg=repr(valor)):
                convertir(valor, "booleano")


if __name__ == "__main__":
    unittest.main()
