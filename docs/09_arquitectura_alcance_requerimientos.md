# Módulo Sketch – Arquitectura, alcance y requerimientos

Equipo Verde · IDE ESP32-S3 · 03/12/2026

## 1. Rol y nivel de abstracción

El módulo Sketch se diseñó desde la perspectiva de un **backend de integración**: convierte cada opción del menú Sketch del IDE en operaciones de ESP-IDF y devuelve siempre un resultado JSON con la misma estructura. No contiene interfaz gráfica; la interfaz la ponen los equipos Editor/Compilador y Log.

**Nivel de abstracción.** Quien usa el módulo pide una operación con nombre (compilar, subir, exportar, listar puertos, abrir carpeta) y recibe un resultado. No necesita saber cómo se activa ESP-IDF, qué Python usa, qué comandos de `idf.py` se ejecutan ni dónde quedan los binarios: el módulo lo resuelve y lo informa en el JSON.

**Arquitectura.** El módulo se organiza en cuatro capas; cada una solo habla con la de al lado.

| Capa | Componentes | Responsable | Estado |
| --- | --- | --- | --- |
| 1. Interfaz del IDE | Editor/Compilador pide la operación; Log muestra el resultado | Equipos Morado y Azul | Conexión real pendiente (P-11) |
| 2. Contrato | Línea de comandos con resultado JSON (`docs/04_contrato_integracion.md`); API REST `/api/v1/sketch` en `ide-esp32` | Equipo Verde e integrador | CLI probada; API probada por HTTP el 03/12 (`docs/10`) |
| 3. Backend Sketch | `esp_idf_backend.py` valida, ejecuta y arma el JSON; `esp32_debugger.py` clasifica errores | Equipo Verde | Probado |
| 4. ESP-IDF 6.1 | `idf.py`, CMake, Ninja, compilador Xtensa, `esptool` → `.bin` para ESP32-S3 | Espressif | Probado |

La interfaz pide una operación por el contrato, el backend la valida y la ejecuta con ESP-IDF, y el resultado JSON sube por el mismo camino.

**Principios de desarrollo.**

- Validar antes de ejecutar: ruta, `CMakeLists.txt`, objetivo, puerto y tiempo máximo se revisan antes de llamar a ESP-IDF.
- Contrato estable: los campos del JSON no cambian de nombre; los nuevos se agregan sin romper a quien ya los usa.
- Separar el backend de la interfaz y cada operación de las demás (compilar, exportar y subir se prueban por separado).
- Sin Arduino IDE ni Arduino CLI en el flujo de compilación.
- Fallar con información: un error resumido, el log completo y un diagnóstico con sugerencia.
- Nunca declarar éxito si el proceso falló, ni informar `.bin` antiguos de una compilación fallida.

**Nivel de calidad buscado.** Ningún requisito se marca como cumplido sin evidencia verificable guardada en `evidence/`. Cada validación y cada corrección tiene una prueba automatizada (43 en total), los errores encontrados se registran con número (`docs/07_depuracion.md`) y la documentación vive en el repositorio junto al código.

## 2. Contexto del negocio y alcance del sistema

**Objetivo.** El módulo Sketch permite compilar, grabar y exportar programas para ESP32-S3 desde la IDE, usando ESP-IDF como sistema de compilación y sin depender de Arduino IDE ni de Arduino CLI.

**Problema que resuelve.** Compilar con ESP-IDF exige abrir su terminal, activar su entorno de Python y escribir comandos de `idf.py` a mano; un error de configuración hace que se use el Python equivocado o que la compilación falle sin un mensaje claro. El módulo hace esos pasos por el usuario y le devuelve el resultado, los binarios y, si algo falla, qué pasó y cómo corregirlo.

**Quiénes lo usan.**

- El programador que escribe su programa en la IDE y usa las opciones del menú Sketch.
- Los módulos Editor/Compilador, Log y Herramientas, que consumen el resultado JSON.
- [Pendiente: confirmar con la entrevista al cliente el perfil de usuario final.]

