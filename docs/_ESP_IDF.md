# Migración inicial a ESP-IDF

## Objetivo
Eliminar la dependencia de Arduino IDE y Arduino CLI. Este prototipo llama a `idf.py build`.

## Importante

- El ejemplo es un proyecto ESP-IDF en C, no un sketch `.ino`.
- El backend Python funciona como adaptador: prepara el entorno y ejecuta las herramientas de ESP-IDF, pero no es un compilador propio.
- Requiere ESP-IDF y su toolchain instalados.
- La compilación de `hello_idf` con ESP-IDF 6.1 se validó inicialmente el 12/11/2026.
- El 02/12/2026 se registraron una compilación para ESP32-S3 y la ejecución del firmware mediante QEMU.
- El 03/12/2026 se registraron la exportación de archivos BIN y la ejecución del binario exportado mediante QEMU.
- Estas pruebas no equivalen a una validación de carga en una placa física, que continúa pendiente.

## Prueba en Windows
1. Instala ESP-IDF desde la guía oficial de Espressif.
2. Abre la terminal de ESP-IDF configurada.
3. Copia `examples/hello_idf` a una ruta sin espacios, por ejemplo `C:\esp\hello_idf`.
4. Entra a esa carpeta y ejecuta `idf.py set-target esp32s3` (o `esp32` para el ESP32 clásico).
5. Ejecuta `idf.py build`.
6. Si compila, revisa los `.bin` en `build`.
7. Desde la raíz del repositorio, prueba el backend:
   `python src/esp_idf_backend.py C:\esp\hello_idf --target esp32s3 --json-out evidence\hello_idf_esp32s3.json`

El objetivo cambia para chips como ESP32-S3, C3, etc. según la placa real.
