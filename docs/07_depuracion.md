# Bitácora de depuración — Módulo Sketch (ESP-IDF)

**Responsable:** Salvador García Vázquez (Presupuesto y depuración)
**Fecha de revisión:** 11/11/2026
**Alcance revisado:** `src/esp_idf_backend.py`, `src/arduino_backend.py`, `README.md`, `README_ESP.md`, `docs/01` a `docs/06`, `docs/_ESP_IDF.md` y `evidence/`.

## Método

1. Lectura completa del código y de la documentación del repositorio.
2. Comparación entre lo que afirma la documentación y lo que contiene el repositorio.
3. Corrección del backend y pruebas automatizadas de la lógica con un `idf.py` **simulado**. La revisión inicial registró 12 pruebas; posteriormente, la suite se amplió a 43 pruebas entre backend y diagnóstico (`tests/test_esp_idf_backend.py`).

> **Limitación:** la revisión se hizo sin ESP-IDF instalado. Las correcciones del código están verificadas contra un `idf.py` simulado, **no** contra una compilación real. Antes de marcarlas como validadas hay que repetir P-04 en el equipo con ESP-IDF y guardar la evidencia (ver D-08).

## Resumen

| ID | Componente | Problema | Estado |
|---|---|---|---|
| D-01 | Backend | `set-target` se ejecutaba en cada compilación | Corregido en el repositorio (probado con simulación) |
| D-02 | Backend | Los `.bin` se buscaban por extensión | Corregido en el repositorio (probado con simulación) |
| D-03 | Backend | El tiempo máximo no cerraba los procesos hijos | Corregido en el repositorio (probado en Linux; falta Windows) |
| D-04 | Backend | El campo `error` contenía el log completo | Corregido en el repositorio (probado con simulación) |
| D-05 | Backend | `idf.py` se ejecutaba directamente | En el repositorio (pendiente de probar en Windows) |
| D-06 | Backend | Posible error de codificación al imprimir el JSON | En el repositorio (preventivo, no reproducido) |
| D-07 | Backend | El objetivo (`--target`) no se validaba | Corregido en el repositorio (probado con simulación) |
| D-08 | Evidencia | La evidencia no corresponde a las pruebas declaradas | **Pendiente** |
| D-09 | Documentación | Referencias a archivos inexistentes y textos contradictorios | Corregido |
| D-10 | Documentación | `06_bitacora.md` muestra caracteres de escape | Resuelto (el archivo actual ya no tiene escapes) |
| D-11 | Repositorio | `arduino_backend.py` sigue en `src/` | **Pendiente (decisión del equipo)** |
| D-12 | Evidencia | `evidence/` no contiene un proyecto compilable | Corregido (`examples/hello_idf/`) |
| D-13 | Backend | En Linux/macOS `export.sh` se pasaba como `$0` y ESP-IDF se negaba a cargarse | Corregido el 02/12 (compilación real en Linux) |
| I-01 | Integración (Archivo) | Archivo no permite guardar `CMakeLists.txt` | **Pendiente (equipo Café)** — ver `docs/10` |
| I-02 | Integración (Archivo) | La plantilla de "Nuevo" es código Arduino y no compila con ESP-IDF | **Pendiente (equipo Café)** — ver `docs/10` |
| I-03 | Integración | `ide-esp32` tiene otra copia de `esp_idf_backend.py` | **Pendiente (acordar con el integrador)** |

## Detalle

### D-01 — `set-target` en cada compilación
- **Descripción:** si se pasaba `--target`, el backend ejecutaba siempre `idf.py set-target`.
- **Causa:** `set-target` borra la carpeta `build` y reconfigura el proyecto, así que cada compilación era completa y lenta.
- **Solución:** `objetivo_configurado()` lee `CONFIG_IDF_TARGET` de `sdkconfig`. Si ya coincide con el objetivo pedido, se omite `set-target` y se deja una nota en `notes`. Si el objetivo cambia, se ejecuta.
- **Prueba:** `test_set_target_solo_cuando_hace_falta`.