**Funciones principales, tomando como referencia el menú Sketch de un IDE estándar:**

| Opción del menú | Qué hace | Estado |
| --- | --- | --- |
| Verificar / Compilar | Configura el chip si cambió y compila con `idf.py build` | Probado (Windows, esp32; Linux, esp32s3; API de la IDE) |
| Subir | Graba el programa en la placa por el puerto indicado | Implementado, sin probar en placa |
| Exportar binario | Copia los `.bin` y sus direcciones a una carpeta de salida | Probado en Linux y por la API de la IDE |
| Mostrar carpeta del sketch | Abre la carpeta del proyecto en el explorador | Implementado, probado en simulación |
| Listar puertos | Muestra los puertos serie disponibles | Implementado, sin probar en placa |
| Diagnóstico | Clasifica el error y sugiere una solución | Implementado, probado en simulación |

**Fuera del alcance.**

- Convertir archivos `.ino` en proyectos ESP-IDF: ESP-IDF solo compila proyectos CMake. Cómo se organiza el código del usuario se define con Editor/Compilador.
- La interfaz gráfica, el editor de código y la ventana de log: son de otros equipos.
- Garantizar compatibilidad con todas las placas y chips ESP32: cada objetivo se valida por separado.
- El monitor serie y la configuración avanzada (`menuconfig`): corresponden a Herramientas.

**Pendiente dentro del alcance:** incluir bibliotecas (P-10), añadir archivos al proyecto y la integración con los demás módulos desde la interfaz gráfica (P-11).

## 3. Restricciones tecnológicas y entorno

El módulo está escrito en Python, compila con ESP-IDF 6.1 y se desarrolló en Windows; la única restricción dura es no usar Arduino IDE ni Arduino CLI.

| Capa | Tecnología | Versión / detalle | Para qué |
| --- | --- | --- | --- |
| Lenguaje del backend | Python | 3.14.0 en Windows; 3.13 en la prueba en Linux | `esp_idf_backend.py` y `esp32_debugger.py` |
| Framework de compilación | ESP-IDF | v6.1 | Configurar el chip, compilar y grabar |
| Herramientas de compilación | `idf.py`, CMake, Ninja | Las que instala ESP-IDF 6.1 | Ejecutar la compilación |
| Compilador | Xtensa GCC (`xtensa-esp32s3-elf-gcc`) | esp-15.2.0 | Generar el código para ESP32-S3 |
| Grabación e imágenes | esptool | 5.7.0 | Crear la imagen, combinar binarios y grabar la placa |
| Lenguaje del programa de ejemplo | C | `examples/hello_idf` | Proyecto de prueba |
| Pruebas automatizadas | unittest (biblioteca estándar de Python) | 43 pruebas | Validar el backend sin ESP-IDF ni placa |
| Emulación | QEMU de Espressif | 9.2.2, máquina `esp32s3` | Ejecutar el firmware sin placa |
| API en el IDE principal | FastAPI | 0.139.2, repositorio `ide-esp32` | Exponer el módulo como `/api/v1/sketch` |
| Comunicación entre módulos | JSON sobre HTTP o línea de comandos | `docs/04_contrato_integracion.md` | Resultado de cada operación |
| Sistema operativo | Windows con PowerShell | Entorno principal | Desarrollo y pruebas reales |
| Control de versiones | Git y GitHub | `leonardovillanueva1280-hash/Modulo-Sketch-ESP32` | Código, documentación y evidencia |

**Restricciones.**

- Sin Arduino IDE ni Arduino CLI en el flujo de compilación. `src/arduino_backend.py` quedó solo como referencia.
- ESP-IDF debe estar instalado. El backend lo busca en la variable `IDF_PATH` o en `C:\espp\v6.1\esp-idf` y lo activa solo, sin abrir su terminal.
- El proyecto debe ser un proyecto ESP-IDF con `CMakeLists.txt` en su raíz.
- La salida del backend es UTF-8 para evitar errores de codificación en la consola de Windows.
- Para trabajar con la placa hacen falta un cable USB de datos y el driver USB-serial del modelo. [Pendiente: confirmar el modelo exacto de la placa.]

