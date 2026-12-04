# Módulo Sketch ESP32 - Backend ESP-IDF

## Descripción

Este repositorio contiene el desarrollo del módulo Sketch para un IDE orientado a placas ESP32.

Su objetivo es proporcionar un backend capaz de preparar el entorno ESP-IDF, compilar proyectos, identificar los archivos generados y entregar resultados en formato JSON para su utilización por otros módulos del IDE.

El backend utiliza ESP-IDF como sistema de compilación. No depende de Arduino IDE ni de Arduino CLI para el flujo actual.

## Estado actual

- Entorno ESP-IDF 6.1 verificado.
- Preparación automática del entorno desde PowerShell.
- Selección del entorno Python correspondiente a ESP-IDF.
- Proyecto de ejemplo `hello_idf` compilado correctamente con ESP-IDF 6.1.
- Compilación para ESP32-S3 registrada el 02/12/2026.
- Ejecución del firmware compilado mediante QEMU registrada el 02/12/2026.
- Exportación de archivos BIN y ejecución del binario exportado mediante QEMU registradas el 03/12/2026.
- Identificación de los archivos BIN principales: `bootloader.bin`, `hello_idf.bin` y `partition-table.bin`.
- Correcciones D-01 a D-07 de `docs/07_depuracion.md` incorporadas al backend. Su lógica cuenta con cobertura de pruebas automatizadas mediante `idf.py` simulado. D-03 también fue comprobada con procesos reales en Linux. Algunas validaciones específicas, como la de Windows para D-05, siguen pendientes.
- Diagnóstico de errores (`src/esp32_debugger.py`) conectado al resultado JSON.
- Operaciones del menú Sketch implementadas: compilar, subir, exportar, listar puertos y mostrar la carpeta del proyecto. Las operaciones de carga física todavía requieren validación con una placa.
- Prueba de integración con la API de la IDE realizada el 03/12/2026: 18 de 21 pasos completados. Las fallas registradas corresponden al módulo Archivo. Esta prueba no equivale a una validación completa de la interfaz gráfica.
- Integración con la interfaz gráfica y pruebas conjuntas con los módulos Editor/Compilador y Log pendientes.
- Compatibilidad con otras placas y bibliotecas pendiente de validación.

## Estructura relevante

- `src/esp_idf_backend.py`: backend ESP-IDF. Gestiona la compilación, carga, exportación, consulta de puertos y acceso a la carpeta del proyecto.
- `src/esp32_debugger.py`: clasificación de errores de compilación, carga y ejecución.
- `src/arduino_backend.py`: backend inicial basado en Arduino CLI, conservado como referencia histórica.
- `scripts/prueba_integracion_ide.py`: script utilizado para realizar la prueba de integración con la API de la IDE.
- `examples/hello_idf/`: proyecto ESP-IDF de ejemplo.
- `tests/`: pruebas automatizadas del backend.
- `docs/`: documentación de arquitectura, alcance, contrato de integración, pruebas y depuración.
- `docs/09_arquitectura_alcance_requerimientos.md`: resumen de arquitectura, alcance y requerimientos.
- `docs/10_prueba_integracion_ide.md`: registro de la prueba de integración con la API de la IDE.
- `evidence/`: evidencias de compilación, ejecución, exportación, diagnósticos y validación.

## Requisitos

- Windows como entorno documentado de ejecución.
- Python disponible para ejecutar el backend.
- ESP-IDF instalado y accesible.
- Un proyecto ESP-IDF válido con `CMakeLists.txt` en su directorio raíz.

El backend prepara el entorno ESP-IDF automáticamente. No es necesario abrir previamente una terminal ESP-IDF configurada.

## Uso del backend

Abre PowerShell en la carpeta raíz del repositorio.

| Opción del menú Sketch | Comando |
|---|---|
| Verificar / Compilar | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --target esp32s3` |
| Subir | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --accion subir --puerto COM3` |
| Exportar binario compilado | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --accion exportar --salida "C:\salida"` |
| Mostrar carpeta del proyecto | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --accion carpeta` |
| Listar puertos | `python .\src\esp_idf_backend.py --accion puertos` |

**Opciones comunes:**

- `--target`: objetivo ESP-IDF (`esp32`, `esp32s3`, etc.). Solo se ejecuta `set-target` cuando el objetivo cambia.
- `--timeout`: tiempo máximo en segundos (1800 por defecto). Al agotarse, también se cierran los procesos hijos.
- `--baud`: velocidad de carga para la operación `subir`.
- `--json-out archivo.json`: guarda el resultado como evidencia, además de imprimirlo.

**Para probar con el ejemplo del repositorio:**

```powershell
python .\src\esp_idf_backend.py .\examples\hello_idf --target esp32s3 --json-out .\evidence\hello_idf_esp32s3.json
```

La forma anterior (`python .\src\esp_idf_backend.py "C:\ruta"`) sigue funcionando para compilar.

## Resultado JSON

El contrato conserva los campos:

`success`, `returncode`, `stdout`, `stderr`, `command`, `framework`, `project_path`, `build_path`, `artifacts_dir`, `bin_files`, `target` y `error`.