### D-02 — Identificación de artefactos
- **Descripción:** `bin_files` se obtenía con `build.rglob("*.bin")`, que puede incluir archivos que no se graban en la placa.
- **Causa:** búsqueda solo por extensión.
- **Solución:** `leer_artefactos()` usa `build/flasher_args.json`, que lista los archivos exactos y su dirección. Se agregan los campos opcionales `flash_files` (offset y ruta) y `app_bin`. Si el JSON no existe, se usa la búsqueda anterior (sin `CMakeFiles`) y se avisa en `notes`. Los nombres de campos del contrato no cambian.
- **Prueba:** `test_build_ok_artefactos`, `test_build_ok_sin_flasher_args_usa_respaldo`. Con esto P-05 queda mejor soportada y se prepara P-09 (carga).

### D-03 — Tiempo máximo y procesos hijos
- **Descripción:** al agotarse `--timeout`, `subprocess.run` terminaba solo el proceso principal.
- **Causa:** `idf.py` lanza `cmake`, `ninja` y compiladores; en Windows pueden quedar ejecutándose.
- **Solución:** `ejecutar()` usa `Popen` en un grupo de procesos y `terminar_arbol()` cierra todo el árbol (`taskkill /T /F` en Windows, `killpg` en Linux/macOS).
- **Prueba:** `test_timeout_termina_proceso_y_hijos` (se comprobó que falla con el comportamiento anterior).

### D-04 — Campo `error` demasiado largo
- **Descripción:** ante una falla, `error` contenía todo el log de compilación.
- **Causa:** se copiaba `stderr` o `stdout` completos.
- **Solución:** `resumir_error()` conserva las últimas 15 líneas relevantes (máximo 2000 caracteres). El log completo sigue en `stdout` y `stderr`. **Cambio de comportamiento:** el módulo Log debe leer `error` como resumen.
- **Prueba:** `test_fallo_no_informa_bin_antiguos`, `test_resumir_error_limita_tamano`.

### D-05 — Invocación de `idf.py`
- **Descripción:** se ejecutaba la ruta de `idf.py` directamente.
- **Causa:** en Windows, ejecutar un `.py` sin intérprete puede fallar (WinError 193) según la asociación de archivos. En el equipo del autor funcionó.
- **Solución:** `construir_comando()` ejecuta `python idf.py ...` cuando la ruta termina en `.py`. Además, si `idf.py` no está en `PATH`, se busca en `IDF_PATH/tools/`.
- **Pendiente:** confirmarlo en Windows con ESP-IDF real.

### D-06 — Codificación de la salida
- **Descripción:** imprimir un log con caracteres especiales en una consola de Windows con codificación distinta de UTF-8 puede provocar `UnicodeEncodeError`.
- **Solución:** se reconfigura `stdout` a UTF-8 al iniciar. No se reprodujo el fallo; es una medida preventiva.

### D-07 — Validación del objetivo
- **Descripción:** `--target` se pasaba a `idf.py` sin revisar.
- **Causa:** un valor que empiece con `-` se interpretaría como opción de `idf.py`.
- **Solución:** se acepta solo `^[a-z0-9][a-z0-9_-]*$` (por ejemplo `esp32`, `esp32s3`). Otro valor devuelve error sin ejecutar nada.
- **Prueba:** `test_target_invalido`.

### D-08 — La evidencia no corresponde a lo declarado
- **Descripción:** `evidence/compilacion_esp32_2026-10-22.png` muestra **Arduino CLI** (`arduino-cli_1.5.2`, `PruebaESP32.ino`), no ESP-IDF con `hello_idf`. La matriz de pruebas marca P-03 a P-07 como completadas con "Resultado JSON", pero ese JSON no está en el repositorio.
- **Causa:** la evidencia de la prueba con ESP-IDF no se guardó.
- **Acción propuesta:** en el equipo con ESP-IDF, ejecutar
  `python src\esp_idf_backend.py C:\ruta\hello_idf --target esp32 --json-out evidence\hello_idf_resultado.json`
  y agregar una captura de la terminal. Para P-06 y P-07 se puede repetir con una ruta inexistente y con una carpeta sin `CMakeLists.txt`, guardando cada resultado.
- **Estado:** pendiente; requiere ejecutarse en el equipo del responsable de Sketch.

### D-09 — Referencias rotas y textos contradictorios

- **Descripción:** se encontraron referencias a carpetas y documentos inexistentes, además de diferencias entre el estado de validación descrito en los README.
- **Solución:** se incorporó `examples/hello_idf/`, se corrigieron las referencias documentales y se actualizaron `README_ESP.md` y `docs/_ESP_IDF.md`.
- **Estado:** corregido el 28/11/2026.

