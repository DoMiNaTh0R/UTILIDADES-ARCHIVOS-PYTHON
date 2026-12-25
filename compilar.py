# Utilidades de archivos · Copyright (C) 2026  Kevin González (DoMiNaTh0R)
# SPDX-License-Identifier: GPL-3.0-or-later  (ver LICENSE)
"""
Compila Utilidades de archivos con PyInstaller.

Uso (con el venv del proyecto, build_env; lo crea build_env.bat):
    python compilar.py              carpeta (recomendado: arranca más rápido)
    python compilar.py --onefile    un solo .exe

Opciones:
    --consola       con ventana de consola (para diagnosticar errores)
    --sin-prueba    no ejecuta la autoprueba al terminar
    --sin-firma     no firma el .exe

Firma digital: si en tu PC hay una herramienta de firma de Inno Setup (Tools → Configure Sign Tools...),
el .exe se firma con ella al compilar, antes de la autoprueba. Se usa la que nombra «SignTool=» en
Instalador\\innoF.iss, o la de la variable de entorno UTILIDADES_FIRMA. Aquí no se guarda ningún
certificado ni contraseña: se lee la configuración de Inno Setup de tu usuario. Sin ella, no se firma.

Resultado:
    dist\\pyinstaller\\UtilidadesArchivos\\UtilidadesArchivos.exe   (--onefile: dist\\pyinstaller\\UtilidadesArchivos.exe)

Junto al .exe (y dentro de él) van LICENSE (GNU GPL v3) y THIRD_PARTY_NOTICES.txt, que se
genera aquí con el mismo formato que la pestaña «Licencias»: la licencia completa de cada paquete de build_env.

Al terminar ejecuta el .exe con --autoprueba (sin mostrar la ventana): prueba recursos,
complementos de Qt y cada pestaña (incluido el JSON extra de Licencias) y muestra el resultado.
"""
import ast
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
FUENTE = RAIZ / "utilidades_archivos.py"
RECURSOS = RAIZ / "recursos"
ICONO = RECURSOS / "app.ico"
LOGO = RECURSOS / "logo_app.png"
LICENCIA = RAIZ / "LICENSE"
LICENCIA_IMAGENES = RECURSOS / "LICENCIA_LOGO_Y_AVATAR.txt"     # el logo y el avatar no están bajo la GPL
TRABAJO = RAIZ / "build"
AVISOS = TRABAJO / "THIRD_PARTY_NOTICES.txt"
DIST = RAIZ / "dist"

ONEFILE = "--onefile" in sys.argv
CONSOLA = "--consola" in sys.argv

# Módulos que la app no usa (menos tamaño y menos tiempo de análisis)
EXCLUIR = ["tkinter", "numpy", "PIL", "PyQt5", "PyQt6", "PySide2"]
# Archivos grandes de Qt que no hacen falta (la interfaz no usa OpenGL)
SOBRANTES = ["opengl32sw.dll"]
# Paquetes de Python que van dentro del .exe (lo demás es la biblioteca estándar de Python)
PAQUETES_INCLUIDOS = ["PySide6-Essentials", "shiboken6"]
# PySide6 se usa bajo la LGPL v3, pero su paquete solo trae el aviso de la licencia comercial de Qt: en los
# avisos de terceros va el texto de la LGPL (el de la GPL v3, que la LGPL completa, va en LICENSE)
LICENCIA_LGPL = RECURSOS / "LICENCIA_LGPL-3.0.txt"
CODIGO_PYSIDE = "https://download.qt.io/official_releases/QtForPython/pyside6/"
CODIGO_QT = "https://download.qt.io/official_releases/qt/"


def datos_app() -> dict:
    """APP_NOMBRE, APP_VERSION... (y el lector y formato de licencias) leídos del código fuente sin importarlo."""
    datos = {}
    for nodo in ast.parse(FUENTE.read_text(encoding="utf-8")).body:
        if isinstance(nodo, ast.Assign) and isinstance(nodo.value, ast.Constant):
            for destino in nodo.targets:
                if isinstance(destino, ast.Name) and (destino.id.startswith("APP_") or destino.id in (
                        "HELPER_ENTORNO", "ENCABEZADO_LICENCIAS", "ANCHO_DOC")):
                    datos[destino.id] = nodo.value.value
    return datos


