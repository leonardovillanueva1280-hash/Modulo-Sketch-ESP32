"""Backend ESP-IDF para el modulo Sketch.

Operaciones disponibles (todas devuelven el resultado JSON del contrato):

- compilar: idf.py set-target (solo si hace falta) + idf.py build.
- subir:    idf.py -p PUERTO flash (compila si hace falta).
- exportar: copia los binarios y sus direcciones a una carpeta de salida.
- puertos:  lista los puertos serie disponibles.
- carpeta:  abre la carpeta del proyecto en el explorador del sistema.

No depende de Arduino IDE ni de Arduino CLI.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path

try:
    from esp32_debugger import analyze_output
except ImportError:  # pragma: no cover - depende de como se importe el modulo
    try:
        from .esp32_debugger import analyze_output  # type: ignore
    except ImportError:
        analyze_output = None


# Ruta predeterminada de ESP-IDF 6.1.
# Si IDF_PATH existe en el entorno, se utiliza primero.
IDF_PATH_PREDETERMINADO = Path(r"C:\espp\v6.1\esp-idf")

TIMEOUT_PREDETERMINADO = 1800
TIMEOUT_ENTORNO = 120
TIMEOUT_PUERTOS = 60

MAX_LINEAS_ERROR = 15
MAX_CARACTERES_ERROR = 2000

ES_WINDOWS = os.name == "nt"

# Objetivos como esp32, esp32s3 o esp32c6. Un valor que empiece con "-"
# se interpretaria como opcion de idf.py, por eso se rechaza (D-07).
PATRON_TARGET = re.compile(r"^[a-z0-9][a-z0-9_-]*$")

# Puertos como COM3, /dev/ttyUSB0 o /dev/cu.usbserial-0001.
PATRON_PUERTO = re.compile(r"^[A-Za-z0-9_./\\:][A-Za-z0-9_./\\:-]*$")

PALABRAS_ERROR = re.compile(r"error|fatal|failed|fallo|exception|traceback", re.IGNORECASE)

# Script que se ejecuta con el Python de ESP-IDF, que ya incluye pyserial.
SCRIPT_PUERTOS = (
    "import json\n"
    "from serial.tools import list_ports\n"
    "print(json.dumps([{'device': p.device, 'description': p.description, "
    "'hwid': p.hwid, 'vid': p.vid, 'pid': p.pid, "
    "'serial_number': p.serial_number} for p in list_ports.comports()]))\n"
)


# ---------------------------------------------------------------------------
# Entorno ESP-IDF
# ---------------------------------------------------------------------------

def _script_export(idf_path):
    """Devuelve el script que activa ESP-IDF segun el sistema."""
    return idf_path / ("export.bat" if ES_WINDOWS else "export.sh")


def localizar_idf():
    """Localiza la instalacion de ESP-IDF."""
    candidatos = []

    idf_path_env = os.environ.get("IDF_PATH")

    if idf_path_env:
        candidatos.append(Path(idf_path_env))

    candidatos.append(IDF_PATH_PREDETERMINADO)

    for candidato in candidatos:
        if _script_export(candidato).is_file():
            return candidato.resolve()

    return None


def preparar_entorno_idf():
    """Ejecuta el script export de ESP-IDF y recupera sus variables.

    Devuelve (python_exe, idf_script, entorno, error).
    """
    idf_path = localizar_idf()

    if idf_path is None:
        return None, None, None, (
            "No se encontro ESP-IDF. Verifica la instalacion "
            "o configura la variable IDF_PATH."
        )

    export = _script_export(idf_path)
    idf_script = idf_path / "tools" / "idf.py"

    if not idf_script.is_file():
        return None, None, None, (
            f"No se encontro el archivo de ESP-IDF: {idf_script}"
        )

    if ES_WINDOWS:
        # Configurar UTF-8, activar ESP-IDF y recuperar sus variables.
        comando_entorno = f'chcp 65001 >nul && call "{export}" >nul && set'
        opciones = {"shell": True}
    else:
        # La ruta va como $1: si fuera $0, export.sh creeria que se
        # ejecuto en lugar de cargarse con source y se detendria.
        comando_entorno = ["bash", "-c", 'source "$1" >/dev/null 2>&1 && env', "bash", str(export)]
        opciones = {}

    try:
        proceso_entorno = subprocess.run(
            comando_entorno,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_ENTORNO,
            check=False,
            **opciones,
        )
    except subprocess.TimeoutExpired:
        return None, None, None, (
            f"La activacion de ESP-IDF excedio {TIMEOUT_ENTORNO} segundos."
        )

    if proceso_entorno.returncode != 0:
        detalle = (
            proceso_entorno.stderr.strip()
            or proceso_entorno.stdout.strip()
            or "No se pudo activar el entorno ESP-IDF."
        )

        return None, None, None, detalle

    # Recuperar las variables del proceso.
    entorno = os.environ.copy()

    for linea in proceso_entorno.stdout.splitlines():
        if "=" in linea and not linea.startswith("="):
            clave, valor = linea.split("=", 1)

            # Windows trata las variables de entorno sin distinguir
            # mayusculas y minusculas. Normalizar PATH evita usar
            # accidentalmente el Python global.
            if clave.lower() == "path":
                entorno["PATH"] = valor
            else:
                entorno[clave] = valor

    # Evitar problemas de codificacion en Windows.
    entorno["PYTHONUTF8"] = "1"
    entorno["PYTHONIOENCODING"] = "utf-8"

    # El script export coloca el Python virtual de ESP-IDF al inicio del PATH.
    python_exe = shutil.which("python", path=entorno.get("PATH"))

    if not python_exe:
        return None, None, None, (
            "ESP-IDF se activo, pero no se encontro su Python virtual."
        )

    return python_exe, idf_script, entorno, None


def construir_comando(python_exe, idf_script, *argumentos):
    """Arma un comando de idf.py ejecutado con el Python de ESP-IDF (D-05).

    Ejecutar idf.py directamente puede fallar en Windows (WinError 193)
    segun la asociacion de archivos; con el interprete explicito no.
    """
    return [str(python_exe), str(idf_script), *argumentos]


# ---------------------------------------------------------------------------
# Ejecucion de procesos
# ---------------------------------------------------------------------------

def terminar_arbol(proceso):
    """Termina el proceso y todos sus hijos (cmake, ninja, compiladores)."""
    if ES_WINDOWS:
        subprocess.run(
            ["taskkill", "/PID", str(proceso.pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def ejecutar(comando, cwd, entorno, timeout):
    """Ejecuta un comando y devuelve un CompletedProcess.

    Si se agota el tiempo, cierra todo el arbol de procesos (D-03) y
    lanza subprocess.TimeoutExpired.
    """
    opciones = {}

    if ES_WINDOWS:
        opciones["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        opciones["start_new_session"] = True

    proceso = subprocess.Popen(
        comando,
        cwd=str(cwd) if cwd else None,
        env=entorno,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        **opciones,
    )

    try:
        stdout, stderr = proceso.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        terminar_arbol(proceso)
        try:
            stdout, stderr = proceso.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            proceso.kill()
            stdout, stderr = "", ""
        raise subprocess.TimeoutExpired(comando, timeout, output=stdout, stderr=stderr)

    return subprocess.CompletedProcess(comando, proceso.returncode, stdout, stderr)


# ---------------------------------------------------------------------------
# Resultado normalizado
# ---------------------------------------------------------------------------

def crear_resultado(
    success=False,
    returncode=None,
    stdout="",
    stderr="",
    command=None,
    proyecto=None,
    build=None,
    bin_files=None,
    error=None,
    target=None,
    operation="compilar",
    notes=None,
    events=None,
    **extra,
):
    """Devuelve un resultado con una estructura consistente.

    Los campos del contrato conservan sus nombres. Los campos extra
    (flash_files, app_bin, diagnostics, port, ports, export_dir...)
    solo aparecen cuando la operacion los produce.
    """
    resultado = {
        "success": success,
        "returncode": returncode,
        "stdout": stdout or "",
        "stderr": stderr or "",
        "command": command or [],
        "framework": "ESP-IDF",
        "project_path": str(proyecto) if proyecto else None,
        "build_path": str(build) if build else None,
        "artifacts_dir": str(build) if build else None,
        "bin_files": bin_files or [],
        "target": target,
        "operation": operation,
        "notes": notes or [],
        "events": events or [],
    }

    for clave, valor in extra.items():
        if valor is not None:
            resultado[clave] = valor

    if error:
        resultado["error"] = error

    return resultado


def resumir_error(stdout, stderr):
    """Resume la falla en las ultimas lineas relevantes (D-04).

    El log completo se conserva en stdout y stderr.
    """
    texto = (stderr or "").strip() or (stdout or "").strip()

    if not texto:
        return "La operacion fallo sin proporcionar detalles."

    lineas = [linea.rstrip() for linea in texto.splitlines() if linea.strip()]
    relevantes = [linea for linea in lineas if PALABRAS_ERROR.search(linea)]
    resumen = "\n".join((relevantes or lineas)[-MAX_LINEAS_ERROR:])

    if len(resumen) > MAX_CARACTERES_ERROR:
        resumen = resumen[-MAX_CARACTERES_ERROR:]

    return resumen


def diagnosticar(stdout, stderr):
    """Clasifica los errores con esp32_debugger, si esta disponible."""
    if analyze_output is None:
        return None

    try:
        return analyze_output(stdout or "", stderr or "")
    except Exception as exc:  # el diagnostico nunca debe romper el resultado
        return {
            "has_diagnostics": False,
            "error_count": 0,
            "classified_errors": [],
            "summary": f"No se pudo ejecutar el diagnostico: {exc}",
        }


# ---------------------------------------------------------------------------
# Proyecto, objetivo y artefactos
# ---------------------------------------------------------------------------

def validar_proyecto(ruta_proyecto):
    """Devuelve (proyecto, build, error)."""
    proyecto = Path(ruta_proyecto).expanduser().resolve()
    build = proyecto / "build"

    if not proyecto.is_dir():
        return proyecto, build, f"No existe la carpeta del proyecto: {proyecto}"

    if not (proyecto / "CMakeLists.txt").is_file():
        return proyecto, build, "Falta CMakeLists.txt en la raiz del proyecto."

    return proyecto, build, None


def validar_target(target):
    """Devuelve un mensaje de error si el objetivo no es valido."""
    if target is None:
        return None

    if not PATRON_TARGET.match(target):
        return (
            f"Objetivo no valido: '{target}'. Usa nombres como esp32 o esp32s3."
        )

    return None


def objetivo_configurado(proyecto):
    """Lee CONFIG_IDF_TARGET de sdkconfig, o None si no existe."""
    sdkconfig = Path(proyecto) / "sdkconfig"

    if not sdkconfig.is_file():
        return None

    try:
        contenido = sdkconfig.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    coincidencia = re.search(r'^CONFIG_IDF_TARGET="([^"]+)"', contenido, re.MULTILINE)
    return coincidencia.group(1) if coincidencia else None


def _offset_numerico(offset):
    try:
        return int(str(offset), 0)
    except ValueError:
        return 0


def leer_artefactos(build):
    """Identifica los binarios que se graban en la placa (D-02).

    Usa build/flasher_args.json, que lista cada archivo con su direccion.
    Si no existe, busca .bin fuera de CMakeFiles y lo avisa en notes.

    Devuelve (bin_files, flash_files, app_bin, chip, notes).
    """
    build = Path(build)
    notas = []
    flasher_args = build / "flasher_args.json"

    if flasher_args.is_file():
        try:
            datos = json.loads(flasher_args.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            datos = None
            notas.append(f"No se pudo leer flasher_args.json: {exc}")

        if datos:
            flash_files = []
            for offset, relativo in sorted(
                (datos.get("flash_files") or {}).items(),
                key=lambda par: _offset_numerico(par[0]),
            ):
                ruta = (build / relativo).resolve()
                if ruta.is_file():
                    flash_files.append({"offset": offset, "path": str(ruta)})
                else:
                    notas.append(f"flasher_args.json menciona un archivo inexistente: {relativo}")

            app_rel = (datos.get("app") or {}).get("file")
            app_bin = str((build / app_rel).resolve()) if app_rel else None
            chip = (datos.get("extra_esptool_args") or {}).get("chip")

            if flash_files:
                bin_files = [archivo["path"] for archivo in flash_files]
                return bin_files, flash_files, app_bin, chip, notas

    if build.is_dir():
        bin_files = sorted(
            str(archivo.resolve())
            for archivo in build.rglob("*.bin")
            if archivo.is_file() and "CMakeFiles" not in archivo.parts
        )
    else:
        bin_files = []

    notas.append(
        "No se encontro build/flasher_args.json; los .bin se identificaron "
        "por extension y no incluyen su direccion de carga."
    )
    return bin_files, None, None, None, notas


def _configurar_objetivo(proyecto, target, python_exe, idf_script, entorno, timeout,
                         comandos, notas):
    """Ejecuta set-target solo si el objetivo cambia (D-01).

    Devuelve el CompletedProcess si fallo, o None si todo salio bien.
    """
    if not target:
        return None

    actual = objetivo_configurado(proyecto)

    if actual == target:
        notas.append(
            f"El objetivo {target} ya estaba configurado; se omitio set-target."
        )
        return None

    comando = construir_comando(python_exe, idf_script, "set-target", target)
    comandos.append(comando)
    proceso = ejecutar(comando, proyecto, entorno, timeout)

    if proceso.returncode != 0:
        return proceso

    if actual:
        notas.append(
            f"El objetivo cambio de {actual} a {target}; set-target limpio la carpeta build."
        )

    return None


# ---------------------------------------------------------------------------
# Operaciones
# ---------------------------------------------------------------------------

def compilar_proyecto(ruta_proyecto, timeout=TIMEOUT_PREDETERMINADO, target=None):
    """Prepara ESP-IDF, compila el proyecto y devuelve un JSON normalizado."""
    proyecto, build, error = validar_proyecto(ruta_proyecto)
    base = {"proyecto": proyecto, "build": build, "target": target, "operation": "compilar"}

    if error:
        return crear_resultado(error=error, **base)

    if timeout <= 0:
        return crear_resultado(error="El tiempo maximo debe ser mayor que cero.", **base)

    error = validar_target(target)
    if error:
        return crear_resultado(error=error, **base)

    comandos = []
    notas = []
    eventos = ["compile_started"]

    try:
        python_exe, idf_script, entorno, error_entorno = preparar_entorno_idf()

        if error_entorno:
            eventos.append("compile_failed")
            return crear_resultado(error=error_entorno, events=eventos, **base)

        fallo = _configurar_objetivo(
            proyecto, target, python_exe, idf_script, entorno, timeout, comandos, notas
        )

        if fallo is not None:
            eventos.append("compile_failed")
            return crear_resultado(
                returncode=fallo.returncode,
                stdout=fallo.stdout,
                stderr=fallo.stderr,
                command=comandos,
                notes=notas,
                events=eventos,
                diagnostics=diagnosticar(fallo.stdout, fallo.stderr),
                error=(
                    "No se pudo configurar el objetivo ESP-IDF. "
                    f"Detalle: {resumir_error(fallo.stdout, fallo.stderr)}"
                ),
                **base,
            )

        comando_build = construir_comando(python_exe, idf_script, "build")
        comandos.append(comando_build)
        proceso = ejecutar(comando_build, proyecto, entorno, timeout)

        if proceso.returncode != 0:
            # Nunca se informan .bin antiguos de una compilacion fallida.
            eventos.append("compile_failed")
            return crear_resultado(
                returncode=proceso.returncode,
                stdout=proceso.stdout,
                stderr=proceso.stderr,
                command=comandos,
                notes=notas,
                events=eventos,
                diagnostics=diagnosticar(proceso.stdout, proceso.stderr),
                error=resumir_error(proceso.stdout, proceso.stderr),
                **base,
            )

        bin_files, flash_files, app_bin, chip, notas_artefactos = leer_artefactos(build)
        notas.extend(notas_artefactos)
        eventos.append("compile_succeeded")

        return crear_resultado(
            success=True,
            returncode=proceso.returncode,
            stdout=proceso.stdout,
            stderr=proceso.stderr,
            command=comandos,
            bin_files=bin_files,
            notes=notas,
            events=eventos,
            flash_files=flash_files,
            app_bin=app_bin,
            chip=chip,
            **base,
        )

    except subprocess.TimeoutExpired as exc:
        eventos.append("compile_failed")
        return crear_resultado(
            stdout=exc.output or "",
            stderr=exc.stderr or "",
            command=comandos,
            notes=notas,
            events=eventos,
            error=f"Tiempo maximo excedido ({timeout} segundos). Se cerraron los procesos.",
            **base,
        )

    except OSError as exc:
        eventos.append("compile_failed")
        return crear_resultado(
            command=comandos,
            notes=notas,
            events=eventos,
            error=f"No se pudo ejecutar ESP-IDF: {exc}",
            **base,
        )


def subir_proyecto(ruta_proyecto, puerto, baud=None, timeout=TIMEOUT_PREDETERMINADO,
                   target=None):
    """Graba el firmware en la placa con idf.py -p PUERTO flash.

    idf.py flash compila primero si hace falta, como "Subir" en un IDE.
    Pendiente de validar con hardware real (P-09).
    """
    proyecto, build, error = validar_proyecto(ruta_proyecto)
    base = {
        "proyecto": proyecto,
        "build": build,
        "target": target,
        "operation": "subir",
        "port": puerto,
    }

    if error:
        return crear_resultado(error=error, **base)

    if not puerto:
        return crear_resultado(error="Indica el puerto de la placa, por ejemplo COM3.", **base)

    if not PATRON_PUERTO.match(puerto):
        return crear_resultado(error=f"Puerto no valido: '{puerto}'.", **base)

    if baud is not None and baud <= 0:
        return crear_resultado(error="La velocidad (baud) debe ser mayor que cero.", **base)

    if timeout <= 0:
        return crear_resultado(error="El tiempo maximo debe ser mayor que cero.", **base)

    error = validar_target(target)
    if error:
        return crear_resultado(error=error, **base)

    comandos = []
    notas = []
    eventos = ["upload_started"]

    try:
        python_exe, idf_script, entorno, error_entorno = preparar_entorno_idf()

        if error_entorno:
            eventos.append("upload_failed")
            return crear_resultado(error=error_entorno, events=eventos, **base)

        fallo = _configurar_objetivo(
            proyecto, target, python_exe, idf_script, entorno, timeout, comandos, notas
        )

        if fallo is not None:
            eventos.append("upload_failed")
            return crear_resultado(
                returncode=fallo.returncode,
                stdout=fallo.stdout,
                stderr=fallo.stderr,
                command=comandos,
                notes=notas,
                events=eventos,
                diagnostics=diagnosticar(fallo.stdout, fallo.stderr),
                error=(
                    "No se pudo configurar el objetivo ESP-IDF. "
                    f"Detalle: {resumir_error(fallo.stdout, fallo.stderr)}"
                ),
                **base,
            )

        argumentos = ["-p", puerto]
        if baud:
            argumentos += ["-b", str(baud)]
        argumentos.append("flash")

        comando = construir_comando(python_exe, idf_script, *argumentos)
        comandos.append(comando)
        proceso = ejecutar(comando, proyecto, entorno, timeout)

        if proceso.returncode != 0:
            eventos.append("upload_failed")
            return crear_resultado(
                returncode=proceso.returncode,
                stdout=proceso.stdout,
                stderr=proceso.stderr,
                command=comandos,
                notes=notas,
                events=eventos,
                diagnostics=diagnosticar(proceso.stdout, proceso.stderr),
                error=resumir_error(proceso.stdout, proceso.stderr),
                **base,
            )

        bin_files, flash_files, app_bin, chip, notas_artefactos = leer_artefactos(build)
        notas.extend(notas_artefactos)
        eventos.append("upload_succeeded")

        return crear_resultado(
            success=True,
            returncode=proceso.returncode,
            stdout=proceso.stdout,
            stderr=proceso.stderr,
            command=comandos,
            bin_files=bin_files,
            notes=notas,
            events=eventos,
            flash_files=flash_files,
            app_bin=app_bin,
            chip=chip,
            **base,
        )

    except subprocess.TimeoutExpired as exc:
        eventos.append("upload_failed")
        return crear_resultado(
            stdout=exc.output or "",
            stderr=exc.stderr or "",
            command=comandos,
            notes=notas,
            events=eventos,
            error=f"Tiempo maximo excedido ({timeout} segundos). Se cerraron los procesos.",
            **base,
        )

    except OSError as exc:
        eventos.append("upload_failed")
        return crear_resultado(
            command=comandos,
            notes=notas,
            events=eventos,
            error=f"No se pudo ejecutar ESP-IDF: {exc}",
            **base,
        )


def exportar_binarios(ruta_proyecto, destino=None):
    """Copia los binarios de la ultima compilacion a una carpeta de salida.

    Escribe tambien flash_files.json con la direccion de cada archivo, para
    grabarlos despues con esptool u otra herramienta. No necesita ESP-IDF.
    """
    proyecto, build, error = validar_proyecto(ruta_proyecto)
    salida = Path(destino).expanduser().resolve() if destino else proyecto / "export"
    base = {"proyecto": proyecto, "build": build, "operation": "exportar",
            "export_dir": str(salida)}

    if error:
        return crear_resultado(error=error, **base)

    if salida == build or build in salida.parents:
        return crear_resultado(
            error="La carpeta de salida no puede estar dentro de build.", **base
        )

    bin_files, flash_files, app_bin, chip, notas = leer_artefactos(build)

    if not bin_files:
        return crear_resultado(
            error="No hay binarios para exportar. Compila el proyecto primero.",
            notes=notas,
            **base,
        )

    try:
        salida.mkdir(parents=True, exist_ok=True)
        copiados = []
        registro = []
        offsets = {archivo["path"]: archivo["offset"] for archivo in (flash_files or [])}

        for origen in bin_files:
            origen = Path(origen)
            final = salida / origen.name
            shutil.copy2(origen, final)
            copiados.append(str(final))
            registro.append({"offset": offsets.get(str(origen)), "file": final.name})

        (salida / "flash_files.json").write_text(
            json.dumps(
                {"chip": chip, "app": Path(app_bin).name if app_bin else None,
                 "flash_files": registro},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    except OSError as exc:
        return crear_resultado(
            bin_files=bin_files,
            notes=notas,
            error=f"No se pudieron copiar los binarios: {exc}",
            **base,
        )

    return crear_resultado(
        success=True,
        bin_files=bin_files,
        notes=notas,
        flash_files=flash_files,
        app_bin=app_bin,
        chip=chip,
        exported_files=copiados,
        **base,
    )


def listar_puertos(timeout=TIMEOUT_PUERTOS):
    """Lista los puertos serie con el Python de ESP-IDF (incluye pyserial).

    Pendiente de validar con hardware real (P-08).
    """
    base = {"operation": "puertos"}

    if timeout <= 0:
        return crear_resultado(error="El tiempo maximo debe ser mayor que cero.", **base)

    comandos = []

    try:
        python_exe, _, entorno, error_entorno = preparar_entorno_idf()

        if error_entorno:
            return crear_resultado(error=error_entorno, **base)

        comando = [str(python_exe), "-c", SCRIPT_PUERTOS]
        comandos.append(comando)
        proceso = ejecutar(comando, None, entorno, timeout)

        if proceso.returncode != 0:
            return crear_resultado(
                returncode=proceso.returncode,
                stdout=proceso.stdout,
                stderr=proceso.stderr,
                command=comandos,
                error=resumir_error(proceso.stdout, proceso.stderr),
                **base,
            )

        try:
            puertos = json.loads(proceso.stdout.strip() or "[]")
        except ValueError:
            return crear_resultado(
                returncode=proceso.returncode,
                stdout=proceso.stdout,
                stderr=proceso.stderr,
                command=comandos,
                error="La lista de puertos no tiene un formato valido.",
                **base,
            )

        return crear_resultado(
            success=True,
            returncode=proceso.returncode,
            stdout=proceso.stdout,
            stderr=proceso.stderr,
            command=comandos,
            ports=puertos,
            notes=[] if puertos else ["No se detectaron puertos serie."],
            **base,
        )

    except subprocess.TimeoutExpired:
        return crear_resultado(
            command=comandos,
            error=f"Tiempo maximo excedido ({timeout} segundos).",
            **base,
        )

    except OSError as exc:
        return crear_resultado(
            command=comandos, error=f"No se pudieron listar los puertos: {exc}", **base
        )


def _abrir_en_explorador(carpeta):
    """Abre una carpeta con el explorador del sistema."""
    if ES_WINDOWS:
        os.startfile(str(carpeta))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(carpeta)])
    else:
        subprocess.Popen(["xdg-open", str(carpeta)])


def abrir_carpeta(ruta_proyecto):
    """Muestra la carpeta del sketch en el explorador del sistema."""
    carpeta = Path(ruta_proyecto).expanduser().resolve()
    base = {"proyecto": carpeta, "operation": "carpeta"}

    if not carpeta.is_dir():
        return crear_resultado(error=f"No existe la carpeta del proyecto: {carpeta}", **base)

    try:
        _abrir_en_explorador(carpeta)
    except OSError as exc:
        return crear_resultado(error=f"No se pudo abrir la carpeta: {exc}", **base)

    return crear_resultado(success=True, opened=str(carpeta), **base)


# ---------------------------------------------------------------------------
# Linea de comandos
# ---------------------------------------------------------------------------

ACCIONES = ("compilar", "subir", "exportar", "puertos", "carpeta")


def crear_parser():
    parser = argparse.ArgumentParser(
        description="Backend ESP-IDF para ESP32, sin Arduino CLI.",
        epilog=(
            "Ejemplos:\n"
            '  python esp_idf_backend.py "C:\\proyecto" --target esp32s3\n'
            '  python esp_idf_backend.py "C:\\proyecto" --accion subir --puerto COM3\n'
            '  python esp_idf_backend.py "C:\\proyecto" --accion exportar --salida "C:\\salida"\n'
            "  python esp_idf_backend.py --accion puertos"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "project",
        nargs="?",
        help="Ruta de la carpeta raiz de un proyecto ESP-IDF.",
    )
    parser.add_argument(
        "--accion",
        choices=ACCIONES,
        default="compilar",
        help="Operacion a realizar. Por defecto: compilar.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=None,
        help="Tiempo maximo por operacion, en segundos.",
    )
    parser.add_argument(
        "--target",
        help="Objetivo ESP-IDF, por ejemplo esp32 o esp32s3.",
    )
    parser.add_argument("--puerto", help="Puerto de la placa para subir, por ejemplo COM3.")
    parser.add_argument("--baud", type=int, help="Velocidad de carga, por ejemplo 460800.")
    parser.add_argument("--salida", help="Carpeta de salida para exportar los binarios.")
    parser.add_argument(
        "--json-out",
        help="Guarda tambien el resultado JSON en este archivo (evidencia).",
    )
    return parser


def ejecutar_accion(args):
    """Ejecuta la accion pedida con los argumentos ya validados."""
    if args.accion == "puertos":
        return listar_puertos(timeout=args.timeout or TIMEOUT_PUERTOS)

    timeout = args.timeout or TIMEOUT_PREDETERMINADO

    if args.accion == "subir":
        return subir_proyecto(
            args.project, args.puerto, baud=args.baud, timeout=timeout, target=args.target
        )
    if args.accion == "exportar":
        return exportar_binarios(args.project, destino=args.salida)
    if args.accion == "carpeta":
        return abrir_carpeta(args.project)

    return compilar_proyecto(args.project, timeout=timeout, target=args.target)


def main(argv=None):
    """Procesa los argumentos de la linea de comandos."""
    # Evitar UnicodeEncodeError en consolas de Windows (D-06).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = crear_parser()
    args = parser.parse_args(argv)

    if args.accion != "puertos" and not args.project:
        parser.error("indica la ruta del proyecto")

    resultado = ejecutar_accion(args)
    texto = json.dumps(resultado, ensure_ascii=False, indent=2)

    if args.json_out:
        destino = Path(args.json_out)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto + "\n", encoding="utf-8")

    print(texto)

    return 0 if resultado["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
