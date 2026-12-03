"""Pruebas del modulo de diagnostico con salidas de ejemplo de idf.py."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from esp32_debugger import analyze_output  # noqa: E402


def categorias(resultado):
    return [error["category"] for error in resultado["classified_errors"]]


class TestDiagnostico(unittest.TestCase):

    def test_salida_limpia(self):
        resultado = analyze_output("Project build complete.", "")
        self.assertFalse(resultado["has_diagnostics"])
        self.assertEqual(resultado["error_count"], 0)

    def test_cabecera_faltante(self):
        salida = "C:\\p\\main\\main.c:2:10: fatal error: led_strip.h: No such file or directory"
        resultado = analyze_output("", salida)

        error = resultado["classified_errors"][0]
        self.assertEqual(error["category"], "LIBRERIA_FALTANTE")
        self.assertEqual(error["line"], 2)
        self.assertIn("led_strip.h", error["suggestion"])
        self.assertIn("add-dependency", error["suggestion"])

    def test_simbolo_no_declarado_en_c(self):
        salida = "main/main.c:12:5: error: 'contador' undeclared (first use in this function)"
        resultado = analyze_output(salida, "")

        self.assertEqual(categorias(resultado), ["SINTAXIS_DECLARACION"])
        self.assertIn("contador", resultado["classified_errors"][0]["suggestion"])

    def test_funcion_implicita(self):
        salida = "main/main.c:8:3: error: implicit declaration of function 'gpio_set'"
        resultado = analyze_output(salida, "")
        self.assertEqual(categorias(resultado), ["SINTAXIS_DECLARACION"])

    def test_error_generico_con_linea(self):
        salida = "main/main.c:20:1: error: expected ';' before '}' token"
        resultado = analyze_output(salida, "")

        self.assertEqual(categorias(resultado), ["ERROR_COMPILACION"])
        self.assertEqual(resultado["classified_errors"][0]["file"], "main/main.c")

    def test_desbordamiento_de_memoria(self):
        salida = "region `dram0_0_seg' overflowed by 1024 bytes"
        resultado = analyze_output(salida, "")

        self.assertEqual(categorias(resultado), ["DESBORDAMIENTO_MEMORIA"])
        self.assertIn("1024", resultado["classified_errors"][0]["suggestion"])
        self.assertNotIn("PROGMEM", resultado["classified_errors"][0]["suggestion"])

    def test_conexion_y_puerto(self):
        salida = (
            "could not open port 'COM7': FileNotFoundError\n"
            "A fatal error occurred: Failed to connect to ESP32: No serial data received."
        )
        resultado = analyze_output("", salida)

        self.assertIn("PUERTO_NO_DISPONIBLE", categorias(resultado))
        self.assertIn("CONEXION_PUERTO", categorias(resultado))

    def test_panico_en_ejecucion(self):
        salida = "Guru Meditation Error: Core  0 panic'ed (LoadProhibited). Exception was unhandled."
        resultado = analyze_output(salida, "")

        self.assertEqual(categorias(resultado), ["PANICO_RUNTIME"])
        self.assertIn("LoadProhibited", resultado["classified_errors"][0]["suggestion"])

    def test_no_repite_errores(self):
        linea = "main/main.c:12:5: error: 'x' undeclared (first use in this function)\n"
        resultado = analyze_output(linea * 2, linea)
        self.assertEqual(resultado["error_count"], 1)

    def test_objetivo_distinto(self):
        salida = "Project sdkconfig was generated for target 'esp32', but ..."
        resultado = analyze_output(salida, "")
        self.assertEqual(categorias(resultado), ["CONFIGURACION_PLACA"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