### D-10 — Formato de `06_bitacora.md`

- **Descripción:** el archivo contenía caracteres de escape (`\\###`, `\\*\\*`) que provocaban que GitHub mostrara el formato Markdown como texto crudo.
- **Solución:** se corrigieron los caracteres de escape y se conservó la entrada histórica de la prueba con Arduino CLI, diferenciándola de las pruebas posteriores con ESP-IDF.
- **Estado:** resuelto.

### D-11 — `arduino_backend.py`
- **Descripción:** el objetivo del módulo es no depender de Arduino CLI, pero el archivo sigue en `src/`.
- **Acción propuesta:** el equipo decide si se elimina o se marca como obsoleto. Su función `list-ports` podría servir de referencia para P-08 (detección de puertos).

### D-12 — Estructura del proyecto de ejemplo

- **Descripción:** `evidence/main.c` y `evidence/CMakeLists.txt` estaban en una estructura que no correspondía a la esperada por ESP-IDF.
- **Solución:** se incorporó el proyecto `examples/hello_idf/` con `main/main.c` y `main/CMakeLists.txt`, incluyendo `idf_component_register`.
- **Estado:** corregido el 28/11/2026.

## Actualización 03/12/2026

- Prueba de integración con la IDE (`docs/10_prueba_integracion_ide.md`): crear, abrir, editar y guardar archivos, compilar para ESP32-S3 y exportar los `.bin` funcionan por la API de la IDE. Los hallazgos I-01 a I-03 corresponden a otros módulos o al integrador.
- D-13: hallado al compilar con ESP-IDF real en Linux el 02/12 y corregido el mismo día.

## Actualización 03/12/2026

Se realizó una prueba de integración entre los módulos Archivo, Editor y Sketch utilizando el backend real de la IDE `Monchito5/ide-esp32`, rama `develop`, commit `0e99b3f`.

La prueba se ejecutó mediante llamadas HTTP a la API de la IDE, reproduciendo las operaciones utilizadas por las interfaces de Archivo y Sketch. Se completaron correctamente 18 de los 21 pasos registrados.

**Resultados principales:**

- **Archivo y Editor:** se comprobó la creación, apertura y edición de archivos, así como la conservación de los cambios guardados en `main.c`.
- **Compilación:** se compiló un proyecto ESP-IDF para ESP32-S3 mediante la API de Sketch.
- **Exportación:** se descargaron los tres archivos `.bin` generados (`bootloader.bin`, `hello_idf.bin` y `partition-table.bin`).
- **Ejecución en emulador:** los binarios exportados se combinaron en una imagen y se ejecutaron en QEMU para ESP32-S3. Se verificó la salida correspondiente al código editado desde el Editor.

**Problemas identificados:**

- **I-01 — Módulo Archivo:** no permite guardar archivos `CMakeLists.txt`, debido a las extensiones permitidas en su configuración. Esto impide guardar directamente los archivos de configuración de un proyecto ESP-IDF.
- **I-02 — Módulo Archivo:** la plantilla de "Nuevo" genera código Arduino (`setup()`, `loop()` y `Serial`), incompatible con el flujo de compilación ESP-IDF.
- **I-03 — Integración:** el repositorio `ide-esp32` contiene otra copia de `esp_idf_backend.py`, por lo que las correcciones realizadas en un repositorio no se reflejan automáticamente en el otro.

Los hallazgos I-01 e I-02 corresponden al módulo Archivo y quedan pendientes de corrección por el equipo responsable. I-03 requiere un acuerdo con el integrador sobre el mantenimiento de una única versión del backend.

**Alcance de la validación:** la prueba se ejecutó en Linux en la nube, con ESP-IDF v6.1 y objetivo ESP32-S3. No se utilizó la interfaz gráfica de Flutter, por lo que se validaron las operaciones mediante API, pero no los clics ni el comportamiento visual. Quedan pendientes la repetición de la prueba en Windows desde la interfaz gráfica y la validación de la carga de firmware con una placa física (P-09).

La evidencia y el procedimiento para repetir la prueba se encuentran documentados en `docs/10_prueba_integracion_ide.md`.
## Cómo ejecutar las pruebas del backend

```
python -m unittest discover -s tests -v
```

Son 43 pruebas (backend y diagnóstico) que usan un `idf.py` simulado. **No sustituyen** P-04 (compilación real).
