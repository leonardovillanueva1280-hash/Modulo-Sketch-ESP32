"""
Módulo de Depuración y Diagnóstico para ESP32 (Área 4)
Responsable: MARINO XAVIER FIERROS PRIETO

Clasifica la salida de idf.py (compilación, carga y monitor) en errores
conocidos y propone una sugerencia para cada uno. Lo usa
esp_idf_backend.py para llenar el campo opcional "diagnostics".
"""
from __future__ import annotations

import re
from typing import Any, Dict, List


class _Valores(dict):
    """Deja vacío cualquier marcador que el patrón no haya capturado."""

    def __missing__(self, clave):
        return ""


PATTERNS = [
    # 1. Cabecera o componente no encontrado
    {
        "category": "LIBRERIA_FALTANTE",
        "title": "Biblioteca o archivo de cabecera no encontrado",
        "pattern": r"(?P<file>[^\s:][^:\n]*?):(?P<line>\d+):\d+:\s+fatal error:\s+(?P<header>[^:\n]+?):\s+No such file or directory",
        "suggestion": (
            "No se encontró '{header}'. Si pertenece a un componente, agrégalo con "
            "idf.py add-dependency o declara el componente en REQUIRES de "
            "main/CMakeLists.txt. Si es un archivo propio, revisa INCLUDE_DIRS."
        ),
    },
    # 2. Componente del gestor de componentes no resuelto
    {
        "category": "COMPONENTE_NO_RESUELTO",
        "title": "Componente de ESP-IDF no encontrado o no resuelto",
        "pattern": r"(?:Failed to resolve component '(?P<component>[^']+)'|Component \"?(?P<component2>[\w/.-]+)\"? not found)",
        "suggestion": (
            "Revisa el nombre y la versión del componente en main/idf_component.yml "
            "y que exista en el registro de componentes de Espressif."
        ),
    },
    # 3. Símbolo no declarado (C++ y C)
    {
        "category": "SINTAXIS_DECLARACION",
        "title": "Error de sintaxis o variable/función no declarada",
        "pattern": (
            r"(?P<file>[^\s:][^:\n]*?):(?P<line>\d+):\d+:\s+error:\s+"
            r"(?:'(?P<symbol>[^']+)'\s+was not declared in this scope"
            r"|'(?P<symbol2>[^']+)'\s+undeclared"
            r"|implicit declaration of function\s+'(?P<symbol3>[^']+)')"
        ),
        "suggestion": (
            "Verifica que '{symbol}' esté declarado antes de usarlo y que su "
            "cabecera esté incluida."
        ),
    },
    # 4. Error genérico del compilador con archivo y línea
    {
        "category": "ERROR_COMPILACION",
        "title": "Error de compilación",
        "pattern": r"(?P<file>[^\s:][^:\n]*?\.(?:c|cpp|cc|h|hpp)):(?P<line>\d+):\d+:\s+error:\s+(?P<message>(?!'[^']+'\s+(?:was not declared|undeclared))(?!implicit declaration).+)",
        "suggestion": "Revisa la línea indicada: {message}",
    },
    # 5. Objetivo (chip) no válido o distinto al del proyecto
    {
        "category": "CONFIGURACION_PLACA",
        "title": "Objetivo ESP-IDF no válido o distinto al del proyecto",
        "pattern": r"(?:is not a valid target|Unsupported target|Invalid value for [^\n]*target|generated for target '(?P<old>\w+)')",
        "suggestion": (
            "Elige un objetivo que corresponda al chip de la placa (por ejemplo "
            "esp32s3) y ejecuta set-target. Cambiar de objetivo borra la carpeta build."
        ),
    },
    # 6. Desbordamiento de memoria DRAM / IRAM / Flash
    {
        "category": "DESBORDAMIENTO_MEMORIA",
        "title": "Desbordamiento de memoria RAM o Flash",
        "pattern": r"region `(?P<region>[^']+)' overflowed by (?P<bytes>\d+) bytes",
        "suggestion": (
            "La región '{region}' se excede por {bytes} bytes. Reduce arreglos "
            "globales, declara datos constantes con const para dejarlos en Flash o "
            "agranda la partición de la aplicación."
        ),
    },
    # 7. App más grande que su partición
    {
        "category": "PARTICION_INSUFICIENTE",
        "title": "La aplicación no cabe en la partición",
        "pattern": r"(?:app partition is too small|binary size .* is larger than)",
        "suggestion": (
            "Usa una tabla de particiones con una partición de app más grande "
            "(idf.py menuconfig > Partition Table) o reduce el tamaño del programa."
        ),
    },
    # 8. Puerto serie no disponible
    {
        "category": "PUERTO_NO_DISPONIBLE",
        "title": "No se pudo abrir el puerto serie",
        "pattern": r"(?:could not open port\s+'?(?P<port>[^':\s]+)|Could not open (?P<port2>\S+), the port|Access is denied|PermissionError)",
        "suggestion": (
            "Verifica que el puerto exista, que ningún otro programa (otro monitor "
            "serie) lo esté usando y que tengas permisos sobre él."
        ),
    },
    # 9. Error de conexión / carga (esptool)
    {
        "category": "CONEXION_PUERTO",
        "title": "Fallo de conexión o sincronización con el ESP32",
        "pattern": r"Failed to connect to ESP32|Failed to connect to Espressif device|Timed out waiting for packet header|No serial data received",
        "suggestion": (
            "1. Mantén presionado el botón BOOT durante la carga.\n"
            "2. Revisa que el cable USB sea de datos.\n"
            "3. Selecciona el puerto correcto e instala el driver USB-serial si hace falta."
        ),
    },
    # 10. Brownout Detector (caída de voltaje)
    {
        "category": "ALIMENTACION_VOLTAJE",
        "title": "Caída de voltaje detectada (Brownout Reset)",
        "pattern": r"Brownout detector was triggered",
        "suggestion": (
            "Conecta el ESP32 a un puerto USB con más corriente o agrega un "
            "capacitor electrolítico entre 3V3 y GND."
        ),
    },
    # 11. Panic Handler / Guru Meditation
    {
        "category": "PANICO_RUNTIME",
        "title": "Excepción crítica en tiempo de ejecución (Guru Meditation)",
        "pattern": r"Guru Meditation Error: Core\s+(?P<core>\d+)\s+panic'ed\s+\((?P<cause>[^)]*)\)",
        "suggestion": (
            "Falla '{cause}' en el núcleo {core}. Revisa el Backtrace, punteros no "
            "inicializados y accesos fuera de un arreglo."
        ),
    },
]

