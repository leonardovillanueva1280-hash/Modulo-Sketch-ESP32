"""Prueba de integracion con la IDE: las mismas llamadas HTTP que hace la interfaz de Sketch.

Uso (con el backend de ide-esp32 corriendo en el puerto 8765):
    python scripts/prueba_integracion_ide.py [salida.json]
Variables opcionales: IDE_API (URL base de la API) y SKETCH_E2E_DIR (carpeta de trabajo).

Flujo: Archivo (nuevo, guardar, abrir, editar, guardar) -> Sketch (explorar,
compilar carpeta, consultar tarea, descargar .bin) y Sketch (compilar codigo
del editor). Escribe un registro legible y un JSON con todos los resultados.
"""
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


import os
import sys

REPO = Path(__file__).resolve().parents[1]
API = os.environ.get("IDE_API", "http://127.0.0.1:8765/api/v1")
BASE = Path(os.environ.get("SKETCH_E2E_DIR", REPO / "e2e_sketchbook")).resolve()
SALIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "evidence" / "prueba_integracion_ide.json"
PROYECTO = BASE / "prueba_idf"
EXPORT = BASE / "export_bin"
REGISTRO = []
RESULTADOS = {}


def log(paso, ok, detalle):
    REGISTRO.append({"paso": paso, "ok": ok, "detalle": detalle})
    print(("OK  " if ok else "FALLA ") + paso + " :: " + detalle)