## 4. Requerimientos funcionales y reglas de negocio

El módulo ofrece cinco operaciones; todas reciben sus datos por línea de comandos (o por la API de la IDE) y devuelven el mismo JSON con `success`, `error` y los datos propios de la operación.

| Operación | Entradas | Salida principal | Requisitos que cubre |
| --- | --- | --- | --- |
| Compilar (predeterminada) | Ruta del proyecto, `--target` opcional, `--timeout` | `bin_files`, `flash_files` con dirección, `app_bin`, `chip` | RF-01 a RF-08 |
| Subir | Ruta, `--puerto`, `--baud` y `--target` opcionales | Resultado de la grabación, `port` | RF-11, RF-12 |
| Exportar | Ruta, `--salida` (por defecto `export/` en el proyecto) | `exported_files` y `flash_files.json` | RF-09, RF-12 |
| Listar puertos | `--timeout` | `ports`: dispositivo, descripción y VID/PID | RF-10 |
| Mostrar carpeta | Ruta | `opened` | Menú Sketch |

Todas las operaciones aceptan `--json-out archivo.json` para guardar el resultado como evidencia (RF-13).

**Reglas de negocio y validaciones.** Se revisan antes de ejecutar ESP-IDF; si una falla, el módulo responde `success: false` con el motivo y no ejecuta nada.

| Regla | Comportamiento esperado |
| --- | --- |
| La carpeta del proyecto debe existir | Error “No existe la carpeta del proyecto” |
| El proyecto debe tener `CMakeLists.txt` en la raíz | Error “Falta CMakeLists.txt en la raíz del proyecto” |
| El tiempo máximo debe ser mayor que cero | Error, sin ejecutar ESP-IDF |
| El objetivo debe ser un nombre válido (`esp32`, `esp32s3`…); no puede empezar con “-” | Error “Objetivo no válido” |
| `set-target` solo se ejecuta si el objetivo cambia | Si `sdkconfig` ya tiene ese chip, se omite y se avisa en `notes` (cambiarlo borra la carpeta `build`) |
| Subir exige un puerto válido (`COM3`, `/dev/ttyUSB0`) | Error si falta o tiene caracteres no permitidos |
| La velocidad de carga debe ser mayor que cero | Error, sin ejecutar ESP-IDF |
| Exportar exige una compilación previa | Error “No hay binarios para exportar. Compila el proyecto primero.” |
| La carpeta de exportación no puede estar dentro de `build` | Error |
| Una compilación fallida nunca informa `.bin` | `bin_files` vacío aunque existan binarios antiguos |
| El éxito depende solo del código de salida del proceso | `success: true` únicamente con código 0 |

**Comportamiento ante situaciones.**

- **ESP-IDF no instalado o sin activar:** error que pide revisar la instalación o la variable `IDF_PATH`.
- **Error de compilación:** `error` con las últimas líneas relevantes, el log completo en `stdout` y `stderr`, y `diagnostics` con la categoría (biblioteca faltante, símbolo no declarado, memoria insuficiente…) y una sugerencia.
- **Tiempo agotado:** se cierra el proceso y todos sus subprocesos, y se informa el límite excedido.
- **Falla de conexión al subir:** diagnóstico con los pasos a revisar (botón BOOT, cable de datos, puerto, driver).
- **Sin `flasher_args.json`:** los `.bin` se buscan por extensión y se avisa en `notes` que no traen dirección de carga.

## 5. Requerimientos no funcionales

El módulo prioriza la confiabilidad: no dice “éxito” sin un código de salida 0, nunca deja procesos colgados y siempre responde con la misma estructura JSON. Los valores medidos son del ejemplo `hello_idf`.