También incluye los siguientes campos, según la operación:

- `operation`: operación realizada (compilar, subir, exportar, puertos o carpeta).
- `notes`: avisos que no representan errores.
- `events`: eventos generados por el backend para su posible consumo por el módulo Log (`compile_started`, `compile_succeeded`, `compile_failed`, `upload_started`, `upload_succeeded`, `upload_failed`).
- `flash_files` y `app_bin`: información de los archivos necesarios para la grabación.
- `chip`: información del objetivo o chip asociado al proyecto.
- `diagnostics`: errores clasificados por `esp32_debugger.py` cuando la operación falla.
- `port`, `ports`, `export_dir`, `exported_files` y `opened`: información adicional según la operación.

**Cambio para Log:** `error` contiene un resumen de las últimas líneas relevantes, con un máximo de 2000 caracteres. La salida completa se conserva en `stdout` y `stderr`.

El detalle del contrato se encuentra en `docs/04_contrato_integracion.md`.

## Pruebas automatizadas

Para ejecutar las pruebas:

```bash
python -m unittest discover -s tests -v
```

Estas pruebas utilizan un `idf.py` simulado. No requieren ESP-IDF ni una placa física y no sustituyen las pruebas realizadas con ESP-IDF real, QEMU o hardware.

Los resultados deben consultarse junto con la matriz de pruebas y las evidencias correspondientes.

## Evidencias disponibles

En la carpeta `evidence/` se conservan registros de distintas etapas de validación:

- `compilacion_hello_idf_2026-11-12.json`: compilación exitosa inicial con ESP-IDF 6.1.
- `diagnostico_entorno_python_2026-11-12.json`: registro del problema inicial de selección del entorno Python.
- `compilacion_hello_idf_esp32s3_nube_2026-12-02.json`: registro de compilación para ESP32-S3.
- `captura_compilacion_esp32s3_2026-12-02.png`: evidencia visual de la compilación.
- `ejecucion_hello_idf_esp32s3_qemu_2026-12-02.log`: registro de ejecución mediante QEMU.
- `captura_ejecucion_qemu_esp32s3_2026-12-02.png`: evidencia visual de la ejecución mediante QEMU.
- `ejecucion_bin_exportado_qemu_2026-12-03.log`: registro de ejecución del binario exportado mediante QEMU.
- `captura_bin_exportado_qemu_2026-12-03.png`: evidencia visual de la exportación y ejecución del binario.
- `prueba_integracion_ide_2026-12-03.json`: resultado de la prueba de integración con la API de la IDE.
- `captura_integracion_ide_2026-12-03.png`: evidencia visual de la prueba de integración.

La carpeta también contiene otros archivos utilizados durante las pruebas. La descripción de cada evidencia y los resultados completos se documentan en `evidence/README.md`, la matriz de pruebas y la bitácora.

## Limitaciones actuales

- El backend no convierte automáticamente archivos `.ino` en proyectos ESP-IDF.
- La prueba de integración realizada corresponde a la API de la IDE; todavía falta validar el flujo completo desde la interfaz gráfica.
- Las operaciones de carga (`subir`) y su funcionamiento con una placa física requieren pruebas de hardware.
- La compatibilidad con diferentes placas y bibliotecas debe validarse individualmente.
- La integración conjunta con los módulos Editor/Compilador y Log requiere pruebas adicionales.

## Criterio de validación

Una función se considera validada cuando se ejecuta la prueba correspondiente y se conserva evidencia verificable de su resultado.

La compilación exitosa demuestra el funcionamiento del proceso de compilación del backend. La ejecución mediante QEMU permite comprobar el comportamiento del firmware en ese entorno de emulación. Ninguna de estas pruebas, por sí sola, demuestra que todo el módulo Sketch esté terminado o que funcione correctamente con una placa física.

## Registro de avance

**12 de noviembre de 2026**

Se ejecutó el backend desde PowerShell normal utilizando ESP-IDF 6.1.

El resultado registrado fue:

- `success: true`
- `returncode: 0`
- Tres artefactos BIN identificados:
  - `bootloader.bin`
  - `hello_idf.bin`
  - `partition-table.bin`

También se corrigió la selección de la variable PATH del entorno de Windows para evitar utilizar accidentalmente el Python global.

**28 de noviembre de 2026**

Se incorporaron correcciones de depuración, el diagnóstico y nuevas operaciones del backend. Estos cambios se describen en `docs/06_bitacora.md` y `docs/07_depuracion.md`.

**2 de diciembre de 2026**

Se registraron la compilación del proyecto para ESP32-S3 y su ejecución mediante QEMU.

**3 de diciembre de 2026**

Se registraron la exportación y ejecución del binario exportado mediante QEMU, así como una prueba de integración con la API de la IDE. Esta última completó 18 de 21 pasos; las fallas identificadas correspondieron al módulo Archivo.

Las pruebas desde la interfaz gráfica, la integración conjunta con otros módulos y la validación con una placa física permanecen pendientes.