def pedir(metodo, ruta, datos=None, crudo=False):
    url = API + ruta
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    req = urllib.request.Request(url, data=cuerpo, method=metodo,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            contenido = r.read()
            return r.status, (contenido if crudo else json.loads(contenido))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


CMAKE_RAIZ = (
    "cmake_minimum_required(VERSION 3.16)\n"
    "include($ENV{IDF_PATH}/tools/cmake/project.cmake)\n"
    "project(prueba_idf)\n"
)
CMAKE_MAIN = 'idf_component_register(SRCS "main.c"\n                       INCLUDE_DIRS ".")\n'
CODIGO_V1 = (
    '#include <stdio.h>\n#include "freertos/FreeRTOS.h"\n#include "freertos/task.h"\n'
    '#include "esp_log.h"\n\nstatic const char *TAG = "SKETCH_IDE";\n\n'
    "void app_main(void)\n{\n    while (1) {\n"
    '        ESP_LOGI(TAG, "Version 1");\n'
    "        vTaskDelay(pdMS_TO_TICKS(1000));\n    }\n}\n"
)
CODIGO_V2 = CODIGO_V1.replace('"Version 1"', '"Editado desde el IDE: hola ESP32-S3"').replace(
    "pdMS_TO_TICKS(1000)", "pdMS_TO_TICKS(500)")

# 1. Crear (Archivo > Nuevo)
s, d = pedir("POST", "/archivo/nuevo")
plantilla = d.get("content", "")
log("Archivo > Nuevo", s == 200 and d.get("success"),
    f"plantilla de {len(plantilla.splitlines())} lineas; contiene setup/loop: {'void setup' in plantilla}")
RESULTADOS["nuevo"] = d

# 2. Guardar el sketch nuevo (Archivo > Guardar, crea carpeta de proyecto)
ino = BASE / "prueba_sketch" / "prueba_sketch.ino"
s, d = pedir("POST", "/archivo/guardar",
             {"filepath": str(ino), "content": plantilla, "create_project_folder": True})
log("Archivo > Guardar (sketch nuevo)", d.get("success") and ino.is_file(), d.get("result", ""))

# 3. Abrir lo guardado (Archivo > Abrir)
s, d = pedir("POST", "/archivo/abrir", {"filepath": str(ino)})
log("Archivo > Abrir", d.get("success") and d.get("content") == plantilla,
    f"contenido identico al guardado: {d.get('content') == plantilla}")

# 4a. Intentar crear los CMakeLists.txt de un proyecto ESP-IDF desde Archivo > Guardar
for ruta, contenido in [(PROYECTO / "CMakeLists.txt", CMAKE_RAIZ),
                        (PROYECTO / "main" / "CMakeLists.txt", CMAKE_MAIN)]:
    s, d = pedir("POST", "/archivo/guardar", {"filepath": str(ruta), "content": contenido})
    log(f"Archivo > Guardar {ruta.relative_to(BASE)}", d.get("success") and ruta.is_file(),
        d.get("result", "") + " " + " ".join(d.get("errors") or []))

# 4b. Proyecto ESP-IDF existente (como el ejemplo hello_idf del modulo), abierto desde la IDE
import shutil
shutil.copytree(REPO / "examples" / "hello_idf", PROYECTO, dirs_exist_ok=True)
s, d = pedir("POST", "/archivo/guardar", {"filepath": str(PROYECTO / "main" / "main.c"), "content": CODIGO_V1})
log("Archivo > Guardar main.c en el proyecto existente", d.get("success"), d.get("result", ""))

# 5. Explorar el proyecto desde Sketch (boton Explorar)
s, d = pedir("GET", "/sketch/archivos?" + urllib.parse.urlencode({"project_path": str(PROYECTO)}))
nombres = [i["path"] for i in d.get("items", [])]
log("Sketch > Explorar archivos", s == 200 and "main/main.c" in nombres, ", ".join(nombres))

# 6. Abrir main.c en el editor, editarlo y guardar
main_c = PROYECTO / "main" / "main.c"
s, d = pedir("POST", "/archivo/abrir", {"filepath": str(main_c)})
log("Sketch > Abrir main.c en el Editor", d.get("success") and "Version 1" in d.get("content", ""),
    "contenido original con 'Version 1'")
s, d = pedir("POST", "/archivo/guardar", {"filepath": str(main_c), "content": CODIGO_V2})
log("Editor > Guardar cambios", d.get("success"), d.get("result", ""))
s, d = pedir("POST", "/archivo/abrir", {"filepath": str(main_c)})
log("Archivo > Abrir de nuevo (verificar edicion)",
    d.get("success") and "Editado desde el IDE" in d.get("content", ""),
    "el archivo conserva el texto editado")

# 7. Compilar carpeta ESP-IDF desde Sketch y seguir la tarea
t0 = time.time()
s, d = pedir("POST", "/sketch/compilar", {"project_path": str(PROYECTO), "target": "esp32s3", "timeout": 1800})
task = d.get("task_id")
log("Sketch > Compilar carpeta ESP-IDF", s == 202 and bool(task), f"HTTP {s}, task_id {task}, estado {d.get('status')}")
estados = []
while True:
    s, t = pedir("GET", f"/sketch/tareas/{task}")
    if not estados or estados[-1] != t["status"]:
        estados.append(t["status"])
    if t["status"] in ("completed", "failed"):
        break
    time.sleep(2)
res = t.get("result") or {}
RESULTADOS["tarea"] = {k: v for k, v in t.items() if k != "result"}
RESULTADOS["resultado"] = {k: v for k, v in res.items() if k not in ("stdout", "stderr")}
RESULTADOS["stdout_cola"] = (res.get("stdout") or "")[-2500:]
log("Sketch > Consultar tarea", t["status"] == "completed" and res.get("success"),
    f"estados: {' -> '.join(estados)}; success {res.get('success')}; {round(time.time() - t0)} s; "
    f"{len(res.get('bin_files') or [])} binarios")

# 8. Exportar / descargar cada .bin desde Sketch
EXPORT.mkdir(parents=True, exist_ok=True)
exportados = []
for ruta in res.get("bin_files") or []:
    nombre = Path(ruta).name
    s, datos = pedir("GET", f"/sketch/tareas/{task}/binarios/{urllib.parse.quote(nombre)}", crudo=True)
    destino = EXPORT / nombre
    if s == 200:
        destino.write_bytes(datos)
    igual = s == 200 and hashlib.sha256(datos).hexdigest() == hashlib.sha256(Path(ruta).read_bytes()).hexdigest()
    exportados.append({"archivo": nombre, "bytes": len(datos) if s == 200 else 0, "identico": igual})
    log(f"Sketch > Descargar {nombre}", igual, f"HTTP {s}, {len(datos) if s == 200 else 0} bytes, identico al de build: {igual}")
RESULTADOS["exportados"] = exportados

# 9. Seguridad de la descarga: un nombre que no es .bin de la tarea
s, d = pedir("GET", f"/sketch/tareas/{task}/binarios/..%2F..%2FCMakeLists.txt")
log("Sketch > Descarga de un archivo no permitido (debe rechazarse)", s in (404, 409), f"HTTP {s}: {d.get('detail')}")

# 10. Compilar codigo del Editor (camino alterno de la interfaz)
t0 = time.time()
s, d = pedir("POST", "/sketch/compilar-codigo",
             {"codigo": CODIGO_V2, "nombre_proyecto": "desde_editor", "nombre_archivo": "main.c", "target": "esp32s3"})
RESULTADOS["compilar_codigo"] = {k: v for k, v in d.items() if k not in ("compilation_logs",)}
log("Sketch > Compilar codigo del Editor", s == 200 and d.get("success"),
    f"HTTP {s}, success {d.get('success')}, {round(time.time() - t0)} s, binarios: "
    f"{[b.get('filename') for b in d.get('binaries', [])]}")

for b in d.get("binaries", []):
    s2, datos = pedir("GET", b["download_url"].replace("/api/v1", "", 1), crudo=True)
    ok = s2 == 200 and len(datos) == b["size_bytes"]
    if ok:
        (EXPORT / ("editor_" + b["filename"])).write_bytes(datos)
    log(f"Archivo > Descargar {b['filename']} ({b['flash_offset']})", ok, f"HTTP {s2}, {len(datos) if s2 == 200 else 0} bytes")

# 11. Compilar la plantilla de Archivo > Nuevo tal cual
s, d = pedir("POST", "/sketch/compilar-codigo",
             {"codigo": plantilla, "nombre_proyecto": "plantilla_nueva", "nombre_archivo": "main.c", "target": "esp32s3"})
RESULTADOS["compilar_plantilla"] = {k: (v[-1500:] if isinstance(v, str) else v) for k, v in d.items()}
log("Sketch > Compilar la plantilla de Archivo > Nuevo", s == 200 and d.get("success"),
    f"HTTP {s}, success {d.get('success')}: {str(d.get('result_summary'))[:160]}")

SALIDA.parent.mkdir(parents=True, exist_ok=True)
SALIDA.write_text(
    json.dumps({"registro": REGISTRO, "resultados": RESULTADOS}, ensure_ascii=False, indent=2), encoding="utf-8")
