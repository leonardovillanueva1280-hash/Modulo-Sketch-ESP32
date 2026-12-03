# Bitacora de trabajo - Modulo Sketch ESP32

## 22/10/2026 - Prueba de compilacion para ESP32

**Responsable:** Leonardo Villanueva.

**Objetivo:** Verificar la compilacion de un programa de prueba para ESP32 y la generacion de archivos binarios mediante Arduino CLI.

**Procedimiento realizado:**

- Se preparo un sketch de prueba llamado `PruebaESP32.ino`.
- Se configuro Arduino CLI con el paquete de soporte ESP32.
- Se compilo el sketch para la configuracion de placa `esp32:esp32:esp32`.
- Se especifico una carpeta de salida para conservar los archivos generados.

**Resultado observado:** Se generaron archivos binarios, incluidos `PruebaESP32.ino.bin`, `PruebaESP32.ino.merged.bin` y `PruebaESP32.ino.partitions.bin`, ademas de archivos de compilacion `.elf` y `.map`.

**Evidencia:** `evidence/compilacion_esp32_2026-10-22.png`.

**Alcance y limitaciones:** Se comprobo la generacion de archivos de compilacion para la configuracion seleccionada. No se realizo una carga en una placa fisica ni se valido el funcionamiento del programa en hardware. Esta prueba constituye un avance tecnico del modulo Sketch y no representa la finalizacion de su integracion.

**Pendiente en ese momento:** Integrar el proceso de compilacion en el modulo propio, continuar con las pruebas previstas y coordinar la integracion con los demas equipos.

---

## 12/11/2026 - Correccion del entorno y compilacion con ESP-IDF

**Responsable:** Leonardo Villanueva.

**Objetivo:** Verificar el funcionamiento del backend de Sketch mediante ESP-IDF 6.1 desde una terminal PowerShell normal y conservar evidencia de una compilacion exitosa.

**Problema detectado:**

Durante las pruebas se identifico que el backend podia seleccionar el Python global de Windows en lugar del Python correspondiente al entorno virtual de ESP-IDF. Esto ocasionaba errores al ejecutar las herramientas del framework por la falta de dependencias en el Python global.

**Correccion realizada:**

- Se reviso la salida de `export.bat` de ESP-IDF.
- Se identifico que Windows proporcionaba la variable de entorno como `Path`, mientras que el backend consultaba `PATH`.
- Se normalizo la clave de la variable de entorno para conservar correctamente la ruta de ESP-IDF.
- Se verifico que el backend seleccionara el ejecutable Python ubicado en `idf6.1_py3.14_env`.

**Procedimiento de validacion:**

- Se ejecuto el backend desde PowerShell normal, sin activar manualmente el entorno ESP-IDF.
- Se compilo el proyecto de ejemplo `hello_idf` mediante ESP-IDF 6.1.
- Se verifico el resultado JSON generado por el backend.
- Se comprobaron el codigo de salida y las rutas de los archivos binarios.

**Resultado obtenido:**

La compilacion finalizo correctamente con `success: true` y `returncode: 0`. El backend identifico tres archivos binarios:

- `bootloader.bin`
- `hello_idf.bin`
- `partition-table.bin`

**Evidencias:**

- `evidence/compilacion_hello_idf_2026-11-12.json`: resultado de la compilacion exitosa.
- `evidence/diagnostico_entorno_python_2026-11-12.json`: diagnostico inicial del problema de seleccion de Python.

**Alcance y limitaciones:** Esta prueba valida la preparacion automatica del entorno y la compilacion del proyecto de ejemplo mediante ESP-IDF 6.1. No demuestra la carga del firmware en una placa fisica ni la integracion completa con la interfaz Sketch, el modulo Compilador, Log o el IDE principal.

**Pendiente:** Continuar con las pruebas de proyectos adicionales, acordar el contrato de intercambio de archivos con Compilador, coordinar la integracion con los demas equipos y realizar las pruebas de hardware correspondientes.

---

## 28/11/2026 - Correcciones de depuracion, diagnostico y operaciones del menu Sketch

**Objetivo:** Incorporar al repositorio las correcciones de `docs/07_depuracion.md`, conectar el modulo de diagnostico y agregar las operaciones del menu Sketch que faltaban.

**Cambios realizados:**

- Backend: correcciones D-01 a D-07 y opcion `--json-out`.
- Nuevas acciones: `subir`, `exportar`, `puertos` y `carpeta`, ademas de `compilar`.
- Campo `events` con los eventos del contrato y campo `diagnostics` con los errores clasificados.
- `esp32_debugger.py`: patrones adaptados a ESP-IDF (cabeceras y componentes, simbolos no declarados en C, objetivo distinto, particion insuficiente, puerto ocupado).
- `examples/hello_idf/` con estructura ESP-IDF valida.
- 43 pruebas automatizadas con `idf.py` simulado; todas pasan.

**Alcance y limitaciones:** En esta fecha, los cambios se probaron mediante pruebas automatizadas con `idf.py` simulado. Todavía no se habían realizado pruebas de las nuevas operaciones con ESP-IDF real ni con una placa física. Por ello, quedaron pendientes las validaciones correspondientes a P-08, P-09, P-13 y P-14. Las pruebas posteriores se registran en las entradas del 02/12/2026 y 03/12/2026.

---

## 02/12/2026 - Compilacion para ESP32-S3 y ejecucion en emulador

**Objetivo:** Validar el backend actualizado con ESP-IDF real.

**Resultado:** `examples/hello_idf` compilo para `esp32s3` con ESP-IDF v6.1 en Linux (`success: true`). Una segunda compilacion omitio `set-target` (D-01) y la exportacion genero `flash_files.json`. El firmware se ejecuto en el emulador QEMU ESP32-S3 e imprimio su mensaje cada segundo.

**Correccion:** En Linux/macOS el backend pasaba la ruta de `export.sh` como `$0` y ESP-IDF lo rechazaba ("This script should be sourced"). Se corrigio pasandola como `$1`. En Windows no aplica.

**Pendiente:** Repetir la compilacion en Windows y probar la carga en una placa real (P-09).

---

## 03/12/2026 - Prueba de integracion con la IDE y documento de requerimientos

**Objetivo:** Comprobar desde la API que usa la interfaz de Sketch que se pueden crear, abrir, editar y guardar archivos, compilar y exportar el `.bin`.

**Resultado:** 18 de 21 pasos correctos con el backend de `ide-esp32` (rama `develop`). Los `.bin` exportados se ejecutaron en el emulador ESP32-S3 con el codigo editado. Las 3 fallas son del modulo Archivo: no permite guardar `CMakeLists.txt` y su plantilla de "Nuevo" es codigo Arduino. Detalle en `docs/10_prueba_integracion_ide.md`.

**Documentacion:** se agrego `docs/09_arquitectura_alcance_requerimientos.md` (rol y arquitectura, alcance, tecnologias, requerimientos funcionales y no funcionales, contratos de API).

**Pendiente:** repetir la prueba con la interfaz grafica en Windows y probar la carga en placa (P-09).
