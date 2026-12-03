# Modulo Sketch ESP32 - Backend ESP-IDF

## Descripcion

Este repositorio contiene los avances del modulo Sketch para un IDE orientado a placas ESP32.

El objetivo es proporcionar un backend capaz de preparar el entorno ESP-IDF, compilar proyectos, identificar los artefactos generados y entregar resultados en formato JSON para su utilizacion por otros modulos del IDE.

El backend no depende de Arduino IDE ni de Arduino CLI.

## Estado actual

- Entorno ESP-IDF 6.1 verificado.
- Preparacion automatica del entorno desde PowerShell.
- Seleccion del entorno Python correspondiente a ESP-IDF.
- Proyecto de ejemplo `hello_idf` compilado correctamente (12/11/2026).
- Identificacion de los tres archivos BIN principales comprobada.
- Correcciones D-01 a D-07 de `docs/07_depuracion.md` incorporadas al backend y cubiertas por pruebas con `idf.py` simulado.
- Diagnostico de errores (`src/esp32_debugger.py`) conectado al resultado JSON.
- Operaciones del menu Sketch agregadas: subir, exportar, listar puertos y mostrar carpeta. **Implementadas, pendientes de validar con ESP-IDF real y con una placa fisica.**
- Integracion con la IDE probada por su API el 03/12/2026: crear, abrir, editar y guardar archivos, compilar para ESP32-S3 y exportar `.bin` (18 de 21 pasos; las fallas son del modulo Archivo). Falta repetirla con la interfaz grafica.
- Comunicacion con Editor/Compilador y Log pendiente de pruebas conjuntas.
- Compatibilidad con otras placas y bibliotecas pendiente de validacion.

## Estructura relevante

- `src/esp_idf_backend.py`: backend ESP-IDF (compilar, subir, exportar, puertos y carpeta).
- `src/esp32_debugger.py`: clasificacion de errores de compilacion, carga y ejecucion.
- `src/arduino_backend.py`: backend inicial con Arduino CLI, conservado solo como referencia (ver D-11).
- `examples/hello_idf/`: proyecto ESP-IDF de ejemplo con la estructura que espera ESP-IDF.
- `tests/`: pruebas automatizadas con `idf.py` simulado.
- `docs/`: documentacion, arquitectura, contrato de integracion y pruebas. Resumen general en `docs/09_arquitectura_alcance_requerimientos.md`; prueba con la IDE en `docs/10_prueba_integracion_ide.md`.
- `scripts/prueba_integracion_ide.py`: prueba de punta a punta contra la API de la IDE (`ide-esp32`).
- `evidence/`: evidencias de compilacion, diagnosticos y registros de validacion.

## Requisitos

- Windows (tambien funciona en Linux/macOS con `export.sh`).
- Python disponible para ejecutar el backend.
- ESP-IDF instalado y accesible.
- Un proyecto ESP-IDF valido con `CMakeLists.txt` en su directorio raiz.

El backend prepara el entorno ESP-IDF automaticamente. No es necesario abrir previamente una terminal ESP-IDF configurada.

## Uso del backend

Abre PowerShell en la carpeta raiz del repositorio.

| Opcion del menu Sketch | Comando |
|---|---|
| Verificar / Compilar | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --target esp32s3` |
| Subir | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --accion subir --puerto COM3` |
| Exportar binario compilado | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --accion exportar --salida "C:\salida"` |
| Mostrar carpeta del sketch | `python .\src\esp_idf_backend.py "C:\ruta\al\proyecto" --accion carpeta` |
| Listar puertos | `python .\src\esp_idf_backend.py --accion puertos` |

Opciones comunes:

- `--target`: objetivo ESP-IDF (`esp32`, `esp32s3`, ...). Solo se ejecuta `set-target` cuando el objetivo cambia.
- `--timeout`: tiempo maximo en segundos (1800 por defecto). Al agotarse se cierran tambien los procesos hijos.
- `--baud`: velocidad de carga para `subir`.
- `--json-out archivo.json`: guarda el resultado como evidencia, ademas de imprimirlo.

Para probar con el ejemplo del repositorio:

```powershell
python .\src\esp_idf_backend.py .\examples\hello_idf --target esp32s3 --json-out .\evidence\hello_idf_esp32s3.json
```

La forma anterior (`python .\src\esp_idf_backend.py "C:\ruta"`) sigue funcionando y compila.

## Resultado JSON

Los campos del contrato se conservan: `success`, `returncode`, `stdout`, `stderr`, `command`, `framework`, `project_path`, `build_path`, `artifacts_dir`, `bin_files`, `target` y `error`.

Campos nuevos:

- `operation`: `compilar`, `subir`, `exportar`, `puertos` o `carpeta`.
- `notes`: avisos que no son errores (por ejemplo, que se omitio `set-target`).
- `events`: eventos para Log (`compile_started`, `compile_succeeded`, `compile_failed`, `upload_started`, `upload_succeeded`, `upload_failed`).
- `flash_files`, `app_bin`, `chip`: archivos a grabar con su direccion, leidos de `build/flasher_args.json`.
- `diagnostics`: errores clasificados por `esp32_debugger.py` cuando la operacion falla.
- `port`, `ports`, `export_dir`, `exported_files`, `opened`: segun la operacion.

**Cambio para Log:** `error` ahora es un resumen (ultimas 15 lineas relevantes, maximo 2000 caracteres). El log completo sigue en `stdout` y `stderr`.

El detalle esta en `docs/04_contrato_integracion.md`.

## Pruebas automatizadas

```powershell
python -m unittest discover -s tests -v
```

Usan un `idf.py` simulado: no necesitan ESP-IDF ni una placa y **no sustituyen** las pruebas reales de la matriz (P-04, P-08, P-09).

## Evidencias disponibles

En la carpeta `evidence/` se conservan:

- `compilacion_hello_idf_2026-11-12.json`: resultado de una compilacion exitosa con ESP-IDF 6.1.
- `diagnostico_entorno_python_2026-11-12.json`: registro del problema inicial de seleccion del entorno Python.
- `README.md`: descripcion de las evidencias y pruebas realizadas.

La matriz de pruebas y la bitacora de desarrollo se encuentran en `docs/`.

## Limitaciones actuales

- El backend no convierte automaticamente archivos `.ino` en proyectos ESP-IDF.
- La integracion con el editor y la interfaz Sketch aun debe definirse y probarse.
- Las operaciones `subir` y `puertos` no se han probado con una placa real.
- La compatibilidad con diferentes placas y bibliotecas debe validarse individualmente.
- La integracion con los modulos Compilador y Log requiere pruebas conjuntas.

## Criterio de validacion

Una funcion se considera validada solamente despues de ejecutar la prueba correspondiente y conservar evidencia verificable.

La compilacion exitosa del proyecto `hello_idf` demuestra el funcionamiento del proceso de compilacion del backend, pero no significa que todo el modulo Sketch este terminado.

## Registro de avance

El 12 de noviembre de 2026 se ejecuto el backend desde PowerShell normal utilizando ESP-IDF 6.1.

Resultado registrado:

- `success: true`
- `returncode: 0`
- Tres artefactos BIN identificados:
  - `bootloader.bin`
  - `hello_idf.bin`
  - `partition-table.bin`

Tambien se corrigio la seleccion de la variable PATH del entorno de Windows para evitar utilizar accidentalmente el Python global.

El 28 de noviembre de 2026 se incorporaron las correcciones de depuracion, el diagnostico y las nuevas operaciones (ver `docs/06_bitacora.md`). Hay que repetir P-04 con ESP-IDF real para validarlas.

Las pruebas de integracion y de hardware permanecen pendientes.