_COMPILADOS = [
    (regla, re.compile(regla["pattern"], re.IGNORECASE | re.MULTILINE))
    for regla in PATTERNS
]


def _valores(match: re.Match) -> _Valores:
    """Une los grupos alternativos (symbol2, port2...) con su nombre base."""
    datos = _Valores()
    for nombre, valor in match.groupdict().items():
        if valor is None:
            continue
        base = nombre.rstrip("0123456789") or nombre
        datos.setdefault(base, valor.strip())
    return datos


def analyze_output(stdout: str, stderr: str) -> Dict[str, Any]:
    """
    Analiza stdout y stderr producidos por idf.py.
    Devuelve un diccionario de diagnóstico estructurado.
    """
    text = f"{stdout or ''}\n{stderr or ''}"
    detected_errors: List[Dict[str, Any]] = []
    vistos = set()
    lineas_cubiertas = set()

    for rule, regex in _COMPILADOS:
        for match in regex.finditer(text):
            datos = _valores(match)
            clave = (rule["category"], match.group(0).strip())
            if clave in vistos:
                continue

            # Un error de compilación ya clasificado por una regla más
            # específica no se repite como error genérico.
            ubicacion = (datos.get("file"), datos.get("line"))
            if rule["category"] == "ERROR_COMPILACION" and ubicacion in lineas_cubiertas:
                continue
            if datos.get("file") and datos.get("line"):
                lineas_cubiertas.add(ubicacion)

            vistos.add(clave)
            detected_errors.append({
                "category": rule["category"],
                "title": rule["title"],
                "raw_match": match.group(0).strip(),
                "file": datos.get("file"),
                "line": int(datos["line"]) if datos.get("line") else None,
                "suggestion": rule["suggestion"].format_map(datos),
            })

    has_errors = len(detected_errors) > 0
    return {
        "has_diagnostics": has_errors,
        "error_count": len(detected_errors),
        "classified_errors": detected_errors,
        "summary": (
            f"Se detectaron {len(detected_errors)} problema(s) de compilación/depuración."
            if has_errors
            else "No se detectaron patrones de error conocidos."
        ),
    }