APP = datos_app()
NOMBRE_EXE = APP["APP_ID"]
# En las propiedades del .exe va solo el nombre real; dentro de la app se ve también DoMiNaTh0R
AUTOR_EXE = APP["APP_AUTOR_NOMBRE"]
COPYRIGHT = f"© {APP['APP_ANIO']} {AUTOR_EXE}. Licencia {APP['APP_LICENCIA']}."


def version_windows() -> tuple[str, ...]:
    return tuple((APP["APP_VERSION"].split(".") + ["0", "0", "0", "0"])[:4])


def _quitar_solo_lectura(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def borrar(ruta: Path):
    if ruta.is_dir():
        if sys.version_info >= (3, 12):
            shutil.rmtree(ruta, onexc=_quitar_solo_lectura)
        else:
            shutil.rmtree(ruta, onerror=_quitar_solo_lectura)
    elif ruta.exists():
        os.chmod(ruta, stat.S_IWRITE)
        ruta.unlink()


def preparar_icono():
    """Regenera recursos\\app.ico si cambiaste logo_app.png (hace falta Pillow)."""
    if not LOGO.exists():
        # El logo y el avatar no van en el repositorio: sin ellos se compila igual, sin icono propio
        if not ICONO.exists():
            print("Aviso: no está recursos\\logo_app.png: el .exe se compila sin icono propio ni imágenes.")
        return
    if ICONO.exists() and ICONO.stat().st_mtime >= LOGO.stat().st_mtime:
        return
    try:
        from PIL import Image
    except ImportError:
        if not ICONO.exists():
            sys.exit("Falta recursos\\app.ico y Pillow para crearlo:  ejecuta build_env.bat")
        print("Aviso: logo_app.png es más nuevo que app.ico, pero sin Pillow no se puede regenerar.")
        return
    imagen = Image.open(LOGO).convert("RGBA")
    lado = max(imagen.size)
    lienzo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))     # el .ico tiene que ser cuadrado
    lienzo.paste(imagen, ((lado - imagen.width) // 2, (lado - imagen.height) // 2))
    lienzo.save(ICONO, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    print(f"Icono regenerado desde {LOGO.name}")


def tamano_mb(ruta: Path) -> float:
    if ruta.is_file():
        return ruta.stat().st_size / 1e6
    return sum(f.stat().st_size for f in ruta.rglob("*") if f.is_file()) / 1e6


def escribir_avisos_de_terceros() -> Path:
    """
    THIRD_PARTY_NOTICES.txt: el encabezado de la app y, debajo, el mismo documento que genera la
    pestaña «Licencias» con todos los paquetes del venv de compilación (build_env) y Python. Usa el
    mismo lector de licencias que la app, ejecutado con el Python del venv.
    """
    TRABAJO.mkdir(parents=True, exist_ok=True)
    lector, datos = TRABAJO / "leer_licencias.py", TRABAJO / "licencias_venv.json"
    lector.write_text(APP["HELPER_ENTORNO"], encoding="utf-8")
    r = subprocess.run([sys.executable, str(lector), "licencias", str(datos)], capture_output=True, text=True)
    if r.returncode != 0 or not datos.exists():
        sys.exit(f"No se pudieron leer las licencias del venv:\n{r.stderr}")

    def normalizar(nombre: str) -> str:          # PEP 503: PySide6_Essentials == pyside6-essentials
        return re.sub(r"[-_.]+", "-", nombre).lower()

    paquetes = json.loads(datos.read_text(encoding="utf-8"))["paquetes"]
    instalados = {normalizar(p["nombre"]) for p in paquetes}
    for nombre in PAQUETES_INCLUIDOS:
        if normalizar(nombre) not in instalados:
            sys.exit(f"Falta {nombre} en el venv: ejecuta build_env.bat")
    if "pyqt6" in instalados:
        sys.exit("El venv todavía tiene PyQt6, que la app ya no usa: ejecuta build_env.bat")
    lgpl = LICENCIA_LGPL.read_text(encoding="utf-8").strip()
    incluidos = {normalizar(n) for n in PAQUETES_INCLUIDOS}
    for p in paquetes:
        if normalizar(p["nombre"]) in incluidos:
            p.update(tipo="LGPL-3.0-only", texto="Copyright (C) The Qt Company Ltd. y otros colaboradores.\n"
                     f"Se distribuye sin modificar. Código fuente: {CODIGO_PYSIDE}\n\n{lgpl}")
            version_qt = p["version"]           # cada PySide6 trae el Qt de su misma versión
    paquetes.append({"nombre": "Qt", "version": version_qt, "tipo": "LGPL-3.0-only",
                     "texto": "Copyright (C) The Qt Company Ltd. y otros colaboradores.\n"
                              f"Se distribuye sin modificar. Código fuente: {CODIGO_QT}\n"
                              "Qt lleva dentro otras bibliotecas libres (FreeType, HarfBuzz, PCRE2, libpng, libjpeg-turbo, "
                              "zlib...),\ncada una con su propia licencia y sus avisos: "
                              f"https://doc.qt.io/qt-6/licenses-used-in-qt.html\n\n{lgpl}"})
    # Python también va dentro del .exe, pero no es un paquete del venv. Su LICENSE.txt trae además las
    # licencias de lo que lleva dentro (OpenSSL, libffi, bzip2...) y las condiciones de las DLL de Microsoft
    licencia_python = Path(sys.base_prefix) / "LICENSE.txt"
    if licencia_python.is_file():
        paquetes.append({"nombre": "Python", "version": ".".join(map(str, sys.version_info[:3])), "tipo": "PSF-2.0",
                         "texto": licencia_python.read_text(encoding="utf-8", errors="replace").strip()})
    else:
        print(f"Aviso: no está {licencia_python}: THIRD_PARTY_NOTICES.txt queda sin la licencia de Python.")
    filas = sorted(((p["nombre"], p["version"], p["tipo"], p["texto"]) for p in paquetes),
                   key=lambda x: x[0].lower())

    ancho = APP["ANCHO_DOC"]

    def titulo_doc(texto: str) -> str:            # igual que en la pestaña «Licencias»
        return "=" * ancho + "\n" + texto.center(ancho) + "\n" + "=" * ancho

    linea = "=" * 72
    partes = [linea, "AVISOS DE TERCEROS / THIRD-PARTY NOTICES".center(72), linea, "",
              f"{APP['APP_NOMBRE']} {APP['APP_VERSION']} · {COPYRIGHT}",
              f"Código fuente: {APP['APP_REPO']}", "",
              "Este programa incluye los componentes de terceros de abajo, cada uno con su licencia.",
              "PySide6 y Qt se usan bajo la GNU LGPL v3 y van sin modificar, en archivos separados (carpetas PySide6 y",
              "shiboken6) que se pueden reemplazar por otra versión compatible. En la versión de un solo .exe van dentro",
              "de él: para cambiarlos, se vuelve a compilar con el código fuente de la app, que es público.",
              "Robocopy, PowerShell y winget son programas de Windows que la app solo ejecuta: no van incluidos.",
              ""]
    # Desde aquí, exactamente el documento de la pestaña «Licencias»
    partes += [titulo_doc("LICENSE INFORMATION DOCUMENT"), ""]
    partes.append(APP["ENCABEZADO_LICENCIAS"].format(app="esta aplicación").strip())
    partes += ["", "", titulo_doc("SUMMARY OF INCLUDED PACKAGES"), ""]
    partes += [f"{nombre}=={version}" for nombre, version, _, _ in filas]
    partes += ["", "", titulo_doc("DETAILED LICENSE TEXTS"), ""]
    for nombre, version, tipo, texto in filas:
        partes += [f"--- {nombre} ({version}) ---", f"License Type: {tipo}", "", texto, "", "-" * ancho, ""]
    with open(AVISOS, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write("\n".join(partes).rstrip() + "\n")
    print(f"Avisos de terceros: {len(filas)} componentes, Python incluido ({AVISOS.stat().st_size // 1024} KB)")
    return AVISOS


def copiar_documentos_legales(carpeta: Path):
    """Las licencias (GPL y LGPL), THIRD_PARTY_NOTICES.txt y el aviso del logo y avatar, a la vista junto al .exe."""
    for archivo in (LICENCIA, LICENCIA_LGPL, AVISOS, LICENCIA_IMAGENES):
        if archivo.exists():
            shutil.copy2(archivo, carpeta / archivo.name)


def quitar_sobrantes(carpeta: Path):
    for nombre in SOBRANTES:
        for archivo in carpeta.rglob(nombre):
            archivo.unlink()
            print(f"  quitado {archivo.relative_to(carpeta)}")


# ─── PyInstaller ────────────────────────────────────────────────────────────

def escribir_version_info() -> Path:
    v = ", ".join(version_windows())
    ruta = TRABAJO / "version_info.txt"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(filevers=({v}), prodvers=({v}), mask=0x3f, flags=0x0, OS=0x4, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('040a04B0', [
        StringStruct('CompanyName', '{AUTOR_EXE}'),
        StringStruct('FileDescription', '{APP['APP_NOMBRE']}'),
        StringStruct('FileVersion', '{APP['APP_VERSION']}'),
        StringStruct('InternalName', '{NOMBRE_EXE}'),
        StringStruct('LegalCopyright', '{COPYRIGHT}'),
        StringStruct('OriginalFilename', '{NOMBRE_EXE}.exe'),
        StringStruct('ProductName', '{APP['APP_NOMBRE']}'),
        StringStruct('ProductVersion', '{APP['APP_VERSION']}')])
    ]),
    VarFileInfo([VarStruct('Translation', [1034, 1200])])
  ]
)
""", encoding="utf-8")
    return ruta


def compilar_pyinstaller() -> Path:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller no está instalado:  ejecuta build_env.bat")
    destino = DIST / "pyinstaller"
    exe = destino / f"{NOMBRE_EXE}.exe" if ONEFILE else destino / NOMBRE_EXE / f"{NOMBRE_EXE}.exe"
    borrar(exe if ONEFILE else exe.parent)
    cmd = [sys.executable, "-m", "PyInstaller", str(FUENTE),
           "--name", NOMBRE_EXE, "--noconfirm", "--clean",
           "--distpath", str(destino),
           "--workpath", str(TRABAJO / "pyinstaller"), "--specpath", str(TRABAJO / "pyinstaller"),
           "--version-file", str(escribir_version_info()),
           "--add-data", f"{LICENCIA}{os.pathsep}.",
           "--add-data", f"{AVISOS}{os.pathsep}.",
           "--onefile" if ONEFILE else "--onedir",
           "--console" if CONSOLA else "--windowed"]
    if ICONO.exists():
        cmd += ["--icon", str(ICONO)]
    if RECURSOS.is_dir():
        cmd += ["--add-data", f"{RECURSOS}{os.pathsep}recursos"]
    for modulo in EXCLUIR:
        cmd += ["--exclude-module", modulo]
    print(f"\n=== PyInstaller ({'un solo .exe' if ONEFILE else 'carpeta'}) ===")
    if subprocess.run(cmd, cwd=RAIZ).returncode != 0:
        sys.exit("PyInstaller falló.")
    if not ONEFILE:
        quitar_sobrantes(exe.parent)
    copiar_documentos_legales(exe.parent)
    print(f"Listo: {exe}  ({tamano_mb(exe if ONEFILE else exe.parent):.0f} MB)")
    return exe


# ─── Firma digital ──────────────────────────────────────────────────────────

INNO = RAIZ / "Instalador" / "innoF.iss"        # no va en el repositorio: solo existe en la PC de quien publica


def herramienta_de_firma() -> tuple[str, str] | None:
    """
    (nombre, comando) de la herramienta de firma de Inno Setup con la que también se firma el instalador:
    la de «SignTool=» en Instalador\\innoF.iss, o la de la variable UTILIDADES_FIRMA. None si no hay.
    """
    nombre = os.environ.get("UTILIDADES_FIRMA")
    if not nombre and INNO.is_file():
        m = re.search(r"(?im)^[ \t]*SignTool[ \t]*=[ \t]*(\S+)", INNO.read_text(encoding="utf-8", errors="replace"))
        nombre = m.group(1) if m else None
    if not nombre or os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Jordan Russell\Inno Setup\SignTools") as clave:
            for i in range(winreg.QueryInfoKey(clave)[1]):
                definicion = str(winreg.EnumValue(clave, i)[1])     # «nombre=comando»
                n, _, comando = definicion.partition("=")
                if n.strip().lower() == nombre.lower() and comando.strip():
                    return n.strip(), comando.strip()
    except OSError:
        pass
    return None


def comando_de_firma(comando: str, archivo: Path) -> str:
    """El comando de Inno Setup con sus marcas resueltas: $q = comillas, $f = el archivo, $p = parámetros, $$ = $."""
    return (comando.replace("$$", "\0").replace("$q", '"').replace("$f", f'"{archivo}"').replace("$p", "")
            .replace("\0", "$"))


def firmar(exe: Path):
    """Firma el .exe con la misma herramienta que firma el instalador (si la hay)."""
    if "--sin-firma" in sys.argv:
        print("Firma: omitida (--sin-firma).")
        return
    herramienta = herramienta_de_firma()
    if herramienta is None:
        print("Firma: no hay herramienta de firma de Inno Setup en esta PC; el .exe queda sin firmar.")
        return
    nombre, comando = herramienta
    print(f"\nFirmando {exe.name} con «{nombre}»...")
    try:
        r = subprocess.run(comando_de_firma(comando, exe), timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        sys.exit(f"La firma falló: {e}. Para compilar sin firmar: python compilar.py --sin-firma")
    if r.returncode != 0:
        sys.exit(f"La firma falló (código {r.returncode}). Para compilar sin firmar: python compilar.py --sin-firma")
    print("Firmado.")


# ─── Autoprueba ─────────────────────────────────────────────────────────────

def autoprueba(exe: Path, intento: int = 1) -> bool:
    print(f"\nAutoprueba de {exe.name} (sin ventana, con configuración temporal)...")
    datos = Path(tempfile.mkdtemp(prefix="utilidades_autoprueba_"))
    try:
        codigo = subprocess.run([str(exe), "--autoprueba"], env=dict(os.environ, UTILIDADES_DATOS=str(datos)),
                                timeout=600).returncode
        informe = datos / "autoprueba.json"
        if not informe.exists():
            print(f"Autoprueba: FALLÓ, el .exe no dejó informe (código {codigo}).")
            print("Si el antivirus mostró un aviso, lo más probable es que lo cerrara él: vuelve a compilar.")
            return False
        d = json.loads(informe.read_text(encoding="utf-8"))
        for nombre, r in d["pruebas"].items():
            extra = {k: v for k, v in r.items() if k != "ok"}
            print(f"  {'OK   ' if r['ok'] else 'FALLO'} {nombre}  {json.dumps(extra, ensure_ascii=False)}")
        print(f"Autoprueba: {d['resultado']} ({d['ejecucion']}, Python {d['python']}, Qt {d['qt']})")
        fallos = [n for n, r in d["pruebas"].items() if not r["ok"]]
        if fallos == ["interfaz_sin_congelarse"] and intento == 1:
            # Un .exe recién compilado y sin firma lo revisa el antivirus la primera vez que lanza
            # procesos (Avast llega a pausar todo el programa unos segundos): se repite una vez.
            print("Solo falló la medición de congelamiento: suele ser el antivirus revisando un .exe nuevo. "
                  "Se repite la autoprueba...")
            return autoprueba(exe, intento=2)
        return codigo == 0
    except subprocess.TimeoutExpired:
        print("Autoprueba: el .exe no terminó a tiempo.")
        return False
    finally:
        shutil.rmtree(datos, ignore_errors=True)


def main():
    # «pyinstaller» como primer argumento se acepta igual (así se llamaba antes)
    desconocidos = [a for a in sys.argv[1:] if not a.startswith("--") and a.lower() != "pyinstaller"]
    if desconocidos or "--help" in sys.argv:
        print(__doc__)
        sys.exit(2)
    print(f"{APP['APP_NOMBRE']} {APP['APP_VERSION']}")
    if not LICENCIA.exists():
        sys.exit("Falta el archivo LICENSE en la raíz del proyecto.")
    if not LICENCIA_LGPL.exists():
        sys.exit(f"Falta recursos\\{LICENCIA_LGPL.name}: sin él no se puede distribuir PySide6 ni Qt.")
    preparar_icono()
    escribir_avisos_de_terceros()
    exe = compilar_pyinstaller()
    firmar(exe)
    if "--sin-prueba" not in sys.argv and not autoprueba(exe):
        sys.exit(1)


if __name__ == "__main__":
    main()