| Atributo | Criterio | Cómo se cumple | Medición o evidencia |
| --- | --- | --- | --- |
| Rendimiento | Una recompilación sin cambios no repite trabajo | `set-target` solo si el chip cambia | Primera compilación ESP32-S3: unos 70 s, 1079 pasos. Recompilación: 3 s (Linux, 02/12/2026) |
| Rendimiento | El programa cabe con margen en su partición | ESP-IDF revisa el tamaño al compilar | 166 KB, 84% libre en ESP32-S3; 86% libre en esp32 (Windows, 12/11/2026) |
| Estabilidad | Ninguna operación se queda colgada | Tiempo máximo configurable (1800 s por defecto); al agotarse se cierran el proceso y sus subprocesos | Probado con procesos reales en Linux; en Windows usa `taskkill /T /F`, falta probarlo |
| Confiabilidad | No informar éxito ni binarios de una compilación fallida | Éxito solo con código 0; `bin_files` vacío al fallar | Prueba automatizada |
| Confiabilidad | Identificar exactamente qué se graba y dónde | Lee `build/flasher_args.json` | 3 binarios con dirección: 0x0, 0x8000 y 0x10000 en ESP32-S3 |
| Manejo de errores | Mensaje corto y legible, sin perder el detalle | `error` = últimas 15 líneas relevantes, máximo 2000 caracteres; log completo en `stdout`/`stderr` | Prueba automatizada |
| Manejo de errores | Orientar al usuario para corregir | `diagnostics` con 11 tipos de error y una sugerencia por cada uno | Probado con salidas de ejemplo; falta una compilación real con error (P-14) |
| Compatibilidad | Funcionar en el entorno del equipo | Activa ESP-IDF con `export.bat` (Windows) o `export.sh` (Linux/macOS); salida UTF-8 | Windows con ESP-IDF 6.1 y Linux con ESP-IDF 6.1 |
| Compatibilidad | Chips ESP32 | Objetivo configurable | Probados `esp32` (Windows) y `esp32s3` (Linux y emulador). Otros chips sin validar |
| Compatibilidad con otros módulos | El contrato no se rompe | Los campos originales del JSON no cambian; los nuevos se agregan | La forma anterior del comando sigue funcionando (prueba automatizada) |
| Seguridad básica | Una entrada no puede convertirse en otra opción de `idf.py` | Validación de objetivo y puerto | Prueba automatizada |
| Mantenibilidad | Cada cambio queda probado y documentado | 43 pruebas automatizadas; registro de depuración; bitácora | `python -m unittest discover -s tests -v`: 43 correctas |

**Lo que estos datos no demuestran:** la carga en una placa física, el comportamiento con bibliotecas y la integración desde la interfaz gráfica. La ejecución en el emulador ESP32-S3 confirma que el programa arranca y corre, pero no sustituye la prueba en placa (P-09).

## 6. Especificación de contratos de API

Sketch se comunica de dos formas: por línea de comandos, con este repositorio, y por la API REST del módulo Sketch dentro de `ide-esp32`. Las dos devuelven JSON y el contrato completo está en `docs/04_contrato_integracion.md`.

**Línea de comandos (backend del repositorio).**

```
python src/esp_idf_backend.py RUTA [--accion compilar|subir|exportar|puertos|carpeta]
       [--target esp32s3] [--timeout 1800] [--puerto COM3] [--baud 460800]
       [--salida CARPETA] [--json-out archivo.json]
```

Código de salida del proceso: 0 si `success` es `true`, 1 en cualquier otro caso. El JSON se imprime en UTF-8.

**API REST en la IDE (`ide-esp32`, rama `develop`, prefijo `/api/v1/sketch`).** Probada por HTTP el 03/12/2026 (`docs/10_prueba_integracion_ide.md`).

| Método | Ruta | Entrada | Respuesta |
| --- | --- | --- | --- |
| POST | `/compilar` | `project_path`, `timeout`, `target` opcional | HTTP 202 con `task_id`; la compilación corre en segundo plano |
| GET | `/tareas/{task_id}` | — | Estado `pending`, `running`, `completed` o `failed`, y el resultado |
| GET | `/tareas/{task_id}/binarios/{nombre}` | — | Descarga del `.bin`; 404 si no pertenece a la tarea, 409 si la compilación no terminó bien |
| POST | `/compilar-codigo` | `codigo`, `nombre_proyecto`, `nombre_archivo`, `target` | Arma el proyecto ESP-IDF, compila y devuelve los binarios con su dirección y URL de descarga |
| GET | `/archivos` | `project_path` | Lista de archivos del proyecto (sin `build`, `.git`) |
| GET | `/estado` | — | Resumen del módulo y número de tareas por estado |

