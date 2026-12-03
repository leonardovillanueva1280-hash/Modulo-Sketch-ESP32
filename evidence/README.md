# Evidencias de compilacion ESP-IDF

Esta carpeta conserva evidencias relacionadas con la validacion del modulo Sketch mediante ESP-IDF.

## 1. Evidencias disponibles

- `compilacion_hello_idf_2026-11-12.json`: resultado JSON de una compilacion real y exitosa del proyecto `hello_idf` mediante ESP-IDF 6.1.
- `diagnostico_entorno_python_2026-11-12.json`: resultado del diagnostico inicial que permitio identificar un problema en la seleccion del Python de ESP-IDF.
- `compilacion_esp32_2026-10-22.png`: captura historica de una compilacion de ejemplo realizada mediante Arduino CLI. No corresponde a la prueba actual de ESP-IDF.

El codigo de ejemplo (`main.c` y `CMakeLists.txt`) se movio a `examples/hello_idf/` con la estructura que espera ESP-IDF (D-12). Esta carpeta conserva solo capturas y resultados JSON.

Nota: `compilacion_hello_idf_2026-11-12.json` registra `target: null`, es decir, se compilo con el objetivo ya configurado en el proyecto. Para respaldar P-03 conviene guardar tambien un resultado con `--target` y `--json-out`.

## 2. Pruebas realizadas

- Verificacion del entorno Python y ESP-IDF.
- Seleccion automatica del Python perteneciente al entorno virtual de ESP-IDF.
- Configuracion del objetivo `esp32`.
- Compilacion exitosa del proyecto `hello_idf` mediante ESP-IDF 6.1 (12/11/2026).
- Identificacion de tres archivos `.bin`: bootloader, aplicacion y tabla de particiones.
- Prueba con una ruta de proyecto inexistente.
- Prueba con una carpeta sin `CMakeLists.txt`.

## 3. Incidencia corregida

Durante la ejecucion desde PowerShell se detecto que el backend podia seleccionar el Python global de Windows en lugar del Python del entorno virtual de ESP-IDF.

La causa fue la diferencia entre `Path` y `PATH` al recuperar las variables de entorno en Windows.

Se corrigio la normalizacion de la variable de entorno y se verifico que el backend seleccionara el ejecutable correcto. Posteriormente, la compilacion real de `hello_idf` finalizo correctamente.

## 4. Pruebas pendientes

- Compilacion de proyectos adicionales.
- Validacion con otras familias de chips ESP32.
- Deteccion de puertos USB/serial.
- Carga del firmware en una placa fisica.
- Integracion del backend con la interfaz Sketch y los demas modulos.

## 5. Criterios de evidencia

Cada prueba debe indicar que se ejecuto, el resultado obtenido y cualquier error relevante. No se debe presentar una prueba pendiente como completada.

La compilacion de un proyecto de ejemplo demuestra el funcionamiento del backend con ese proyecto, pero no confirma por si sola la integracion completa del modulo Sketch ni la carga del firmware en una placa fisica.

## Compilacion y ejecucion en ESP32-S3 (02/12/2026)

Prueba hecha en un entorno Linux en la nube, no en el equipo del autor:

- `compilacion_hello_idf_esp32s3_nube_2026-12-02.json`: `examples/hello_idf` compilado con el backend (`--target esp32s3 --json-out`) y ESP-IDF v6.1. `success: true`, `returncode: 0`, tres binarios con su direccion.
- `ejecucion_hello_idf_esp32s3_qemu_2026-12-02.log`: los binarios combinados en una imagen de 2 MB y ejecutados en el emulador QEMU de Espressif (`-machine esp32s3`). El programa imprime `SKETCH_IDF: Prueba de compilacion ESP-IDF para ESP32` cada segundo.
- `captura_compilacion_esp32s3_2026-12-02.png` y `captura_ejecucion_qemu_esp32s3_2026-12-02.png`: capturas generadas a partir de esa salida.

Limitaciones: el emulador no sustituye a una placa fisica (P-09 sigue pendiente). En ese entorno el gestor de componentes estaba desactivado (`IDF_COMPONENT_MANAGER=0`) porque no habia acceso a PyPI; el ejemplo no usa componentes externos.

## Prueba de integracion con la IDE (03/12/2026)

- `prueba_integracion_ide_2026-12-03.json`: registro de los 21 pasos (Archivo + Editor + Sketch) contra la API de `ide-esp32` y sus respuestas.
- `captura_integracion_ide_2026-12-03.png`: los 21 pasos y su resultado.
- `ejecucion_bin_exportado_qemu_2026-12-03.log` y `captura_bin_exportado_qemu_2026-12-03.png`: los `.bin` descargados desde Sketch, ejecutados en el emulador ESP32-S3; muestran el texto editado desde la IDE.

Se hizo por la API, no con la interfaz grafica de Flutter. Detalle en `docs/10_prueba_integracion_ide.md`.

