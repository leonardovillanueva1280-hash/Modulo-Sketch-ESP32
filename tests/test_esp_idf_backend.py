"""Pruebas del backend ESP-IDF con un idf.py simulado.

No necesitan ESP-IDF instalado ni una placa. No sustituyen las pruebas
reales de la matriz (P-04, P-08, P-09).

Ejecutar desde la raiz del repositorio:
    python -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import esp_idf_backend as backend  # noqa: E402


def completado(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode,
                                       stdout=stdout, stderr=stderr)


class BaseProyecto(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.raiz = Path(self.temp_dir.name)
        self.proyecto = self.raiz / "proyecto"
        self.proyecto.mkdir()

        (self.proyecto / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)", encoding="utf-8"
        )

        self.build = self.proyecto / "build"
        self.build.mkdir()

        self.entorno_falso = ("python.exe", Path("idf.py"), {}, None)

    def tearDown(self):
        self.temp_dir.cleanup()

    def crear_binarios(self, con_flasher_args=True):
        (self.build / "bootloader").mkdir(exist_ok=True)
        (self.build / "partition_table").mkdir(exist_ok=True)
        (self.build / "bootloader" / "bootloader.bin").write_bytes(b"boot")
        (self.build / "partition_table" / "partition-table.bin").write_bytes(b"pt")
        (self.build / "proyecto.bin").write_bytes(b"app")

        # Un .bin que no se graba en la placa.
        (self.build / "CMakeFiles").mkdir(exist_ok=True)
        (self.build / "CMakeFiles" / "ignorar.bin").write_bytes(b"x")
        (self.build / "esp-idf").mkdir(exist_ok=True)
        (self.build / "esp-idf" / "auxiliar.bin").write_bytes(b"x")

        if con_flasher_args:
            (self.build / "flasher_args.json").write_text(json.dumps({
                "flash_files": {
                    "0x10000": "proyecto.bin",
                    "0x1000": "bootloader/bootloader.bin",
                    "0x8000": "partition_table/partition-table.bin",
                },
                "app": {"offset": "0x10000", "file": "proyecto.bin"},
                "extra_esptool_args": {"chip": "esp32s3"},
            }), encoding="utf-8")

    def simular(self, respuestas):
        """Parchea el entorno y ejecutar(); devuelve los parches activos."""
        entorno = patch.object(backend, "preparar_entorno_idf",
                               return_value=self.entorno_falso)
        ejecutar = patch.object(backend, "ejecutar", side_effect=respuestas)
        self.addCleanup(entorno.stop)
        self.addCleanup(ejecutar.stop)
        entorno.start()
        return ejecutar.start()


class TestValidaciones(BaseProyecto):

    def test_proyecto_inexistente(self):
        with patch.object(backend, "preparar_entorno_idf") as preparar:
            resultado = backend.compilar_proyecto(self.proyecto / "inexistente")

        self.assertFalse(resultado["success"])
        self.assertIn("No existe la carpeta", resultado["error"])
        preparar.assert_not_called()

    def test_proyecto_sin_cmakelists(self):
        sin_cmake = self.raiz / "sin_cmake"
        sin_cmake.mkdir()

        with patch.object(backend, "preparar_entorno_idf") as preparar:
            resultado = backend.compilar_proyecto(sin_cmake)

        self.assertFalse(resultado["success"])
        self.assertIn("CMakeLists.txt", resultado["error"])
        preparar.assert_not_called()

    def test_timeout_invalido(self):
        with patch.object(backend, "preparar_entorno_idf") as preparar:
            resultado = backend.compilar_proyecto(self.proyecto, timeout=0)

        self.assertFalse(resultado["success"])
        preparar.assert_not_called()

    def test_target_invalido(self):
        """D-07: un objetivo que empieza con '-' no llega a idf.py."""
        with patch.object(backend, "preparar_entorno_idf") as preparar:
            resultado = backend.compilar_proyecto(self.proyecto, target="--help")

        self.assertFalse(resultado["success"])
        self.assertIn("Objetivo no valido", resultado["error"])
        preparar.assert_not_called()

    def test_resultado_conserva_campos_del_contrato(self):
        resultado = backend.compilar_proyecto(self.proyecto / "inexistente")
        for campo in ("success", "returncode", "stdout", "stderr", "command",
                      "framework", "project_path", "build_path", "artifacts_dir",
                      "bin_files", "target", "error"):
            self.assertIn(campo, resultado)
        self.assertEqual(resultado["framework"], "ESP-IDF")


class TestCompilar(BaseProyecto):

    def test_error_al_configurar_target(self):
        ejecutar = self.simular([completado(2, stderr="target failed")])

        resultado = backend.compilar_proyecto(self.proyecto, target="esp32")

        self.assertFalse(resultado["success"])
        self.assertIn("No se pudo configurar el objetivo", resultado["error"])
        self.assertEqual(ejecutar.call_count, 1)
        self.assertIn("compile_failed", resultado["events"])

    def test_set_target_solo_cuando_hace_falta(self):
        """D-01: si sdkconfig ya tiene el objetivo, no se repite set-target."""
        (self.proyecto / "sdkconfig").write_text(
            'CONFIG_IDF_TARGET="esp32s3"\n', encoding="utf-8"
        )
        self.crear_binarios()
        ejecutar = self.simular([completado(0, "build ok")])

        resultado = backend.compilar_proyecto(self.proyecto, target="esp32s3")

        self.assertTrue(resultado["success"])
        self.assertEqual(ejecutar.call_count, 1)
        self.assertEqual(ejecutar.call_args[0][0][-1], "build")
        self.assertTrue(any("se omitio set-target" in n for n in resultado["notes"]))

    def test_set_target_cuando_cambia_el_objetivo(self):
        (self.proyecto / "sdkconfig").write_text(
            'CONFIG_IDF_TARGET="esp32"\n', encoding="utf-8"
        )
        self.crear_binarios()
        ejecutar = self.simular([completado(0), completado(0, "build ok")])

        resultado = backend.compilar_proyecto(self.proyecto, target="esp32s3")

        self.assertTrue(resultado["success"])
        primeros = [llamada[0][0][-2:] for llamada in ejecutar.call_args_list]
        self.assertEqual(primeros[0], ["set-target", "esp32s3"])
        self.assertEqual(primeros[1][-1], "build")

    def test_error_de_compilacion(self):
        self.simular([completado(1, stdout="build failed", stderr="compile error")])

        resultado = backend.compilar_proyecto(self.proyecto)

        self.assertFalse(resultado["success"])
        self.assertEqual(resultado["returncode"], 1)
        self.assertIn("compile error", resultado["error"])

    def test_fallo_no_informa_bin_antiguos(self):
        self.crear_binarios()
        self.simular([completado(1, stderr="ninja: build stopped: subcommand failed.")])

        resultado = backend.compilar_proyecto(self.proyecto)

        self.assertFalse(resultado["success"])
        self.assertEqual(resultado["bin_files"], [])

    def test_compilacion_exitosa_usa_flasher_args(self):
        """D-02: los .bin y sus direcciones salen de flasher_args.json."""
        self.crear_binarios()
        self.simular([completado(0, "build ok")])

        resultado = backend.compilar_proyecto(self.proyecto)

        self.assertTrue(resultado["success"])
        nombres = [Path(ruta).name for ruta in resultado["bin_files"]]
        self.assertEqual(nombres, ["bootloader.bin", "partition-table.bin", "proyecto.bin"])
        self.assertEqual(
            [archivo["offset"] for archivo in resultado["flash_files"]],
            ["0x1000", "0x8000", "0x10000"],
        )
        self.assertEqual(Path(resultado["app_bin"]).name, "proyecto.bin")
        self.assertEqual(resultado["chip"], "esp32s3")
        self.assertEqual(resultado["events"], ["compile_started", "compile_succeeded"])

    def test_compilacion_sin_flasher_args_usa_respaldo(self):
        self.crear_binarios(con_flasher_args=False)
        self.simular([completado(0, "build ok")])

        resultado = backend.compilar_proyecto(self.proyecto)

        self.assertTrue(resultado["success"])
        nombres = [Path(ruta).name for ruta in resultado["bin_files"]]
        self.assertIn("bootloader.bin", nombres)
        self.assertIn("proyecto.bin", nombres)
        self.assertNotIn("ignorar.bin", nombres)
        self.assertTrue(any("flasher_args.json" in n for n in resultado["notes"]))

    def test_timeout_devuelve_error(self):
        self.simular(subprocess.TimeoutExpired(["idf.py"], 5))

        resultado = backend.compilar_proyecto(self.proyecto, timeout=5)

        self.assertFalse(resultado["success"])
        self.assertIn("Tiempo maximo excedido", resultado["error"])

    def test_fallo_incluye_diagnostico(self):
        salida = (
            "C:/proyecto/main/main.c:3:10: fatal error: led_strip.h: "
            "No such file or directory\n"
        )
        self.simular([completado(1, stderr=salida)])

        resultado = backend.compilar_proyecto(self.proyecto)

        diagnostico = resultado["diagnostics"]
        self.assertTrue(diagnostico["has_diagnostics"])
        self.assertEqual(diagnostico["classified_errors"][0]["category"], "LIBRERIA_FALTANTE")
        self.assertEqual(diagnostico["classified_errors"][0]["line"], 3)


class TestUtilidades(unittest.TestCase):

    def test_resumir_error_limita_tamano(self):
        """D-04: error es un resumen; el log completo queda en stdout/stderr."""
        log = "\n".join(f"error: linea {i} " + "x" * 300 for i in range(100))

        resumen = backend.resumir_error("", log)

        self.assertLessEqual(len(resumen), backend.MAX_CARACTERES_ERROR)
        self.assertLessEqual(len(resumen.splitlines()), backend.MAX_LINEAS_ERROR)
        self.assertIn("linea 99", resumen)

    def test_resumir_error_prefiere_lineas_relevantes(self):
        log = "Compilando...\nmain.c:1:1: error: algo fallo\nNinja termino\n"
        self.assertEqual(backend.resumir_error(log, ""), "main.c:1:1: error: algo fallo")

    def test_construir_comando_usa_python(self):
        """D-05: idf.py se ejecuta con el interprete de ESP-IDF."""
        comando = backend.construir_comando("python.exe", Path("tools/idf.py"), "build")
        self.assertEqual(comando, ["python.exe", str(Path("tools/idf.py")), "build"])

    @unittest.skipIf(os.name == "nt", "La prueba usa grupos de procesos POSIX")
    def test_timeout_termina_proceso_y_hijos(self):
        """D-03: al agotarse el tiempo se cierra todo el arbol de procesos."""
        with tempfile.TemporaryDirectory() as temporal:
            archivo_pid = Path(temporal) / "hijo.pid"
            codigo = (
                "import subprocess, sys, time\n"
                "hijo = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                f"open({str(archivo_pid)!r}, 'w').write(str(hijo.pid))\n"
                "time.sleep(60)\n"
            )

            with self.assertRaises(subprocess.TimeoutExpired):
                backend.ejecutar([sys.executable, "-c", codigo], None, None, timeout=2)

            pid_hijo = int(archivo_pid.read_text())
            for _ in range(50):
                try:
                    os.kill(pid_hijo, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.1)
            else:
                self.fail("El proceso hijo siguio ejecutandose")


class TestSubir(BaseProyecto):

    def test_sin_puerto(self):
        resultado = backend.subir_proyecto(self.proyecto, None)
        self.assertFalse(resultado["success"])
        self.assertIn("puerto", resultado["error"])

    def test_puerto_invalido(self):
        with patch.object(backend, "preparar_entorno_idf") as preparar:
            resultado = backend.subir_proyecto(self.proyecto, "-p")
        self.assertFalse(resultado["success"])
        self.assertIn("Puerto no valido", resultado["error"])
        preparar.assert_not_called()

    def test_subida_exitosa(self):
        self.crear_binarios()
        ejecutar = self.simular([completado(0, "Hard resetting via RTS pin...")])

        resultado = backend.subir_proyecto(self.proyecto, "COM3", baud=460800)

        self.assertTrue(resultado["success"])
        comando = ejecutar.call_args[0][0]
        self.assertEqual(comando[-5:], ["-p", "COM3", "-b", "460800", "flash"])
        self.assertEqual(resultado["port"], "COM3")
        self.assertEqual(resultado["operation"], "subir")
        self.assertEqual(resultado["events"], ["upload_started", "upload_succeeded"])

    def test_subida_fallida_con_diagnostico(self):
        self.simular([completado(2, stderr="A fatal error occurred: Failed to connect to ESP32: "
                                           "No serial data received.")])

        resultado = backend.subir_proyecto(self.proyecto, "COM3")

        self.assertFalse(resultado["success"])
        self.assertEqual(resultado["events"], ["upload_started", "upload_failed"])
        categorias = [e["category"] for e in resultado["diagnostics"]["classified_errors"]]
        self.assertIn("CONEXION_PUERTO", categorias)


class TestExportar(BaseProyecto):

    def test_exporta_binarios_y_direcciones(self):
        self.crear_binarios()
        salida = self.raiz / "salida"

        resultado = backend.exportar_binarios(self.proyecto, salida)

        self.assertTrue(resultado["success"])
        self.assertEqual(sorted(p.name for p in salida.glob("*.bin")),
                         ["bootloader.bin", "partition-table.bin", "proyecto.bin"])
        registro = json.loads((salida / "flash_files.json").read_text(encoding="utf-8"))
        self.assertEqual(registro["chip"], "esp32s3")
        self.assertEqual(registro["flash_files"][0], {"offset": "0x1000", "file": "bootloader.bin"})

    def test_carpeta_predeterminada(self):
        self.crear_binarios()
        resultado = backend.exportar_binarios(self.proyecto)
        self.assertTrue(resultado["success"])
        self.assertTrue((self.proyecto / "export" / "proyecto.bin").is_file())

    def test_sin_binarios(self):
        resultado = backend.exportar_binarios(self.proyecto, self.raiz / "salida")
        self.assertFalse(resultado["success"])
        self.assertIn("Compila el proyecto primero", resultado["error"])

    def test_salida_dentro_de_build(self):
        self.crear_binarios()
        resultado = backend.exportar_binarios(self.proyecto, self.build / "copia")
        self.assertFalse(resultado["success"])


class TestPuertosYCarpeta(BaseProyecto):

    def test_lista_puertos(self):
        puertos = [{"device": "COM3", "description": "USB-SERIAL CH340", "hwid": "x",
                    "vid": 6790, "pid": 29987, "serial_number": None}]
        self.simular([completado(0, json.dumps(puertos))])

        resultado = backend.listar_puertos()

        self.assertTrue(resultado["success"])
        self.assertEqual(resultado["ports"][0]["device"], "COM3")

    def test_puertos_respuesta_invalida(self):
        self.simular([completado(0, "no es json")])
        resultado = backend.listar_puertos()
        self.assertFalse(resultado["success"])

    def test_abrir_carpeta(self):
        with patch.object(backend, "_abrir_en_explorador") as abrir:
            resultado = backend.abrir_carpeta(self.proyecto)
        self.assertTrue(resultado["success"])
        abrir.assert_called_once()

    def test_abrir_carpeta_inexistente(self):
        with patch.object(backend, "_abrir_en_explorador") as abrir:
            resultado = backend.abrir_carpeta(self.proyecto / "no")
        self.assertFalse(resultado["success"])
        abrir.assert_not_called()


class TestLineaDeComandos(BaseProyecto):

    def test_json_out_guarda_evidencia(self):
        destino = self.raiz / "evidencia" / "resultado.json"
        falso = backend.crear_resultado(success=True, proyecto=self.proyecto)

        with patch.object(backend, "compilar_proyecto", return_value=falso), \
                patch("sys.stdout"):
            codigo = backend.main([str(self.proyecto), "--json-out", str(destino)])

        self.assertEqual(codigo, 0)
        self.assertTrue(json.loads(destino.read_text(encoding="utf-8"))["success"])

    def test_compatibilidad_con_la_forma_anterior(self):
        falso = backend.crear_resultado(success=True)

        with patch.object(backend, "compilar_proyecto", return_value=falso) as compilar, \
                patch("sys.stdout"):
            backend.main([str(self.proyecto), "--target", "esp32"])

        compilar.assert_called_once_with(str(self.proyecto), timeout=1800, target="esp32")

    def test_proyecto_obligatorio_salvo_puertos(self):
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            backend.main(["--accion", "subir"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