Subir, puertos y carpeta todavía no tienen ruta en la API. [Pendiente: acordar con el integrador si se agregan.]

**Campos del resultado JSON (línea de comandos).**

| Campo | Tipo | Cuándo aparece | Significado |
| --- | --- | --- | --- |
| `success` | booleano | Siempre | `true` solo si el proceso terminó con código 0 |
| `returncode` | entero o null | Siempre | Código de salida de ESP-IDF; null si no se llegó a ejecutar |
| `stdout`, `stderr` | texto | Siempre | Salida completa del proceso |
| `command` | lista | Siempre | Comandos ejecutados |
| `framework` | texto | Siempre | Siempre “ESP-IDF” |
| `project_path`, `build_path`, `artifacts_dir` | texto o null | Siempre | Rutas del proyecto y de `build` |
| `bin_files` | lista | Siempre | `.bin` generados; vacía si falló |
| `target` | texto o null | Siempre | Objetivo pedido |
| `operation` | texto | Siempre | `compilar`, `subir`, `exportar`, `puertos` o `carpeta` |
| `notes` | lista | Siempre | Avisos que no son errores |
| `events` | lista | Siempre | Eventos producidos, en orden |
| `error` | texto | Solo si falló | Resumen: últimas 15 líneas relevantes, máximo 2000 caracteres |
| `diagnostics` | objeto | Si falló una operación de ESP-IDF | `classified_errors` con `category`, `file`, `line` y `suggestion` |
| `flash_files`, `app_bin`, `chip` | lista, texto, texto | Compilar y subir con éxito | Binarios con su dirección de carga |
| `port` / `ports` | texto / lista | Subir / puertos | Puerto usado / puertos encontrados |
| `export_dir`, `exported_files` | texto, lista | Exportar | Carpeta y archivos copiados |

**Eventos para Log:** `compile_started`, `compile_succeeded`, `compile_failed`, `upload_started`, `upload_succeeded` y `upload_failed`. Hoy viajan en el campo `events` del resultado; todavía no existe un canal de eventos compartido entre módulos.

**Categorías de error del diagnóstico:** `LIBRERIA_FALTANTE`, `COMPONENTE_NO_RESUELTO`, `SINTAXIS_DECLARACION`, `ERROR_COMPILACION`, `CONFIGURACION_PLACA`, `DESBORDAMIENTO_MEMORIA`, `PARTICION_INSUFICIENTE`, `PUERTO_NO_DISPONIBLE`, `CONEXION_PUERTO`, `ALIMENTACION_VOLTAJE` y `PANICO_RUNTIME`.

**Acuerdos pendientes con el integrador y los otros equipos.**

- [ ] Cómo recibe Sketch la ruta del proyecto desde Editor y Archivo (equipos Morado y Café).
- [ ] Cómo llega el objetivo elegido desde el IDE principal.
- [ ] Qué versión del backend usa la IDE: la de este repositorio o la copia en `ide-esp32/modules/sketch`.
- [ ] Cómo recibe Log el resultado y los eventos (equipo Azul). Aviso: `error` ahora es un resumen y el log completo va en `stdout` y `stderr`.
- [ ] Si la lista de puertos la da Sketch o Herramientas (equipo Gris).
- [ ] Cómo se integra la carga del firmware con Herramientas, que ya tiene `/platformio/flashear`.
- [ ] Que Archivo permita guardar `CMakeLists.txt` y use una plantilla con `app_main()` (ver `docs/10`).
- [ ] Validar el contrato con los responsables de cada módulo (prueba conjunta P-11).
