# =============================================================================
#  Utilidades de archivos
#  Copyright (C) 2026  Kevin González (DoMiNaTh0R)
#  SPDX-License-Identifier: GPL-3.0-or-later
#
#  Este programa es software libre: puedes redistribuirlo y/o modificarlo bajo
#  los términos de la Licencia Pública General de GNU publicada por la Free
#  Software Foundation, ya sea la versión 3 de la Licencia o (a tu elección)
#  cualquier versión posterior.
#
#  Este programa se distribuye con la esperanza de que sea útil, pero SIN
#  NINGUNA GARANTÍA; ni siquiera la garantía implícita de COMERCIABILIDAD o
#  IDONEIDAD PARA UN PROPÓSITO PARTICULAR. Consulta la Licencia Pública General
#  de GNU para más detalles.
#
#  Deberías haber recibido una copia de la Licencia Pública General de GNU junto
#  con este programa (archivo LICENSE). Si no, visita <https://www.gnu.org/licenses/>.
#
#  El logo y el avatar (recursos/logo_app.png, app.ico y avatar_DoMiN.jpg) NO
#  están bajo la GPL: tienen condiciones propias. Ver
#  recursos/LICENCIA_LOGO_Y_AVATAR.txt.
#
#  Código fuente: https://github.com/DoMiNaTh0R/UTILIDADES-ARCHIVOS-PYTHON
# =============================================================================
"""
utilidades_archivos.py — Utilidades de archivos en una sola ventana (PySide6).

Pestañas:
    1. Copiar            Robocopy con exclusiones editables, sesiones guardadas y salida en vivo.
    2. Organizar         Escanea una carpeta (recursivo), cuenta por extensión y mueve/copia
                         las extensiones elegidas a <destino>/<extensión>/.
    3. Listar rutas      Genera un .txt con las rutas de archivos y/o carpetas (recursivo),
                         con filtro de extensiones y carpetas a ignorar.
    4. Info entorno      Versiones de paquetes de un venv o del Python global -> requirements.txt.
    5. Licencias         THIRD_PARTY_NOTICES.txt con las licencias de un venv o del Python global.
    6. Actualizaciones   winget upgrade: revisa que winget y sus orígenes sean los oficiales,
                         verifica SHA256 y firma (PowerShell), actualiza uno por uno y hace un reporte.
    7. Acerca de         Versión, creador, licencia y datos de la app. Busca versiones nuevas en GitHub
                         y la actualiza (descarga comprobada + instalador de Inno Setup en silencio).

La configuración (tema, sesiones guardadas, último venv...) y los registros viven en
%LOCALAPPDATA%\\DEUS MACHINA\\UtilidadesArchivos (utilidades_config.json y registros\\), igual con el
código fuente que con el .exe compilado.

Requisitos: Python 3.10+ y PySide6  (pip install PySide6-Essentials)

Se compila con PyInstaller (ver INSTALL.md y compilar.py). Tras compilar:
    UtilidadesArchivos.exe --autoprueba    prueba sin ventana y deja autoprueba.json
"""

from __future__ import annotations

import bisect
import codecs
import copy
import fnmatch
import html
import json
import math
import ntpath
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.parse
from array import array
from collections import defaultdict, deque
from pathlib import Path

from PySide6 import __version__ as PYSIDE_VERSION
from PySide6.QtCore import (QByteArray, QElapsedTimer, QEvent, QObject, QProcess, QSize, Qt, QThread, QTimer, QUrl,
                            Signal, qVersion)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QIcon, QPainter,
                           QPainterPath, QPalette, QPixmap, QTextCharFormat, QTextCursor)
from PySide6.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QApplication, QBoxLayout, QButtonGroup,
                               QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton,
                               QRadioButton, QScrollArea, QSizePolicy, QSpinBox,
                               QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem,
                               QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

# Datos de la app: los scripts de compilación los leen de aquí (sin importar PySide6)
APP_NOMBRE = "Utilidades de archivos"
APP_ID = "UtilidadesArchivos"            # nombre del .exe y de su carpeta de datos
APP_EDITOR = "DEUS MACHINA"              # carpeta del editor en %LOCALAPPDATA%: los datos van en <editor>\<APP_ID>
APP_VERSION = "1.4.0"
APP_AUTOR = "DoMiNaTh0R"
APP_AUTOR_NOMBRE = "Kevin González"
APP_ANIO = "2026"
APP_REPO = "https://github.com/DoMiNaTh0R/UTILIDADES-ARCHIVOS-PYTHON"
APP_LICENCIA = "GNU GPL v3"
APP_USER_MODEL_ID = "DoMiNaTh0R.UtilidadesArchivos"

ES_WINDOWS = sys.platform.startswith("win")


# ─── Rutas (código fuente, PyInstaller y Nuitka) ────────────────────────────

def forma_de_ejecucion() -> str:
    if getattr(sys, "frozen", False):
        return "PyInstaller"
    if "__compiled__" in globals():
        return "Nuitka"
    return "Código fuente"


def carpeta_app() -> Path:
    """Carpeta real del script o del .exe (en un onefile, la del .exe, no la temporal)."""
    if getattr(sys, "frozen", False):                      # PyInstaller
        return Path(sys.executable).resolve().parent
    compilado = globals().get("__compiled__")
    if compilado is not None:                              # Nuitka: __file__ apunta a la
        contenedora = getattr(compilado, "containing_dir", None)   # carpeta de extracción
        if contenedora:
            return Path(contenedora)
        return Path(sys.argv[0]).resolve().parent
    return Path(__file__).resolve().parent


def carpeta_recursos() -> Path:
    """recursos\\ (logo, avatar, icono): dentro del paquete compilado o junto al script."""
    meipass = getattr(sys, "_MEIPASS", None)
    base = Path(meipass) if meipass else Path(__file__).resolve().parent
    return base / "recursos"


def recurso(nombre: str) -> Path:
    return carpeta_recursos() / nombre


def archivo_legal(nombre: str) -> Path | None:
    """LICENSE o THIRD_PARTY_NOTICES.txt: junto al .exe, dentro del paquete compilado o en la raíz del proyecto."""
    candidatos = [carpeta_app() / nombre, carpeta_recursos().parent / nombre, carpeta_recursos() / nombre,
                  Path(__file__).resolve().parent / nombre, Path(__file__).resolve().parent.parent / nombre]
    return next((c for c in candidatos if c.is_file()), None)


def carpeta_local() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))


def carpeta_datos() -> Path:
    """
    Dónde van la configuración, los registros y fallo_grave.log:
    %LOCALAPPDATA%\\DEUS MACHINA\\UtilidadesArchivos, igual con el código fuente que con el .exe.
    La variable UTILIDADES_DATOS la cambia (la usa la autoprueba).
    """
    if os.environ.get("UTILIDADES_DATOS"):
        return Path(os.environ["UTILIDADES_DATOS"])
    if "--autoprueba" in sys.argv:          # nunca toca tu configuración real
        return Path(tempfile.gettempdir()) / f"{APP_ID}_autoprueba"
    return carpeta_local() / APP_EDITOR / APP_ID


CARPETA_DATOS = carpeta_datos()
CONFIG_PATH = CARPETA_DATOS / "utilidades_config.json"
# Hasta la 1.1.0 los datos iban directo en %LOCALAPPDATA%\UtilidadesArchivos
CARPETA_DATOS_ANTERIOR = carpeta_local() / APP_ID


def _fusionar_carpeta(origen: Path, destino: Path) -> tuple[int, list[str]]:
    """
    Mueve lo de origen a destino sin pisar nada: si algo ya existe en destino (la app nueva ya lo
    creó), se queda el de destino y el viejo no se toca. Devuelve (cuántos movió, lo que no pudo).
    """
    movidos, quedaron = 0, []
    for item in list(origen.iterdir()):
        objetivo = destino / item.name
        try:
            if not objetivo.exists():
                shutil.move(str(item), str(objetivo))
                movidos += 1
            elif item.is_dir() and objetivo.is_dir():
                m, q = _fusionar_carpeta(item, objetivo)
                movidos, quedaron = movidos + m, quedaron + q
                try:
                    item.rmdir()                # solo si quedó vacía
                except OSError:
                    pass
            else:
                quedaron.append(str(item))
        except OSError:
            quedaron.append(str(item))          # en uso (ej. otra copia de la app abierta)
    return movidos, quedaron


def mover_datos_a_carpeta_nueva() -> tuple[str, str] | None:
    """
    La primera vez que abre esta versión, mueve %LOCALAPPDATA%\\UtilidadesArchivos a
    %LOCALAPPDATA%\\DEUS MACHINA\\UtilidadesArchivos. Si DEUS MACHINA ya existe se usa tal cual: de lo
    que tenga dentro solo se toca la carpeta UtilidadesArchivos. Devuelve (tipo, mensaje) para el
    registro, o None si no había nada que mover.
    """
    if os.environ.get("UTILIDADES_DATOS") or "--autoprueba" in sys.argv:
        return None
    viejo, nuevo = CARPETA_DATOS_ANTERIOR, CARPETA_DATOS
    if not viejo.is_dir() or norm(viejo) == norm(nuevo):
        return None
    try:
        nuevo.parent.mkdir(parents=True, exist_ok=True)         # DEUS MACHINA: se crea solo si no existe
        if not nuevo.exists():
            try:
                os.rename(viejo, nuevo)                         # misma unidad: se mueve de un solo paso
                return "ok", f"Los datos de la app (configuración, sesiones y registros) se movieron a «{nuevo}»."
            except OSError:
                pass                                            # algo abierto dentro: se mueve uno por uno
        nuevo.mkdir(exist_ok=True)
        movidos, quedaron = _fusionar_carpeta(viejo, nuevo)
        try:
            viejo.rmdir()
        except OSError:
            pass
    except OSError as e:
        return "aviso", f"No se pudieron mover los datos de «{viejo}» a «{nuevo}»: {e}"
    if not movidos:
        return None                 # lo que queda ya estaba en la carpeta nueva: no se avisa en cada arranque
    if quedaron:
        return "aviso", (f"Los datos de la app se movieron a «{nuevo}», salvo {len(quedaron)} elemento(s) que se "
                         f"quedaron en «{viejo}» (ya existían en la carpeta nueva o estaban en uso).")
    return "ok", f"Los datos de la app (configuración, sesiones y registros) se movieron a «{nuevo}»."


def migrar_datos_viejos():
    """
    Hasta ahora la configuración y los registros se guardaban junto al script o al .exe.
    La primera vez que la app usa %LOCALAPPDATA% se copian ahí (los originales no se tocan).
    """
    if os.environ.get("UTILIDADES_DATOS") or "--autoprueba" in sys.argv or CONFIG_PATH.exists():
        return
    viejo = carpeta_app()
    if viejo.resolve() == CARPETA_DATOS.resolve():
        return
    try:
        if (viejo / "utilidades_config.json").is_file():
            CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
            shutil.copy2(viejo / "utilidades_config.json", CONFIG_PATH)
        if (viejo / "registros").is_dir():
            destino = CARPETA_DATOS / "registros"
            destino.mkdir(parents=True, exist_ok=True)
            for archivo in (viejo / "registros").iterdir():
                if archivo.is_file() and not (destino / archivo.name).exists():
                    shutil.copy2(archivo, destino / archivo.name)
    except OSError:
        pass


# ═════════════════════════════════════════════════════════════════════════════
# DESIGN TOKENS
# ═════════════════════════════════════════════════════════════════════════════

SPACING_XS = 4
SPACING_SM = 8
SPACING_MD = 16
SPACING_LG = 24

RADIUS_SM = 2
RADIUS_DEFAULT = 4
RADIUS_LG = 8

TXT_HEADLINE_MD = 20
TXT_HEADLINE_SM = 16
TXT_BODY_MD = 14
TXT_BODY_SM = 13
TXT_LABEL_MD = 12

# Se eligen en tiempo de ejecución la primera fuente instalada de cada lista
FUENTES_CUERPO = ["Inter", "Segoe UI", "Noto Sans", "Helvetica Neue", "Arial"]
FUENTES_TITULO = ["Hanken Grotesk", "Segoe UI Semibold", "Segoe UI", "Noto Sans", "Arial"]
FUENTES_MONO = ["Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", "Courier New"]

PALETAS = {
    "claro": {
        "bg": "#faf9ff",
        "superficie": "#ffffff",
        "superficie_baja": "#f1f3ff",
        "superficie_alta": "#e1e8ff",
        "borde": "#c3c6d6",
        "borde_fuerte": "#737685",
        "texto": "#051a3e",
        "texto_suave": "#434654",
        "primario": "#003d9b",
        "primario_hover": "#0052cc",
        "sobre_primario": "#ffffff",
        "primario_suave": "#dae2ff",
        "texto_primario_suave": "#003d9b",
        "peligro": "#ba1a1a",
        "peligro_hover": "#93000a",
        "sobre_peligro": "#ffffff",
        "deshabilitado_bg": "#eceef6",
        "deshabilitado_texto": "#9a9daa",
        "consola_bg": "#ffffff",
        "tooltip_bg": "#1d3054",
        "tooltip_texto": "#edf0ff",
    },
    "oscuro": {
        "bg": "#0B121F",
        "superficie": "#161C27",
        "superficie_baja": "#1E2738",
        "superficie_alta": "#252D3D",
        "borde": "#2c3548",
        "borde_fuerte": "#3d4560",
        "texto": "#edf0ff",
        "texto_suave": "#9ca3b8",
        "primario": "#b2c5ff",
        "primario_hover": "#c9d6ff",
        "sobre_primario": "#002a6b",
        "primario_suave": "#0040a2",
        "texto_primario_suave": "#edf0ff",
        "peligro": "#ffb4ab",
        "peligro_hover": "#ffdad6",
        "sobre_peligro": "#690005",
        "deshabilitado_bg": "#1a2130",
        "deshabilitado_texto": "#5b6378",
        "consola_bg": "#0f1622",
        "tooltip_bg": "#edf0ff",
        "tooltip_texto": "#0B121F",
    },
}

# Colores del registro: tonos medios que se leen bien en ambos temas
COLOR_LOG = {
    "ok": "#2e9d5b",
    "aviso": "#d08700",
    "error": "#e5484d",
    "titulo": "#4c7dff",
    "suave": "#8a90a2",
    "destaca": "#9b6dff",       # el resultado que más importa (ej. cómo queda el destino)
}


def elegir_fuente(candidatas: list[str]) -> str:
    disponibles = set(QFontDatabase.families())
    for nombre in candidatas:
        if nombre in disponibles:
            return nombre
    return QApplication.font().family()


# Iconos de línea (cuadro de 24×24) del menú lateral y del registro
TRAZOS_ICONOS = {
    "copiar": "M9 9h11v11H9z M5 15H4V4h11v1",
    "organizar": "M3 6.5h6l2 2.5h10v10.5H3z",
    "rutas": "M9 6h11 M9 12h11 M9 18h11 M4.5 6h.01 M4.5 12h.01 M4.5 18h.01",
    "entorno": "M5 7l5 5-5 5 M12.5 17.5H19",
    "licencias": "M6 3h8l4 4v14H6z M14 3v4h4 M9 12h6 M9 16h6",
    "actualizar": "M20 11a8 8 0 0 0-14.3-4L3 9.5 M3 4.5v5h5 M4 13a8 8 0 0 0 14.3 4L21 14.5 M21 19.5v-5h-5",
    "acerca": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z M12 11v5.5 M12 7.5h.01",
    "sol": ("M12 8a4 4 0 1 0 0 8a4 4 0 0 0 0-8z M12 2.5v2 M12 19.5v2 M2.5 12h2 M19.5 12h2 M5.3 5.3l1.4 1.4 "
            "M17.3 17.3l1.4 1.4 M5.3 18.7l1.4-1.4 M17.3 6.7l1.4-1.4"),
    "luna": "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z",
    "plegado": "M9 6l6 6-6 6",
    "desplegado": "M6 9l6 6 6-6",
    "registro": "M4 5h16v14H4z M8 10l2.5 2.5L8 15 M13 15h3.5",
    "buscar": "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 0 0 0-13z M15.5 15.5L20.5 20.5",
    "seguridad": "M12 3l7.5 3v5.5c0 4.5-3 7.8-7.5 9.5c-4.5-1.7-7.5-5-7.5-9.5V6z M8.8 12l2.3 2.3L15.4 10",
    "instalar": "M12 4v10.5 M7.5 10.5L12 15l4.5-4.5 M4.5 19.5h15",
    "terminar": "M6 21V4 M6 4.5h12l-2.5 4l2.5 4H6",
    "ignorar": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 0 0 0-17z M6.2 6.2l11.6 11.6",
    "firma": "M4 20h16 M5 16l1-4L15.5 2.5l3 3L9 15z",
}
ICONOS_TEMA: dict[str, str] = {}        # nombre → .svg del tema en uso (los «_activo», con el color de lo elegido)


def icono(nombre: str, activo: str | None = None) -> QIcon:
    """Icono de línea del tema en uso; «activo» es el que se ve con el botón marcado."""
    ic = QIcon(ICONOS_TEMA.get(nombre, ""))
    if activo:
        ic.addFile(ICONOS_TEMA.get(activo, ""), QSize(), QIcon.Mode.Normal, QIcon.State.On)
    return ic


def preparar_iconos(p: dict, tema: str) -> dict:
    """Escribe los SVG del tema en una carpeta temporal, para usarlos en QSS y en los botones."""
    carpeta = Path(tempfile.gettempdir()) / "utilidades_archivos_iconos"
    carpeta.mkdir(parents=True, exist_ok=True)
    trazos = {
        "check": ("M5 12.5l4.5 4.5L19 7.5", p["sobre_primario"]),
        "abajo": ("M6 9l6 6 6-6", p["texto_suave"]),
        "arriba": ("M6 15l6-6 6 6", p["texto_suave"]),
    }
    svgs = {nombre: (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="3" '
                     'stroke-linecap="round" stroke-linejoin="round"/>')
            for nombre, (d, color) in trazos.items()}
    for nombre, d in TRAZOS_ICONOS.items():
        for sufijo, color in (("", p["texto_suave"]), ("_activo", p["texto_primario_suave"])):
            svgs[f"linea_{nombre}{sufijo}"] = (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.9" '
                                               'stroke-linecap="round" stroke-linejoin="round"/>')
    # Engranaje (botón de opciones): contorno con 8 dientes y el agujero del centro
    svgs["engranaje"] = (f'<path d="{ruta_engranaje()}" fill="{p["texto_suave"]}" fill-rule="evenodd" '
                         f'stroke="{p["texto_suave"]}" stroke-width="1" stroke-linejoin="round"/>')
    for nombre, x, fondo, borde, bola in (
            ("interruptor_no", 11, p["superficie_alta"], p["borde_fuerte"], p["texto_suave"]),
            ("interruptor_si", 27, p["primario"], p["primario"], p["sobre_primario"]),
            ("interruptor_no_gris", 11, p["deshabilitado_bg"], p["borde"], p["borde"]),
            ("interruptor_si_gris", 27, p["borde"], p["borde"], p["deshabilitado_texto"])):
        svgs[nombre] = (f'<rect x="1" y="1" width="36" height="20" rx="10" fill="{fondo}" stroke="{borde}" '
                        f'stroke-width="1.5"/><circle cx="{x}" cy="11" r="6" fill="{bola}"/>')
    rutas = {}
    for nombre, cuerpo in svgs.items():
        w, h = (38, 22) if nombre.startswith("interruptor") else (24, 24)
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{cuerpo}</svg>'
        ruta = carpeta / f"{nombre}_{tema}.svg"
        try:
            ruta.write_text(svg, encoding="utf-8")
        except OSError:
            pass
        rutas[nombre] = ruta.as_posix()
    ICONOS_TEMA.update({n.removeprefix("linea_"): r for n, r in rutas.items() if n.startswith("linea_")})
    return rutas


def ruta_engranaje(dientes: int = 8, r_ext: float = 10.5, r_int: float = 7.8, r_hueco: float = 3.2) -> str:
    paso = 2 * math.pi / dientes
    puntos = []
    for i in range(dientes):
        a = i * paso - math.pi / 2
        for desfase, r in ((-0.29, r_int), (-0.15, r_ext), (0.15, r_ext), (0.29, r_int)):
            puntos.append((12 + r * math.cos(a + desfase * paso), 12 + r * math.sin(a + desfase * paso)))
    contorno = "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in puntos) + " Z"
    hueco = (f"M{12 + r_hueco:.2f} 12 A{r_hueco} {r_hueco} 0 1 0 {12 - r_hueco:.2f} 12 "
             f"A{r_hueco} {r_hueco} 0 1 0 {12 + r_hueco:.2f} 12 Z")
    return f"{contorno} {hueco}"


def construir_qss(p: dict, ic: dict, f_cuerpo: str, f_titulo: str, f_mono: str) -> str:
    return f"""
QWidget {{
    color: {p['texto']};
    font-family: '{f_cuerpo}';
    font-size: {TXT_BODY_MD}px;
}}
QMainWindow, QDialog, QMessageBox, QInputDialog {{ background-color: {p['bg']}; }}
QWidget#raiz, QWidget#contenidoScroll, QWidget#pagina {{ background-color: {p['bg']}; }}

/* ─── Menú lateral ───────────────────────────────── */
QFrame#menuLateral {{ background-color: {p['superficie']}; border: none; border-right: 1px solid {p['borde']}; }}
QFrame#lineaMenu {{ background-color: {p['borde']}; border: none; min-height: 1px; max-height: 1px; }}
QLabel[class="grupo-menu"] {{
    font-size: 11px; font-weight: 600; color: {p['texto_suave']}; padding: 12px 12px 3px 12px;
}}
QPushButton[class="menu"] {{
    background: transparent; border: none; border-radius: {RADIUS_LG}px; text-align: left;
    padding: 8px 12px; font-size: {TXT_BODY_SM}px; font-weight: 600; color: {p['texto_suave']};
}}
QPushButton[class="menu"]:hover {{ background-color: {p['superficie_baja']}; color: {p['texto']}; }}
QPushButton[class="menu"]:focus {{ border: 1px solid {p['borde_fuerte']}; padding: 7px 11px; }}
QPushButton[class="menu"]:checked {{ background-color: {p['primario_suave']}; color: {p['texto_primario_suave']}; }}
QLabel[class="insignia"] {{
    background-color: {p['primario']}; color: {p['sobre_primario']}; border-radius: 9px;
    font-size: 11px; font-weight: 700; padding: 0 6px; min-height: 18px; max-height: 18px; min-width: 8px;
}}

/* ─── Textos ─────────────────────────────────────── */
QLabel {{ background: transparent; }}
QLabel[class="titulo-pagina"] {{
    font-family: '{f_titulo}';
    font-size: {TXT_HEADLINE_MD}px;
    font-weight: 600;
}}
QLabel[class="titulo-card"] {{
    font-family: '{f_titulo}';
    font-size: {TXT_HEADLINE_SM}px;
    font-weight: 600;
}}
QLabel[class="etiqueta"] {{
    font-size: {TXT_LABEL_MD}px;
    font-weight: 600;
    color: {p['texto_suave']};
}}
QLabel[class="suave"] {{ color: {p['texto_suave']}; font-size: {TXT_BODY_SM}px; }}
QLabel[class="aviso"] {{ color: {COLOR_LOG['aviso']}; font-size: {TXT_LABEL_MD}px; font-weight: 600; }}
QLabel[class="ok"] {{ color: {COLOR_LOG['ok']}; font-size: {TXT_LABEL_MD}px; font-weight: 600; }}
QLabel[class="comando"] {{
    font-family: '{f_mono}';
    font-size: {TXT_LABEL_MD}px;
    background-color: {p['superficie_baja']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_DEFAULT}px;
    padding: {SPACING_SM}px;
}}
QLabel[class="dato"] {{ font-weight: 600; }}
QLabel[class="error-texto"] {{ color: {COLOR_LOG['error']}; font-weight: 700; }}
QLabel[class="chip-ok"], QLabel[class="chip-aviso"], QLabel[class="chip-error"], QLabel[class="chip-info"],
QLabel[class="chip-primario"] {{
    font-size: {TXT_LABEL_MD}px;
    font-weight: 600;
    border-radius: 12px;
    padding: 4px {SPACING_MD - 4}px;
}}
QLabel[class="chip-ok"] {{ color: {COLOR_LOG['ok']}; background-color: rgba(46, 157, 91, 0.14);
    border: 1px solid rgba(46, 157, 91, 0.45); }}
QLabel[class="chip-aviso"] {{ color: {COLOR_LOG['aviso']}; background-color: rgba(208, 135, 0, 0.14);
    border: 1px solid rgba(208, 135, 0, 0.45); }}
QLabel[class="chip-error"] {{ color: {COLOR_LOG['error']}; background-color: rgba(229, 72, 77, 0.14);
    border: 1px solid rgba(229, 72, 77, 0.45); }}
QLabel[class="chip-info"] {{ color: {p['texto_suave']}; background-color: {p['superficie_baja']};
    border: 1px solid {p['borde']}; }}
QLabel[class="chip-primario"] {{ color: {p['texto_primario_suave']}; background-color: {p['primario_suave']};
    border: 1px solid {p['primario_suave']}; }}
QLabel[class="version"] {{
    font-size: {TXT_LABEL_MD}px;
    font-weight: 600;
    color: {p['texto_primario_suave']};
    background-color: {p['primario_suave']};
    border-radius: {RADIUS_DEFAULT}px;
    padding: 2px {SPACING_SM}px;
}}
QLabel[class="autor"] {{
    font-family: '{f_titulo}';
    font-size: {TXT_HEADLINE_SM}px;
    font-weight: 700;
}}

/* ─── Cards ──────────────────────────────────────── */
QFrame[class="card"] {{
    background-color: {p['superficie']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_LG}px;
}}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget#qt_scrollarea_viewport {{ background: transparent; }}

/* ─── Botones ────────────────────────────────────── */
QPushButton {{
    font-size: {TXT_LABEL_MD}px;
    font-weight: 600;
    padding: {SPACING_SM}px {SPACING_MD}px;
    border-radius: {RADIUS_DEFAULT}px;
    border: 1px solid {p['borde']};
    background-color: {p['superficie']};
    color: {p['texto']};
    min-height: 16px;
}}
QPushButton:hover {{ background-color: {p['superficie_baja']}; border-color: {p['borde_fuerte']}; }}
QPushButton:pressed {{ background-color: {p['superficie_alta']}; }}
QPushButton:focus {{ border-color: {p['primario']}; }}
QPushButton:disabled {{
    color: {p['deshabilitado_texto']};
    border-color: {p['borde']};
    background-color: {p['deshabilitado_bg']};
}}
QPushButton[class="primario"] {{
    background-color: {p['primario']};
    color: {p['sobre_primario']};
    border: 1px solid {p['primario']};
}}
QPushButton[class="primario"]:hover {{ background-color: {p['primario_hover']}; border-color: {p['primario_hover']}; }}
QPushButton[class="primario"]:pressed {{ background-color: {p['primario']}; }}
QPushButton[class="primario"]:disabled {{
    background-color: {p['deshabilitado_bg']};
    color: {p['deshabilitado_texto']};
    border-color: {p['borde']};
}}
QPushButton[class="fantasma"] {{
    background-color: {p['superficie_alta']};
    border: 1px solid {p['superficie_alta']};
    color: {p['texto']};
    padding: {SPACING_SM}px {SPACING_SM + SPACING_XS}px;
}}
QPushButton[class="fantasma"]:hover {{ background-color: {p['borde']}; border-color: {p['borde']}; }}
QPushButton[class="fantasma"]:pressed {{ background-color: {p['primario_suave']}; color: {p['texto_primario_suave']}; }}
QPushButton[class="fantasma"]:focus {{ border-color: {p['primario']}; }}
QPushButton[class="fantasma"]:disabled {{
    background-color: {p['deshabilitado_bg']}; border-color: {p['deshabilitado_bg']}; color: {p['deshabilitado_texto']};
}}
QPushButton[class="en-tabla"] {{
    background: transparent;
    border: none;
    border-radius: 0;
    color: {p['primario']};
    padding: 0 {SPACING_SM}px;
    text-align: left;
    text-decoration: underline;
}}
QPushButton[class="en-tabla"]:hover {{ background-color: {p['superficie_alta']}; }}
QPushButton[class="creador"] {{
    background: transparent;
    border: 1px solid {p['borde']};
    border-radius: 16px;
    color: {p['texto']};
    padding: 3px {SPACING_MD - 4}px 3px 4px;
    text-align: left;
}}
QPushButton[class="creador"]:hover {{ background-color: {p['superficie_baja']}; border-color: {p['borde_fuerte']}; }}
QPushButton[class="peligro"] {{
    background-color: transparent;
    color: {p['peligro']};
    border: 1px solid {p['peligro']};
}}
QPushButton[class="peligro"]:hover {{ background-color: {p['peligro']}; color: {p['sobre_peligro']}; }}
QPushButton[class="peligro"]:disabled {{
    color: {p['deshabilitado_texto']};
    border-color: {p['borde']};
    background: transparent;
}}

/* ─── Entradas ───────────────────────────────────── */
QLineEdit, QSpinBox, QComboBox {{
    background-color: {p['superficie']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_DEFAULT}px;
    padding: {SPACING_XS}px {SPACING_SM}px;
    min-height: 24px;
    selection-background-color: {p['primario_suave']};
    selection-color: {p['texto_primario_suave']};
}}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover {{ border-color: {p['borde_fuerte']}; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {p['primario']}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    background-color: {p['deshabilitado_bg']};
    color: {p['deshabilitado_texto']};
}}
QComboBox::drop-down {{ border: none; width: {SPACING_LG}px; }}
QComboBox::down-arrow {{ image: url({ic['abajo']}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background-color: {p['superficie']};
    border: 1px solid {p['borde']};
    padding: {SPACING_XS}px;
    outline: none;
    selection-background-color: {p['primario_suave']};
    selection-color: {p['texto_primario_suave']};
}}
QSpinBox {{ padding-right: {SPACING_LG}px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 20px;
    border: none;
    background: transparent;
}}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-arrow {{ image: url({ic['arriba']}); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url({ic['abajo']}); width: 10px; height: 10px; }}

/* ─── Consola ────────────────────────────────────── */
QPlainTextEdit#consola {{
    font-family: '{f_mono}';
    font-size: {TXT_LABEL_MD}px;
    background-color: {p['consola_bg']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_DEFAULT}px;
    padding: {SPACING_SM}px;
    selection-background-color: {p['primario_suave']};
    selection-color: {p['texto_primario_suave']};
}}

/* ─── Listas y tablas ────────────────────────────── */
QListWidget {{
    background-color: {p['superficie_baja']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_DEFAULT}px;
    padding: {SPACING_XS}px;
    outline: none;
}}
QListWidget::item {{ padding: {SPACING_XS}px {SPACING_SM}px; border-radius: {RADIUS_DEFAULT}px; }}
QListWidget::item:hover {{ background-color: {p['superficie_alta']}; }}
QListWidget::item:selected {{
    background-color: {p['primario_suave']};
    color: {p['texto_primario_suave']};
}}
QTableWidget {{
    background-color: {p['superficie']};
    alternate-background-color: {p['superficie_baja']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_DEFAULT}px;
    gridline-color: transparent;
    outline: none;
    font-size: {TXT_BODY_SM}px;
    selection-background-color: {p['primario_suave']};
    selection-color: {p['texto_primario_suave']};
}}
QTableWidget::item {{ padding: 0 {SPACING_SM}px; }}
QHeaderView {{ background-color: {p['superficie_baja']}; border: none; }}
QHeaderView::section {{
    background-color: {p['superficie_baja']};
    color: {p['texto_suave']};
    font-size: {TXT_LABEL_MD}px;
    font-weight: 600;
    padding: {SPACING_SM}px;
    border: none;
    border-bottom: 1px solid {p['borde']};
}}
QTableCornerButton::section {{ background-color: {p['superficie_baja']}; border: none; }}

/* ─── Checkbox / radio / indicadores ─────────────── */
QCheckBox, QRadioButton {{ spacing: {SPACING_SM}px; background: transparent; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {p['deshabilitado_texto']}; }}
QCheckBox::indicator, QListWidget::indicator, QTableWidget::indicator {{
    width: 16px; height: 16px;
    border: 2px solid {p['borde_fuerte']};
    border-radius: {RADIUS_SM}px;
    background: {p['superficie']};
}}
QCheckBox::indicator:hover, QListWidget::indicator:hover, QTableWidget::indicator:hover {{
    border-color: {p['primario']};
}}
QCheckBox::indicator:checked, QListWidget::indicator:checked, QTableWidget::indicator:checked {{
    background-color: {p['primario']};
    border-color: {p['primario']};
    image: url({ic['check']});
}}
QCheckBox::indicator:disabled {{ border-color: {p['borde']}; background: {p['deshabilitado_bg']}; }}
QRadioButton::indicator {{
    width: 16px; height: 16px;
    border: 2px solid {p['borde_fuerte']};
    border-radius: 10px;
    background: {p['superficie']};
}}
QRadioButton::indicator:hover {{ border-color: {p['primario']}; }}
QRadioButton::indicator:checked {{
    border: 5px solid {p['primario']};
    background: {p['sobre_primario']};
    width: 10px; height: 10px;
}}

/* ─── Pestañas ───────────────────────────────────── */
QTabWidget::pane {{ border: none; background: {p['bg']}; }}
QTabWidget::tab-bar {{ left: {SPACING_LG}px; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    padding: {SPACING_SM + SPACING_XS}px {SPACING_MD}px;
    margin-right: {SPACING_XS}px;
    font-size: {TXT_BODY_SM}px;
    font-weight: 600;
    color: {p['texto_suave']};
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {p['primario']}; border-bottom: 2px solid {p['primario']}; }}
QTabBar::tab:hover:!selected {{ color: {p['texto']}; background: {p['superficie_baja']}; }}

/* ─── Varios ─────────────────────────────────────── */
QProgressBar {{
    background-color: {p['superficie_alta']};
    border: none;
    border-radius: {RADIUS_SM}px;
    max-height: 6px;
    min-height: 6px;
}}
QProgressBar::chunk {{ background-color: {p['primario']}; border-radius: {RADIUS_SM}px; }}
QSplitter::handle {{ background: transparent; }}
QToolTip {{
    background-color: {p['tooltip_bg']};
    color: {p['tooltip_texto']};
    border: none;
    padding: {SPACING_XS}px {SPACING_SM}px;
}}
QScrollBar:vertical {{ width: 10px; background: transparent; margin: 0; }}
QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 0; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {p['borde']};
    border-radius: 4px;
    min-height: 24px;
    min-width: 24px;
    margin: 2px;
}}
QScrollBar::handle:hover {{ background: {p['borde_fuerte']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
/* Con min-width, QMessageBox encogía los botones largos y cortaba su texto: más relleno en su lugar */
QMessageBox QPushButton {{ padding: {SPACING_SM}px {SPACING_LG}px; }}

/* ─── Menús (clic derecho: Copiar, Pegar…) ───────── */
QMenu {{
    background-color: {p['superficie']};
    color: {p['texto']};
    border: 1px solid {p['borde_fuerte']};
    padding: {SPACING_XS}px;
}}
QMenu::item {{
    background: transparent;
    padding: 6px {SPACING_LG}px 6px {SPACING_SM + SPACING_XS}px;
    border-radius: {RADIUS_DEFAULT}px;
}}
QMenu::item:selected {{ background-color: {p['primario_suave']}; color: {p['texto_primario_suave']}; }}
QMenu::item:disabled {{ color: {p['deshabilitado_texto']}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {p['borde']}; margin: {SPACING_XS}px {SPACING_SM}px; }}

/* ─── Actualizaciones ────────────────────────────── */
QFrame#barraAcciones {{
    background-color: {p['superficie']};
    border: none;
    border-top: 1px solid {p['borde']};
}}
QTabWidget#pestanasPaquetes::tab-bar {{ left: 0px; }}
QPushButton#btnOpciones {{ qproperty-icon: url({ic['engranaje']}); qproperty-iconSize: 18px 18px; }}
QFrame[class="dato-reporte"] {{
    background-color: {p['superficie_baja']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_LG}px;
}}
QLabel[class="numero-reporte"] {{
    font-family: '{f_titulo}';
    font-size: 26px;
    font-weight: 700;
}}
QLabel[class="mono"] {{ font-family: '{f_mono}'; font-size: {TXT_LABEL_MD}px; }}
QLabel[class="seccion"] {{
    font-family: '{f_titulo}';
    font-size: {TXT_BODY_MD}px;
    font-weight: 600;
    padding-top: {SPACING_XS}px;
}}

/* ─── Ventana de opciones ────────────────────────── */
QLabel[class="opcion"] {{ font-size: {TXT_BODY_MD}px; font-weight: 600; }}
QLabel[class="opcion-ayuda"] {{ font-size: {TXT_BODY_SM}px; color: {p['texto_suave']}; }}
QLabel[class="opcion"]:disabled, QLabel[class="opcion-ayuda"]:disabled {{ color: {p['deshabilitado_texto']}; }}
QFrame[class="linea-opcion"] {{ background-color: {p['superficie_alta']}; border: none; min-height: 1px; max-height: 1px; }}
QCheckBox[class="interruptor"] {{ spacing: 0; padding: 3px; border: 1px solid transparent; border-radius: 14px; }}
QCheckBox[class="interruptor"]:focus {{ border-color: {p['primario']}; }}
QCheckBox[class="interruptor"]::indicator {{
    width: 38px; height: 22px; border: none; background: transparent; image: url({ic['interruptor_no']});
}}
QCheckBox[class="interruptor"]::indicator:checked {{
    border: none; background: transparent; image: url({ic['interruptor_si']});
}}
QCheckBox[class="interruptor"]::indicator:disabled {{ background: transparent; image: url({ic['interruptor_no_gris']}); }}
QCheckBox[class="interruptor"]::indicator:checked:disabled {{
    background: transparent; image: url({ic['interruptor_si_gris']});
}}

/* ─── Tarjetas, tablas y campos ──────────────────── */
QFrame[class="card"] {{ border-radius: 10px; }}
QPushButton, QLineEdit, QSpinBox, QComboBox, QTableWidget, QListWidget, QPlainTextEdit#consola {{ border-radius: 6px; }}
QLineEdit, QSpinBox, QComboBox {{ background-color: {p['superficie_baja']}; }}
QTableWidget::item {{ border-bottom: 1px solid {p['superficie_baja']}; }}
QPushButton[class="plegar"] {{
    background: transparent; border: none; text-align: left; padding: 2px 0;
    font-family: '{f_titulo}'; font-size: {TXT_HEADLINE_SM}px; font-weight: 600; color: {p['texto']};
}}
QPushButton[class="plegar"]:hover {{ color: {p['primario']}; }}

/* ─── Versión nueva de la app ────────────────────── */
QFrame#avisoApp {{
    background-color: {p['primario_suave']};
    border: none;
    border-bottom: 1px solid {p['borde']};
}}
QFrame#avisoApp QLabel {{ color: {p['texto_primario_suave']}; font-weight: 600; }}
QFrame#avisoApp[tipo="ok"] {{ background-color: rgba(46, 157, 91, 0.16); }}
QFrame#avisoApp[tipo="aviso"] {{ background-color: rgba(208, 135, 0, 0.16); }}
QFrame#avisoApp[tipo="ok"] QLabel, QFrame#avisoApp[tipo="aviso"] QLabel {{ color: {p['texto']}; }}
QTextBrowser#notasRelease {{
    background-color: {p['superficie']};
    border: 1px solid {p['borde']};
    border-radius: {RADIUS_DEFAULT}px;
    padding: {SPACING_SM}px;
}}
"""


def paleta_qt(p: dict) -> QPalette:
    """
    Colores del tema para lo que Qt dibuja por su cuenta (menús de clic derecho, selección,
    diálogos): sin esto, en el tema oscuro salían con fondo blanco y letra clara.
    """
    pal = QPalette()
    grupos = (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled)
    R = QPalette.ColorRole
    colores = {
        R.Window: p["bg"], R.WindowText: p["texto"], R.Base: p["superficie"],
        R.AlternateBase: p["superficie_baja"], R.Text: p["texto"], R.Button: p["superficie"],
        R.ButtonText: p["texto"], R.BrightText: p["peligro"], R.Highlight: p["primario_suave"],
        R.HighlightedText: p["texto_primario_suave"], R.ToolTipBase: p["tooltip_bg"],
        R.ToolTipText: p["tooltip_texto"], R.PlaceholderText: p["texto_suave"], R.Link: p["primario"],
        R.LinkVisited: p["primario"], R.Light: p["superficie_alta"], R.Midlight: p["superficie_baja"],
        R.Mid: p["borde"], R.Dark: p["borde_fuerte"], R.Shadow: p["bg"],
    }
    for grupo in grupos:
        for rol, color in colores.items():
            pal.setColor(grupo, rol, QColor(color))
    for rol in (R.WindowText, R.Text, R.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, rol, QColor(p["deshabilitado_texto"]))
    return pal


def cargar_traduccion_qt(app: QApplication):
    """Los menús propios de Qt (Copiar, Pegar, Seleccionar todo…) en español."""
    from PySide6.QtCore import QLibraryInfo, QTranslator
    # La de Qt; en la versión de Nuitka, compilar.py la deja en traducciones\
    carpetas = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
                str(carpeta_recursos().parent / "traducciones"),
                str(carpeta_app() / "traducciones")]
    traductor = QTranslator(app)
    for carpeta in carpetas:
        if carpeta and traductor.load("qtbase_es", carpeta):
            app.installTranslator(traductor)
            return True
    return False


# ═════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN (JSON en %LOCALAPPDATA%\DEUS MACHINA\UtilidadesArchivos)
# ═════════════════════════════════════════════════════════════════════════════

class Config:
    def __init__(self, ruta: Path):
        self.ruta = ruta
        self.datos: dict = {}
        self.error: str | None = None
        if ruta.exists():
            try:
                with open(ruta, "r", encoding="utf-8") as fh:
                    datos = json.load(fh)
                if isinstance(datos, dict):
                    self.datos = datos
            except Exception as e:
                # No se pierde: se guarda una copia antes de empezar de cero
                try:
                    shutil.copy2(ruta, ruta.with_name(ruta.name + ".bak"))
                except OSError:
                    pass
                self.error = f"No se pudo leer la configuración ({e}). Se guardó una copia .bak."
        self.datos.setdefault("version", 1)
        if self.datos.get("tema") not in PALETAS:
            self.datos["tema"] = "oscuro"

    def seccion(self, nombre: str) -> dict:
        s = self.datos.get(nombre)
        if not isinstance(s, dict):
            s = self.datos[nombre] = {}
        return s

    def guardar(self):
        tmp = self.ruta.with_name(self.ruta.name + ".tmp")
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.datos, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.ruta)
        except OSError as e:
            self.error = f"No se pudo guardar la configuración: {e}"


# ═════════════════════════════════════════════════════════════════════════════
# UTILIDADES GENERALES
# ═════════════════════════════════════════════════════════════════════════════

def norm(ruta) -> str:
    """Ruta normalizada para comparar (mayúsculas/minúsculas en Windows, separadores)."""
    return os.path.normcase(os.path.abspath(str(ruta)))


def esta_dentro(hija, padre) -> bool:
    h, p = norm(hija), norm(padre)
    return h == p or h.startswith(p.rstrip("\\/") + os.sep)


def ruta_libre(destino: Path) -> Path:
    """Si ya existe, añade _1, _2... para no sobrescribir."""
    if not destino.exists():
        return destino
    n = 1
    while True:
        candidato = destino.with_name(f"{destino.stem}_{n}{destino.suffix}")
        if not candidato.exists():
            return candidato
        n += 1


def normalizar_extension(texto: str) -> str:
    e = texto.strip().lower()
    if not e or e == ".":
        return ""
    return e if e.startswith(".") else "." + e


def abrir_en_sistema(ruta):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(ruta)))


# ─── Avisos: sonido e icono en naranja en la barra de tareas ────────────────
# Las notas de cada sonido: (frecuencia en Hz, segundo en que empieza, duración). Se generan al
# vuelo: no hay archivos de audio que repartir ni licencias que añadir.
SONIDOS = {
    "terminado": ((659.25, 0.0, 0.30), (783.99, 0.13, 0.30), (1046.50, 0.26, 0.55)),    # mi, sol, do
    "atencion": ((880.0, 0.0, 0.20), (880.0, 0.22, 0.34)),                              # dos toques
}
_CACHE_SONIDOS: dict = {}


def sonido_wav(nombre: str) -> bytes:
    """El sonido como un .wav en memoria (22 050 Hz, mono, 16 bits)."""
    if nombre not in _CACHE_SONIDOS:
        import struct
        ritmo = 22050
        notas = SONIDOS[nombre]
        muestras = [0.0] * int(ritmo * (max(i + d for _, i, d in notas) + 0.05))
        for frecuencia, inicio, duracion in notas:
            primera = int(ritmo * inicio)
            for n in range(int(ritmo * duracion)):
                t = n / ritmo
                # Entra en 5 ms, se apaga poco a poco y acaba en cero: así no se oyen chasquidos
                volumen = min(t / 0.005, 1.0) * math.exp(-5.0 * t / duracion) * min((duracion - t) / 0.02, 1.0)
                angulo = 2 * math.pi * frecuencia * t
                muestras[primera + n] += 0.22 * volumen * (math.sin(angulo) + 0.25 * math.sin(2 * angulo))
        datos = struct.pack(f"<{len(muestras)}h", *(int(max(-1.0, min(1.0, m)) * 32767) for m in muestras))
        _CACHE_SONIDOS[nombre] = (b"RIFF" + struct.pack("<I", 36 + len(datos)) + b"WAVEfmt "
                                  + struct.pack("<IHHIIHH", 16, 1, 1, ritmo, ritmo * 2, 2, 16)
                                  + b"data" + struct.pack("<I", len(datos)) + datos)
    return _CACHE_SONIDOS[nombre]


def reproducir_sonido(nombre: str):
    """Lo toca sin trabar la ventana (con el volumen de Windows). Sin tarjeta de sonido no pasa nada."""
    if not ES_WINDOWS:
        return

    def tocar():
        try:
            import winsound
            # Desde la memoria, Windows solo lo toca de forma síncrona: por eso va en su propio hilo
            winsound.PlaySound(sonido_wav(nombre), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
        except (ImportError, RuntimeError, OSError):
            pass
    threading.Thread(target=tocar, daemon=True, name="sonido").start()


def parpadear_en_barra(ventana: QWidget, activo: bool = True):
    """
    El icono de la ventana en la barra de tareas parpadea y se queda en naranja hasta que vuelvas a la app
    (activo=False lo apaga). ventana: la principal, que es la que tiene botón en la barra.
    """
    if not ES_WINDOWS:
        return
    try:
        import ctypes
        from ctypes import wintypes

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                        ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]
        FLASHW_STOP, FLASHW_TRAY, FLASHW_TIMERNOFG = 0, 2, 12
        info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), int(ventana.winId()),
                          FLASHW_TRAY | FLASHW_TIMERNOFG if activo else FLASHW_STOP, 0, 0)
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
    except (OSError, AttributeError):
        pass


# ─── La PC no se duerme con algo en curso ──────────────────────────────────

def mantener_despierta(activo: bool) -> int:
    """
    Pide a Windows que no se suspenda sola mientras hay algo en curso (la pantalla sí se puede apagar).
    Vale para el hilo que la llama y se quita sola si la app se cierra. Devuelve el estado anterior.
    """
    if not ES_WINDOWS:
        return 0
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x1
    pedir = ctypes.WinDLL("kernel32").SetThreadExecutionState
    pedir.argtypes, pedir.restype = [ctypes.c_uint], ctypes.c_uint
    return pedir(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if activo else 0))


# ─── Apagar el equipo ───────────────────────────────────────────────────────

SEGUNDOS_APAGADO = 60       # lo que hay para cancelarlo


def apagar_equipo() -> str | None:
    """
    Apaga Windows por completo (así también termina lo que pedía reiniciar). Con /t 0 y sin /f no cierra nada
    a la fuerza: si un programa tiene algo sin guardar, Windows lo muestra y espera. Devuelve el motivo si no
    se pudo, o None si ya se está apagando.
    """
    if not ES_WINDOWS or "--autoprueba" in sys.argv:
        return "Aquí no se apaga nada."
    apagar = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "shutdown.exe"
    try:
        r = subprocess.run([str(apagar), "/s", "/t", "0"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    if r.returncode == 0:
        return None
    return r.stdout.decode("oem", "replace").strip() or f"Windows devolvió el código {r.returncode}."


# ─── Una sola copia abierta ─────────────────────────────────────────────────

class InstanciaUnica:
    """
    Con dos copias abiertas, la última que guarda borra las sesiones y opciones que guardó la otra. La
    segunda le pide a la primera que se muestre y se cierra. El nombre lleva la carpeta de datos: una copia
    que usa otros datos no estorba. También funciona si una de las dos corre como administrador.
    """
    YA_EXISTE, SIN_PERMISO = 183, 5
    SINCRONIZAR, MODIFICAR = 0x100000, 0x2

    def __init__(self, carpeta: Path):
        import hashlib
        self.nombre = f"Local\\{APP_ID}." + hashlib.sha256(norm(carpeta).encode("utf-8")).hexdigest()[:16]
        self._mutex = self._mostrar = self._visto = None
        self._aviso = None

    @staticmethod
    def _k32():
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        for funcion, argumentos in ((k.CreateMutexW, [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]),
                                    (k.CreateEventW, [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]),
                                    (k.OpenEventW, [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR])):
            funcion.argtypes, funcion.restype = argumentos, wintypes.HANDLE
        k.SetEvent.argtypes = k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.LocalFree.argtypes = [ctypes.c_void_p]
        return k

    @staticmethod
    def _permisos(k32):
        """Para que una copia normal pueda avisarle a una que corre como administrador."""
        import ctypes
        from ctypes import wintypes

        class SECURITY_ATTRIBUTES(ctypes.Structure):
            _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p),
                        ("bInheritHandle", wintypes.BOOL)]
        descriptor = ctypes.c_void_p()
        convertir = ctypes.WinDLL("advapi32").ConvertStringSecurityDescriptorToSecurityDescriptorW
        convertir.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
        if not convertir("D:(A;;GA;;;OW)(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;IU)S:(ML;;NW;;;ME)", 1,
                         ctypes.byref(descriptor), None):
            return None
        return SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), descriptor, False)

    def tomar(self, segundos: float = 0) -> bool:
        """True si esta es la única. segundos: cuánto esperar a que se cierre la otra (al reabrirse la app)."""
        if not ES_WINDOWS:
            return True
        import ctypes
        try:
            k32 = self._k32()
            permisos = self._permisos(k32)
            ref = ctypes.byref(permisos) if permisos is not None else None
            limite = time.monotonic() + segundos
            while True:
                mutex = k32.CreateMutexW(ref, False, self.nombre)
                error = ctypes.get_last_error()
                if mutex and error != self.YA_EXISTE:
                    self._mutex = mutex
                    self._mostrar = k32.CreateEventW(ref, False, False, self.nombre + ".mostrar")
                    self._visto = k32.CreateEventW(ref, False, False, self.nombre + ".visto")
                    if permisos is not None:
                        k32.LocalFree(permisos.lpSecurityDescriptor)
                    return True
                if mutex:
                    k32.CloseHandle(mutex)
                elif error != self.SIN_PERMISO:
                    return True                     # Windows no deja saberlo: mejor abrir que no abrir
                if time.monotonic() >= limite:
                    return False
                time.sleep(0.2)
        except (OSError, AttributeError):
            return True

    def avisar_a_la_otra(self, segundos: float = 15) -> bool:
        """Le pide a la copia abierta que se muestre. False si no contesta (está trabada)."""
        import ctypes
        from ctypes import wintypes
        try:
            k32 = self._k32()
            ctypes.WinDLL("user32").AllowSetForegroundWindow(wintypes.DWORD(0xFFFFFFFF))     # que pueda ponerse al frente
            limite = time.monotonic() + segundos
            while time.monotonic() < limite:
                mostrar = k32.OpenEventW(self.MODIFICAR, False, self.nombre + ".mostrar")
                visto = k32.OpenEventW(self.SINCRONIZAR, False, self.nombre + ".visto")
                try:
                    if mostrar and visto:
                        k32.SetEvent(mostrar)
                        return k32.WaitForSingleObject(visto, int(max(0.0, limite - time.monotonic()) * 1000)) == 0
                finally:
                    for h in (mostrar, visto):
                        if h:
                            k32.CloseHandle(h)
                time.sleep(0.1)
        except (OSError, AttributeError):
            pass
        return False

    def escuchar(self, al_pedirlo, padre: QObject):
        """al_pedirlo(): cuando otra copia pide que esta se muestre."""
        if not self._mostrar:
            return
        # Se mira con un temporizador: QWinEventNotifier rechaza el identificador del evento en PySide6 6.12
        # (y con setHandle cierra la app de golpe)
        k32, mostrar = self._k32(), self._mostrar

        def mirar():
            if k32.WaitForSingleObject(mostrar, 0) == 0:
                k32.SetEvent(self._visto)
                al_pedirlo()
        self._aviso = QTimer(padre)
        self._aviso.setInterval(250)
        self._aviso.timeout.connect(mirar)
        self._aviso.start()

    def soltar(self):
        if self._aviso is not None:
            self._aviso.stop()
            self._aviso = None
        for h in (self._mostrar, self._visto, self._mutex):
            if h:
                self._k32().CloseHandle(h)
        self._mutex = self._mostrar = self._visto = None


# ─── Espacio libre y carpetas donde mover archivos rompe cosas ──────────────

def espacio_libre(ruta) -> int | None:
    """Bytes libres donde está (o estará) esa ruta; None si no se puede saber."""
    p = Path(os.path.abspath(str(ruta)))
    for candidata in (p, *p.parents):
        if candidata.exists():
            try:
                return shutil.disk_usage(candidata).free
            except OSError:
                return None
    return None


def carpetas_del_sistema() -> list[str]:
    """Las de Windows, los programas y sus datos (AppData)."""
    e = os.environ
    datos = [str(Path(e[v]).parent) for v in ("LOCALAPPDATA",) if e.get(v)]
    return [x for x in [e.get(v) for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")] + datos if x]


def motivo_carpeta_delicada(carpeta: str, todos=(), a_mover=()) -> str:
    """
    Por qué mover archivos de esa carpeta puede romper algo; "" si no se ve ningún problema.
    todos: los archivos escaneados (para reconocer proyectos y programas); a_mover: los que se moverían.
    """
    real = os.path.realpath(carpeta)
    for sistema in carpetas_del_sistema():
        if esta_dentro(real, os.path.realpath(sistema)):
            return f"«{carpeta}» está dentro de «{sistema}», donde Windows y los programas guardan lo que necesitan"
    for sistema in carpetas_del_sistema():
        if esta_dentro(os.path.realpath(sistema), real):
            return f"«{carpeta}» incluye «{sistema}», donde Windows y los programas guardan lo que necesitan"
    if es_raiz_de_unidad(carpeta):
        return f"«{carpeta}» es una unidad completa: puede tener programas o proyectos dentro"
    raiz_escaneada = norm(carpeta)
    raices: dict[str, tuple[str, str]] = {}     # carpeta → (qué es, cómo se escribe)
    for ruta in todos:
        for marca in (".git", "node_modules"):
            i = ruta.find(os.sep + marca + os.sep)
            if i > 0:
                raices.setdefault(norm(ruta[:i]), ("un proyecto de programación", ruta[:i]))
        nombre = os.path.basename(ruta).lower()
        if nombre == "pyvenv.cfg":
            raices.setdefault(norm(os.path.dirname(ruta)), ("un entorno de Python (venv)", os.path.dirname(ruta)))
        elif nombre.endswith(".dll") and norm(os.path.dirname(ruta)) != raiz_escaneada:
            # Una .dll suelta en la propia carpeta escaneada (ej. Descargas) no la hace un programa
            raices.setdefault(norm(os.path.dirname(ruta)), ("un programa", os.path.dirname(ruta)))
    a_mover = list(a_mover)
    if any(r.lower().endswith(".dll") for r in a_mover):
        return "entre esos archivos hay bibliotecas (.dll) que usan los programas"
    if not raices:
        return ""
    vistas: dict[str, str | None] = {}

    def raiz_de(d: str) -> str | None:
        camino = []
        while d not in vistas:
            camino.append(d)
            padre = os.path.dirname(d)
            if d in raices or padre == d:
                vistas[d] = d if d in raices else None
                break
            d = padre
        for x in camino:
            vistas[x] = vistas[d]
        return vistas[d]
    for ruta in a_mover:
        raiz = raiz_de(norm(os.path.dirname(ruta)))
        if raiz:
            que, donde = raices[raiz]
            return f"entre esos archivos hay algunos de {que} («{donde}»)"
    return ""


def codificacion_consola() -> str:
    if ES_WINDOWS:
        try:
            import ctypes
            return f"cp{ctypes.windll.kernel32.GetOEMCP()}"
        except Exception:
            return "cp850"
    return "utf-8"


def entorno_limpio() -> dict:
    """Variables de entorno para lanzar OTRO python sin que herede las de esta app."""
    env = os.environ.copy()
    for var in ("PYTHONHOME", "PYTHONPATH", "__PYVENV_LAUNCHER__", "PYTHONSTARTUP"):
        env.pop(var, None)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def entorno_powershell() -> dict | None:
    """
    Si la app se abrió desde PowerShell 7, hereda su PSModulePath y Windows PowerShell 5.1 no puede cargar
    Get-AuthenticodeSignature: sin ella, usa sus módulos de siempre. None = el entorno de la app tal cual.
    """
    if "PSModulePath" not in os.environ:
        return None
    return {k: v for k, v in os.environ.items() if k.lower() != "psmodulepath"}


FLAGS_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def variable_de_prueba(nombre: str) -> str | None:
    """
    Las variables de entorno que cambian winget o GitHub por unos simulados (UTILIDADES_WINGET_PRUEBA,
    UTILIDADES_RELEASE_URL) solo valen en la autoprueba o desde el código fuente. En la app instalada se
    ignoran: cualquier programa podría ponerlas para que «actualizar» abriera un instalador suyo.
    """
    if "--autoprueba" in sys.argv or forma_de_ejecucion() == "Código fuente":
        return os.environ.get(nombre) or None
    return None


class Cancelado(Exception):
    pass


def ejecutar_cancelable(tarea, cmd, timeout=600, env: dict | None = None) -> subprocess.CompletedProcess:
    """subprocess.run que se puede cancelar desde la interfaz."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL, env=env or entorno_limpio(),
                            creationflags=FLAGS_SIN_VENTANA)
    inicio = time.monotonic()
    while True:
        try:
            out, err = proc.communicate(timeout=0.25)
            break
        except subprocess.TimeoutExpired:
            if tarea is not None and tarea.cancelada:
                proc.kill()
                proc.communicate()
                raise Cancelado()
            if time.monotonic() - inicio > timeout:
                proc.kill()
                proc.communicate()
                raise TimeoutError(f"El proceso tardó más de {timeout} s: {cmd[0]}")
    return subprocess.CompletedProcess(
        cmd, proc.returncode,
        out.decode("utf-8", errors="replace"),
        err.decode("utf-8", errors="replace"))


# ─── Localizar el Python de un venv o el global ─────────────────────────────

def buscar_python_venv(texto: str) -> tuple[Path, Path]:
    """Devuelve (python, carpeta_del_venv). Acepta la carpeta del venv, su Scripts/bin o el python."""
    if not texto:
        raise ValueError("Elige la carpeta del entorno virtual.")
    p = Path(texto)
    if p.is_file():
        carpeta = p.parent.parent if p.parent.name.lower() in ("scripts", "bin") else p.parent
        return p, carpeta
    if not p.is_dir():
        raise ValueError(f"No existe la carpeta: {p}")
    if p.name.lower() in ("scripts", "bin"):
        p = p.parent
    for rel in ("Scripts/python.exe", "bin/python", "bin/python3", "python.exe"):
        exe = p / rel
        if exe.is_file():
            return exe, p
    raise ValueError(f"No encontré python dentro de '{p}'. ¿Es la carpeta de un venv?")


def buscar_python_global(tarea=None) -> Path:
    """
    El python que aparece al abrir cmd sin activar ningún venv: el primero del PATH,
    ignorando carpetas de venvs activos y el alias falso de la Microsoft Store.
    """
    excluir = []
    for var in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        if os.environ.get(var):
            excluir.append(os.environ[var])
    if sys.prefix != getattr(sys, "base_prefix", sys.prefix):
        excluir.append(sys.prefix)  # esta app corre dentro de un venv: no contarlo
    entradas = [e for e in os.environ.get("PATH", "").split(os.pathsep)
                if e and not any(esta_dentro(e, x) for x in excluir)]
    ruta_path = os.pathsep.join(entradas)

    candidatos = []
    for nombre in (("python",) if ES_WINDOWS else ("python3", "python")):
        exe = shutil.which(nombre, path=ruta_path)
        if exe and "windowsapps" not in exe.lower():
            candidatos.append([exe])
    if ES_WINDOWS and shutil.which("py"):
        candidatos.append([shutil.which("py"), "-3"])
    base = Path(getattr(sys, "base_prefix", sys.prefix))
    for rel in ("python.exe", "bin/python3", "bin/python"):
        if (base / rel).is_file():
            candidatos.append([str(base / rel)])

    for cmd in candidatos:
        try:
            r = ejecutar_cancelable(tarea, cmd + ["-c", "import sys; print(sys.executable)"], timeout=30)
        except (OSError, TimeoutError):
            continue
        real = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        if r.returncode == 0 and real and Path(real).is_file():
            return Path(real)
    raise RuntimeError("No encontré un Python global en el PATH.")


# ─── Script auxiliar que se ejecuta DENTRO del python elegido ───────────────
# Lee los paquetes con importlib.metadata del propio entorno (y sus licencias).
# Compatible con Python 3.8+.

HELPER_ENTORNO = r'''
import json, os, re, sys
from importlib import metadata

PATRON_LICENCIA = re.compile(
    r"(^|/)(licen[cs]e|licence|copying|notice|authors|copyright)[^/]*$", re.I)
EXT_TEXTO = {"", ".txt", ".md", ".rst", ".text", ".apache", ".bsd", ".mit", ".gpl"}
AVISOS = []

def parece_texto(contenido):
    if not contenido or "\x00" in contenido[:2000]:
        return False
    muestra = contenido[:2000]
    raros = sum(1 for c in muestra if not c.isprintable() and c not in "\n\r\t")
    if raros > len(muestra) * 0.02:
        return False
    pistas = ("import ", "def ", "class ", "@dataclass", "#!/usr/bin/env")
    if sum(1 for p in pistas if p in muestra) >= 2:
        return False
    return True

def leer(ruta):
    for cod in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            with open(ruta, "r", encoding=cod) as fh:
                return fh.read().strip()
        except UnicodeDecodeError:
            continue
        except OSError:
            return ""
    return ""

def tipo_de_licencia(md):
    exp = md.get("License-Expression")
    if exp:
        return exp.strip()
    for clas in md.get_all("Classifier") or []:
        if clas.startswith("License ::"):
            nombre = clas.split("::")[-1].strip()
            if nombre and nombre != "OSI Approved":
                return nombre
    lic = (md.get("License") or "").strip()
    if lic and "\n" not in lic and len(lic) <= 80:
        return lic
    return "Ver texto de la licencia"

def texto_de_licencia(dist):
    partes = []
    try:
        archivos = list(dist.files or [])
    except Exception:
        archivos = []
    vistos = set()
    for f in archivos:
        ruta = str(f).replace("\\", "/")
        if ".dist-info/" not in ruta and ".egg-info/" not in ruta:
            continue
        if not PATRON_LICENCIA.search(ruta):
            continue
        nombre = ruta.rsplit("/", 1)[-1]
        if os.path.splitext(nombre)[1].lower() not in EXT_TEXTO:
            continue
        if nombre.lower() in vistos:
            continue
        vistos.add(nombre.lower())
        contenido = ""
        try:
            contenido = dist.read_text(str(f)) or ""
        except Exception:
            contenido = ""
        if not contenido.strip():
            try:
                contenido = leer(str(dist.locate_file(f)))
            except Exception:
                contenido = ""
        contenido = (contenido or "").strip()
        if contenido and not parece_texto(contenido):
            AVISOS.append("%s: '%s' no parece una licencia; se omite"
                          % (dist.metadata.get("Name"), nombre))
            contenido = ""
        if contenido:
            etiqueta = "[%s]\n" % nombre if len(vistos) > 1 else ""
            partes.append(etiqueta + contenido)
    if partes:
        return "\n\n".join(partes)
    lic = (dist.metadata.get("License") or "").strip()
    if lic and ("\n" in lic or len(lic) > 80):
        return lic
    if lic:
        return ("Licencia declarada: %s\n"
                "El paquete no incluye el texto completo en su distribución." % lic)
    return ("El paquete no declara licencia ni incluye su texto en la distribución.\n"
            "Consulta el proyecto original para conocer sus términos.")

def main():
    modo, salida = sys.argv[1], sys.argv[2]
    paquetes = {}
    for dist in metadata.distributions():
        try:
            md = dist.metadata
            nombre = (md.get("Name") or "").strip()
            if not nombre or nombre.lower() in paquetes:
                continue
            fila = {"nombre": nombre, "version": dist.version or "?"}
            if modo == "licencias":
                fila["tipo"] = tipo_de_licencia(md)
                fila["texto"] = texto_de_licencia(dist)
            paquetes[nombre.lower()] = fila
        except Exception as e:
            AVISOS.append("No se pudo leer un paquete: %s" % e)
    datos = {
        "version": sys.version,
        "executable": sys.executable,
        "prefix": sys.prefix,
        "base_prefix": getattr(sys, "base_prefix", sys.prefix),
        "paquetes": sorted(paquetes.values(), key=lambda f: f["nombre"].lower()),
        "avisos": AVISOS,
    }
    with open(salida, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False)

main()
'''


def leer_entorno(tarea, python: Path, modo: str) -> dict:
    """Ejecuta HELPER_ENTORNO con el python indicado y devuelve sus datos."""
    carpeta = Path(tempfile.mkdtemp(prefix="utilidades_"))
    try:
        script = carpeta / "leer_entorno.py"
        salida = carpeta / "datos.json"
        script.write_text(HELPER_ENTORNO, encoding="utf-8")
        r = ejecutar_cancelable(tarea, [str(python), str(script), modo, str(salida)])
        if r.returncode != 0 or not salida.exists():
            detalle = (r.stderr or r.stdout).strip().splitlines()
            raise RuntimeError("El python elegido no pudo leer sus paquetes"
                               + (f": {detalle[-1]}" if detalle else "."))
        with open(salida, "r", encoding="utf-8") as fh:
            return json.load(fh)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)


def resolver_python(tarea, usa_global: bool, venv: str) -> tuple[Path, Path | None]:
    if usa_global:
        tarea.log("Buscando el Python global…", "suave")
        return buscar_python_global(tarea), None
    return buscar_python_venv(venv)


# ─── Entornos de conda (Anaconda, Miniconda, Miniforge, Mambaforge…) ────────

# Carpetas donde los instaladores dejan conda por defecto (para el usuario o para todos)
NOMBRES_CONDA = {"anaconda3": "Anaconda", "anaconda": "Anaconda", "miniconda3": "Miniconda",
                 "miniconda": "Miniconda", "miniforge3": "Miniforge", "miniforge": "Miniforge",
                 "mambaforge": "Mambaforge", "micromamba": "micromamba"}


def carpeta_escritorio() -> Path:
    """El Escritorio real (también si OneDrive lo movió)."""
    from PySide6.QtCore import QStandardPaths
    ruta = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
    return Path(ruta) if ruta else Path.home() / "Desktop"


def es_entorno_conda(carpeta) -> bool:
    try:
        return (Path(carpeta) / "conda-meta").is_dir()
    except OSError:
        return False


def python_de_conda(carpeta: Path) -> Path | None:
    for rel in ("python.exe", "bin/python3", "bin/python"):
        if (carpeta / rel).is_file():
            return carpeta / rel
    return None


def raiz_conda(entorno: Path) -> Path | None:
    """La instalación de conda a la que pertenece un entorno (la que tiene condabin\\)."""
    if (entorno / "condabin").is_dir():
        return entorno                                      # es el «base»
    if entorno.parent.name.lower() == "envs" and (entorno.parent.parent / "condabin").is_dir():
        return entorno.parent.parent
    # Entornos creados en otra carpeta (ej. %USERPROFILE%\.conda\envs): conda anota quién los creó
    try:
        with open(entorno / "conda-meta" / "history", encoding="utf-8", errors="replace") as fh:
            for linea in fh:
                m = re.match(r"#\s*cmd:\s*(.+?[\\/])(Scripts|bin)[\\/]conda", linea, re.I)
                if m and (Path(m.group(1)) / "condabin").is_dir():
                    return Path(m.group(1))
    except OSError:
        pass
    return None


def conda_ejecutable(entorno: Path) -> str | None:
    """conda.exe (o conda.bat / mamba.exe) para exportar el entorno con «conda env export»."""
    raices = [r for r in (raiz_conda(entorno),) if r]
    if os.environ.get("CONDA_EXE"):
        raices.append(Path(os.environ["CONDA_EXE"]).parent.parent)
    raices += [Path(e["raiz"]) for e in detectar_entornos_conda() if e.get("raiz")]
    for raiz in raices:
        for rel in ("Scripts/conda.exe", "condabin/conda.bat", "Scripts/mamba.exe", "bin/conda"):
            if (raiz / rel).is_file():
                return str(raiz / rel)
    return shutil.which("conda")


def version_python_conda(carpeta: Path) -> str:
    """Versión de Python del entorno sin ejecutarlo (conda-meta\\python-3.11.5-….json)."""
    try:
        for f in (carpeta / "conda-meta").glob("python-*.json"):
            m = re.match(r"python-(\d+(?:\.\d+)+)-", f.name)
            if m:
                return m.group(1)
    except OSError:
        pass
    return ""


_CACHE_CONDA: list | None = None


def detectar_entornos_conda(refrescar: bool = False) -> list[dict]:
    """
    Entornos de conda con Python: {ruta, nombre, distribucion, version, raiz}. Solo mira carpetas
    (no ejecuta conda, que tarda): las instalaciones habituales, sus envs\\ y la lista que conda
    guarda en %USERPROFILE%\\.conda\\environments.txt.
    """
    global _CACHE_CONDA
    if _CACHE_CONDA is not None and not refrescar:
        return _CACHE_CONDA
    bases = [Path.home(), Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"),
             Path(os.environ.get("ProgramData") or r"C:\ProgramData"), Path((os.environ.get("SystemDrive") or "C:") + "\\")]
    raices = [b / n for b in bases for n in NOMBRES_CONDA]
    for var in ("CONDA_EXE", "MAMBA_EXE"):
        if os.environ.get(var):
            raices.append(Path(os.environ[var]).parent.parent)
    if os.environ.get("MAMBA_ROOT_PREFIX"):
        raices.append(Path(os.environ["MAMBA_ROOT_PREFIX"]))
    candidatas: list[Path] = []
    for raiz in raices:
        if es_entorno_conda(raiz) or (raiz / "envs").is_dir():
            candidatas.append(raiz)
            try:
                candidatas += sorted((x for x in (raiz / "envs").iterdir() if x.is_dir()), key=lambda x: x.name.lower())
            except OSError:
                pass
    try:
        candidatas += sorted((x for x in (Path.home() / ".conda" / "envs").iterdir() if x.is_dir()),
                             key=lambda x: x.name.lower())
    except OSError:
        pass
    try:
        with open(Path.home() / ".conda" / "environments.txt", encoding="utf-8", errors="replace") as fh:
            candidatas += [Path(x.strip()) for x in fh if x.strip()]
    except OSError:
        pass

    entornos, vistos = [], set()
    for c in candidatas:
        clave = norm(c)
        if clave in vistos or not es_entorno_conda(c) or python_de_conda(c) is None:
            continue
        vistos.add(clave)
        raiz = raiz_conda(c)
        distribucion = NOMBRES_CONDA.get((raiz or c).name.lower(), (raiz or c).name if raiz else "conda")
        entornos.append({"ruta": str(c), "nombre": "base" if raiz == c else c.name,
                         "distribucion": distribucion, "version": version_python_conda(c),
                         "raiz": str(raiz) if raiz else ""})
    _CACHE_CONDA = entornos
    return entornos


def nombre_entorno_conda(ruta: str) -> str:
    """Para los nombres de archivo: «py311», o la carpeta de la instalación si es el base (ej. «miniforge3»)."""
    return Path(ruta).name or "conda"


def nombre_python_global(version: str | None) -> str:
    """«3.14.0 (tags/…)» → «python314»: el nombre de archivo para lo del Python global."""
    m = re.match(r"\s*(\d+)\.(\d+)", version or "")
    return f"python{m.group(1)}{m.group(2)}" if m else "python_global"


def normalizar_saltos(texto: str) -> str:
    """
    Todo con «\\n». La salida de pip llega con «\\r\\n»: escrita tal cual en modo texto en Windows
    quedaba «\\r\\r\\n» y cada fila salía seguida de una vacía.
    """
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def nombre_con_entorno(nombre: str, por_defecto: str, entorno: str) -> str:
    """Si dejaste el nombre predeterminado, se le añade el entorno: varios entornos al Escritorio no se pisan."""
    if nombre != por_defecto:
        return nombre
    base, ext = os.path.splitext(por_defecto)
    return f"{base}_{entorno}{ext}"


# ═════════════════════════════════════════════════════════════════════════════
# COMPONENTES DE INTERFAZ
# ═════════════════════════════════════════════════════════════════════════════

def tarjeta(titulo: str | None = None, descripcion: str | None = None):
    marco = QFrame()
    marco.setProperty("class", "card")
    lay = QVBoxLayout(marco)
    lay.setContentsMargins(SPACING_MD, SPACING_MD, SPACING_MD, SPACING_MD)
    lay.setSpacing(SPACING_SM)
    if titulo:
        t = QLabel(titulo)
        t.setProperty("class", "titulo-card")
        lay.addWidget(t)
    if descripcion:
        d = QLabel(descripcion)
        d.setProperty("class", "suave")
        d.setWordWrap(True)
        lay.addWidget(d)
    return marco, lay


def titulo_card(texto: str) -> QLabel:
    t = QLabel(texto)
    t.setProperty("class", "titulo-card")
    return t


def boton(texto: str, clase: str | None = None, tooltip: str | None = None) -> QPushButton:
    b = QPushButton(texto)
    if clase:
        b.setProperty("class", clase)
    if tooltip:
        b.setToolTip(tooltip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def etiqueta(texto: str, clase: str = "etiqueta") -> QLabel:
    lbl = QLabel(texto)
    lbl.setProperty("class", clase)
    lbl.setWordWrap(True)
    return lbl


_CACHE_IMAGENES: dict[str, QPixmap] = {}


def imagen(nombre: str) -> QPixmap:
    """Imagen de recursos\\ (se lee una sola vez). Si falta, un pixmap nulo: la app sigue igual."""
    if nombre not in _CACHE_IMAGENES:
        _CACHE_IMAGENES[nombre] = QPixmap(str(recurso(nombre)))
    return _CACHE_IMAGENES[nombre]


def pixmap_escalado(nombre: str, lado: int, dpr: float = 1.0) -> QPixmap:
    original = imagen(nombre)
    if original.isNull():
        return QPixmap()
    px = original.scaled(int(lado * dpr), int(lado * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    px.setDevicePixelRatio(dpr)
    return px


def pixmap_circular(nombre: str, lado: int, dpr: float = 1.0) -> QPixmap:
    """Recorte circular (para el avatar del creador)."""
    original = imagen(nombre)
    if original.isNull():
        return QPixmap()
    tam = int(lado * dpr)
    cuadrado = original.scaled(tam, tam, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
    salida = QPixmap(tam, tam)
    salida.fill(Qt.GlobalColor.transparent)
    p = QPainter(salida)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    camino = QPainterPath()
    camino.addEllipse(0, 0, tam, tam)
    p.setClipPath(camino)
    p.drawPixmap((tam - cuadrado.width()) // 2, (tam - cuadrado.height()) // 2, cuadrado)
    p.end()
    salida.setDevicePixelRatio(dpr)
    return salida


def refrescar_estilo(w: QWidget):
    w.style().unpolish(w)
    w.style().polish(w)


def pasar_rueda_a_pagina(widget: QWidget, e):
    """Manda la rueda del mouse a la barra de desplazamiento de la página que contiene al widget."""
    padre = widget.parentWidget()
    while padre is not None and not isinstance(padre, QAbstractScrollArea):
        padre = padre.parentWidget()
    if padre is not None:
        QApplication.sendEvent(padre.verticalScrollBar(), e)
    e.accept()


class SpinSinRueda(QSpinBox):
    """QSpinBox que ignora la rueda del mouse: al desplazarte por la página no cambia de valor."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, e):
        pasar_rueda_a_pagina(self, e)


class ComboSinRueda(QComboBox):
    """QComboBox que ignora la rueda del mouse (igual que SpinSinRueda)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, e):
        pasar_rueda_a_pagina(self, e)


class CampoRuta(QLineEdit):
    """QLineEdit que acepta arrastrar carpetas/archivos desde el explorador."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls():
            ruta = e.mimeData().urls()[0].toLocalFile()
            if ruta:
                self.setText(str(Path(ruta)))
            e.acceptProposedAction()
        else:
            super().dropEvent(e)


class SelectorRuta(QWidget):
    """Campo de texto + botón Examinar. modo: 'carpeta' | 'archivo' | 'guardar'."""
    cambiado = Signal(str)

    def ancho_completo(self) -> int:
        """Lo que necesita para que se lea entero su texto de ejemplo."""
        texto = self.campo.fontMetrics().horizontalAdvance(self.campo.placeholderText())
        return texto + 2 * SPACING_MD + SPACING_SM + self.btn.sizeHint().width()

    def __init__(self, modo="carpeta", placeholder="", filtro="Todos los archivos (*)", parent=None):
        super().__init__(parent)
        self.modo, self.filtro = modo, filtro
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(SPACING_SM)
        self.campo = CampoRuta()
        self.campo.setPlaceholderText(placeholder)
        self.campo.setClearButtonEnabled(True)
        self.campo.textChanged.connect(self.cambiado.emit)
        self.btn = boton("Examinar…")
        self.btn.clicked.connect(self._examinar)
        lay.addWidget(self.campo, 1)
        lay.addWidget(self.btn)

    def _examinar(self):
        inicio = self.texto() or str(Path.home())
        if self.modo == "carpeta":
            r = QFileDialog.getExistingDirectory(self, "Elegir carpeta", inicio)
        elif self.modo == "archivo":
            r, _ = QFileDialog.getOpenFileName(self, "Elegir archivo", inicio, self.filtro)
        else:
            r, _ = QFileDialog.getSaveFileName(self, "Guardar como", inicio, self.filtro)
        if r:
            self.campo.setText(str(Path(r)))

    def texto(self) -> str:
        return self.campo.text().strip().strip('"')

    def establecer(self, texto: str):
        self.campo.setText(texto or "")


class ListaEditable(QWidget):
    """Lista con casillas: agregar (varios separados por coma), quitar, editar con doble clic."""
    cambiado = Signal()

    def __init__(self, titulo, ayuda="", placeholder="Agregar…", normalizar=None, parent=None):
        super().__init__(parent)
        self.normalizar = normalizar
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(SPACING_XS)
        if titulo:
            v.addWidget(etiqueta(titulo))
        if ayuda:
            v.addWidget(etiqueta(ayuda, "suave"))

        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lista.setMinimumHeight(112)
        self.lista.setMaximumHeight(176)
        self.lista.setToolTip("Desmarca para no usarla sin borrarla. Doble clic para editar.")
        self.lista.itemChanged.connect(self._item_cambiado)
        v.addWidget(self.lista)

        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText(placeholder)
        self.entrada.returnPressed.connect(self.agregar)
        self.btn_agregar = boton("Agregar")
        self.btn_agregar.clicked.connect(self.agregar)
        self.btn_quitar = boton("Quitar", "fantasma", "Quita los elementos seleccionados")
        self.btn_quitar.clicked.connect(self.quitar)
        fila.addWidget(self.entrada, 1)
        fila.addWidget(self.btn_agregar)
        fila.addWidget(self.btn_quitar)
        v.addLayout(fila)

    def _norm(self, texto: str) -> str:
        t = texto.strip().strip('"')
        if t and self.normalizar:
            t = self.normalizar(t)
        return t

    def _nuevo_item(self, texto: str, activo: bool = True) -> QListWidgetItem:
        it = QListWidgetItem(texto)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
        it.setCheckState(Qt.CheckState.Checked if activo else Qt.CheckState.Unchecked)
        return it

    def agregar(self):
        existentes = {t.lower() for t, _ in self.valores()}
        agregados = 0
        self.lista.blockSignals(True)
        for parte in re.split(r"[,;]", self.entrada.text()):
            t = self._norm(parte)
            if t and t.lower() not in existentes:
                self.lista.addItem(self._nuevo_item(t))
                existentes.add(t.lower())
                agregados += 1
        self.lista.blockSignals(False)
        self.entrada.clear()
        if agregados:
            self.cambiado.emit()

    def quitar(self):
        seleccion = self.lista.selectedItems()
        for it in seleccion:
            self.lista.takeItem(self.lista.row(it))
        if seleccion:
            self.cambiado.emit()

    def _item_cambiado(self, it: QListWidgetItem):
        nuevo = self._norm(it.text())
        self.lista.blockSignals(True)
        if not nuevo:
            self.lista.takeItem(self.lista.row(it))
        elif nuevo != it.text():
            it.setText(nuevo)
        self.lista.blockSignals(False)
        self.cambiado.emit()

    def valores(self) -> list:
        return [[self.lista.item(i).text(), self.lista.item(i).checkState() == Qt.CheckState.Checked]
                for i in range(self.lista.count())]

    def activos(self) -> list[str]:
        return [t for t, activo in self.valores() if activo]

    def establecer(self, valores):
        self.lista.blockSignals(True)
        self.lista.clear()
        for v in valores or []:
            texto, activo = (v, True) if isinstance(v, str) else (v[0], bool(v[1]))
            texto = self._norm(texto)
            if texto:
                self.lista.addItem(self._nuevo_item(texto, activo))
        self.lista.blockSignals(False)


PREDETERMINADA = "Predeterminada"


class BarraSesiones(QFrame):
    """
    Combo de sesiones con nombre para una pestaña. 'Predeterminada' siempre existe
    y no se puede sobrescribir. Los cambios sin guardar se marcan, pero se pueden
    usar igual sin guardarlos.
    «Sin guardar» se decide comparando con lo que había al cargar o guardar la sesión, no
    con cada señal: así no se marca por cambios automáticos (ej. los hilos según el disco)
    y se desmarca si deshaces el cambio.
    comparable(estado) quita lo que no cuenta como cambio (ej. los hilos si van en automático).
    """
    sesion_cargada = Signal(object)             # «object» y no «dict»: PySide6 vacía los que tienen claves no texto

    def __init__(self, config: Config, clave: str, defaults: dict, obtener_estado, parent=None, comparable=None):
        super().__init__(parent)
        self.config, self.clave, self.defaults = config, clave, defaults
        self.obtener_estado = obtener_estado
        self.comparable = comparable or (lambda estado: estado)
        self._referencia: dict | None = None     # el estado de la sesión elegida (None = no coincide con ninguna)
        self._mod = False
        self._cargando = False
        self.setProperty("class", "card")

        v = QVBoxLayout(self)
        v.setContentsMargins(SPACING_MD, SPACING_MD, SPACING_MD, SPACING_MD)
        v.setSpacing(SPACING_SM)
        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        fila.addWidget(etiqueta("SESIÓN"))
        self.combo = ComboSinRueda()
        self.combo.setMinimumWidth(120)
        self.combo.currentTextChanged.connect(self._al_cambiar)
        fila.addWidget(self.combo, 1)
        self.lbl_mod = etiqueta("● sin guardar", "aviso")
        self.lbl_mod.setWordWrap(False)
        self.lbl_mod.setToolTip("Hay cambios respecto a la sesión elegida. Puedes usarlos sin guardarlos.")
        self.lbl_mod.setVisible(False)
        fila.addWidget(self.lbl_mod)
        v.addLayout(fila)
        self.btn_guardar = boton("Guardar", "fantasma", "Sobrescribe la sesión elegida")
        self.btn_guardar_como = boton("Guardar como…", "fantasma", "Guarda la configuración actual con un nombre nuevo")
        self.btn_eliminar = boton("Eliminar", "fantasma", "Elimina la sesión elegida")
        self.btn_guardar.clicked.connect(self.guardar)
        self.btn_guardar_como.clicked.connect(self.guardar_como)
        self.btn_eliminar.clicked.connect(self.eliminar)
        for b in (self.btn_guardar, self.btn_guardar_como, self.btn_eliminar):
            fila.addWidget(b)

    # ─── datos ───
    def _sec(self) -> dict:
        return self.config.seccion(self.clave)

    def _sesiones(self) -> dict:
        s = self._sec().get("sesiones")
        if not isinstance(s, dict):
            s = self._sec()["sesiones"] = {}
        return s

    def _rellenar(self, seleccion: str):
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem(PREDETERMINADA)
        for nombre in sorted(self._sesiones(), key=str.lower):
            self.combo.addItem(nombre)
        idx = self.combo.findText(seleccion)
        self.combo.setCurrentIndex(max(idx, 0))
        self.combo.blockSignals(False)
        self._actualizar_botones()

    def _actualizar_botones(self):
        es_pred = self.combo.currentText() == PREDETERMINADA
        self.btn_eliminar.setEnabled(not es_pred)
        self.btn_guardar.setEnabled(not es_pred)

    def _set_mod(self, valor: bool):
        self._mod = valor
        self.lbl_mod.setVisible(valor)

    def _estado_comparable(self) -> dict:
        return self.comparable(copy.deepcopy(self.obtener_estado()))

    def _tomar_referencia(self):
        """Lo que hay en pantalla pasa a ser «guardado»."""
        self._referencia = self._estado_comparable()
        self._set_mod(False)

    def modificado(self) -> bool:
        return self._mod

    # ─── acciones ───
    def cargar_inicial(self):
        nombre = self._sec().get("ultima", PREDETERMINADA)
        if nombre not in self._sesiones():
            nombre = PREDETERMINADA
        self._rellenar(nombre)
        self._aplicar(nombre)

    def _al_cambiar(self, nombre: str):
        if not nombre:
            return
        self._aplicar(nombre)
        self._sec()["ultima"] = nombre
        self.config.guardar()

    def _aplicar(self, nombre: str):
        estado = copy.deepcopy(self.defaults)
        if nombre != PREDETERMINADA:
            estado.update(copy.deepcopy(self._sesiones().get(nombre, {})))
        self._cargando = True
        try:
            self.sesion_cargada.emit(estado)
        finally:
            self._cargando = False
        self._tomar_referencia()
        self._actualizar_botones()

    def marcar_modificado(self):
        """Avisa de un posible cambio: se marca solo si de verdad difiere de la sesión elegida."""
        if not self._cargando:
            self._set_mod(self._referencia is None or self._estado_comparable() != self._referencia)

    def guardar(self):
        nombre = self.combo.currentText()
        if nombre == PREDETERMINADA:
            self.guardar_como()
            return
        self._sesiones()[nombre] = self.obtener_estado()
        self.config.guardar()
        self._tomar_referencia()

    def guardar_como(self):
        sugerido = self.combo.currentText() if self.combo.currentText() != PREDETERMINADA else ""
        nombre, ok = QInputDialog.getText(self, "Guardar sesión", "Nombre de la sesión:", text=sugerido)
        nombre = (nombre or "").strip()
        if not ok or not nombre:
            return
        if nombre.lower() == PREDETERMINADA.lower():
            QMessageBox.warning(self, "Guardar sesión", "Ese nombre está reservado. Elige otro.")
            return
        if nombre in self._sesiones():
            r = QMessageBox.question(self, "Guardar sesión", f"Ya existe «{nombre}». ¿Sobrescribirla?")
            if r != QMessageBox.StandardButton.Yes:
                return
        self._sesiones()[nombre] = self.obtener_estado()
        self._sec()["ultima"] = nombre
        self.config.guardar()
        self._rellenar(nombre)
        self._tomar_referencia()

    def eliminar(self):
        nombre = self.combo.currentText()
        if nombre == PREDETERMINADA:
            return
        r = QMessageBox.question(self, "Eliminar sesión", f"¿Eliminar la sesión «{nombre}»?")
        if r != QMessageBox.StandardButton.Yes:
            return
        self._sesiones().pop(nombre, None)
        self._sec()["ultima"] = PREDETERMINADA
        self.config.guardar()
        # Se conservan los valores en pantalla; solo cambia la sesión seleccionada
        self._rellenar(PREDETERMINADA)
        self._referencia = None
        self._set_mod(True)


class SelectorPython(QWidget):
    """Elegir un venv, un entorno de conda o el Python global."""
    cambiado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(SPACING_SM)
        self.rb_venv = QRadioButton("Un entorno virtual (venv)")
        self.rb_conda = QRadioButton("Un entorno de conda (Anaconda, Miniconda, Miniforge…)")
        self.rb_global = QRadioButton("Python global (el que sale en cmd sin activar ningún venv)")
        self.rb_venv.setChecked(True)
        grupo = QButtonGroup(self)
        for rb in (self.rb_venv, self.rb_conda, self.rb_global):
            grupo.addButton(rb)
            v.addWidget(rb)
        self.ruta = SelectorRuta("carpeta", "Carpeta del venv, ej. C:\\proyecto\\.venv")
        v.addWidget(self.ruta)
        # Entornos de conda encontrados en el equipo (o uno elegido a mano)
        self.fila_conda = QWidget()
        fc = QHBoxLayout(self.fila_conda)
        fc.setContentsMargins(0, 0, 0, 0)
        fc.setSpacing(SPACING_SM)
        self.combo_conda = ComboSinRueda()
        self.combo_conda.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        fc.addWidget(self.combo_conda, 1)
        b = boton("Otra carpeta…", "fantasma", "Elegir a mano la carpeta de un entorno de conda")
        b.clicked.connect(self._elegir_conda)
        fc.addWidget(b)
        b = boton("↻", "fantasma", "Volver a buscar entornos de conda")
        b.clicked.connect(lambda: self._llenar_conda(self.venv(), refrescar=True))
        fc.addWidget(b)
        v.addWidget(self.fila_conda)
        self.info = etiqueta("", "suave")
        v.addWidget(self.info)
        self._llenar_conda("")
        self.rb_venv.toggled.connect(self._actualizar)
        self.rb_conda.toggled.connect(self._actualizar)
        self.ruta.cambiado.connect(self._actualizar)
        self.combo_conda.currentIndexChanged.connect(self._actualizar)
        self._actualizar()

    def usa_global(self) -> bool:
        return self.rb_global.isChecked()

    def es_conda(self) -> bool:
        return self.rb_conda.isChecked()

    def venv(self) -> str:
        """Carpeta del entorno elegido (venv o conda; vacío si es el global)."""
        if self.es_conda():
            return self.combo_conda.currentData() or ""
        return self.ruta.texto()

    def carpeta_venv(self) -> Path | None:
        """Carpeta del venv si es válida (para rutas de salida por defecto)."""
        if self.usa_global():
            return None
        try:
            return buscar_python_venv(self.venv())[1]
        except ValueError:
            return None

    def _llenar_conda(self, seleccion: str, refrescar: bool = False):
        self.combo_conda.blockSignals(True)
        self.combo_conda.clear()
        for e in detectar_entornos_conda(refrescar):
            texto = f"{e['nombre']} · {e['distribucion']}" + (f" · Python {e['version']}" if e["version"] else "")
            self.combo_conda.addItem(texto, e["ruta"])
            self.combo_conda.setItemData(self.combo_conda.count() - 1, e["ruta"], Qt.ItemDataRole.ToolTipRole)
        if seleccion:
            self._seleccionar_conda(seleccion)
        self.combo_conda.blockSignals(False)
        if refrescar:
            self._actualizar()

    def _seleccionar_conda(self, ruta: str):
        """Selecciona ese entorno; si no estaba en la lista (elegido a mano), lo agrega."""
        for i in range(self.combo_conda.count()):
            if norm(self.combo_conda.itemData(i) or "") == norm(ruta):
                self.combo_conda.setCurrentIndex(i)
                return
        self.combo_conda.addItem(f"{Path(ruta).name} · {ruta}", ruta)
        self.combo_conda.setCurrentIndex(self.combo_conda.count() - 1)

    def _elegir_conda(self):
        carpeta = QFileDialog.getExistingDirectory(self, "Carpeta del entorno de conda", self.venv())
        if not carpeta:
            return
        if not es_entorno_conda(carpeta):
            QMessageBox.warning(self, APP_NOMBRE, f"«{carpeta}» no es un entorno de conda (no tiene conda-meta\\). "
                                                  "Si es un venv, elige «Un entorno virtual (venv)».")
            return
        self._seleccionar_conda(str(Path(carpeta)))

    def _actualizar(self, *_):
        conda = self.es_conda()
        self.ruta.setVisible(not conda)
        self.ruta.setEnabled(not self.usa_global())
        self.fila_conda.setVisible(conda)
        if self.usa_global():
            self.info.setText("Se detectará al ejecutar (primer python del PATH).\n"
                              "Los archivos se guardan por defecto en el Escritorio.")
            self.info.setProperty("class", "suave")
        elif conda and not self.venv():
            self.info.setText("No encontré entornos de conda con Python. Usa «Otra carpeta…» para elegirlo a mano.")
            self.info.setProperty("class", "aviso")
        elif conda:
            try:
                exe, _ = buscar_python_venv(self.venv())
                self.info.setText(f"✓ Python encontrado: {exe}\nLos archivos se guardan por defecto en el Escritorio.")
                self.info.setProperty("class", "ok")
            except ValueError as e:
                self.info.setText(str(e))
                self.info.setProperty("class", "aviso")
        elif not self.venv():
            self.info.setText("Elige la carpeta del venv (la que contiene Scripts\\ o bin\\).")
            self.info.setProperty("class", "suave")
        else:
            try:
                exe, _ = buscar_python_venv(self.venv())
                self.info.setText(f"✓ Python encontrado: {exe}")
                self.info.setProperty("class", "ok")
            except ValueError as e:
                self.info.setText(str(e))
                self.info.setProperty("class", "aviso")
        refrescar_estilo(self.info)
        self.cambiado.emit()

    def estado(self) -> dict:
        return {"global": self.usa_global(), "venv": self.ruta.texto(), "conda": self.es_conda(),
                "conda_env": self.combo_conda.currentData() or ""}

    def establecer(self, d: dict):
        d = d or {}
        (self.rb_global if d.get("global") else self.rb_conda if d.get("conda") else self.rb_venv).setChecked(True)
        if d.get("venv"):
            self.ruta.establecer(d["venv"])
        if d.get("conda_env"):
            self.combo_conda.blockSignals(True)
            self._seleccionar_conda(d["conda_env"])
            self.combo_conda.blockSignals(False)
        self._actualizar()


class Consola(QPlainTextEdit):
    """
    Registro de solo lectura. Todo lo que llega se acumula y se escribe en bloque
    ~12 veces por segundo: así miles de líneas por segundo no congelan la interfaz.
    'agregar' escribe mensajes con hora y color; 'alimentar' recibe la salida cruda
    de un proceso (maneja \\r y los porcentajes de robocopy).
    """
    RE_PORCENTAJE = re.compile(r"^\s*\d+(\.\d+)?%\s*$")
    RE_CORTE = re.compile(r"(\r\n|\n|\r)")
    MAX_LINEAS = 20000
    # Dibujar cada línea cuesta ~30 µs; por encima de esto se muestran solo las más
    # recientes de cada tanda (nadie puede leer 20.000 líneas por segundo).
    LIMITE_POR_VACIADO = 1500

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("consola")
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setMaximumBlockCount(self.MAX_LINEAS)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._pendiente: list[tuple] = []
        self._formatos: dict[str, QTextCharFormat] = {}
        self._reiniciar_linea()
        self._cr_pendiente = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._vaciar)

    # ─── API ───
    def agregar(self, texto: str, tipo: str = "normal"):
        self._pendiente.append(("msg", str(texto), tipo, time.strftime("%H:%M:%S")))
        self._programar()

    def alimentar(self, texto: str):
        if texto:
            self._pendiente.append(("raw", texto))
            self._programar()

    def agregar_lineas(self, lineas: list[list[tuple[str, str]]], titulo: str = ""):
        """
        Varias líneas con partes de distinto color (ej. una tabla): [[(texto, tipo), …], …]. La hora (y el
        título) van en su propio renglón y las líneas debajo, pegadas a la izquierda.
        """
        self._pendiente.append(("lineas", lineas, time.strftime("%H:%M:%S"), titulo))
        self._programar()

    def cerrar_linea(self):
        self._pendiente.append(("fin",))
        self._programar()

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.document().isEmpty():
            return
        p = QPainter(self.viewport())       # vacío: un icono y una línea que dicen para qué es
        r = self.viewport().rect()
        baja = 28 if r.height() >= 100 else 0       # si no caben los dos, solo el texto
        if baja:
            p.setOpacity(0.6)
            icono("registro").paint(p, r.center().x() - 18, r.center().y() - 40, 36, 36)
        p.setPen(QColor(COLOR_LOG["suave"]))
        p.setFont(QApplication.font())
        p.setOpacity(1)
        p.drawText(r.adjusted(12, baja, -12, baja), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                   "Aquí verás en vivo lo que va haciendo")
        p.end()

    def limpiar(self):
        self._pendiente.clear()
        self.clear()
        self._reiniciar_linea()
        self._cr_pendiente = False

    # ─── internos ───
    def _programar(self):
        if not self._timer.isActive():
            self._timer.start()

    def _reiniciar_linea(self):
        self._linea, self._pct, self._tras_cr = "", "", False

    def _viva(self) -> str:
        return self._linea + (f"   {self._pct.strip()}" if self._pct else "")

    def _formato(self, tipo: str) -> QTextCharFormat:
        f = self._formatos.get(tipo)
        if f is None:
            f = QTextCharFormat()
            color = COLOR_LOG.get(tipo)
            if color:
                f.setForeground(QColor(color))
            if tipo in ("titulo", "destaca"):
                f.setFontWeight(QFont.Weight.Bold)
            self._formatos[tipo] = f
        return f

    def _al_final(self) -> bool:
        barra = self.verticalScrollBar()
        return barra.value() >= barra.maximum() - 4

    def _procesar_crudo(self, texto: str) -> list[str]:
        """Actualiza la línea en curso y devuelve las líneas que quedaron terminadas."""
        if self._cr_pendiente:
            texto, self._cr_pendiente = "\r" + texto, False
        if texto.endswith("\r"):  # puede ser la mitad de un \r\n: se decide con el siguiente trozo
            texto, self._cr_pendiente = texto[:-1], True
        terminadas = []
        for parte in self.RE_CORTE.split(texto):
            if parte in ("\r\n", "\n"):
                terminadas.append(self._viva())
                self._reiniciar_linea()
            elif parte == "\r":
                self._tras_cr = True
            elif parte:
                if self.RE_PORCENTAJE.match(parte):
                    self._pct = parte
                elif self._tras_cr:
                    self._linea, self._pct = parte, ""
                else:
                    self._linea += parte
                self._tras_cr = False
        return terminadas

    def _escribir_crudo(self, c: QTextCursor, terminadas: list[str]):
        """Sustituye la última línea (la 'viva') por las terminadas + la nueva línea viva."""
        if len(terminadas) > self.LIMITE_POR_VACIADO:
            omitidas = len(terminadas) - self.LIMITE_POR_VACIADO
            terminadas = [f"… {omitidas:,} líneas sin mostrar (llegan demasiado rápido)"] \
                + terminadas[-self.LIMITE_POR_VACIADO:]
        c.movePosition(QTextCursor.MoveOperation.End)
        c.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
        c.insertText("\n".join(terminadas + [self._viva()]), QTextCharFormat())

    def _escribir_msg(self, c: QTextCursor, texto: str, tipo: str, hora: str):
        c.movePosition(QTextCursor.MoveOperation.End)
        for i, linea in enumerate(texto.splitlines() or [""]):
            c.insertText(f"[{hora}] " if i == 0 else " " * 11, self._formato("suave"))
            c.insertText(linea, self._formato(tipo))
            c.insertText("\n", QTextCharFormat())

    def _escribir_lineas(self, c: QTextCursor, lineas: list, hora: str, titulo: str = ""):
        c.movePosition(QTextCursor.MoveOperation.End)
        c.insertText(f"[{hora}]" + (" " if titulo else ""), self._formato("suave"))
        c.insertText(titulo + "\n", self._formato("titulo"))
        for partes in lineas:
            for texto, tipo in partes:
                c.insertText(texto, self._formato(tipo))
            c.insertText("\n", QTextCharFormat())

    def _vaciar(self):
        items, self._pendiente = self._pendiente, []
        if not items:
            return
        # Si llegó una avalancha de mensajes, solo se muestran los últimos
        sobran = len(items) - self.LIMITE_POR_VACIADO
        omitidos = 0
        while sobran > 0 and items[omitidos][0] == "msg":
            omitidos += 1
            sobran -= 1
        if omitidos:
            items = [("msg", f"… {omitidos:,} líneas sin mostrar (llegan demasiado rápido)", "suave",
                      time.strftime("%H:%M:%S"))] + items[omitidos:]

        abajo = self._al_final()
        c = QTextCursor(self.document())
        c.beginEditBlock()
        terminadas: list[str] = []
        for item in items:
            if item[0] == "raw":
                terminadas += self._procesar_crudo(item[1])
                continue
            # 'fin' o 'msg': primero se cierra la línea cruda que estuviera a medias
            self._cr_pendiente = False
            if self._linea or self._pct:
                terminadas.append(self._viva())
                self._reiniciar_linea()
            if terminadas:
                # La línea viva ya está vacía, así que esto termina en salto de línea
                self._escribir_crudo(c, terminadas)
                terminadas = []
            if item[0] == "msg":
                self._escribir_msg(c, item[1], item[2], item[3])
            elif item[0] == "lineas":
                self._escribir_lineas(c, item[1], item[2], item[3])
        self._escribir_crudo(c, terminadas)
        c.endEditBlock()
        if abajo:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())


# ═════════════════════════════════════════════════════════════════════════════
# TAREAS EN SEGUNDO PLANO
# ═════════════════════════════════════════════════════════════════════════════

class Tarea(QThread):
    """
    Ejecuta funcion(tarea, *args) en otro hilo. La función usa tarea.log/progreso/revisar.
    Los mensajes y el progreso se guardan aquí y la página los recoge cada 100 ms
    (en vez de una señal por línea, que satura la interfaz).
    """
    listo = Signal(object)
    fallo = Signal(str)
    cancelado = Signal()

    def __init__(self, funcion, *args, parent=None):
        super().__init__(parent)
        self._funcion, self._args = funcion, args
        self.cancelada = False
        self._lock = threading.Lock()
        self._mensajes: list[tuple[str, str]] = []
        self._avance: tuple | None = None

    def cancelar(self):
        self.cancelada = True

    def revisar(self):
        if self.cancelada:
            raise Cancelado()

    def log(self, texto: str, tipo: str = "normal"):
        with self._lock:
            self._mensajes.append((texto, tipo))

    def progreso(self, actual: int, total: int, texto: str = ""):
        self._avance = (actual, total, texto)

    def tomar(self) -> tuple[list, tuple | None]:
        with self._lock:
            mensajes, self._mensajes = self._mensajes, []
        avance, self._avance = self._avance, None
        return mensajes, avance

    def run(self):
        try:
            self.listo.emit(self._funcion(self, *self._args))
        except Cancelado:
            self.cancelado.emit()
        except Exception as e:
            self.fallo.emit(f"{type(e).__name__}: {e}")


# ═════════════════════════════════════════════════════════════════════════════
# PÁGINA BASE
# ═════════════════════════════════════════════════════════════════════════════

class Pagina(QWidget):
    """Formulario a la izquierda (con scroll) + registro y progreso a la derecha."""
    sin_dialogos = False        # la autoprueba no puede esperar clics

    def __init__(self, ventana, titulo: str, descripcion: str):
        super().__init__()
        self.setObjectName("pagina")
        self.ventana = ventana
        self.config: Config = ventana.config
        self.tarea: Tarea | None = None
        self._acciones: list[QPushButton] = []
        self.salio_bien = True   # la barra queda llena solo si la última operación terminó bien

        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(SPACING_LG, SPACING_MD, SPACING_LG, SPACING_LG)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(SPACING_MD)
        raiz.addWidget(splitter)

        # ─── Izquierda ───
        izq = QWidget()
        vi = QVBoxLayout(izq)
        vi.setContentsMargins(0, 0, 0, 0)
        vi.setSpacing(SPACING_MD)
        cab = QVBoxLayout()
        cab.setSpacing(SPACING_XS)
        lbl_t = QLabel(titulo)
        lbl_t.setProperty("class", "titulo-pagina")
        cab.addWidget(lbl_t)
        cab.addWidget(etiqueta(descripcion, "suave"))
        vi.addLayout(cab)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.formulario = QWidget()
        self.formulario.setObjectName("contenidoScroll")
        self.cuerpo = QVBoxLayout(self.formulario)
        self.cuerpo.setContentsMargins(0, 0, SPACING_MD, 0)
        self.cuerpo.setSpacing(SPACING_MD)
        self.scroll.setWidget(self.formulario)
        vi.addWidget(self.scroll, 1)

        self.fila_acciones = QHBoxLayout()
        self.fila_acciones.setSpacing(SPACING_SM)
        self.fila_acciones.addStretch(1)
        self.btn_cancelar = boton("Cancelar", "peligro")
        self.btn_cancelar.setEnabled(False)
        self.btn_cancelar.clicked.connect(self.cancelar)
        self.fila_acciones.addWidget(self.btn_cancelar)
        vi.addLayout(self.fila_acciones)

        # ─── Derecha ───
        der, vd = tarjeta()
        cab_d = QHBoxLayout()
        lbl_r = QLabel("Registro")
        lbl_r.setProperty("class", "titulo-card")
        cab_d.addWidget(lbl_r)
        cab_d.addStretch(1)
        btn_limpiar = boton("Limpiar", "fantasma")
        cab_d.addWidget(btn_limpiar)
        vd.addLayout(cab_d)
        self.consola = Consola()
        btn_limpiar.clicked.connect(self.consola.limpiar)
        vd.addWidget(self.consola, 1)
        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.setRange(0, 1)
        self.barra.setValue(0)
        vd.addWidget(self.barra)
        self.lbl_estado = etiqueta("Listo.", "suave")
        vd.addWidget(self.lbl_estado)

        splitter.addWidget(izq)
        splitter.addWidget(der)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 6)
        splitter.setSizes([620, 600])
        self.splitter = splitter
        splitter.splitterMoved.connect(self._arrastrado)        # solo salta al arrastrarlo
        self._pulida = False

    # Qué parte del ancho se lleva el registro. Las páginas con el mismo número lo tienen siempre igual de ancho,
    # para que no brinque al pasar de una a otra; si lo arrastras en una, cambia en las demás de su grupo
    PARTE_REGISTRO = 0.488
    ANCHO_REGISTRO = 320        # lo mínimo para que se lea al lado del formulario

    def campos_completos(self) -> list:
        """Los SelectorRuta en los que tiene que caber entero su texto de ejemplo."""
        return []

    def ancho_formulario(self) -> int:
        """Lo mínimo para que en el formulario no se corte nada."""
        if not self._pulida:                # aún sin mostrarse: sin los estilos mediría de menos
            for w in self.formulario.findChildren(QWidget):
                w.ensurePolished()
            self._pulida = True
        margenes = 3 * SPACING_MD + 2       # los de la tarjeta y el hueco de la barra de desplazamiento
        return SPACING_SM + max([self.formulario.minimumSizeHint().width()]
                                + [margenes + s.ancho_completo() for s in self.campos_completos()])

    def _arrastrado(self, *_):
        if self.splitter.orientation() == Qt.Orientation.Horizontal:
            formulario, registro = self.splitter.sizes()
            self.ventana.partes_registro[self.PARTE_REGISTRO] = registro / max(formulario + registro, 1)

    def showEvent(self, e):
        super().showEvent(e)
        self._acomodar()
        QTimer.singleShot(0, self._acomodar)        # ya con los estilos puestos: antes mediría de menos

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._acomodar()

    def _acomodar(self):
        """El formulario nunca queda cortado: si no caben los dos lado a lado, el registro pasa abajo."""
        if not self.isVisible():
            return
        minimo = max(p.ancho_formulario() for _, p in self.ventana.paginas
                     if getattr(p, "PARTE_REGISTRO", None) == self.PARTE_REGISTRO)
        util = self.width() - 2 * SPACING_LG - self.splitter.handleWidth()
        cabe = util >= minimo + self.ANCHO_REGISTRO
        self.scroll.setMinimumWidth(minimo if cabe else 0)
        sentido = Qt.Orientation.Horizontal if cabe else Qt.Orientation.Vertical
        cambia = self.splitter.orientation() != sentido
        if cambia:
            self.splitter.setOrientation(sentido)
        if cabe:
            parte = self.ventana.partes_registro.get(self.PARTE_REGISTRO, self.PARTE_REGISTRO)
            registro = max(min(round(util * parte), util - minimo), self.ANCHO_REGISTRO)
            self.splitter.setSizes([util - registro, registro])
        elif cambia:
            self.splitter.setSizes([700, 260])

    # ─── helpers para subclases ───
    def agregar_accion(self, b: QPushButton):
        self.fila_acciones.insertWidget(len(self._acciones), b)
        self._acciones.append(b)

    def estado(self, texto: str):
        self.lbl_estado.setText(texto)

    def set_ocupado(self, ocupado: bool):
        self.formulario.setEnabled(not ocupado)
        for b in self._acciones:
            b.setEnabled(not ocupado)
        self.btn_cancelar.setEnabled(ocupado)
        if ocupado:
            self.salio_bien = True
            self.barra.setRange(0, 0)
        else:
            self.barra.setRange(0, 1)
            self.barra.setValue(1 if self.salio_bien else 0)
            self.actualizar_acciones()

    def actualizar_acciones(self):
        """Las subclases lo usan para habilitar botones según el estado."""

    def ocupada(self) -> bool:
        return self.tarea is not None

    def lanzar(self, funcion, args: tuple, al_terminar, texto_estado="Trabajando…"):
        self.tarea = t = Tarea(funcion, *args, parent=self)
        t.listo.connect(lambda r: (self._drenar(), al_terminar(r)))
        t.fallo.connect(self._fallo)
        t.cancelado.connect(self._cancelado)
        t.finished.connect(self._terminada)
        if not hasattr(self, "_sondeo"):
            self._sondeo = QTimer(self)
            self._sondeo.setInterval(100)
            self._sondeo.timeout.connect(self._drenar)
        self.estado(texto_estado)
        self.set_ocupado(True)
        self._sondeo.start()
        t.start()

    def _drenar(self):
        """Pasa al registro y a la barra lo que la tarea fue dejando desde la última vez."""
        if self.tarea is None:
            return
        mensajes, avance = self.tarea.tomar()
        for texto, tipo in mensajes:
            self.consola.agregar(texto, tipo)
        if avance:
            self._avance(*avance)

    def _avance(self, actual: int, total: int, texto: str):
        if total > 0:
            self.barra.setRange(0, total)
            self.barra.setValue(actual)
        else:
            self.barra.setRange(0, 0)
        if texto:
            self.estado(texto)

    def _fallo(self, mensaje: str):
        self.salio_bien = False
        self._drenar()
        self.consola.agregar(mensaje, "error")
        self.estado("Terminó con error.")

    def _cancelado(self):
        self.salio_bien = False
        self._drenar()
        self.consola.agregar("Operación cancelada.", "aviso")
        self.estado("Cancelado.")

    def _terminada(self):
        self._drenar()
        self._sondeo.stop()
        if self.tarea is not None:
            self.tarea.deleteLater()
        self.tarea = None
        self.set_ocupado(False)

    def cancelar(self):
        if self.tarea is not None:
            self.tarea.cancelar()
            self.estado("Cancelando…")

    def esperar(self, ms: int = 3000):
        if self.tarea is not None:
            self.tarea.wait(ms)

    def error(self, texto: str):
        QMessageBox.warning(self, APP_NOMBRE, texto)

    def rutas_sin_pisar(self, rutas: list[Path]) -> list[Path] | None:
        """
        Dónde guardar sin perder nada: si alguna ya existe, pregunta si se reemplaza, se guarda con otro
        nombre o se cancela (None). Solo cambia de nombre las que ya existen.
        """
        existentes = [r for r in rutas if r.exists()]
        if self.sin_dialogos or not existentes:
            return rutas
        otras = [ruta_libre(r) if r in existentes else r for r in rutas]
        nuevas = " y ".join(f"«{o.name}»" for r, o in zip(rutas, otras) if r in existentes)
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setWindowTitle(APP_NOMBRE)
        lineas = []
        for r in existentes:
            try:
                lineas.append(f"«{r}»  (del {time.strftime('%d/%m/%Y %H:%M', time.localtime(r.stat().st_mtime))})")
            except OSError:
                lineas.append(f"«{r}»")
        caja.setText("Ya existe:\n" + "\n".join(lineas) + "\n\nSi lo reemplazas, lo que tenía se pierde.")
        reemplazar = caja.addButton("Reemplazar", QMessageBox.ButtonRole.DestructiveRole)
        otro = caja.addButton("Guardar con otro nombre", QMessageBox.ButtonRole.AcceptRole)
        otro.setToolTip(f"Se guardará como {nuevas}")
        cancelar = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setInformativeText(f"Con otro nombre sería {nuevas}.")
        caja.setDefaultButton(otro)
        caja.setEscapeButton(cancelar)
        caja.exec()
        if caja.clickedButton() is reemplazar:
            return rutas
        return otras if caja.clickedButton() is otro else None


def mismo_contenido(ruta: Path, texto: str) -> bool:
    """¿Ese archivo de texto ya dice exactamente eso? (sin contar cómo termina cada línea)"""
    try:
        return ruta.read_text(encoding="utf-8") == normalizar_saltos(texto)
    except (OSError, UnicodeDecodeError):
        return False


def grid_opciones() -> QGridLayout:
    g = QGridLayout()
    g.setHorizontalSpacing(SPACING_MD)
    g.setVerticalSpacing(SPACING_SM)
    g.setColumnStretch(1, 1)
    return g


# ═════════════════════════════════════════════════════════════════════════════
# 1. COPIAR (ROBOCOPY)
# ═════════════════════════════════════════════════════════════════════════════

HILOS_CPU = os.cpu_count() or 8
# Robocopy usa 8 por defecto. Se escala con los hilos lógicos del PC, sin pasar de 32:
# el límite real suele ser el disco, no la CPU.
HILOS_RECOMENDADOS = max(8, min(32, HILOS_CPU))
HILOS_USB = 4
HILOS_HDD = 8
# Para el tiempo restante cada archivo "cuesta" como 64 KB extra: copiar miles de
# archivos pequeños tarda mucho más de lo que dicen sus bytes.
COSTO_POR_ARCHIVO = 64 * 1024

DEFAULT_COPIAR = {
    "origen": "",
    "destino": "",
    "copiar_carpeta": True,
    "excluir_carpetas": [[".venv*", True], ["__pycache__", True], ["venv*", True], ["build*", True]],
    "excluir_archivos": [],
    "reintentos": 4,
    "espera": 5,
    "multihilo": True,
    "hilos_auto": True,
    "hilos": HILOS_RECOMENDADOS,
    "calcular_total": True,
    "simular": False,
    "sin_porcentaje": False,
    "guardar_registro": False,
    "extra": "",
}
CARPETA_REGISTROS = CARPETA_DATOS / "registros"


def formatear_bytes(n: float) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return f"{n:.2f} TB"


def formatear_duracion(seg: float) -> str:
    seg = int(max(seg, 0))
    h, resto = divmod(seg, 3600)
    m, s = divmod(resto, 60)
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min {s:02d} s"
    return f"{s} s"


# ─── Tipo de disco (solo Windows) ───────────────────────────────────────────

NOMBRES_TIPO_DISCO = {"usb": "USB / tarjeta", "hdd": "disco mecánico (HDD)", "ssd": "SSD",
                      "red": "red", "desconocido": "tipo desconocido"}


def info_unidad(ruta: str) -> dict | None:
    """
    {'unidad': 'E:', 'tipo': 'usb'|'hdd'|'ssd'|'red'|'desconocido', 'modelo': str}
    Usa el bus del disco (IOCTL_STORAGE_QUERY_PROPERTY), así detecta también los discos
    USB externos que Windows muestra como "fijos". None si no se puede saber.
    """
    if not ES_WINDOWS or not ruta:
        return None
    ruta = ntpath.abspath(ruta)
    if ruta.startswith("\\\\"):
        return {"unidad": "\\\\" + ruta.lstrip("\\").split("\\")[0], "tipo": "red", "modelo": ""}
    unidad = ntpath.splitdrive(ruta)[0].upper()
    if len(unidad) != 2:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
        k32.GetDriveTypeW.restype = wintypes.UINT
        tipo_windows = k32.GetDriveTypeW(unidad + "\\")
        if tipo_windows in (0, 1):      # desconocida / no existe
            return None
        if tipo_windows == 4:           # unidad de red mapeada
            return {"unidad": unidad, "tipo": "red", "modelo": ""}

        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                        wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                        wintypes.LPVOID]
        k32.DeviceIoControl.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]

        # Acceso 0 = solo consultar (no necesita permisos de administrador)
        h = k32.CreateFileW(f"\\\\.\\{unidad}", 0, 0x1 | 0x2, None, 3, 0, None)
        if not h or h == ctypes.c_void_p(-1).value:
            return {"unidad": unidad, "tipo": "usb" if tipo_windows == 2 else "desconocido", "modelo": ""}
        try:
            def consultar(propiedad: int, tamano: int) -> bytes | None:
                consulta = (ctypes.c_ubyte * 12)()      # STORAGE_PROPERTY_QUERY
                ctypes.c_uint32.from_buffer(consulta, 0).value = propiedad
                salida = (ctypes.c_ubyte * tamano)()
                devuelto = wintypes.DWORD(0)
                ok = k32.DeviceIoControl(h, 0x002D1400, consulta, 12, salida, tamano,
                                         ctypes.byref(devuelto), None)
                return bytes(salida[:devuelto.value]) if ok else None

            bus = modelo = None
            d = consultar(0, 1024)                       # StorageDeviceProperty
            if d and len(d) >= 32:
                bus = int.from_bytes(d[28:32], "little")
                partes = []
                for off in (int.from_bytes(d[12:16], "little"), int.from_bytes(d[16:20], "little")):
                    if 0 < off < len(d):
                        partes.append(d[off:].split(b"\0", 1)[0].decode("ascii", "ignore").strip())
                modelo = " ".join(p for p in partes if p)
            penaliza = None
            d = consultar(7, 12)                         # StorageDeviceSeekPenaltyProperty
            if d and len(d) >= 9:
                penaliza = bool(d[8])
        finally:
            k32.CloseHandle(h)

        if bus in (7, 12, 13) or tipo_windows == 2:      # USB, SD, MMC o extraíble
            tipo = "usb"
        elif bus == 17 or penaliza is False:             # NVMe o sin penalización de búsqueda
            tipo = "ssd"
        elif penaliza:
            tipo = "hdd"
        else:
            tipo = "desconocido"
        return {"unidad": unidad, "tipo": tipo, "modelo": modelo or ""}
    except Exception:
        return None


def hilos_segun_discos(infos: list) -> tuple[int, str]:
    tipos = {i["tipo"] for i in infos if i}
    if "usb" in tipos:
        return HILOS_USB, "hay una unidad USB"
    if "hdd" in tipos:
        return HILOS_HDD, "hay un disco mecánico"
    if not tipos:
        return HILOS_RECOMENDADOS, f"tu PC tiene {HILOS_CPU} hilos lógicos"
    return HILOS_RECOMENDADOS, f"discos rápidos y {HILOS_CPU} hilos lógicos"


# ─── Robocopy: salida y progreso ────────────────────────────────────────────

def describir_codigo_robocopy(codigo: int, borra: str | None = None, simulado: bool = False,
                              borrados: int | None = None) -> tuple[str, str]:
    """
    borra: «/MIR» o «/PURGE» si se usó (entonces lo extra del destino se borra, no se queda).
    borrados: cuántos borró de verdad, si se sabe (robocopy también cuenta como «extra» las
    carpetas omitidas con /XD que hay en el destino, y esas no las borra).
    """
    if codigo >= 16:
        return "error", f"Código {codigo}: error grave, robocopy no copió nada (revisa rutas y permisos)."
    partes = []
    if codigo == 0:
        partes.append("No había nada que copiar: el destino ya estaba al día.")
    if codigo & 1:
        partes.append("Hay archivos que copiar (es una simulación: no se copió nada)." if simulado
                      else "Se copiaron archivos correctamente.")
    if codigo & 2:
        if borra and simulado:
            partes.append(f"Hay cosas que solo están en el destino: con {borra} se borrarían.")
        elif borra and borrados == 0:
            partes.append(f"Hay cosas que solo están en el destino y {borra} no borró (por ejemplo, carpetas "
                          "omitidas con /XD).")
        elif borra:
            partes.append(f"Se BORRÓ del destino lo que ya no estaba en el origen ({borra}).")
        else:
            partes.append("Hay cosas que solo están en el destino: " + ("no se tocarían." if simulado
                                                                        else "no se tocaron."))
    if codigo & 4:
        partes.append("Se detectaron archivos no coincidentes.")
    if codigo & 8:
        partes.append("Algunos archivos o carpetas NO se " + ("podrían" if simulado else "pudieron")
                      + " copiar (revisa el registro).")
    tipo = "error" if codigo & 8 else ("aviso" if codigo & 4 else "ok")
    return tipo, f"Código {codigo}: " + " ".join(partes)


def limpiar_ruta_robocopy(r: str) -> str:
    r = r.strip().strip('"')
    if not re.fullmatch(r"[A-Za-z]:[\\/]?", r):
        r = r.rstrip("\\/")
    return r


ROBOCOPY = str(Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "robocopy.exe")
# La raíz de una unidad (E:\) tiene los atributos «oculto» y «sistema», y guarda la papelera y los puntos
# de restauración: nada de eso debe llegar a la carpeta donde copias la unidad
ATRIBUTO_OCULTO, ATRIBUTO_SISTEMA = 0x2, 0x4
CARPETAS_DE_RAIZ = ("System Volume Information", "$RECYCLE.BIN")


def es_raiz_de_unidad(ruta: str) -> bool:
    """E:\\, \\\\servidor\\recurso o una carpeta donde está montado un volumen."""
    try:
        return os.path.ismount(ruta)
    except (OSError, ValueError):
        return False


def atributos_windows(ruta) -> int | None:
    """Atributos del archivo o carpeta (GetFileAttributes); None si no existe o no es Windows."""
    if not ES_WINDOWS:
        return None
    try:
        import ctypes
        ctypes.windll.kernel32.GetFileAttributesW.restype = ctypes.c_uint32
        a = ctypes.windll.kernel32.GetFileAttributesW(str(ruta))
        return None if a == 0xFFFFFFFF else int(a)
    except Exception:
        return None


def quitar_oculto_heredado(ruta, antes: int | None) -> bool:
    """
    Al copiar la raíz de una unidad, robocopy le pone a la carpeta de destino los atributos de esa raíz
    (oculto + sistema) y la carpeta «desaparece» del Explorador. Se le quitan los que no tenía antes de la
    copia (`antes`; None = no existía). True si quitó alguno.
    """
    ahora = atributos_windows(ruta)
    if ahora is None:
        return False
    heredados = ahora & (ATRIBUTO_OCULTO | ATRIBUTO_SISTEMA) & ~(antes or 0)
    if not heredados:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.kernel32.SetFileAttributesW(str(ruta), ahora & ~heredados))
    except Exception:
        return False


def es_ruta_relativa_omitida(carpeta: str) -> bool:
    """«z OLD\\V2.1 FINAL\\tools»: una ruta dentro del origen (no un nombre suelto ni una ruta completa)."""
    c = carpeta.strip().strip("\\/")
    return bool(re.search(r"[\\/]", c)) and not re.match(r"[A-Za-z]:", c) and not carpeta.strip().startswith("\\\\")


def completar_carpeta_omitida(carpeta: str, origen: str) -> str:
    """
    /XD de robocopy solo entiende nombres (build*) o rutas completas: con una ruta dentro del origen
    («z OLD\\V2.1 FINAL\\tools») no omitía nada. Se completa con el origen; así /MIR tampoco la borra del
    destino (probado con robocopy). Los nombres y las rutas completas quedan igual.
    """
    if not es_ruta_relativa_omitida(carpeta):
        return carpeta.strip()
    relativa = re.sub(r"^\.\\", "", carpeta.strip().replace("/", "\\").strip("\\"))
    return ntpath.join(origen, relativa)


# Filas del resumen final con 6 números (Total, Copiado, Omitido, No coinc., Error, Extras).
# Se identifican por su orden (Carpetas, Archivos, Bytes), no por el texto, que cambia con el idioma.
RE_RESUMEN = re.compile(r"^\s*[^\d\s][^:]*:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$")


def leer_resumen_robocopy(texto: str) -> dict | None:
    """
    Totales del resumen final. Sin /BYTES la fila de bytes no trae números exactos («38.61 g»):
    entonces «bytes» y «bytes_extra» quedan en None.
    """
    filas = [tuple(int(x) for x in m.groups())
             for m in (RE_RESUMEN.match(linea) for linea in texto.splitlines()) if m]
    if len(filas) < 2:
        return None
    carpetas, archivos = filas[0], filas[1]
    bytes_ = filas[2] if len(filas) >= 3 else None
    return {"archivos": archivos[1], "bytes": bytes_[1] if bytes_ else None, "omitidos": archivos[2],
            "archivos_extra": archivos[5], "carpetas_extra": carpetas[5], "bytes_extra": bytes_[5] if bytes_ else None}


# La tabla completa del final, para explicarla: filas Carpetas, Archivos y Bytes con 6 columnas.
# Sin /BYTES, los bytes vienen como «29.371 g» (k, m, g y t de 1024).
RE_FILA_TABLA = re.compile(r"^\s*[^\d\s][^:]{0,20}:\s+(.+?)\s*$")
COLUMNAS_ROBOCOPY = ("total", "copiado", "omitido", "no_coincide", "error", "extras")
UNIDADES_ROBOCOPY = {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3, "t": 1024 ** 4}


def _valores_fila_robocopy(resto: str) -> list[float] | None:
    valores: list[float] = []
    for token in resto.split():
        unidad = UNIDADES_ROBOCOPY.get(token.lower())
        if unidad and valores:
            valores[-1] *= unidad
        elif re.fullmatch(r"\d+(?:[.,]\d+)?", token):
            valores.append(float(token.replace(",", ".")))
        else:
            return None
    return valores


def leer_tabla_robocopy(texto: str) -> dict | None:
    """
    {"carpetas", "archivos", "bytes"} → {total, copiado, omitido, no_coincide, error, extras}.
    Las filas se reconocen por su forma y su orden, no por el texto (cambia con el idioma).
    «bytes» es None si esa fila no se pudo leer.
    """
    filas = []
    for linea in texto.splitlines():
        m = RE_FILA_TABLA.match(linea)
        valores = _valores_fila_robocopy(m.group(1)) if m else None
        if valores is not None and len(valores) == 6:
            filas.append(valores)
    if len(filas) < 2:
        return None
    filas = filas[-3:] if len(filas) >= 3 else filas
    return {"carpetas": dict(zip(COLUMNAS_ROBOCOPY, map(int, filas[0]))),
            "archivos": dict(zip(COLUMNAS_ROBOCOPY, map(int, filas[1]))),
            "bytes": dict(zip(COLUMNAS_ROBOCOPY, filas[2])) if len(filas) >= 3 else None}


RE_DURACION_ROBOCOPY = re.compile(r"(\d+):(\d{2}):(\d{2})")


def leer_tiempos_robocopy(texto: str) -> dict | None:
    """
    La fila de tiempos (Total, Copiado, ERROR, Extras) en segundos, la velocidad (bytes/s, si robocopy la
    escribe: con /MT no) y la línea de la hora en que terminó. None si no hay fila de tiempos.
    """
    tiempos = None
    velocidad = fin = None
    for linea in texto.splitlines():
        m = RE_FILA_TABLA.match(linea)
        if not m:
            continue
        tokens = m.group(1).split()
        if len(tokens) == 4 and all(RE_DURACION_ROBOCOPY.fullmatch(x) for x in tokens):
            segundos = [int(h) * 3600 + int(mi) * 60 + int(s)
                        for h, mi, s in (RE_DURACION_ROBOCOPY.fullmatch(x).groups() for x in tokens)]
            tiempos = dict(zip(("total", "copiando", "errores", "extras"), segundos))
            continue
        v = re.search(r"([\d.,]+)\s*Bytes/s", m.group(1), re.I)
        if v:
            velocidad = int(re.sub(r"\D", "", v.group(1)) or 0) or None
        elif re.search(r"\b(19|20)\d\d\b", m.group(1)) and re.search(r"\d:\d\d", m.group(1)):
            fin = m.group(1).strip()
    if tiempos is None:
        return None
    return dict(tiempos, velocidad=velocidad, fin=fin)


def dibujar_tabla(cabecera: list[str], filas: list[tuple[list[str], str]],
                  separar_antes: tuple[int, ...] = ()) -> list[list[tuple[str, str]]]:
    """
    Tabla con bordes para la consola (letra monoespaciada): una lista de líneas, cada una con sus
    partes [(texto, tipo de color)]. filas: [(celdas, tipo)]; la 1.ª columna va a la izquierda.
    separar_antes: índices de fila que llevan una raya encima.
    """
    anchos = [max(len(f[i]) for f in [cabecera] + [c for c, _ in filas]) for i in range(len(cabecera))]

    def raya(izq: str, medio: str, der: str) -> list[tuple[str, str]]:
        return [(izq + medio.join("─" * (a + 2) for a in anchos) + der, "suave")]

    def fila(celdas: list[str], tipo: str) -> list[tuple[str, str]]:
        partes = [("│", "suave")]
        for i, (celda, ancho) in enumerate(zip(celdas, anchos)):
            partes += [(" " + (celda.ljust(ancho) if i == 0 else celda.rjust(ancho)) + " ", tipo), ("│", "suave")]
        return partes
    lineas = [raya("┌", "┬", "┐"), fila(cabecera, "titulo"), raya("├", "┼", "┤")]
    for i, (celdas, tipo) in enumerate(filas):
        if i in separar_antes:
            lineas.append(raya("├", "┼", "┤"))
        lineas.append(fila(celdas, tipo))
    return lineas + [raya("└", "┴", "┘")]


def resumen_robocopy(t: dict, simulado: bool, borra: str | None, carpetas_borradas: int | None = None,
                     hay_exclusiones: bool = False) -> tuple[list, list[tuple[str, str]]]:
    """
    La tabla final de robocopy, ordenada para leerla: origen (y qué se copia y qué se omite), lo que
    solo está en el destino y CÓMO QUEDA EL DESTINO. Devuelve (líneas de la tabla, avisos [(tipo, texto)]).
    borra: «/MIR» o «/PURGE» si se usó. carpetas_borradas: las carpetas extra que borra de verdad (las
    excluidas con /XD que hay en el destino cuentan como «Extras», pero no se borran); None si no se sabe.
    """
    a, c, b = t["archivos"], t["carpetas"], t["bytes"]
    avisos: list[tuple[str, str]] = []

    def tam(col: str) -> float | None:
        return b[col] if b is not None else None

    def celdas(nombre: str, carpetas: int | None, archivos: int, tamano: float | None) -> list[str]:
        return [nombre, "—" if carpetas is None else f"{carpetas:,}", f"{archivos:,}",
                "?" if tamano is None else formatear_bytes(tamano)]

    # Con /MT robocopy cuenta de más las carpetas copiadas (el total y las omitidas sí salen bien)
    carpetas_copiadas = max(c["total"] - c["omitido"] - c["no_coincide"] - c["error"], 0)
    if c["copiado"] != carpetas_copiadas:
        avisos.append(("suave", ("Carpetas a copiar: " if simulado else "Carpetas copiadas: ")
                       + f"{carpetas_copiadas:,} (el total menos las omitidas). Robocopy decía {c['copiado']:,}: "
                         "con /MT (multihilo) las cuenta de más."))
    v = "se copiaría" if simulado else "se copió"
    filas = [(celdas("En el origen", c["total"], a["total"], tam("total")), "normal"),
             (celdas(f"  {v} (nuevo o cambiado)", carpetas_copiadas, a["copiado"], tam("copiado")), "ok"),
             (celdas("  " + ("se omitiría" if simulado else "se omitió") + " (ya igual o excluido)",
                     c["omitido"], a["omitido"], tam("omitido")), "suave")]
    if a["error"] or c["error"]:
        filas.append((celdas("  ERROR: " + ("no se podría copiar" if simulado else "no se pudo copiar"),
                             c["error"], a["error"], tam("error")), "error"))
        avisos.append(("error", f"⚠ {a['error'] + c['error']:,} elemento(s) " + ("darían" if simulado else "dieron")
                       + " ERROR aunque se reintentó (permisos, archivo en uso, ruta demasiado larga…): busca "
                         "«ERROR» en el registro."))
    if a["no_coincide"] or c["no_coincide"]:
        filas.append((celdas("  archivo y carpeta con el mismo nombre", c["no_coincide"], a["no_coincide"],
                             tam("no_coincide")), "aviso"))
        avisos.append(("aviso", f"⚠ {a['no_coincide'] + c['no_coincide']:,} choque(s) de nombre: hay un archivo en un "
                                "lado y una carpeta con el mismo nombre en el otro; robocopy no puede copiarlos."))

    # Lo que está en el destino y no en el origen: se queda, salvo con /MIR o /PURGE
    raya_destino = len(filas)
    if borra:
        carpetas_borrar = c["extras"] if carpetas_borradas is None else min(carpetas_borradas, c["extras"])
        filas.append((celdas("Solo en el destino: " + ("se BORRARÍA" if simulado else "se BORRÓ") + f" ({borra})",
                             carpetas_borrar, a["extras"], tam("extras")), "aviso"))
        quedan = (c["extras"] - carpetas_borrar, 0, 0.0)
        if quedan[0]:
            filas.append((celdas("Solo en el destino, excluido con /XD: se queda", quedan[0], 0, None), "normal"))
    else:
        filas.append((celdas("Solo en el destino: " + ("se queda" if simulado else "se quedó"),
                             c["extras"], a["extras"], tam("extras")), "normal"))
        quedan = (c["extras"], a["extras"], tam("extras"))

    # Cómo queda: lo del origen que no falló, más lo que solo estaba en el destino y no se borra
    final_c = c["total"] - c["error"] - c["no_coincide"] + quedan[0]
    final_a = a["total"] - a["error"] - a["no_coincide"] + quedan[1]
    final_b = (b["total"] - b["error"] - b["no_coincide"] + (quedan[2] or 0)) if b is not None else None
    raya_final = len(filas)
    filas.append((celdas("CÓMO QUEDARÍA EL DESTINO" if simulado else "CÓMO QUEDÓ EL DESTINO", final_c, final_a,
                         final_b), "destaca"))
    cabecera = ["Simulación (no se copió nada)" if simulado else "Copia", "Carpetas", "Archivos", "Tamaño"]
    lineas = dibujar_tabla(cabecera, filas, (raya_destino, raya_final))
    if hay_exclusiones:
        avisos.append(("suave", "«Cómo quedaría» es aproximado: lo que excluiste cuenta en el origen aunque no se "
                                "copie."))
    return lineas, avisos


def tabla_tiempos_robocopy(tiempos: dict, simulado: bool, bytes_copiados: float | None = None,
                           calculo: float | None = None) -> list:
    """
    Los tiempos de robocopy, cada uno con lo que significa, y debajo la hora en que terminó.
    calculo: lo que tardó la pasada previa que calcula el total para el % (segundos).
    """
    filas = [(["Total", formatear_duracion(tiempos["total"])], "normal"),
             (["  copiando archivos", "— (no copia)" if simulado else formatear_duracion(tiempos["copiando"])],
              "suave"),
             (["  reintentando lo que dio error", formatear_duracion(tiempos["errores"])],
              "error" if tiempos["errores"] else "suave"),
             (["  revisando lo que solo está en el destino", formatear_duracion(tiempos["extras"])], "suave")]
    separar = []
    if calculo:
        separar.append(len(filas))
        filas.append((["Antes: calcular el total (para el % y lo que falta)", formatear_duracion(calculo)], "suave"))
    velocidad = tiempos.get("velocidad")
    if not velocidad and bytes_copiados and tiempos["total"] >= 1:
        velocidad = bytes_copiados / tiempos["total"]
    if velocidad and not simulado:
        if not separar:
            separar.append(len(filas))
        filas.append((["Velocidad media", f"{formatear_bytes(velocidad)}/s"], "ok"))
    lineas = dibujar_tabla(["Tiempo de la simulación" if simulado else "Tiempo de la copia", "Duración"], filas,
                           tuple(separar[:1]))
    if tiempos.get("fin"):
        lineas.append([(f"Terminó: {tiempos['fin']}", "suave")])
    return lineas


# «*Archivo EXTRA  1234  F:\...», «*Directorio EXTRA  -1  F:\...\» (o «*EXTRA File» en inglés):
# está en el destino y no en el origen. Con /MIR o /PURGE robocopy lo borra.
RE_EXTRA_ROBOCOPY = re.compile(r"\*([^\t]*?EXTRA[^\t\d-]*)\s*(-?[\d.,]+(?:\s*[kmgt])?)\s*\t(.+?)\s*$", re.I)
OPCIONES_QUE_BORRAN = ("/MIR", "/PURGE")


def leer_extras_robocopy(texto: str) -> list[tuple[str, int]]:
    """
    (ruta, tamaño) de cada línea EXTRA; las carpetas terminan en «\\». Tamaño None si no viene
    en bytes exactos (sin /BYTES robocopy escribe «10.1 k»).
    """
    extras = []
    for linea in re.split(r"\r\n|\n|\r", texto):
        m = RE_EXTRA_ROBOCOPY.search(linea)
        if m:
            extras.append((m.group(3), int(m.group(2)) if re.fullmatch(r"-?\d+", m.group(2)) else None))
    return extras


def contar_extras(extras: list[tuple[str, int | None]]) -> dict:
    """Las mismas claves que el resumen de robocopy, pero contando solo lo que listó (lo que borra de verdad)."""
    archivos = [tam for ruta, tam in extras if not ruta.endswith(("\\", "/"))]
    exactos = all(t is not None for t in archivos)
    return {"archivos_extra": len(archivos), "carpetas_extra": len(extras) - len(archivos),
            "bytes_extra": sum(t for t in archivos if t and t > 0) if exactos else None}


class ProgresoRobocopy:
    """
    Lee la salida de robocopy (con /BYTES) y lleva la cuenta de bytes y archivos copiados.
    Cada línea de archivo trae su tamaño; el archivo anterior se da por terminado cuando
    aparece el siguiente, y el % por archivo (sin /MT) afina el avance dentro de uno grande.
    Con /MT esa cuenta no sirve (escribe la línea al EMPEZAR cada archivo): ahí manda hechos_escritos().
    """
    RE_ARCHIVO = re.compile(r"\t\s*(\d+)\t(.*\S)\s*$")
    RE_GUIONES = re.compile(r"^\s*-{20,}\s*$")

    def __init__(self, sin_cabecera: bool):
        # Con cabecera, la lista de archivos va entre la 3.ª y la 4.ª línea de guiones
        self._cuerpo = 0 if sin_cabecera else 3
        self._guiones = 0
        self._buffer = ""
        self._actual: int | None = None
        self._pct = 0.0
        self.bytes_hechos = 0
        self.archivos_hechos = 0
        self.anunciados = 0                 # bytes de todos los archivos que robocopy ya nombró
        self._acumulado = array("q")        # total anunciado tras cada archivo, en el orden de robocopy

    def alimentar(self, texto: str):
        self._buffer += texto
        partes = re.split(r"\r\n|\n|\r", self._buffer)
        self._buffer = partes.pop()
        for linea in partes:
            self._linea(linea)
        if Consola.RE_PORCENTAJE.match(self._buffer):
            self._linea(self._buffer)
            self._buffer = ""

    def _linea(self, linea: str):
        if Consola.RE_PORCENTAJE.match(linea):
            try:
                self._pct = float(linea.strip().rstrip("%"))
            except ValueError:
                pass
            return
        if self.RE_GUIONES.match(linea):
            self._guiones += 1
            return
        if self._guiones != self._cuerpo:
            return
        m = self.RE_ARCHIVO.search(linea)
        if not m or "*" in linea[:m.start()]:      # '*EXTRA': solo existe en el destino
            return
        if m.group(2).endswith(("\\", "/")):       # es una carpeta
            return
        self._cerrar_actual()
        self._actual, self._pct = int(m.group(1)), 0.0
        self.anunciados += self._actual
        self._acumulado.append(self.anunciados)

    def _cerrar_actual(self):
        if self._actual is not None:
            self.bytes_hechos += self._actual
            self.archivos_hechos += 1
            self._actual = None

    def terminar(self):
        self._cerrar_actual()

    def hechos(self) -> tuple[float, int]:
        parcial = self._actual * min(self._pct, 100.0) / 100 if self._actual else 0
        return self.bytes_hechos + parcial, self.archivos_hechos

    def hechos_escritos(self, escritos: int) -> tuple[float, int]:
        """
        Con los bytes que robocopy escribió de verdad (ContadorEscrituras). Los archivos terminados se estiman
        por el orden en que los nombró; con /MT su salida llega a tirones, así que pueden ir por detrás.
        """
        return escritos, bisect.bisect_right(self._acumulado, escritos)


class ContadorEscrituras:
    """
    Bytes que escribió un proceso, según Windows (GetProcessIoCounters). Con robocopy son los bytes copiados
    de verdad, también con /MT. escritos() da None si no se pueden leer.
    """

    def __init__(self, pid: int):
        self._h = None
        if not ES_WINDOWS or not pid:
            return
        try:
            import ctypes
            from ctypes import wintypes
            self._k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self._k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            self._k32.OpenProcess.restype = wintypes.HANDLE
            self._k32.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            self._k32.GetProcessIoCounters.restype = wintypes.BOOL
            self._k32.CloseHandle.argtypes = [wintypes.HANDLE]
            self._contadores = (ctypes.c_ulonglong * 6)()      # IO_COUNTERS
            self._ref = ctypes.byref(self._contadores)
            # Solo consultar (PROCESS_QUERY_LIMITED_INFORMATION): no necesita permisos de administrador
            self._h = self._k32.OpenProcess(0x1000, False, int(pid)) or None
        except (OSError, AttributeError):
            self._h = None

    def escritos(self) -> int | None:
        if self._h is None or not self._k32.GetProcessIoCounters(self._h, self._ref):
            return None
        return int(self._contadores[4])                         # WriteTransferCount

    def cerrar(self):
        if self._h is not None:
            self._k32.CloseHandle(self._h)
            self._h = None


class PaginaCopiar(Pagina):
    # Resultado de la detección de discos, que corre en otro hilo: consultar un disco
    # dormido o una unidad de red puede tardar segundos y congelaría la ventana.
    discos_detectados = Signal(object, int)

    def __init__(self, ventana):
        super().__init__(ventana, "Copiar con Robocopy",
                         "Copia una carpeta con todas sus subcarpetas omitiendo lo que no quieras. "
                         "La salida de robocopy se ve en vivo en el registro.")
        self.proceso: QProcess | None = None
        self._fase: str | None = None           # 'calculo' | 'copia'
        self._cancelado = False
        self._totales: dict | None = None
        self._progreso: ProgresoRobocopy | None = None
        self._muestras: deque = deque()
        self._t_inicio = 0.0
        self._salida_calculo: list[str] = []
        self._args_copia: list[str] = []
        self._cache_discos: dict[str, dict | None] = {}
        self._gen_discos = self._gen_mostrada = 0   # se muestra solo la última detección pedida
        self._tras_discos = None                # qué hacer cuando termine (iniciar la copia)
        self.discos_detectados.connect(self._discos_listos)
        self._archivo_registro = None
        self._ruta_registro: Path | None = None
        self._borra: str | None = None          # «/MIR» o «/PURGE» si la copia borra extras del destino
        self._final_salida = ""                 # el final de la salida (para leer el resumen de robocopy)
        self._t_calculo: float | None = None    # cuánto tardó la pasada previa (para el %)
        self._borrados: list = []               # líneas «*EXTRA» de la copia: lo que se borró de verdad
        self._linea_borrados = ""               # línea a medias entre dos lecturas
        self.sin_dialogos = False               # la autoprueba no puede esperar clics

        self.sesiones = BarraSesiones(self.config, "copiar", DEFAULT_COPIAR, self.obtener_estado,
                                      comparable=self._estado_comparable)
        self.sesiones.sesion_cargada.connect(self.aplicar_estado)
        self.cuerpo.addWidget(self.sesiones)

        # Rutas
        card, lay = tarjeta("Rutas", "También puedes arrastrar carpetas desde el explorador.")
        lay.addWidget(etiqueta("ORIGEN"))
        self.origen = SelectorRuta("carpeta", "Carpeta que quieres copiar")
        lay.addWidget(self.origen)
        lay.addWidget(etiqueta("DESTINO"))
        self.destino = SelectorRuta("carpeta", "Carpeta donde quedará la copia")
        lay.addWidget(self.destino)
        self.chk_carpeta = QCheckBox("Copiar la carpeta completa, no solo su contenido (como Ctrl+C / Ctrl+V)")
        lay.addWidget(self.chk_carpeta)
        self.lbl_resultado = etiqueta("", "suave")
        lay.addWidget(self.lbl_resultado)
        self.cuerpo.addWidget(card)

        # Exclusiones
        card, lay = tarjeta("Qué omitir")
        self.lista_carpetas = ListaEditable(
            "CARPETAS A OMITIR (/XD)", "Nombres o comodines (node_modules, .git, build*…), que omiten todas las "
            "que se llamen así, o una ruta dentro del origen (z OLD\\V2.1 FINAL\\tools), que omite solo esa.",
            "Agregar carpeta o patrón (varios separados por coma)")
        self.lista_archivos = ListaEditable(
            "ARCHIVOS A OMITIR (/XF)", "Nombres o comodines: *.tmp, *.log, Thumbs.db…",
            "Agregar archivo o patrón (varios separados por coma)")
        lay.addWidget(self.lista_carpetas)
        lay.addSpacing(SPACING_SM)
        lay.addWidget(self.lista_archivos)
        self.cuerpo.addWidget(card)

        # Opciones
        card, lay = tarjeta("Opciones")
        g = grid_opciones()
        self.sp_reintentos = SpinSinRueda()
        self.sp_reintentos.setRange(0, 9999)
        self.sp_espera = SpinSinRueda()
        self.sp_espera.setRange(0, 3600)
        self.sp_espera.setSuffix(" s")
        self.chk_mt = QCheckBox("Multihilo (/MT)")
        self.chk_mt.setToolTip("Copia varios archivos a la vez. Más rápido con muchos archivos pequeños.")
        fila_hilos = QHBoxLayout()
        fila_hilos.setSpacing(SPACING_SM)
        self.sp_hilos = SpinSinRueda()
        self.sp_hilos.setRange(1, 128)
        self.sp_hilos.setSuffix(" hilos")
        self.chk_auto = QCheckBox("Automático según el disco")
        self.chk_auto.setToolTip(f"USB o tarjeta: {HILOS_USB} · disco mecánico: {HILOS_HDD} · "
                                 f"SSD/NVMe: {HILOS_RECOMENDADOS} (tu PC tiene {HILOS_CPU} hilos lógicos)")
        fila_hilos.addWidget(self.sp_hilos, 1)
        fila_hilos.addWidget(self.chk_auto)
        self.lbl_discos = etiqueta("", "suave")
        self.chk_total = QCheckBox("Calcular el total antes de copiar (para ver % y tiempo restante)")
        self.chk_total.setToolTip("Hace una pasada rápida sin copiar nada (/L) para saber cuántos "
                                  "archivos y bytes hay que copiar de verdad. Así también avisa si no caben en el destino.")
        self.chk_simular = QCheckBox("Solo simular (/L): muestra qué haría sin copiar nada")
        self.chk_np = QCheckBox("Ocultar el % de cada archivo (/NP)")
        self.chk_registro = QCheckBox("Guardar el registro completo en un .txt (carpeta «registros»: Acerca de → Abrir registros)")
        self.chk_registro.setToolTip("Si robocopy va muy rápido, en pantalla solo se ven las últimas líneas; "
                                     "el .txt guarda todas.")
        self.txt_extra = QLineEdit()
        self.txt_extra.setPlaceholderText("Parámetros extra, ej. /XO /XJ")
        g.addWidget(etiqueta("REINTENTOS (/R)"), 0, 0)
        g.addWidget(self.sp_reintentos, 0, 1)
        g.addWidget(etiqueta("ESPERA ENTRE REINTENTOS (/W)"), 1, 0)
        g.addWidget(self.sp_espera, 1, 1)
        g.addWidget(self.chk_mt, 2, 0)
        g.addLayout(fila_hilos, 2, 1)
        g.addWidget(self.lbl_discos, 3, 1)
        g.addWidget(self.chk_total, 4, 0, 1, 2)
        g.addWidget(self.chk_simular, 5, 0, 1, 2)
        g.addWidget(self.chk_np, 6, 0, 1, 2)
        g.addWidget(self.chk_registro, 7, 0, 1, 2)
        g.addWidget(etiqueta("EXTRA"), 8, 0)
        g.addWidget(self.txt_extra, 8, 1)
        self.lbl_aviso_extra = etiqueta("", "aviso")
        self.lbl_aviso_extra.setVisible(False)
        g.addWidget(self.lbl_aviso_extra, 9, 1)
        lay.addLayout(g)
        self.cuerpo.addWidget(card)

        # Comando
        card, lay = tarjeta("Comando")
        self.lbl_comando = QLabel()
        self.lbl_comando.setProperty("class", "comando")
        self.lbl_comando.setWordWrap(True)
        self.lbl_comando.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.lbl_comando)
        if not ES_WINDOWS:
            lay.addWidget(etiqueta("Robocopy solo existe en Windows: aquí solo puedes ver el comando.", "aviso"))
        self.cuerpo.addWidget(card)
        self.cuerpo.addStretch(1)

        self.btn_copiar = boton("Iniciar copia", "primario")
        self.btn_copiar.clicked.connect(self.iniciar)
        self.agregar_accion(self.btn_copiar)

        # Timers: detección de discos (espera a que termines de escribir) y progreso
        self._timer_discos = QTimer(self)
        self._timer_discos.setSingleShot(True)
        self._timer_discos.setInterval(400)
        self._timer_discos.timeout.connect(self._detectar_discos)
        self._reloj = QTimer(self)
        self._reloj.setInterval(500)
        self._reloj.timeout.connect(self._actualizar_progreso)
        self._contador: ContadorEscrituras | None = None
        self._bytes_salida = 0          # lo que robocopy escribió en su salida (no son datos copiados)
        self._multihilo = False
        self._destino_vigilado: tuple[str, int | None] | None = None

        for sig in (self.origen.cambiado, self.destino.cambiado, self.chk_carpeta.toggled,
                    self.lista_carpetas.cambiado, self.lista_archivos.cambiado,
                    self.sp_reintentos.valueChanged, self.sp_espera.valueChanged, self.chk_mt.toggled,
                    self.chk_auto.toggled, self.sp_hilos.valueChanged, self.chk_total.toggled,
                    self.chk_simular.toggled, self.chk_np.toggled, self.chk_registro.toggled,
                    self.txt_extra.textChanged):
            sig.connect(self._cambio)
        for sig in (self.origen.cambiado, self.destino.cambiado, self.chk_carpeta.toggled):
            sig.connect(lambda *_: self._timer_discos.start())
        self.chk_auto.toggled.connect(lambda *_: self._detectar_discos())

        self.sesiones.cargar_inicial()
        self._detectar_discos()
        self._cambio()

    # ─── estado / sesiones ───
    def obtener_estado(self) -> dict:
        return {
            "origen": self.origen.texto(),
            "destino": self.destino.texto(),
            "copiar_carpeta": self.chk_carpeta.isChecked(),
            "excluir_carpetas": self.lista_carpetas.valores(),
            "excluir_archivos": self.lista_archivos.valores(),
            "reintentos": self.sp_reintentos.value(),
            "espera": self.sp_espera.value(),
            "multihilo": self.chk_mt.isChecked(),
            "hilos_auto": self.chk_auto.isChecked(),
            "hilos": self.sp_hilos.value(),
            "calcular_total": self.chk_total.isChecked(),
            "simular": self.chk_simular.isChecked(),
            "sin_porcentaje": self.chk_np.isChecked(),
            "guardar_registro": self.chk_registro.isChecked(),
            "extra": self.txt_extra.text().strip(),
        }

    @staticmethod
    def _estado_comparable(e: dict) -> dict:
        """Con los hilos en automático, el número lo pone el disco detectado: no es un cambio tuyo."""
        if e.get("hilos_auto"):
            e.pop("hilos", None)
        return e

    def aplicar_estado(self, e: dict):
        # Las rutas solo se cambian si la sesión trae alguna (así 'Predeterminada' no borra lo escrito)
        if e.get("origen"):
            self.origen.establecer(e["origen"])
        if e.get("destino"):
            self.destino.establecer(e["destino"])
        self.chk_registro.setChecked(bool(e.get("guardar_registro")))
        self.chk_carpeta.setChecked(bool(e.get("copiar_carpeta", True)))
        self.lista_carpetas.establecer(e.get("excluir_carpetas"))
        self.lista_archivos.establecer(e.get("excluir_archivos"))
        self.sp_reintentos.setValue(int(e.get("reintentos", 4)))
        self.sp_espera.setValue(int(e.get("espera", 5)))
        self.chk_mt.setChecked(bool(e.get("multihilo", True)))
        self.chk_auto.setChecked(bool(e.get("hilos_auto", True)))
        self.sp_hilos.setValue(int(e.get("hilos", HILOS_RECOMENDADOS)))
        self.chk_total.setChecked(bool(e.get("calcular_total", True)))
        self.chk_simular.setChecked(bool(e.get("simular")))
        self.chk_np.setChecked(bool(e.get("sin_porcentaje")))
        self.txt_extra.setText(e.get("extra", ""))
        self._detectar_discos()
        self._cambio()

    def _cambio(self, *_):
        self.sesiones.marcar_modificado()
        self.chk_auto.setEnabled(self.chk_mt.isChecked())
        self.sp_hilos.setEnabled(self.chk_mt.isChecked() and not self.chk_auto.isChecked())
        self.chk_total.setEnabled(not self.chk_simular.isChecked())
        destino = self.destino_efectivo()
        if not destino:
            self.lbl_resultado.setText("")
        elif self.chk_carpeta.isChecked() and destino == limpiar_ruta_robocopy(self.destino.texto()):
            self.lbl_resultado.setText("El origen es una unidad completa: se copiará su contenido.")
        else:
            self.lbl_resultado.setText(f"La copia quedará en: {destino}")
        self.lbl_comando.setText(self._comando_texto(self.argumentos()))
        avisos = []
        borra = self._opcion_borrado()
        if borra:
            avisos.append(f"⚠ {borra} BORRA del destino lo que ya no esté en el origen. Antes de copiar se "
                          "calcula qué se borraría y se te pregunta.")
        if {"/MOV", "/MOVE"} & {a.upper() for a in self._extra_args()}:
            avisos.append("⚠ /MOV y /MOVE borran los archivos del ORIGEN después de copiarlos.")
        self.lbl_aviso_extra.setText("\n".join(avisos))
        self.lbl_aviso_extra.setVisible(bool(avisos))

    def _opcion_borrado(self) -> str | None:
        """«/MIR» o «/PURGE» si están en los parámetros extra: con ellas robocopy borra en el destino."""
        extras = {a.upper() for a in self._extra_args()}
        return next((o for o in OPCIONES_QUE_BORRAN if o in extras), None)

    def _lista_completa(self) -> bool:
        """Si robocopy lista cada archivo y carpeta (con /NFL o /NDL en los extra no los nombra)."""
        return not ({"/NFL", "/NDL"} & {a.upper() for a in self._extra_args()})

    def _cuenta_extras(self, resumen: dict | None, extras: list) -> dict | None:
        """
        Qué se borra: lo que robocopy lista como EXTRA. Su resumen cuenta también las carpetas omitidas
        con /XD que hay en el destino (y esas no las borra); se usa solo si no lista los nombres.
        """
        if self._lista_completa():
            return contar_extras(extras)
        return resumen

    def _anotar_borrados(self, texto: str, final: bool = False):
        partes = re.split(r"\r\n|\n|\r", self._linea_borrados + texto)
        self._linea_borrados = "" if final else partes.pop()
        self._borrados += leer_extras_robocopy("\n".join(partes))

    # ─── discos / hilos ───
    @staticmethod
    def _clave_disco(ruta: str) -> str | None:
        if not ruta:
            return None
        return ntpath.splitdrive(ntpath.abspath(ruta))[0].upper() if ES_WINDOWS else ruta

    def _detectar_discos(self, refrescar: bool = False, luego=None):
        """Consulta en otro hilo los discos que falten (o todos con refrescar) y luego los muestra."""
        rutas = (self.origen.texto(), self.destino.texto())
        faltan = {}
        for ruta in rutas:
            clave = self._clave_disco(ruta)
            if clave and (refrescar or clave not in self._cache_discos):
                faltan[clave] = ruta
        if luego is not None:
            self._tras_discos = luego
        if not faltan:
            self._mostrar_discos()
            if self._gen_discos == self._gen_mostrada:      # no hay otra consulta en curso
                self._ejecutar_tras_discos()
            return
        self._gen_discos += 1
        gen = self._gen_discos

        def consultar():
            resultado = {}
            for clave, ruta in faltan.items():
                try:
                    resultado[clave] = info_unidad(ruta)
                except Exception:
                    resultado[clave] = None
            self.discos_detectados.emit(resultado, gen)

        threading.Thread(target=consultar, daemon=True, name="detectar_discos").start()

    def _discos_listos(self, resultado: dict, gen: int):
        self._cache_discos.update(resultado)
        if gen != self._gen_discos:
            return          # llegará una detección más nueva
        self._gen_mostrada = gen
        self._mostrar_discos()
        self._ejecutar_tras_discos()

    def _ejecutar_tras_discos(self):
        accion, self._tras_discos = self._tras_discos, None
        if accion is not None:
            accion()

    def _mostrar_discos(self):
        infos = [self._cache_discos.get(self._clave_disco(self.origen.texto())),
                 self._cache_discos.get(self._clave_disco(self.destino.texto()))]
        hilos, motivo = hilos_segun_discos(infos)
        partes = []
        for nombre, info in (("Origen", infos[0]), ("Destino", infos[1])):
            if info:
                modelo = f" · {info['modelo']}" if info["modelo"] else ""
                partes.append(f"{nombre} {info['unidad']}: {NOMBRES_TIPO_DISCO[info['tipo']]}{modelo}")
        texto = " | ".join(partes) if partes else "No se pudo detectar el tipo de disco."
        self.lbl_discos.setText(f"{texto}\nRecomendado: {hilos} hilos ({motivo}).")
        if self.chk_auto.isChecked() and self.sp_hilos.value() != hilos:
            # Cambio automático: no cuenta como modificación de la sesión
            self.sp_hilos.blockSignals(True)
            self.sp_hilos.setValue(hilos)
            self.sp_hilos.blockSignals(False)
            self.lbl_comando.setText(self._comando_texto(self.argumentos()))

    # ─── robocopy ───
    def destino_efectivo(self) -> str:
        """Destino real: con 'carpeta completa' es <destino>\\<nombre de la carpeta de origen>."""
        destino = limpiar_ruta_robocopy(self.destino.texto())
        origen = limpiar_ruta_robocopy(self.origen.texto())
        if not destino or not origen or not self.chk_carpeta.isChecked():
            return destino
        nombre = ntpath.basename(origen.rstrip("\\/"))
        if not nombre or re.fullmatch(r"[A-Za-z]:", nombre):
            return destino  # es una unidad (C:\): no hay carpeta que crear
        return ntpath.join(destino, nombre)

    def _base_args(self, extra_xd: list[str] | None = None) -> list[str]:
        origen = limpiar_ruta_robocopy(self.origen.texto()) or "<origen>"
        args = [origen, self.destino_efectivo() or "<destino>", "/E"]
        carpetas = [completar_carpeta_omitida(c, origen) for c in self.lista_carpetas.activos()] + (extra_xd or [])
        if carpetas:
            args += ["/XD", *carpetas]
        archivos = self.lista_archivos.activos()
        if archivos:
            args += ["/XF", *archivos]
        return args

    def _extra_args(self) -> list[str]:
        extra = self.txt_extra.text().strip()
        if not extra:
            return []
        try:
            partes = shlex.split(extra, posix=False)
        except ValueError:
            partes = extra.split()
        return [p.strip('"') for p in partes if p.strip('"')]

    def _con_progreso(self) -> bool:
        return self.chk_total.isChecked() and not self.chk_simular.isChecked()

    def argumentos(self, extra_xd: list[str] | None = None) -> list[str]:
        args = self._base_args(extra_xd)
        args += [f"/R:{self.sp_reintentos.value()}", f"/W:{self.sp_espera.value()}"]
        if self.chk_mt.isChecked():
            args.append(f"/MT:{self.sp_hilos.value()}")
        elif not self.chk_np.isChecked():
            args.append("/ETA")
        if self.chk_np.isChecked():
            args.append("/NP")
        if self.chk_simular.isChecked():
            args.append("/L")
        if self._con_progreso():
            args.append("/BYTES")   # tamaños exactos en cada línea para calcular el avance
        return args + self._extra_args()

    def argumentos_calculo(self, extra_xd: list[str] | None = None) -> list[str]:
        """
        Pasada rápida sin copiar nada (/L): solo el resumen con los totales. Si la copia borra
        (/MIR, /PURGE) también lista los nombres, para enseñar qué se borraría antes de hacerlo.
        """
        args = self._base_args(extra_xd)
        args += ["/L"] + ([] if self._opcion_borrado() else ["/NFL", "/NDL"]) + ["/NJH", "/NP", "/BYTES", "/R:0", "/W:0"]
        if self.chk_mt.isChecked():
            args.append(f"/MT:{self.sp_hilos.value()}")
        return args + self._extra_args()

    @staticmethod
    def _comando_texto(args: list[str]) -> str:
        return "robocopy " + " ".join(f'"{a}"' if " " in a else a for a in args)

    def iniciar(self):
        origen = self.origen.texto()
        destino = self.destino_efectivo()
        if not origen or not Path(origen).is_dir():
            self.error("La carpeta de origen no existe.")
            return
        if not destino:
            self.error("Elige la carpeta de destino.")
            return
        if norm(origen) == norm(destino):
            self.error("El origen y el destino son la misma carpeta.")
            return
        # Robocopy rechaza la copia entera («parámetro no válido») si una ruta lleva comodines
        con_comodin = [c for c in self.lista_carpetas.activos() if re.search(r"[\\/]", c.strip().strip("\\/"))
                       and re.search(r"[*?]", c)]
        if con_comodin:
            self.error(f"Robocopy no acepta comodines dentro de una ruta: «{con_comodin[0]}». Usa un nombre con "
                       "comodín (build*), que omite todas las que se llamen así, o la ruta sin comodines.")
            return
        for c in self.lista_carpetas.activos():
            ruta = completar_carpeta_omitida(c, limpiar_ruta_robocopy(origen))
            if ruta != c.strip() and not Path(ruta).is_dir():
                self.consola.agregar(f"⚠ «{c}» no existe dentro del origen, así que no omite nada (la ruta es a "
                                     "partir de la carpeta de origen).", "aviso")
        # Origen DENTRO del destino con /MIR o /PURGE: robocopy ve la carpeta de origen como algo que «sobra»
        # en el destino y la borra junto con todo lo demás (comprobado con /L). Rutas reales, por si hay enlaces.
        borra = self._opcion_borrado()
        if borra and (esta_dentro(origen, destino)
                      or esta_dentro(os.path.realpath(origen), os.path.realpath(destino))):
            self.error(f"El origen está DENTRO del destino y {borra} borra del destino todo lo que no esté en el "
                       f"origen: borraría el propio origen («{origen}») y lo demás que hay en «{destino}». Elige otra "
                       f"carpeta de destino o quita {borra}.")
            return
        extra_xd = []
        if es_raiz_de_unidad(origen):
            # La papelera y los puntos de restauración de la unidad no son tuyos: copiarlos da errores de acceso
            del_sistema = [ntpath.join(limpiar_ruta_robocopy(origen), n) for n in CARPETAS_DE_RAIZ
                           if os.path.isdir(os.path.join(origen, n))]
            if del_sistema:
                extra_xd += del_sistema
                self.consola.agregar("El origen es una unidad completa: no se copian sus carpetas del sistema ("
                                     + ", ".join(CARPETAS_DE_RAIZ) + ").", "suave")
        if esta_dentro(destino, origen):
            r = QMessageBox.question(
                self, APP_NOMBRE,
                "El destino está DENTRO del origen. Para no copiar la copia sobre sí misma, "
                "se añadirá el destino a las carpetas omitidas.\n\n¿Continuar?")
            if r != QMessageBox.StandardButton.Yes:
                return
            extra_xd.append(destino)
        if not ES_WINDOWS:
            self.error("Robocopy solo está disponible en Windows.")
            return

        self._cancelado = False
        self._totales = None
        self._progreso = None
        self._borra = self._opcion_borrado()
        self._final_salida = self._linea_borrados = ""
        self._borrados = []
        self._fase = "discos"
        self.set_ocupado(True)
        self.estado("Revisando los discos…")
        # Se vuelven a consultar por si conectaste otro USB con la misma letra;
        # los hilos automáticos se ajustan antes de armar el comando.
        self._detectar_discos(refrescar=True, luego=lambda: self._iniciar_tras_discos(extra_xd))

    def _iniciar_tras_discos(self, extra_xd: list[str]):
        if self._fase != "discos":      # se canceló mientras se revisaban los discos
            return
        self._args_copia = self.argumentos(extra_xd)
        # Con /MIR o /PURGE siempre se calcula antes (aunque no pidas el %): hay que saber qué se borraría
        self._t_calculo = None
        if self._con_progreso() or (self._borra and not self.chk_simular.isChecked()):
            self._fase = "calculo"
            self._t_calculo = time.monotonic()      # al acabar el cálculo pasa a ser su duración
            self._salida_calculo = []
            self.consola.agregar("Calculando cuánto hay que copiar…", "suave")
            self.estado("Calculando el tamaño de la copia…")
            self._lanzar_proceso(self.argumentos_calculo(extra_xd))
        else:
            self._arrancar_copia()

    def _lanzar_proceso(self, args: list[str]):
        self._decoder = codecs.getincrementaldecoder(codificacion_consola())(errors="replace")
        self.proceso = QProcess(self)
        self.proceso.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proceso.readyReadStandardOutput.connect(self._leer)
        self.proceso.finished.connect(self._terminado)
        self.proceso.errorOccurred.connect(self._error_proceso)
        # Con su ruta completa: por nombre, Windows lo buscaría también en la carpeta actual y en el PATH
        self.proceso.start(ROBOCOPY if os.path.isfile(ROBOCOPY) else "robocopy", args)

    def _arrancar_copia(self):
        self._fase = "copia"
        simular = self.chk_simular.isChecked()
        # Copiar una unidad completa deja oculta la carpeta de destino: se anota cómo estaba para arreglarla
        self._destino_vigilado = None
        if not simular and es_raiz_de_unidad(self._args_copia[0]):
            self._destino_vigilado = (self._args_copia[1], atributos_windows(self._args_copia[1]))
        if self._con_progreso():
            extras = [a.upper() for a in self._extra_args()]
            self._progreso = ProgresoRobocopy(sin_cabecera="/NJH" in extras)
        self.consola.agregar("▶ " + self._comando_texto(self._args_copia), "titulo")
        self.estado("Simulando…" if simular else "Copiando…")
        self._abrir_registro()
        self._t_inicio = time.monotonic()
        self._muestras.clear()
        self._contador, self._bytes_salida = None, 0
        self._multihilo = any(a.upper().startswith("/MT") for a in self._args_copia)
        if self._progreso is not None:
            self._reloj.start()
        self._lanzar_proceso(self._args_copia)

    def _leer(self):
        if self.proceso is None:
            return
        datos = bytes(self.proceso.readAllStandardOutput())
        texto = self._decoder.decode(datos)
        if self._fase == "calculo":
            self._salida_calculo.append(texto)
            return
        self._bytes_salida += len(datos)
        self._final_salida = (self._final_salida + texto)[-8000:]
        if self._borra:
            self._anotar_borrados(texto)
        if self._progreso is not None:
            self._progreso.alimentar(texto)
        if self._archivo_registro is not None:
            self._archivo_registro.write(texto)
        self.consola.alimentar(texto)

    def _terminado(self, codigo: int, estado_salida):
        # Qt puede avisar «finished» antes que el último «readyRead»: se lee lo que quedó en el búfer
        self._leer()
        resto = self._decoder.decode(b"", final=True)
        if resto:
            if self._fase == "calculo":
                self._salida_calculo.append(resto)
            else:
                self.consola.alimentar(resto)
                self._final_salida = (self._final_salida + resto)[-8000:]
                if self._borra:
                    self._anotar_borrados(resto)
                if self._archivo_registro is not None:
                    self._archivo_registro.write(resto)
                if self._progreso is not None:
                    self._progreso.alimentar(resto)
        if self.proceso is not None:
            self.proceso.deleteLater()
            self.proceso = None

        if self._cancelado:
            self.consola.cerrar_linea()
            self.consola.agregar("Copia cancelada por el usuario.", "aviso")
            self.estado("Cancelado.")
            self.salio_bien = False
            self._fin()
            return
        if self._fase == "calculo":
            self._calculo_listo(codigo)
            return

        self.consola.cerrar_linea()
        if estado_salida == QProcess.ExitStatus.CrashExit:
            self.consola.agregar("Robocopy se cerró de forma inesperada.", "error")
            self.estado("Terminó con error.")
            self.salio_bien = False
        else:
            simulado = self.chk_simular.isChecked()
            borrado = None
            if self._borra:
                self._anotar_borrados("", final=True)
                borrado = self._cuenta_extras(leer_resumen_robocopy(self._final_salida), self._borrados)
            n_borrados = borrado["archivos_extra"] + borrado["carpetas_extra"] if borrado and not simulado else None
            tipo, texto = describir_codigo_robocopy(codigo, self._borra, simulado, n_borrados)
            self.consola.agregar(texto, tipo)
            self.estado("Terminado." if tipo != "error" else "Terminó con errores.")
            self.salio_bien = tipo != "error"
            # La tabla de robocopy, ordenada y con cómo queda el destino (con /NJS robocopy no la escribe)
            tabla = leer_tabla_robocopy(self._final_salida)
            if tabla is not None:
                lineas, avisos = resumen_robocopy(
                    tabla, simulado, self._borra,
                    borrado["carpetas_extra"] if borrado and self._lista_completa() else None,
                    hay_exclusiones=bool(self.lista_carpetas.activos() or self.lista_archivos.activos()))
                self.consola.agregar_lineas(lineas, "Resumen:")
                for tipo_aviso, aviso in avisos:
                    self.consola.agregar(aviso, tipo_aviso)
                tiempos = leer_tiempos_robocopy(self._final_salida)
                if tiempos is not None:
                    self.consola.agregar_lineas(tabla_tiempos_robocopy(
                        tiempos, simulado, (tabla["bytes"] or {}).get("copiado"), self._t_calculo), "Tiempos:")
                self._resumen_final(mostrar=False)
            else:
                if self._borra and not simulado:
                    self._resumen_borrado(borrado)
                self._resumen_final()
        self._fin()

    @staticmethod
    def _texto_extras(t: dict) -> str:
        partes = []
        if t["archivos_extra"]:
            tam = f" ({formatear_bytes(t['bytes_extra'])})" if t.get("bytes_extra") else ""
            partes.append(f"{t['archivos_extra']:,} archivo(s){tam}")
        if t["carpetas_extra"]:
            partes.append(f"{t['carpetas_extra']:,} carpeta(s)")
        return " y ".join(partes)

    def _resumen_borrado(self, t: dict | None):
        """Lo que robocopy borró del destino (sus líneas «*EXTRA», o su resumen si no las escribió)."""
        if t is None:
            self.consola.agregar(f"No se pudo leer cuánto borró {self._borra}: revisa las líneas «*EXTRA» del "
                                 "registro.", "aviso")
        elif t["archivos_extra"] or t["carpetas_extra"]:
            self.consola.agregar(f"🗑 Borrado del destino ({self._borra}): {self._texto_extras(t)} que ya no estaban "
                                 "en el origen.", "aviso")
        else:
            self.consola.agregar(f"{self._borra}: no hubo nada que borrar en el destino.", "suave")

    def _calculo_listo(self, codigo: int):
        self._t_calculo = time.monotonic() - self._t_calculo
        salida = "".join(self._salida_calculo)
        self._totales = leer_resumen_robocopy(salida)
        if codigo >= 16 or self._totales is None or self._totales["bytes"] is None:
            self.consola.agregar("No se pudo calcular el total; se copiará sin porcentaje.", "aviso")
            self._totales = None
        else:
            t = self._totales
            texto = f"Hay que copiar {t['archivos']:,} archivos ({formatear_bytes(t['bytes'])})"
            if t["omitidos"]:
                texto += f"; {t['omitidos']:,} ya están iguales en el destino y se saltan"
            if self._borra:
                extras = self._texto_extras(self._cuenta_extras(t, leer_extras_robocopy(salida)))
                if extras:
                    texto += (f". Además se BORRARÁN del destino {extras} que ya no están en el origen "
                              f"({self._borra})")
            else:
                extras = self._texto_extras(t)
                if extras:
                    texto += f". En el destino hay {extras} que no están en el origen: no se tocan"
            self.consola.agregar(texto + ".", "aviso" if self._borra and extras else "ok")
        if not self._hay_espacio(self._totales):
            self.consola.agregar("No se copió nada: cancelaste la copia porque puede no caber.", "aviso")
            self.estado("Cancelado.")
            self.salio_bien = False
            self._fin()
            return
        if self._borra and not self._confirmar_borrado(self._totales, leer_extras_robocopy(salida)):
            self.consola.agregar(f"No se copió ni se borró nada: cancelaste la copia con {self._borra}.", "aviso")
            self.estado("Cancelado.")
            self.salio_bien = False
            self._fin()
            return
        self._arrancar_copia()

    def _hay_espacio(self, totales: dict | None) -> bool:
        """Compara lo que hay que copiar con lo libre en el destino. False = no cabe y elegiste cancelar."""
        if not totales or not totales["bytes"]:
            return True
        destino = self.destino_efectivo()
        libre = espacio_libre(destino)
        if libre is None:
            return True
        se_borra = (totales["bytes_extra"] or 0) if self._borra else 0      # /MIR libera eso al ir copiando
        falta = totales["bytes"] - se_borra - libre
        if falta <= 0:
            return True
        texto = (f"Puede que no quepa: hay que copiar {formatear_bytes(totales['bytes'])} y en el destino quedan "
                 f"{formatear_bytes(libre)} libres (faltarían {formatear_bytes(falta)}).")
        self.consola.agregar("⚠ " + texto, "aviso")
        if self.sin_dialogos:
            return False
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setWindowTitle(APP_NOMBRE)
        caja.setText(f"{texto}\n\nDestino: {destino}")
        caja.setInformativeText("Solo cabría si muchos de esos archivos reemplazan a otros que ya están ahí. Si se "
                                "llena el disco, la copia se queda a medias.")
        si = caja.addButton("Copiar de todos modos", QMessageBox.ButtonRole.DestructiveRole)
        no = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(no)
        caja.exec()
        return caja.clickedButton() is si

    def _confirmar_borrado(self, resumen: dict | None, extras: list[tuple[str, int]]) -> bool:
        """Antes de que /MIR o /PURGE borren algo del destino: qué se va a borrar y si sigues."""
        totales = self._cuenta_extras(resumen, extras) if resumen is not None else None
        if totales is not None and not totales["archivos_extra"] and not totales["carpetas_extra"]:
            return True                         # no hay nada que borrar
        for ruta, _ in extras[:40]:
            self.consola.agregar(f"   se borraría: {ruta}", "aviso")
        if len(extras) > 40:
            self.consola.agregar(f"   … y {len(extras) - 40:,} más.", "aviso")
        if self.sin_dialogos:
            return True
        destino = self.destino_efectivo()
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setWindowTitle(APP_NOMBRE)
        if totales is None:
            caja.setText(f"No se pudo calcular qué borraría {self._borra} en:\n{destino}\n\n"
                         f"{self._borra} BORRA del destino todo lo que no esté en el origen. Si no estás seguro, "
                         "cancela y prueba antes con «Solo simular (/L)».")
        else:
            caja.setText(f"{self._borra} va a BORRAR del destino {self._texto_extras(totales)} que ya no están "
                         f"en el origen:\n{destino}\n\nNo van a la Papelera: se borran de verdad.\n\n"
                         "¿Copiar y borrarlos?")
            if extras:
                caja.setInformativeText("La lista completa está en «Mostrar detalles…» y en el registro.")
                caja.setDetailedText("\n".join(ruta for ruta, _ in extras[:5000])
                                     + (f"\n… y {len(extras) - 5000:,} más" if len(extras) > 5000 else ""))
        si = caja.addButton("Copiar y borrar", QMessageBox.ButtonRole.DestructiveRole)
        no = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(no)
        caja.exec()
        return caja.clickedButton() is si

    def _resumen_final(self, mostrar: bool = True):
        """mostrar=False: solo cierra el avance (los tiempos ya salen en la tabla de tiempos)."""
        if self._progreso is None or self.chk_simular.isChecked():
            return
        self._progreso.terminar()
        if not mostrar:
            return
        duracion = time.monotonic() - self._t_inicio
        b, n = self._progreso.hechos()
        velocidad = f" · promedio {formatear_bytes(b / duracion)}/s" if duracion >= 1 else ""
        self.consola.agregar(f"Tiempo total: {formatear_duracion(duracion)} · {n:,} archivos · "
                             f"{formatear_bytes(b)}{velocidad}", "ok")

    def _copiado_hasta_ahora(self) -> tuple[float, int]:
        """
        (bytes, archivos) copiados. Los bytes son los que robocopy escribió de verdad: con /MT escribe la
        línea de cada archivo al empezarlo, y contar por las líneas daba 99.9 % en cuanto arrancaba uno grande
        y ahí se quedaba. Sin ese contador, o si no avanza (copia que hace el servidor de red), por las líneas.
        """
        if self._contador is None and self.proceso is not None and self.proceso.processId():
            self._contador = ContadorEscrituras(self.proceso.processId())
        escritos = self._contador.escritos() if self._contador is not None else None
        if escritos is not None:
            escritos = max(0, escritos - self._bytes_salida)
            if escritos or not self._progreso.anunciados or time.monotonic() - self._t_inicio < 15:
                return self._progreso.hechos_escritos(escritos)
        return self._progreso.hechos()

    def _actualizar_progreso(self):
        if self._progreso is None or self._fase != "copia":
            return
        ahora = time.monotonic()
        b, n = self._copiado_hasta_ahora()
        if self._totales and self._totales["bytes"]:
            b = min(b, self._totales["bytes"])     # reintentos (/R) vuelven a escribir lo mismo
            if self._multihilo:                     # con /MT nombra los archivos a tirones: se estiman
                n = max(n, int(self._totales["archivos"] * b / self._totales["bytes"]))
        trabajo = b + n * COSTO_POR_ARCHIVO
        # Velocidad con los últimos ~20 s: reacciona a cambios (archivos grandes/pequeños)
        self._muestras.append((ahora, trabajo, b))
        while len(self._muestras) > 2 and ahora - self._muestras[0][0] > 20:
            self._muestras.popleft()
        t0, w0, b0 = self._muestras[0]
        dt = ahora - t0

        linea1, linea2 = [], []
        tot = self._totales
        if tot and (tot["bytes"] or tot["archivos"]):
            if tot["bytes"]:
                frac = b / tot["bytes"]
            else:
                frac = n / tot["archivos"]
            frac = min(frac, 0.999)
            self.barra.setRange(0, 1000)
            self.barra.setValue(int(frac * 1000))
            linea1 += [f"{frac * 100:.1f}%", f"{formatear_bytes(b)} de {formatear_bytes(tot['bytes'])}",
                       f"{min(n, tot['archivos']):,} de {tot['archivos']:,} archivos"]
            total_trabajo = tot["bytes"] + tot["archivos"] * COSTO_POR_ARCHIVO
            velocidad_trabajo = (trabajo - w0) / dt if dt >= 3 else 0
            if velocidad_trabajo > 0:
                linea2.append(f"quedan ~{formatear_duracion(max(total_trabajo - trabajo, 0) / velocidad_trabajo)}")
            else:
                linea2.append("calculando tiempo restante…")
        else:
            linea1 += [formatear_bytes(b), f"{n:,} archivos"]
        if dt >= 1:
            linea2.append(f"{formatear_bytes((b - b0) / dt)}/s")
        linea2.append(f"transcurrido {formatear_duracion(ahora - self._t_inicio)}")
        self.estado(" · ".join(linea1) + "\n" + " · ".join(linea2))

    def _error_proceso(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.consola.agregar("No se pudo iniciar robocopy. ¿Estás en Windows?", "error")
            self.estado("Error.")
            self.salio_bien = False
            if self.proceso is not None:
                self.proceso.deleteLater()
                self.proceso = None
            self._fin()

    def _abrir_registro(self):
        self._archivo_registro = self._ruta_registro = None
        if not self.chk_registro.isChecked():
            return
        ruta = CARPETA_REGISTROS / time.strftime("robocopy_%Y-%m-%d_%H-%M-%S.txt")
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            self._archivo_registro = open(ruta, "w", encoding="utf-8", newline="")
            self._archivo_registro.write(self._comando_texto(self._args_copia) + "\r\n\r\n")
            self._ruta_registro = ruta
        except OSError as e:
            self.consola.agregar(f"No se pudo crear el registro en «{ruta}»: {e}", "aviso")

    def _cerrar_registro(self):
        if self._archivo_registro is None:
            return
        try:
            self._archivo_registro.close()
            self.consola.agregar(f"Registro completo guardado en «{self._ruta_registro}».", "ok")
        except OSError as e:
            self.consola.agregar(f"No se pudo guardar el registro: {e}", "aviso")
        self._archivo_registro = None

    def _fin(self):
        self._reloj.stop()
        if self._contador is not None:
            self._contador.cerrar()
            self._contador = None
        vigilado, self._destino_vigilado = self._destino_vigilado, None
        if vigilado and quitar_oculto_heredado(*vigilado):      # también si se canceló a medias
            self.consola.agregar(f"La carpeta de destino («{vigilado[0]}») había quedado oculta: robocopy le copia "
                                 "los atributos de la raíz de la unidad. Ya se ve otra vez.", "ok")
        self._cerrar_registro()
        self._fase = None
        self.set_ocupado(False)

    def ocupada(self) -> bool:
        return self.proceso is not None or self._fase is not None

    def cancelar(self):
        if self.proceso is not None:
            self._cancelado = True
            self.estado("Cancelando…")
            self.proceso.kill()
        elif self._fase == "discos":
            self.consola.agregar("Copia cancelada por el usuario.", "aviso")
            self.estado("Cancelado.")
            self.salio_bien = False
            self._fin()

    def esperar(self, ms: int = 3000):
        if self.proceso is not None:
            self.proceso.waitForFinished(ms)


# ═════════════════════════════════════════════════════════════════════════════
# 2. ORGANIZAR POR EXTENSIÓN
# ═════════════════════════════════════════════════════════════════════════════

SIN_EXT = "(sin extensión)"
# Nombres de dispositivos de Windows: no sirven como nombre de carpeta (según la versión, todos o solo «nul»)
RE_NOMBRE_RESERVADO = re.compile(r"(?i)con|prn|aux|nul|com[1-9]|lpt[1-9]")


def tarea_escanear(t: Tarea, origen: str, destino: str) -> dict:
    """Recorre origen y TODAS sus subcarpetas agrupando archivos por extensión."""
    por_ext: dict[str, list[str]] = defaultdict(list)
    destino_n = norm(destino)
    n = 0
    t.log(f"Escaneando «{origen}» y subcarpetas…", "titulo")

    def sin_acceso(err):
        t.log(f"Sin acceso: {err.filename}", "aviso")

    for raiz, dirs, archivos in os.walk(origen, onerror=sin_acceso):
        t.revisar()
        # No volver a contar lo que ya se organizó en una corrida anterior
        dirs[:] = sorted(d for d in dirs if norm(os.path.join(raiz, d)) != destino_n)
        for a in archivos:
            por_ext[os.path.splitext(a)[1].lower()].append(os.path.join(raiz, a))
            n += 1
        t.progreso(n, 0, f"{n:,} archivos encontrados…")
    t.log(f"Total: {n:,} archivos | {len(por_ext)} extensiones distintas.", "ok")
    return dict(por_ext)


# Lo último que movió Organizar: una línea JSON por archivo ({"de", "a"}) o carpeta creada ({"c"}), escrita
# ANTES de mover cada uno. Así se puede deshacer aunque la app se cierre a la mitad.
DIARIO_MOVIDOS = CARPETA_DATOS / "organizar_deshacer.jsonl"


def crear_carpeta(ruta: Path) -> list[Path]:
    """Crea la carpeta y devuelve las que no existían, de afuera hacia adentro."""
    nuevas, p = [], ruta
    while not p.exists() and p.parent != p:
        nuevas.append(p)
        p = p.parent
    ruta.mkdir(parents=True, exist_ok=True)
    return nuevas[::-1]


def leer_diario(diario: Path) -> tuple[dict, list[str], list[dict]] | None:
    """(datos de esa vez, carpetas creadas, movimientos), o None si no hay nada que deshacer."""
    datos, carpetas, movidos = {}, [], []
    try:
        with open(diario, encoding="utf-8") as fh:
            for linea in fh:
                try:
                    x = json.loads(linea)
                except ValueError:
                    continue                    # la última, si la app se cerró mientras la escribía
                if "de" in x:
                    movidos.append(x)
                elif "c" in x:
                    carpetas.append(x["c"])
                else:
                    datos = x
    except (OSError, UnicodeDecodeError):
        return None
    return (datos, carpetas, movidos) if movidos else None


def tarea_deshacer(t: Tarea, diario: Path) -> dict:
    """Devuelve a su sitio lo que movió Organizar la última vez, sin sobrescribir nada."""
    leido = leer_diario(diario)
    if leido is None:
        raise RuntimeError("No hay nada que deshacer.")
    datos, carpetas, movidos = leido
    total = len(movidos)
    t.log(f"Devolviendo {total:,} archivos a donde estaban…", "titulo")
    ok = perdidos = 0
    fallidos: list[dict] = []
    faltan = movidos
    try:
        for i, m in enumerate(reversed(movidos), 1):
            t.revisar()
            actual, original = Path(m["a"]), Path(m["de"])
            try:
                if actual.exists():
                    vuelve = ruta_libre(original)
                    vuelve.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(actual), str(vuelve))
                    ok += 1
                    t.log(f"{actual}  →  {vuelve}")
                    if vuelve != original:
                        t.log(f"«{original}» ya existía: se devolvió como «{vuelve.name}».", "aviso")
                elif not original.exists():
                    perdidos += 1
                    t.log(f"✗ {actual}: ya no está ahí (lo moviste, renombraste o borraste).", "aviso")
            except OSError as e:
                fallidos.append(m)
                t.log(f"✗ {actual}: {e}", "error")
            faltan = movidos[:total - i]
            t.progreso(i, total, f"Devolviendo… {i:,} / {total:,}")
        for c in reversed(carpetas):                # las que creó Organizar, solo si quedaron vacías
            try:
                os.rmdir(c)
            except OSError:
                pass
    finally:
        pendientes = faltan + fallidos[::-1]        # cancelado o con errores: se puede volver a intentar
        if pendientes:
            tmp = diario.with_name(diario.name + ".tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                for x in [datos, *({"c": c} for c in carpetas), *pendientes]:
                    fh.write(json.dumps(x, ensure_ascii=False) + "\n")
            os.replace(tmp, diario)
        else:
            diario.unlink(missing_ok=True)
    t.log(f"✓ Devueltos: {ok:,} archivos" + (f" | con errores: {len(fallidos):,}" if fallidos else "")
          + (f" | ya no estaban: {perdidos:,}" if perdidos else ""), "aviso" if fallidos or perdidos else "ok")
    return {"ok": ok, "errores": len(fallidos), "perdidos": perdidos}


def tarea_organizar(t: Tarea, por_ext: dict, exts: list[str], destino: str,
                    mover: bool, subcarpetas: bool, diario: Path | None = None):
    lista = [(ext, ruta) for ext in exts for ruta in por_ext.get(ext, [])]
    total = len(lista)
    base = Path(destino)
    libre = espacio_libre(base)
    if libre is not None:
        # Mover dentro de la misma unidad no ocupa nada; copiar (o mover a otra) sí
        unidades: dict[str, str] = {}

        def unidad(carpeta: str) -> str:
            if carpeta not in unidades:
                unidades[carpeta] = os.path.splitdrive(os.path.realpath(carpeta))[0].lower()
            return unidades[carpeta]
        necesarios = 0
        for _, ruta in lista:
            t.revisar()
            if not mover or unidad(os.path.dirname(ruta)) != unidad(str(base)):
                try:
                    necesarios += os.path.getsize(ruta)
                except OSError:
                    pass
        if necesarios > libre:
            raise RuntimeError(f"No cabe: son {formatear_bytes(necesarios)} y en el destino quedan "
                               f"{formatear_bytes(libre)} libres. No se tocó ningún archivo.")
    creadas = crear_carpeta(base)
    verbo = "Moviendo" if mover else "Copiando"
    t.log(f"{verbo} {total:,} archivos a «{base}»…", "titulo")
    ok = errores = 0
    anotar = None

    def apuntar(dato: dict):
        nonlocal anotar
        if anotar is None:                      # hasta el primer archivo se conserva lo de la vez anterior
            diario.parent.mkdir(parents=True, exist_ok=True)
            anotar = open(diario, "w", encoding="utf-8")
            apuntar({"fecha": time.strftime("%d/%m/%Y %H:%M"), "destino": str(base)})
        anotar.write(json.dumps(dato, ensure_ascii=False) + "\n")

    try:
        ok, errores = _organizar_lista(t, lista, base, mover, subcarpetas, creadas,
                                       apuntar if mover and diario else None, lambda: anotar and anotar.flush())
    finally:
        if anotar is not None:
            anotar.close()
    t.log(f"✓ {'Movidos' if mover else 'Copiados'}: {ok:,} archivos"
          + (f" | con errores: {errores:,}" if errores else ""), "ok" if not errores else "aviso")
    return {"ok": ok, "errores": errores, "destino": str(base), "mover": mover}


def _organizar_lista(t: Tarea, lista: list, base: Path, mover: bool, subcarpetas: bool, creadas: list[Path],
                     apuntar, vaciar) -> tuple[int, int]:
    """apuntar(dato) y vaciar(): el diario para deshacer (None si se copia)."""
    total, verbo = len(lista), "Moviendo" if mover else "Copiando"
    ok = errores = 0
    for i, (ext, ruta) in enumerate(lista, 1):
        t.revisar()
        origen, destino_archivo = Path(ruta), None
        try:
            if not origen.exists():
                raise FileNotFoundError("ya no existe")
            nombre = ext.lstrip(".") or "sin_extension"
            if RE_NOMBRE_RESERVADO.fullmatch(nombre):       # «nul», «con»…: Windows no deja crear esa carpeta
                nombre += "_"
            carpeta = base / nombre if subcarpetas else base
            creadas += crear_carpeta(carpeta)
            libre = ruta_libre(carpeta / origen.name)
            if apuntar is not None:             # si no se puede anotar, no se mueve
                while creadas:
                    apuntar({"c": str(creadas[0])})
                    creadas.pop(0)
                apuntar({"de": str(origen), "a": str(libre)})
                vaciar()
            destino_archivo = libre
            if mover:
                shutil.move(str(origen), str(destino_archivo))
            else:
                shutil.copy2(str(origen), str(destino_archivo))
            ok += 1
            t.log(f"{origen}  →  {destino_archivo}")
        except Exception as e:
            errores += 1
            t.log(f"✗ {origen}: {e}", "error")
            if destino_archivo is not None and origen.exists():
                try:                            # la copia a medias (el original sigue en su sitio)
                    destino_archivo.unlink(missing_ok=True)
                except OSError:
                    pass
        t.progreso(i, total, f"{verbo}… {i:,} / {total:,}")
    return ok, errores


class PaginaOrganizar(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, "Organizar por extensión",
                         "Escanea una carpeta y todas sus subcarpetas, cuenta los archivos por "
                         "extensión y mueve o copia los tipos que elijas a una carpeta por extensión.")
        self._por_ext: dict | None = None
        self._origen_escaneado = ""
        self._destino_usado: str | None = None

        card, lay = tarjeta("1 · Carpeta a escanear")
        self.origen = SelectorRuta("carpeta", "Carpeta a escanear (incluye subcarpetas)")
        self.origen.cambiado.connect(self._origen_cambiado)
        lay.addWidget(self.origen)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("2 · Extensiones",
                            "Marca las extensiones que quieres mover o copiar.")
        self.tabla = QTableWidget(0, 2)
        self.tabla.setHorizontalHeaderLabels(["EXTENSIÓN", "ARCHIVOS"])
        self.tabla.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.verticalHeader().setDefaultSectionSize(32)
        self.tabla.setMinimumHeight(240)
        self.tabla.itemChanged.connect(lambda *_: self._actualizar_resumen())
        lay.addWidget(self.tabla)
        fila = QHBoxLayout()
        self.btn_todas = boton("Marcar todas", "fantasma")
        self.btn_ninguna = boton("Desmarcar todas", "fantasma")
        self.btn_exportar = boton("Exportar lista .txt", "fantasma",
                                  "Guarda la lista de extensiones encontradas (una por línea)")
        self.btn_todas.clicked.connect(lambda: self._marcar_todas(True))
        self.btn_ninguna.clicked.connect(lambda: self._marcar_todas(False))
        self.btn_exportar.clicked.connect(self._exportar)
        fila.addWidget(self.btn_todas)
        fila.addWidget(self.btn_ninguna)
        fila.addStretch(1)
        fila.addWidget(self.btn_exportar)
        lay.addLayout(fila)
        self.lbl_resumen = etiqueta("Escanea una carpeta para ver sus extensiones.", "suave")
        lay.addWidget(self.lbl_resumen)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("3 · Destino")
        self.destino = SelectorRuta("carpeta", "Predeterminado: <carpeta escaneada>\\Organizado")
        lay.addWidget(self.destino)
        fila = QHBoxLayout()
        self.rb_copiar = QRadioButton("Copiar (los originales se quedan)")
        self.rb_mover = QRadioButton("Mover")
        self.rb_copiar.setChecked(True)
        grupo = QButtonGroup(self)
        for rb in (self.rb_copiar, self.rb_mover):
            grupo.addButton(rb)
            fila.addWidget(rb)
        fila.addStretch(1)
        lay.addLayout(fila)
        self.chk_sub = QCheckBox("Crear una subcarpeta por extensión (ej. Organizado\\pdf\\)")
        self.chk_sub.setChecked(True)
        lay.addWidget(self.chk_sub)
        lay.addWidget(etiqueta("Si ya existe un archivo con el mismo nombre se añade _1, _2… "
                               "(nunca se sobrescribe). Lo último que muevas se puede devolver con «Deshacer».", "suave"))
        self.cuerpo.addWidget(card)
        self.cuerpo.addStretch(1)

        self.btn_escanear = boton("Escanear")
        self.btn_escanear.clicked.connect(self.escanear)
        self.btn_organizar = boton("Organizar", "primario")
        self.btn_organizar.clicked.connect(self.organizar)
        self.agregar_accion(self.btn_escanear)
        self.agregar_accion(self.btn_organizar)
        self.btn_deshacer = boton("Deshacer", "fantasma", "Devuelve a su sitio los archivos que moviste la última vez")
        self.btn_deshacer.clicked.connect(self.deshacer)
        self.agregar_accion(self.btn_deshacer)

        ultima = self.config.seccion("organizar").get("origen", "")
        if ultima:
            self.origen.establecer(ultima)
        self.actualizar_acciones()

    def _destino_efectivo(self) -> str:
        return self.destino.texto() or str(Path(self.origen.texto() or ".") / "Organizado")

    def _origen_cambiado(self, *_):
        if self._por_ext is not None and self.origen.texto() != self._origen_escaneado:
            self._por_ext = None
            self.tabla.setRowCount(0)
            self.lbl_resumen.setText("La carpeta cambió: vuelve a escanear.")
        self.actualizar_acciones()

    def _marcadas(self) -> list[str]:
        return [self.tabla.item(r, 0).data(Qt.ItemDataRole.UserRole)
                for r in range(self.tabla.rowCount())
                if self.tabla.item(r, 0).checkState() == Qt.CheckState.Checked]

    def _marcar_todas(self, valor: bool):
        self.tabla.blockSignals(True)
        for r in range(self.tabla.rowCount()):
            self.tabla.item(r, 0).setCheckState(Qt.CheckState.Checked if valor else Qt.CheckState.Unchecked)
        self.tabla.blockSignals(False)
        self._actualizar_resumen()

    def _actualizar_resumen(self):
        if self._por_ext is None:
            self.actualizar_acciones()
            return
        marcadas = self._marcadas()
        n = sum(len(self._por_ext.get(e, [])) for e in marcadas)
        self.lbl_resumen.setText(f"{len(marcadas)} de {len(self._por_ext)} extensiones marcadas · "
                                 f"{n:,} archivos")
        self.actualizar_acciones()

    def actualizar_acciones(self):
        hay = self._por_ext is not None and self.tabla.rowCount() > 0
        if self.ocupada():
            return
        self.btn_organizar.setEnabled(hay and bool(self._marcadas()))
        self.btn_deshacer.setEnabled(DIARIO_MOVIDOS.is_file())
        for b in (self.btn_todas, self.btn_ninguna, self.btn_exportar):
            b.setEnabled(hay)

    def escanear(self):
        origen = self.origen.texto()
        if not origen or not Path(origen).is_dir():
            self.error("La carpeta a escanear no existe.")
            return
        self.config.seccion("organizar")["origen"] = origen
        self.config.guardar()
        self._origen_escaneado = origen
        self._destino_usado = self._destino_efectivo()
        self.lanzar(tarea_escanear, (origen, self._destino_usado), self._escaneo_listo, "Escaneando…")

    def _escaneo_listo(self, por_ext: dict):
        self._por_ext = por_ext
        self.tabla.blockSignals(True)
        self.tabla.setSortingEnabled(False)
        self.tabla.setRowCount(0)
        for ext, rutas in sorted(por_ext.items(), key=lambda x: (-len(x[1]), x[0])):
            r = self.tabla.rowCount()
            self.tabla.insertRow(r)
            it = QTableWidgetItem(ext or SIN_EXT)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, ext)
            cant = QTableWidgetItem()
            cant.setData(Qt.ItemDataRole.DisplayRole, len(rutas))
            cant.setFlags(Qt.ItemFlag.ItemIsEnabled)
            cant.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tabla.setItem(r, 0, it)
            self.tabla.setItem(r, 1, cant)
        self.tabla.setSortingEnabled(True)
        self.tabla.blockSignals(False)
        self.estado(f"Escaneo listo: {sum(len(v) for v in por_ext.values()):,} archivos.")
        self._actualizar_resumen()

    def _exportar(self):
        if not self._por_ext:
            return
        inicio = str(Path(self._origen_escaneado) / "extensiones.txt")
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar extensiones", inicio, "Texto (*.txt)")
        if not ruta:
            return
        try:
            with open(ruta, "w", encoding="utf-8") as fh:
                fh.write("\n".join(sorted(e or SIN_EXT for e in self._por_ext)))
            self.consola.agregar(f"Lista de extensiones guardada en «{ruta}».", "ok")
        except OSError as e:
            self.error(f"No se pudo guardar: {e}")

    def organizar(self):
        exts = self._marcadas()
        if not self._por_ext or not exts:
            return
        destino = self._destino_efectivo()
        if self._destino_usado and norm(destino) != norm(self._destino_usado) \
                and esta_dentro(destino, self._origen_escaneado):
            self.error("Cambiaste el destino a una carpeta dentro de la escaneada. "
                       "Vuelve a escanear para no incluirla.")
            return
        mover = self._confirmar(exts, destino, self.rb_mover.isChecked())
        if mover is None:
            return
        self.lanzar(tarea_organizar, (self._por_ext, exts, destino, mover, self.chk_sub.isChecked(), DIARIO_MOVIDOS),
                    self._organizado, "Organizando…")

    def _confirmar(self, exts: list[str], destino: str, mover: bool) -> bool | None:
        """True = mover, False = copiar, None = cancelar. Si mover puede romper algo, lo avisa y sugiere copiar."""
        n = sum(len(self._por_ext[e]) for e in exts)
        texto = f"Se van a {{}} {n:,} archivos ({len(exts)} extensiones) a:\n{destino}"
        motivo = ""
        if mover:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                motivo = motivo_carpeta_delicada(self._origen_escaneado, (r for v in self._por_ext.values() for r in v),
                                                 (r for e in exts for r in self._por_ext[e]))
            finally:
                QApplication.restoreOverrideCursor()
        if not motivo:
            r = QMessageBox.question(
                self, APP_NOMBRE, texto.format("MOVER" if mover else "COPIAR")
                + ("\n\nCon «Deshacer» los puedes devolver a su sitio." if mover else "") + "\n\n¿Continuar?")
            return mover if r == QMessageBox.StandardButton.Yes else None
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setWindowTitle(APP_NOMBRE)
        caja.setText(texto.format("MOVER") + f"\n\n⚠ Cuidado: {motivo}. Si los mueves, algo puede dejar de funcionar.")
        caja.setInformativeText("Lo más seguro es copiarlos: los originales se quedan donde están.")
        copiar = caja.addButton("Mejor copiar", QMessageBox.ButtonRole.AcceptRole)
        si = caja.addButton("Mover de todos modos", QMessageBox.ButtonRole.DestructiveRole)
        cancelar = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(copiar)
        caja.setEscapeButton(cancelar)
        caja.exec()
        return {copiar: False, si: True}.get(caja.clickedButton())

    def deshacer(self):
        leido = leer_diario(DIARIO_MOVIDOS)
        if leido is None:
            DIARIO_MOVIDOS.unlink(missing_ok=True)
            self.actualizar_acciones()
            self.error("No hay nada que deshacer.")
            return
        datos, _, movidos = leido
        r = QMessageBox.question(
            self, APP_NOMBRE, f"Se van a devolver {len(movidos):,} archivos a donde estaban antes de moverlos el "
                              f"{datos.get('fecha', '?')} a:\n{datos.get('destino', '?')}\n\n¿Continuar?")
        if r == QMessageBox.StandardButton.Yes:
            self.lanzar(tarea_deshacer, (DIARIO_MOVIDOS,), self._deshecho, "Devolviendo…")

    def _deshecho(self, res: dict):
        self.salio_bien = not res["errores"]
        self.estado(f"Devueltos: {res['ok']:,} archivos"
                    + (f"; {res['errores']:,} con error (puedes volver a intentarlo)." if res["errores"] else "."))
        self._olvidar_escaneo("Archivos devueltos. Vuelve a escanear si quieres seguir.")

    def _olvidar_escaneo(self, texto: str):
        """Los archivos ya no están donde estaban: el escaneo quedó viejo."""
        self._por_ext = None
        self.tabla.setRowCount(0)
        self.lbl_resumen.setText(texto)

    def _organizado(self, res: dict):
        self.estado(f"Listo: {res['ok']:,} archivos" + (f", {res['errores']:,} con error." if res["errores"] else "."))
        if res["mover"]:
            self._olvidar_escaneo("Archivos movidos («Deshacer» los devuelve). Vuelve a escanear si quieres seguir.")


# ═════════════════════════════════════════════════════════════════════════════
# 3. LISTAR RUTAS
# ═════════════════════════════════════════════════════════════════════════════

DEFAULT_RUTAS = {
    "carpeta": "",
    "incluir": "ambos",               # archivos | carpetas | ambos
    "modo_filtro": "todo",            # todo | solo | excluir
    "extensiones": [[".bat", True], [".lnk", True], [".exe", True], [".msi", True], [".pdf", True]],
    "ignorar": [],
    "carpeta_salida": "",
    "nombre_salida": "lista_archivos.txt",
    "relativas": False,
}


def tarea_rutas(t: Tarea, cfg: dict) -> dict:
    base = Path(cfg["carpeta"]).absolute()
    salida = Path(cfg["salida"])
    incluir_archivos = cfg["incluir"] in ("archivos", "ambos")
    incluir_carpetas = cfg["incluir"] in ("carpetas", "ambos")
    modo = cfg["modo_filtro"]
    exts = tuple(e.lower() for e in cfg["extensiones"])
    ignorar = [p.lower() for p in cfg["ignorar"]]
    relativas = cfg["relativas"]

    salida.parent.mkdir(parents=True, exist_ok=True)
    tmp = salida.with_name(salida.name + ".tmp")
    propios = {norm(salida), norm(tmp)}
    n_carpetas = n_archivos = vistos = 0

    def pasa(nombre: str) -> bool:
        if modo == "todo":
            return True
        coincide = nombre.lower().endswith(exts)
        return coincide if modo == "solo" else not coincide

    def texto(ruta: str) -> str:
        return os.path.relpath(ruta, base) if relativas else ruta

    def sin_acceso(err):
        t.log(f"Sin acceso: {err.filename}", "aviso")

    t.log(f"Recorriendo «{base}»…", "titulo")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            for raiz, dirs, archivos in os.walk(base, onerror=sin_acceso):
                t.revisar()
                dirs[:] = sorted(d for d in dirs
                                 if not any(fnmatch.fnmatch(d.lower(), p) for p in ignorar))
                # Cada carpeta aparece justo antes de su contenido
                if incluir_carpetas and norm(raiz) != norm(base):
                    f.write(texto(raiz) + "\n")
                    n_carpetas += 1
                if incluir_archivos:
                    for a in sorted(archivos):
                        vistos += 1
                        ruta = os.path.join(raiz, a)
                        if pasa(a) and norm(ruta) not in propios:
                            f.write(texto(ruta) + "\n")
                            n_archivos += 1
                t.progreso(n_carpetas + n_archivos, 0, f"{n_carpetas + n_archivos:,} rutas…")
        os.replace(tmp, salida)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise

    if incluir_carpetas:
        t.log(f"Carpetas guardadas: {n_carpetas:,}")
    if incluir_archivos:
        t.log(f"Archivos guardados: {n_archivos:,} (de {vistos:,} encontrados)")
    t.log(f"✓ Lista generada en «{salida}».", "ok")
    return {"salida": str(salida), "total": n_carpetas + n_archivos}


class PaginaRutas(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, "Listar rutas",
                         "Recorre una carpeta y todas sus subcarpetas y guarda las rutas en un .txt. "
                         "Por defecto incluye todo.")
        self._ultima_salida: str | None = None

        self.sesiones = BarraSesiones(self.config, "rutas", DEFAULT_RUTAS, self.obtener_estado)
        self.sesiones.sesion_cargada.connect(self.aplicar_estado)
        self.cuerpo.addWidget(self.sesiones)

        card, lay = tarjeta("Carpeta a analizar")
        self.carpeta = SelectorRuta("carpeta", "Carpeta raíz")
        lay.addWidget(self.carpeta)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("Qué incluir")
        fila = QHBoxLayout()
        self.rb_archivos = QRadioButton("Solo archivos")
        self.rb_carpetas = QRadioButton("Solo carpetas")
        self.rb_ambos = QRadioButton("Archivos y carpetas")
        self.grupo_incluir = QButtonGroup(self)
        for rb in (self.rb_ambos, self.rb_archivos, self.rb_carpetas):
            self.grupo_incluir.addButton(rb)
            fila.addWidget(rb)
        fila.addStretch(1)
        lay.addLayout(fila)
        self.chk_relativas = QCheckBox("Rutas relativas a la carpeta analizada (en vez de completas)")
        lay.addWidget(self.chk_relativas)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("Filtro de archivos", "Solo afecta a los archivos; las carpetas no se filtran.")
        fila = QHBoxLayout()
        self.rb_todo = QRadioButton("Todo")
        self.rb_solo = QRadioButton("Solo estas extensiones")
        self.rb_excluir = QRadioButton("Excluir estas extensiones")
        self.grupo_filtro = QButtonGroup(self)
        for rb in (self.rb_todo, self.rb_solo, self.rb_excluir):
            self.grupo_filtro.addButton(rb)
            fila.addWidget(rb)
        fila.addStretch(1)
        lay.addLayout(fila)
        self.lista_ext = ListaEditable("EXTENSIONES", "", "Agregar extensiones, ej. mp4, jpg, png",
                                       normalizar=normalizar_extension)
        lay.addWidget(self.lista_ext)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta()
        self.lista_ignorar = ListaEditable(
            "CARPETAS A IGNORAR", "No se recorren ni aparecen en la lista. Admite comodines (.git, node_modules, .venv*).",
            "Agregar carpeta o patrón")
        lay.addWidget(self.lista_ignorar)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("Archivo de salida")
        lay.addWidget(etiqueta("CARPETA"))
        self.carpeta_salida = SelectorRuta("carpeta", "Predeterminado: la carpeta analizada")
        lay.addWidget(self.carpeta_salida)
        lay.addWidget(etiqueta("NOMBRE"))
        self.nombre_salida = QLineEdit()
        lay.addWidget(self.nombre_salida)
        self.cuerpo.addWidget(card)
        self.cuerpo.addStretch(1)

        self.btn_generar = boton("Generar lista", "primario")
        self.btn_generar.clicked.connect(self.generar)
        self.btn_abrir = boton("Abrir .txt", "fantasma")
        self.btn_abrir.clicked.connect(lambda: self._ultima_salida and abrir_en_sistema(self._ultima_salida))
        self.btn_abrir_carpeta = boton("Abrir carpeta", "fantasma")
        self.btn_abrir_carpeta.clicked.connect(
            lambda: self._ultima_salida and abrir_en_sistema(Path(self._ultima_salida).parent))
        self.agregar_accion(self.btn_generar)
        self.agregar_accion(self.btn_abrir)
        self.agregar_accion(self.btn_abrir_carpeta)

        for sig in (self.carpeta.cambiado, self.grupo_incluir.buttonToggled, self.chk_relativas.toggled,
                    self.grupo_filtro.buttonToggled, self.lista_ext.cambiado, self.lista_ignorar.cambiado,
                    self.carpeta_salida.cambiado, self.nombre_salida.textChanged):
            sig.connect(self._cambio)

        self.sesiones.cargar_inicial()
        self.actualizar_acciones()

    def _cambio(self, *_):
        self.sesiones.marcar_modificado()
        self.lista_ext.setEnabled(not self.rb_todo.isChecked())

    def actualizar_acciones(self):
        if not self.ocupada():
            hay = bool(self._ultima_salida)
            self.btn_abrir.setEnabled(hay)
            self.btn_abrir_carpeta.setEnabled(hay)

    def _incluir(self) -> str:
        return "archivos" if self.rb_archivos.isChecked() else "carpetas" if self.rb_carpetas.isChecked() else "ambos"

    def _modo(self) -> str:
        return "solo" if self.rb_solo.isChecked() else "excluir" if self.rb_excluir.isChecked() else "todo"

    def obtener_estado(self) -> dict:
        return {
            "carpeta": self.carpeta.texto(),
            "incluir": self._incluir(),
            "modo_filtro": self._modo(),
            "extensiones": self.lista_ext.valores(),
            "ignorar": self.lista_ignorar.valores(),
            "carpeta_salida": self.carpeta_salida.texto(),
            "nombre_salida": self.nombre_salida.text().strip(),
            "relativas": self.chk_relativas.isChecked(),
        }

    def aplicar_estado(self, e: dict):
        if e.get("carpeta"):
            self.carpeta.establecer(e["carpeta"])
        {"archivos": self.rb_archivos, "carpetas": self.rb_carpetas}.get(e.get("incluir"), self.rb_ambos).setChecked(True)
        {"solo": self.rb_solo, "excluir": self.rb_excluir}.get(e.get("modo_filtro"), self.rb_todo).setChecked(True)
        self.lista_ext.establecer(e.get("extensiones"))
        self.lista_ignorar.establecer(e.get("ignorar"))
        if e.get("carpeta_salida"):
            self.carpeta_salida.establecer(e["carpeta_salida"])
        self.nombre_salida.setText(e.get("nombre_salida") or "lista_archivos.txt")
        self.chk_relativas.setChecked(bool(e.get("relativas")))
        self._cambio()

    def generar(self):
        carpeta = self.carpeta.texto()
        if not carpeta or not Path(carpeta).is_dir():
            self.error("La carpeta a analizar no existe.")
            return
        extensiones = self.lista_ext.activos()
        if self._modo() != "todo" and not extensiones:
            self.error("El filtro necesita al menos una extensión marcada (o elige «Todo»).")
            return
        nombre = self.nombre_salida.text().strip() or "lista_archivos.txt"
        if not nombre.lower().endswith(".txt"):
            nombre += ".txt"
        elegida = self.rutas_sin_pisar([Path(self.carpeta_salida.texto() or carpeta) / nombre])
        if elegida is None:
            self.estado("Cancelado: no se generó ninguna lista.")
            return
        salida = elegida[0]
        cfg = {
            "carpeta": carpeta,
            "salida": str(salida),
            "incluir": self._incluir(),
            "modo_filtro": self._modo(),
            "extensiones": extensiones,
            "ignorar": self.lista_ignorar.activos(),
            "relativas": self.chk_relativas.isChecked(),
        }
        self.lanzar(tarea_rutas, (cfg,), self._listo, "Generando lista…")

    def _listo(self, res: dict):
        self._ultima_salida = res["salida"]
        self.estado(f"Listo: {res['total']:,} rutas guardadas.")


# ═════════════════════════════════════════════════════════════════════════════
# 4. INFO DEL ENTORNO
# ═════════════════════════════════════════════════════════════════════════════

def tarea_info(t: Tarea, usa_global: bool, venv: str, conda: bool = False, exportar_yml: bool = False) -> dict:
    exe, carpeta = resolver_python(t, usa_global, venv)
    t.log(f"Python: {exe}", "titulo")
    datos = leer_entorno(t, exe, "info")
    t.log(f"Versión: {datos['version'].split()[0]} | {len(datos['paquetes'])} paquetes")

    # En conda, «pip freeze» escribe «numpy @ file:///C:/b/abs_…» para lo instalado con conda;
    # «pip list --format=freeze» da paquete==versión, que sí se puede reinstalar
    comando = ["pip", "list", "--format=freeze"] if conda else ["pip", "freeze"]
    t.log(f"Ejecutando {' '.join(comando)}…", "suave")
    freeze, fuente = "", " ".join(comando)
    try:
        r = ejecutar_cancelable(t, [str(exe), "-m"] + comando, timeout=300)
        if r.returncode == 0:
            freeze = r.stdout
        else:
            ultima = (r.stderr.strip().splitlines() or ["pip no disponible"])[-1]
            t.log(f"pip freeze falló ({ultima}). Se usará la lista de paquetes.", "aviso")
    except (OSError, TimeoutError) as e:
        t.log(f"No se pudo ejecutar pip freeze ({e}). Se usará la lista de paquetes.", "aviso")
    if not freeze.strip():
        fuente = "lista de paquetes instalados"
        freeze = "".join(f"{p['nombre']}=={p['version']}\n" for p in datos["paquetes"])

    yml = None
    if conda and exportar_yml:
        programa = conda_ejecutable(Path(carpeta))
        if programa is None:
            t.log("No encontré conda.exe: no se generó el environment.yml.", "aviso")
        else:
            t.log(f"Ejecutando conda env export ({programa})…", "suave")
            try:
                r = ejecutar_cancelable(t, [programa, "env", "export", "-p", str(carpeta), "--no-builds"], timeout=300)
                if r.returncode == 0 and r.stdout.strip():
                    yml = r.stdout.replace("\r\n", "\n")
                else:
                    ultima = ((r.stderr or r.stdout).strip().splitlines() or ["sin salida"])[-1]
                    t.log(f"conda env export falló: {ultima}", "aviso")
            except (OSError, TimeoutError) as e:
                t.log(f"No se pudo ejecutar conda env export ({e}).", "aviso")

    datos.update({"exe": str(exe), "carpeta_venv": str(carpeta) if carpeta else None,
                  "freeze": freeze, "fuente": fuente, "conda": conda, "environment_yml": yml})
    return datos


class PaginaEntorno(Pagina):
    PARTE_REGISTRO = 0.33       # aquí importa menos: el sitio es para el formulario
    ANCHO_REGISTRO = 260

    def campos_completos(self) -> list:
        return [self.carpeta_salida]

    def __init__(self, ventana):
        super().__init__(ventana, "Info del entorno",
                         "Muestra la versión de Python y de cada librería instalada en un venv "
                         "(o en el Python global) y lo guarda como requirements.txt.")
        self._datos: dict | None = None

        card, lay = tarjeta("Python a analizar")
        self.selector = SelectorPython()
        lay.addWidget(self.selector)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("Guardar")
        self.chk_guardar = QCheckBox("Guardar el archivo automáticamente al analizar")
        self.chk_guardar.setChecked(True)
        lay.addWidget(self.chk_guardar)
        self.chk_yml = QCheckBox("Conda: guardar también environment.yml (conda env export)")
        self.chk_yml.setToolTip("Con él se recrea el entorno completo: conda env create -f environment_<entorno>.yml")
        self.chk_yml.setChecked(True)
        lay.addWidget(self.chk_yml)
        lay.addWidget(etiqueta("CARPETA"))
        self.carpeta_salida = SelectorRuta(
            "carpeta", "Predeterminado: la carpeta del venv (el Escritorio si es conda o el global)")
        lay.addWidget(self.carpeta_salida)
        lay.addWidget(etiqueta("NOMBRE"))
        self.nombre_salida = QLineEdit("requirements.txt")
        self.nombre_salida.setToolTip("En conda, si lo dejas así se guarda como requirements_<entorno>.txt")
        lay.addWidget(self.nombre_salida)
        self.cuerpo.addWidget(card)
        self.selector.cambiado.connect(lambda: self.chk_yml.setEnabled(self.selector.es_conda()))
        self.chk_yml.setEnabled(self.selector.es_conda())

        card, lay = tarjeta("Resultado")
        g = grid_opciones()
        self.lbl_version = QLabel("—")
        self.lbl_exe = QLabel("—")
        self.lbl_tipo = QLabel("—")
        self.lbl_total = QLabel("—")
        for i, (nombre, lbl) in enumerate([("PYTHON", self.lbl_version), ("EJECUTABLE", self.lbl_exe),
                                            ("TIPO", self.lbl_tipo), ("PAQUETES", self.lbl_total)]):
            lbl.setProperty("class", "dato")
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            g.addWidget(etiqueta(nombre), i, 0)
            g.addWidget(lbl, i, 1)
        lay.addLayout(g)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Filtrar paquetes…")
        self.buscar.setClearButtonEnabled(True)
        self.buscar.textChanged.connect(self._filtrar)
        lay.addWidget(self.buscar)
        self.tabla = QTableWidget(0, 2)
        self.tabla.setHorizontalHeaderLabels(["PAQUETE", "VERSIÓN"])
        self.tabla.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.verticalHeader().setDefaultSectionSize(28)
        self.tabla.setMinimumHeight(280)
        lay.addWidget(self.tabla)
        self.cuerpo.addWidget(card)
        self.cuerpo.addStretch(1)

        self.btn_analizar = boton("Analizar", "primario")
        self.btn_analizar.clicked.connect(self.analizar)
        self.btn_guardar = boton("Guardar ahora")
        self.btn_guardar.clicked.connect(lambda: self.guardar())
        self.agregar_accion(self.btn_analizar)
        self.agregar_accion(self.btn_guardar)

        sec = self.config.seccion("entorno")
        self.selector.establecer(sec.get("python", {}))
        self.actualizar_acciones()

    def actualizar_acciones(self):
        if not self.ocupada():
            self.btn_guardar.setEnabled(self._datos is not None)

    def analizar(self):
        if not self.selector.usa_global():
            try:
                buscar_python_venv(self.selector.venv())
            except ValueError as e:
                self.error(str(e))
                return
        self.config.seccion("entorno")["python"] = self.selector.estado()
        self.config.guardar()
        conda = self.selector.es_conda()
        self.lanzar(tarea_info, (self.selector.usa_global(), self.selector.venv(), conda,
                                 conda and self.chk_yml.isChecked()),
                    self._listo, "Analizando entorno…")

    def _listo(self, d: dict):
        self._datos = d
        es_venv = d["prefix"] != d["base_prefix"]
        self.lbl_version.setText(d["version"].split()[0])
        self.lbl_exe.setText(d["exe"])
        if d.get("conda"):
            entorno = next((e for e in detectar_entornos_conda() if norm(e["ruta"]) == norm(d["carpeta_venv"])), None)
            self.lbl_tipo.setText("Entorno de conda" + (f" ({entorno['distribucion']})" if entorno else ""))
        else:
            self.lbl_tipo.setText("Entorno virtual" if es_venv else "Instalación global")
        self.lbl_total.setText(f"{len(d['paquetes'])}")
        self.tabla.setSortingEnabled(False)
        self.tabla.setRowCount(len(d["paquetes"]))
        for i, p in enumerate(d["paquetes"]):
            self.tabla.setItem(i, 0, QTableWidgetItem(p["nombre"]))
            self.tabla.setItem(i, 1, QTableWidgetItem(p["version"]))
        self.tabla.setSortingEnabled(True)
        self._filtrar(self.buscar.text())
        self.estado(f"{len(d['paquetes'])} paquetes encontrados.")
        if self.chk_guardar.isChecked():
            self.guardar()

    def _filtrar(self, texto: str):
        texto = texto.strip().lower()
        for r in range(self.tabla.rowCount()):
            it = self.tabla.item(r, 0)
            self.tabla.setRowHidden(r, bool(texto) and (it is None or texto not in it.text().lower()))

    def _ruta_salida(self) -> Path:
        d = self._datos or {}
        nombre = self.nombre_salida.text().strip() or "requirements.txt"
        if d.get("conda") or not d.get("carpeta_venv"):
            # Conda y el Python global: al Escritorio, con el nombre del entorno para que varios no se pisen
            entorno = (nombre_entorno_conda(d["carpeta_venv"]) if d.get("conda")
                       else nombre_python_global(d.get("version")))
            carpeta = self.carpeta_salida.texto() or str(carpeta_escritorio())
            nombre = nombre_con_entorno(nombre, "requirements.txt", entorno)
        else:
            carpeta = self.carpeta_salida.texto() or d["carpeta_venv"]
        return Path(carpeta) / nombre

    def guardar(self):
        if not self._datos:
            return
        ruta = self._ruta_salida()
        archivos = [(ruta, self._datos["freeze"], self._datos["fuente"])]
        if self._datos.get("environment_yml"):
            yml = ruta.with_name(f"environment_{nombre_entorno_conda(self._datos['carpeta_venv'])}.yml")
            archivos.append((yml, self._datos["environment_yml"], "conda env export"))
        iguales = [r for r, contenido, _ in archivos if mismo_contenido(r, contenido)]
        for r in iguales:
            self.consola.agregar(f"✓ {r.name} ya estaba al día en «{r.parent}».", "ok")
        archivos = [a for a in archivos if a[0] not in iguales]
        rutas = self.rutas_sin_pisar([a[0] for a in archivos])
        if rutas is None:
            self.consola.agregar("No se guardó nada: se queda el archivo que ya tenías.", "aviso")
            return
        for destino, (_, contenido, fuente) in zip(rutas, archivos):
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                with open(destino, "w", encoding="utf-8", newline="\r\n") as fh:
                    fh.write(normalizar_saltos(contenido))
                self.consola.agregar(f"✓ {destino.name} guardado ({fuente}) en «{destino.parent}».", "ok")
            except OSError as e:
                self.consola.agregar(f"No se pudo guardar «{destino}»: {e}", "error")


# ═════════════════════════════════════════════════════════════════════════════
# 5. LICENCIAS
# ═════════════════════════════════════════════════════════════════════════════

ANCHO_DOC = 60
SEPARADOR_DOC = "-" * ANCHO_DOC
ENCABEZADO_LICENCIAS = (
    "Este documento contiene los textos completos y sin modificar de las licencias\n"
    "de todas las librerías externas que usa {app}.\n"
    "Las licencias se reproducen tal cual para cumplir con los requisitos legales\n"
    "de redistribución.\n\n"
    "Este archivo se entrega únicamente con fines informativos y de cumplimiento legal.\n"
)

DEFAULT_LICENCIAS = {
    "python": {"global": False, "venv": "", "conda": False, "conda_env": ""},
    "app": "esta aplicación",
    "carpeta_salida": "",
    "nombre_salida": "THIRD_PARTY_NOTICES.txt",
    "excluir": "",
    "solo_requeridos": False,
    "requirements": "",
    "extra": "",
}


def leer_texto(ruta) -> str:
    for cod in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            with open(ruta, "r", encoding=cod) as fh:
                return fh.read().strip()
        except UnicodeDecodeError:
            continue
        except OSError:
            return ""
    return ""


def titulo_doc(texto: str) -> str:
    return "=" * ANCHO_DOC + "\n" + texto.center(ANCHO_DOC) + "\n" + "=" * ANCHO_DOC


def componentes_extra(t: Tarea, config: dict, base: str) -> list:
    """Componentes que no son paquetes de Python (FFmpeg, Ghostscript, modelos...)."""
    salida = []
    for comp in config.get("componentes") or []:
        nombre = comp.get("nombre")
        if not nombre:
            continue
        texto = comp.get("texto") or ""
        if not texto and comp.get("archivo"):
            ruta = comp["archivo"]
            if not os.path.isabs(ruta):
                ruta = os.path.join(base, ruta)
            texto = leer_texto(ruta)
            if not texto:
                t.log(f"No se pudo leer la licencia de {nombre}: {ruta}", "aviso")
        encabezado = []
        if comp.get("url"):
            encabezado.append(f"Proyecto: {comp['url']}")
        if comp.get("nota"):
            encabezado.append(comp["nota"])
        cuerpo = "\n".join(encabezado + ([""] if encabezado else []) + [texto or "(sin texto)"])
        salida.append((nombre, comp.get("version", "?"),
                       comp.get("tipo", "Ver texto de la licencia"), cuerpo.strip()))
    return salida


def completar_faltantes(paquetes: list, config: dict, base: str) -> list:
    """Rellena los paquetes sin licencia con la sección 'faltantes' del JSON."""
    faltantes = {k.lower(): v for k, v in (config.get("faltantes") or {}).items()}
    if not faltantes:
        return paquetes
    salida = []
    for nombre, version, tipo, texto in paquetes:
        datos = faltantes.get(nombre.lower())
        if datos and texto.startswith(("El paquete no declara", "Licencia declarada:")):
            nuevo = datos.get("texto") or ""
            if not nuevo and datos.get("archivo"):
                ruta = datos["archivo"]
                if not os.path.isabs(ruta):
                    ruta = os.path.join(base, ruta)
                nuevo = leer_texto(ruta)
            if nuevo:
                texto = nuevo
                tipo = datos.get("tipo", tipo)
        salida.append((nombre, version, tipo, texto))
    return salida


def nombres_de_requirements(ruta) -> set:
    nombres = set()
    for linea in (leer_texto(ruta) or "").splitlines():
        linea = linea.split("#", 1)[0].strip()
        if not linea or linea.startswith("-"):
            continue
        m = re.match(r"^([A-Za-z0-9._-]+)", linea)
        if m:
            nombres.add(m.group(1).lower().replace("_", "-"))
    return nombres


def tarea_licencias(t: Tarea, cfg: dict, solo_listar: bool) -> dict:
    exe, carpeta_venv = resolver_python(t, cfg["global"], cfg["venv"])
    t.log(f"Python: {exe}", "titulo")

    config, base = {}, os.getcwd()
    if cfg["extra"]:
        base = os.path.dirname(os.path.abspath(cfg["extra"]))
        try:
            with open(cfg["extra"], "r", encoding="utf-8") as fh:
                config = json.load(fh)
        except Exception as e:
            raise RuntimeError(f"No se pudo leer el JSON extra «{cfg['extra']}»: {e}")

    t.log("Leyendo paquetes y licencias…", "suave")
    datos = leer_entorno(t, exe, "licencias")
    for aviso in datos.get("avisos", []):
        t.log(aviso, "aviso")

    excluir = {x.strip().lower() for x in cfg["excluir"].split(",") if x.strip()}
    paquetes = [(p["nombre"], p["version"], p["tipo"], p["texto"])
                for p in datos["paquetes"] if p["nombre"].lower() not in excluir]

    # Conda y el Python global van al Escritorio, con el nombre del entorno («py311», «python314»)
    if cfg.get("conda") and carpeta_venv:
        entorno = nombre_entorno_conda(str(carpeta_venv))
    elif carpeta_venv is None:
        entorno = nombre_python_global(datos.get("version"))
    else:
        entorno = ""
    if cfg["solo_requeridos"]:
        if entorno:     # el que guarda «Info entorno»: requirements_<entorno>.txt en el Escritorio
            defecto = str(Path(cfg["escritorio"]) / nombre_con_entorno("requirements.txt", "requirements.txt", entorno))
        else:
            defecto = str(Path(carpeta_venv) / "requirements.txt") if carpeta_venv else ""
        req = cfg["requirements"] or defecto
        if not req or not Path(req).is_file():
            raise RuntimeError(f"No encontré el requirements.txt: «{req or '(vacío)'}»")
        pedidos = nombres_de_requirements(req)
        if pedidos:
            paquetes = [x for x in paquetes if x[0].lower().replace("_", "-") in pedidos]
        t.log(f"Filtrado con «{req}»: {len(paquetes)} paquetes.")

    paquetes = completar_faltantes(paquetes, config, base)
    filas = sorted(paquetes + componentes_extra(t, config, base), key=lambda x: x[0].lower())
    if not filas:
        raise RuntimeError("No se encontró ningún paquete.")

    if solo_listar:
        for nombre, version, tipo, _ in filas:
            t.log(f"{nombre}=={version}   [{tipo}]")
        t.log(f"Total: {len(filas)} componentes.", "ok")
        return {"salida": None, "total": len(filas)}

    partes = [titulo_doc("LICENSE INFORMATION DOCUMENT"), ""]
    partes.append((config.get("encabezado") or ENCABEZADO_LICENCIAS.format(app=cfg["app"])).strip())
    partes += ["", "", titulo_doc("SUMMARY OF INCLUDED PACKAGES"), ""]
    partes += [f"{nombre}=={version}" for nombre, version, _, _ in filas]
    partes += ["", "", titulo_doc("DETAILED LICENSE TEXTS"), ""]
    for nombre, version, tipo, texto in filas:
        partes += [f"--- {nombre} ({version}) ---", f"License Type: {tipo}", "", texto, "",
                   SEPARADOR_DOC, ""]
    contenido = normalizar_saltos("\n".join(partes)).rstrip() + "\n"

    nombre = cfg["nombre_salida"] or "THIRD_PARTY_NOTICES.txt"
    if entorno:         # conda o global: al Escritorio, con el nombre del entorno
        carpeta = cfg["carpeta_salida"] or cfg["escritorio"]
        nombre = nombre_con_entorno(nombre, "THIRD_PARTY_NOTICES.txt", entorno)
    else:
        carpeta = cfg["carpeta_salida"] or str(carpeta_venv)
    sin_texto = [n for n, _, _, tx in filas if tx.startswith("El paquete no declara")]
    if sin_texto:
        t.log(f"Sin texto de licencia ({len(sin_texto)}): {', '.join(sin_texto)}", "aviso")
    # Lo guarda la página: si ya existe, antes pregunta
    return {"salida": str(Path(carpeta) / nombre), "contenido": contenido, "total": len(filas)}


class PaginaLicencias(Pagina):
    PARTE_REGISTRO = 0.33       # aquí importa menos: el sitio es para el formulario
    ANCHO_REGISTRO = 260

    def campos_completos(self) -> list:
        return [self.carpeta_salida]

    def __init__(self, ventana):
        super().__init__(ventana, "Licencias de terceros",
                         "Genera un THIRD_PARTY_NOTICES.txt con la licencia completa de cada librería "
                         "instalada en un venv (o en el Python global).")
        self._ultima_salida: str | None = None

        self.sesiones = BarraSesiones(self.config, "licencias", DEFAULT_LICENCIAS, self.obtener_estado)
        self.sesiones.sesion_cargada.connect(self.aplicar_estado)
        self.cuerpo.addWidget(self.sesiones)

        card, lay = tarjeta("Python a analizar")
        self.selector = SelectorPython()
        lay.addWidget(self.selector)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("Documento")
        lay.addWidget(etiqueta("NOMBRE DE LA APLICACIÓN (para el encabezado)"))
        self.txt_app = QLineEdit()
        lay.addWidget(self.txt_app)
        lay.addWidget(etiqueta("CARPETA DE SALIDA"))
        self.carpeta_salida = SelectorRuta(
            "carpeta", "Predeterminado: la carpeta del venv (el Escritorio si es conda o el global)")
        lay.addWidget(self.carpeta_salida)
        lay.addWidget(etiqueta("NOMBRE DEL ARCHIVO"))
        self.nombre_salida = QLineEdit()
        self.nombre_salida.setToolTip("En conda, si lo dejas así se guarda como THIRD_PARTY_NOTICES_<entorno>.txt")
        lay.addWidget(self.nombre_salida)
        self.cuerpo.addWidget(card)

        card, lay = tarjeta("Filtros")
        lay.addWidget(etiqueta("PAQUETES A EXCLUIR (separados por coma)"))
        self.txt_excluir = QLineEdit()
        self.txt_excluir.setPlaceholderText("ej. pip, setuptools, wheel")
        lay.addWidget(self.txt_excluir)
        self.chk_req = QCheckBox("Incluir solo los paquetes de un requirements.txt")
        lay.addWidget(self.chk_req)
        self.req = SelectorRuta("archivo", "Predeterminado: requirements.txt del venv "
                                           "(en conda, requirements_<entorno>.txt del Escritorio)",
                                "Requirements (*.txt);;Todos (*)")
        lay.addWidget(self.req)
        self.cuerpo.addWidget(card)

        self.btn_avanzado = boton("Mostrar opciones avanzadas", "fantasma")
        self.btn_avanzado.setCheckable(True)
        self.cuerpo.addWidget(self.btn_avanzado, 0, Qt.AlignmentFlag.AlignLeft)
        self.card_avanzado, lay = tarjeta(
            "Avanzado: JSON extra",
            "Opcional. Permite un encabezado propio, componentes que no son paquetes de Python "
            "(FFmpeg, Ghostscript…) y licencias para paquetes que no traen la suya.")
        self.extra = SelectorRuta("archivo", "licencias_extra.json", "JSON (*.json);;Todos (*)")
        lay.addWidget(self.extra)
        ayuda = QLabel(
            '{\n  "encabezado": "Texto propio bajo el título",\n'
            '  "componentes": [{"nombre": "FFmpeg", "version": "7.0", "tipo": "GPL v3",\n'
            '                   "url": "https://ffmpeg.org", "nota": "Proceso externo",\n'
            '                   "archivo": "tools/ffmpeg/LICENSE"}],\n'
            '  "faltantes": {"paquete": {"tipo": "MIT", "texto": "…"}}\n}')
        ayuda.setProperty("class", "comando")
        ayuda.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(ayuda)
        self.card_avanzado.setVisible(False)
        self.btn_avanzado.toggled.connect(self._toggle_avanzado)
        self.cuerpo.addWidget(self.card_avanzado)
        self.cuerpo.addStretch(1)

        self.btn_generar = boton("Generar documento", "primario")
        self.btn_generar.clicked.connect(lambda: self.generar(False))
        self.btn_listar = boton("Solo listar", tooltip="Muestra qué encontró sin escribir nada")
        self.btn_listar.clicked.connect(lambda: self.generar(True))
        self.btn_abrir = boton("Abrir archivo", "fantasma")
        self.btn_abrir.clicked.connect(lambda: self._ultima_salida and abrir_en_sistema(self._ultima_salida))
        for b in (self.btn_generar, self.btn_listar, self.btn_abrir):
            self.agregar_accion(b)

        for sig in (self.selector.cambiado, self.txt_app.textChanged, self.carpeta_salida.cambiado,
                    self.nombre_salida.textChanged, self.txt_excluir.textChanged, self.chk_req.toggled,
                    self.req.cambiado, self.extra.cambiado):
            sig.connect(self._cambio)

        self.sesiones.cargar_inicial()
        self.actualizar_acciones()

    def _toggle_avanzado(self, visible: bool):
        self.card_avanzado.setVisible(visible)
        self.btn_avanzado.setText("Ocultar opciones avanzadas" if visible else "Mostrar opciones avanzadas")

    def _cambio(self, *_):
        self.sesiones.marcar_modificado()
        self.req.setEnabled(self.chk_req.isChecked())

    def actualizar_acciones(self):
        if not self.ocupada():
            self.btn_abrir.setEnabled(bool(self._ultima_salida))

    def obtener_estado(self) -> dict:
        return {
            "python": self.selector.estado(),
            "app": self.txt_app.text().strip(),
            "carpeta_salida": self.carpeta_salida.texto(),
            "nombre_salida": self.nombre_salida.text().strip(),
            "excluir": self.txt_excluir.text().strip(),
            "solo_requeridos": self.chk_req.isChecked(),
            "requirements": self.req.texto(),
            "extra": self.extra.texto(),
        }

    def aplicar_estado(self, e: dict):
        self.selector.establecer(e.get("python"))
        self.txt_app.setText(e.get("app", ""))
        self.carpeta_salida.establecer(e.get("carpeta_salida", ""))
        self.nombre_salida.setText(e.get("nombre_salida") or "THIRD_PARTY_NOTICES.txt")
        self.txt_excluir.setText(e.get("excluir", ""))
        self.chk_req.setChecked(bool(e.get("solo_requeridos")))
        self.req.establecer(e.get("requirements", ""))
        self.extra.establecer(e.get("extra", ""))
        if e.get("extra") and not self.btn_avanzado.isChecked():
            self.btn_avanzado.setChecked(True)
        self._cambio()

    def generar(self, solo_listar: bool):
        if not self.selector.usa_global():
            try:
                buscar_python_venv(self.selector.venv())
            except ValueError as e:
                self.error(str(e))
                return
        if self.extra.texto() and not Path(self.extra.texto()).is_file():
            self.error("El JSON extra no existe.")
            return
        conda = self.selector.es_conda()
        cfg = {
            "global": self.selector.usa_global(),
            "venv": self.selector.venv(),
            "conda": conda,
            "escritorio": str(carpeta_escritorio()) if conda or self.selector.usa_global() else "",
            "app": self.txt_app.text().strip() or "esta aplicación",
            "carpeta_salida": self.carpeta_salida.texto(),
            "nombre_salida": self.nombre_salida.text().strip(),
            "excluir": self.txt_excluir.text(),
            "solo_requeridos": self.chk_req.isChecked(),
            "requirements": self.req.texto(),
            "extra": self.extra.texto(),
        }
        self.lanzar(tarea_licencias, (cfg, solo_listar), self._listo,
                    "Listando…" if solo_listar else "Generando documento…")

    def _listo(self, res: dict):
        if res.get("salida") and not self._guardar(Path(res["salida"]), res["contenido"], res["total"]):
            return
        self.estado(f"Listo: {res['total']} componentes.")

    def _guardar(self, salida: Path, contenido: str, total: int) -> bool:
        if mismo_contenido(salida, contenido):
            self._ultima_salida = str(salida)
            self.consola.agregar(f"✓ {salida} ya estaba al día: {total} componentes.", "ok")
            return True
        elegida = self.rutas_sin_pisar([salida])
        if elegida is None:
            self.salio_bien = False
            self.barra.setRange(0, 1)
            self.barra.setValue(0)
            self.consola.agregar(f"No se guardó: se queda el «{salida.name}» que ya tenías.", "aviso")
            self.estado("Cancelado: no se guardó el documento.")
            return False
        salida = elegida[0]
        try:
            salida.parent.mkdir(parents=True, exist_ok=True)
            with open(salida, "w", encoding="utf-8", newline="\r\n") as fh:
                fh.write(contenido)
        except OSError as e:
            self._fallo(f"No se pudo guardar «{salida}»: {e}")
            return False
        self._ultima_salida = str(salida)
        self.consola.agregar(f"✓ {salida}: {total} componentes, {len(contenido) / 1024:.0f} KB.", "ok")
        return True


# ═════════════════════════════════════════════════════════════════════════════
# 6. ACTUALIZACIONES (WINGET + REVISIÓN DE FIRMAS CON POWERSHELL)
# ═════════════════════════════════════════════════════════════════════════════
#
# winget se ejecuta directamente en un QProcess: no traba la interfaz y su código de salida es
# el real. PowerShell solo revisa firmas digitales, con comandos cortos y legibles: nada de
# -EncodedCommand ni -ExecutionPolicy Bypass, porque antivirus como Avast bloquean
# powershell.exe cuando se lanza así (es el patrón típico del malware).
# Seguridad:
#   · winget tiene que ser el original: App Installer firmado por Microsoft (Get-AppxPackage
#     y Get-AuthenticodeSignature sobre winget.exe).
#   · El origen «winget» tiene que ser el oficial (URL, identificador y tipo exactos).
#   · La opción de administrador InstallerHashOverride tiene que estar desactivada: así winget
#     siempre comprueba el SHA256 de cada instalador contra su manifiesto y rechaza el que no
#     coincida. Nunca se usa --ignore-security-hash.
#   · Solo los paquetes de los orígenes oficiales de winget se actualizan en lote; los de la
#     Microsoft Store, de terceros o mal identificados quedan para revisión manual.
#   · Opcional: «winget show» (SHA256 y sitio del instalador) y descarga previa del instalador
#     para revisar su firma digital (Get-AuthenticodeSignature) y recalcular su SHA256.

_SISTEMA = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32"
POWERSHELL = str(_SISTEMA / "WindowsPowerShell" / "v1.0" / "powershell.exe")
TASKKILL = str(_SISTEMA / "taskkill.exe")
CMD = os.environ.get("ComSpec") or str(_SISTEMA / "cmd.exe")

# PowerShell escribe en UTF-8 y devuelve sus datos en una línea marcada con JSON
PREAMBULO_PS = "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
MARCA_JSON = "@@JSON@@ "

# Orígenes oficiales tal como los devuelve «winget source export»: (URL, identificador, tipo, descripción)
ORIGENES_OFICIALES = {
    "winget": ("https://cdn.winget.microsoft.com/cache", "Microsoft.Winget.Source_8wekyb3d8bbwe",
               "Microsoft.PreIndexed.Package", "repositorio oficial de winget (Microsoft)"),
    "winget-font": ("https://cdn.winget.microsoft.com/fonts", "Microsoft.Winget.Fonts.Source_8wekyb3d8bbwe",
                    "Microsoft.PreIndexed.Package", "fuentes tipográficas oficiales de winget"),
    "msstore": ("https://storeedgefd.dsx.mp.microsoft.com/v9.0", "StoreEdgeFD",
                "Microsoft.Rest", "Microsoft Store"),
}
# Solo estos se actualizan en lote: sus manifiestos traen el SHA256 de cada instalador
ORIGENES_EN_LOTE = {"winget", "winget-font"}

# ¿winget es el original? Paquete App Installer y firma digital de su winget.exe
SCRIPT_APPX = (
    "$p = Get-AppxPackage -Name Microsoft.DesktopAppInstaller | Sort-Object Version -Descending | "
    "Select-Object -First 1; "
    "$r = [ordered]@{}; "
    "if ($p) { "
    "$exe = Join-Path $p.InstallLocation 'winget.exe'; "
    "$s = if (Test-Path -LiteralPath $exe) { Get-AuthenticodeSignature -LiteralPath $exe } else { $null }; "
    "$r = [ordered]@{ Version = [string]$p.Version; SignatureKind = [string]$p.SignatureKind; "
    "Publisher = [string]$p.Publisher; Status = [string]$p.Status; Exe = $exe; "
    "Firma = if ($s) { [string]$s.Status } else { 'NoEncontrado' }; "
    "Firmante = if ($s -and $s.SignerCertificate) { $s.SignerCertificate.Subject } else { $null } } }; "
    "'" + MARCA_JSON + "' + ($r | ConvertTo-Json -Compress)"
)


def ps_texto(valor) -> str:
    """Cadena literal de PowerShell (comillas simples: nada se interpreta)."""
    return "'" + str(valor).replace("'", "''") + "'"


def carpeta_alias_winget() -> Path:
    """Donde Windows deja el «winget.exe» de App Installer para tu usuario (un alias de ejecución)."""
    return carpeta_local() / "Microsoft" / "WindowsApps"


def ruta_winget() -> tuple[str | None, str | None]:
    """
    (el winget que se va a ejecutar, otro «winget» que va antes en el PATH y se ignora). Se usa el alias de
    App Installer por su ruta completa: buscarlo por nombre ejecutaría el primero del PATH, que puede ser de
    una carpeta donde cualquier programa escribe, mientras la comprobación «es el original» revisaba otro.
    Sin el alias (desactivado, u otra cuenta) queda el del PATH, que evaluar_seguridad solo acepta si está
    en la carpeta de App Installer.
    """
    en_path = shutil.which("winget")
    alias = carpeta_alias_winget() / "winget.exe"
    if os.path.lexists(alias):
        return str(alias), (en_path if en_path and norm(en_path) != norm(alias) else None)
    return en_path, None


def script_firma_archivo(ruta: str, internos: list[str] | None = None, firma_msix: str | None = None) -> str:
    """
    Firma digital y SHA256 de un archivo descargado (Get-AuthenticodeSignature y Get-FileHash).
    internos: instaladores sacados de un .zip/.nupkg (el comprimido en sí no lleva firma).
    firma_msix: la firma PKCS#7 de un .msix/.msixbundle, que Get-AuthenticodeSignature no sabe leer:
    se comprueba con SignedCms y la cadena del certificado.
    """
    script = ("$f = " + ps_texto(ruta) + "; "
              "$s = Get-AuthenticodeSignature -LiteralPath $f; "
              "$r = [ordered]@{ Estado = [string]$s.Status; "
              "Firmante = if ($s.SignerCertificate) { $s.SignerCertificate.Subject } else { $null }; "
              "Emisor = if ($s.SignerCertificate) { $s.SignerCertificate.Issuer } else { $null }; "
              "SelloDeTiempo = [bool]$s.TimeStamperCertificate; "
              "Sha256 = (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash }; ")
    if internos:
        script += ("$r.Internos = @(foreach ($x in @(" + ", ".join(ps_texto(x) for x in internos) + ")) { "
                   "$i = Get-AuthenticodeSignature -LiteralPath $x; [ordered]@{ Estado = [string]$i.Status; "
                   "Firmante = if ($i.SignerCertificate) { $i.SignerCertificate.Subject } else { $null } } }); ")
    if firma_msix:
        # Microsoft firma sus MSIX con certificados de pocos días: si ya venció, la firma vale por su sello
        # de tiempo (como en Authenticode) y la cadena se comprueba en la fecha del sello
        script += ("try { Add-Type -AssemblyName System.Security; "
                   "$cms = New-Object System.Security.Cryptography.Pkcs.SignedCms; "
                   "$cms.Decode([IO.File]::ReadAllBytes(" + ps_texto(firma_msix) + ")); "
                   "$cms.CheckSignature($true); $si = $cms.SignerInfos[0]; $c = $si.Certificate; "
                   "$cadena = { param($cuando) $ch = New-Object System.Security.Cryptography.X509Certificates.X509Chain; "
                   "$ch.ChainPolicy.RevocationMode = 'NoCheck'; $ch.ChainPolicy.ExtraStore.AddRange($cms.Certificates); "
                   "if ($cuando) { $ch.ChainPolicy.VerificationTime = $cuando }; "
                   "@($ch.Build($c), @($ch.ChainStatus | ForEach-Object { [string]$_.Status })) }; "
                   "$ok, $fallas = & $cadena $null; $sello = $null; "
                   "if (-not $ok -and -not ($fallas | Where-Object { $_ -notin 'NotTimeValid', 'NotTimeNested' })) { "
                   "try { $ts = $si.UnsignedAttributes | Where-Object { $_.Oid.Value -eq '1.3.6.1.4.1.311.3.3.1' } "
                   "| Select-Object -First 1; "
                   "if ($ts) { $tok = New-Object System.Security.Cryptography.Pkcs.SignedCms; "
                   "$tok.Decode($ts.Values[0].RawData); $tok.CheckSignature($true); "
                   "$st = $tok.SignerInfos[0].SignedAttributes | Where-Object { $_.Oid.Value -eq '1.2.840.113549.1.9.5' } "
                   "| Select-Object -First 1; if ($st) { $sello = [System.Security.Cryptography.Pkcs.Pkcs9SigningTime]::new("
                   "$st.Values[0].RawData).SigningTime } "
                   # Si el sello no trae «signingTime», su fecha es el genTime (GeneralizedTime) de su TSTInfo
                   "else { $b = $tok.ContentInfo.Content; for ($i = 0; $i -lt $b.Length - 17; $i++) { "
                   "if ($b[$i] -eq 0x18 -and $b[$i + 1] -ge 15 -and $b[$i + 1] -le 23 -and "
                   "$i + 2 + $b[$i + 1] -le $b.Length) { "
                   "$t = [Text.Encoding]::ASCII.GetString($b, $i + 2, $b[$i + 1]); "
                   "if ($t -match '^(\\d{14})(\\.\\d+)?Z$') { $sello = [datetime]::ParseExact($matches[1], 'yyyyMMddHHmmss', "
                   "[Globalization.CultureInfo]::InvariantCulture, 'AssumeUniversal, AdjustToUniversal'); break } } } }; "
                   "if ($sello) { $ok, $fallas = & $cadena $sello } } } "
                   "catch { $fallas = @($fallas) + ('sello de tiempo: ' + $_.Exception.Message) } }; "
                   "$r.Msix = [ordered]@{ Estado = $(if ($ok) { 'Valid' } else { 'NotTrusted' }); "
                   "Firmante = $c.Subject; Emisor = $c.Issuer; Sello = $(if ($sello) { $sello.ToString('yyyy-MM-dd') } "
                   "else { $null }); Fallas = ($fallas -join ', ') } } "
                   "catch { $r.Msix = [ordered]@{ Estado = 'Invalid'; Motivo = $_.Exception.Message } }; ")
    return script + "'" + MARCA_JSON + "' + ($r | ConvertTo-Json -Compress -Depth 4)"


EXT_PAQUETE_MSIX = (".msix", ".msixbundle", ".appx", ".appxbundle")
EXT_COMPRIMIDOS = (".zip", ".nupkg")
EXT_INSTALADORES = (".exe", ".msi", ".msp")


def preparar_revision_interna(archivo: Path, carpeta: Path) -> dict:
    """
    Lo que Get-AuthenticodeSignature no puede revisar directamente (corre en otro hilo):
    · .zip / .nupkg: saca los instaladores de dentro (los 8 más grandes, sin las rutas del comprimido:
      nada sale de la carpeta temporal) → {"internos": [(ruta temporal, nombre dentro del comprimido)]}
    · .msix / .msixbundle: saca su firma (AppxSignature.p7x sin la cabecera «PKCX») → {"msix": ruta}
    """
    import zipfile
    ext = archivo.suffix.lower()
    if ext in EXT_PAQUETE_MSIX:
        with zipfile.ZipFile(archivo) as z:
            datos = z.read("AppxSignature.p7x")
        if datos[:4] != b"PKCX":
            raise ValueError("AppxSignature.p7x no tiene el formato esperado")
        destino = carpeta / "_firma_msix.p7s"
        destino.write_bytes(datos[4:])
        return {"msix": str(destino)}
    if ext not in EXT_COMPRIMIDOS:
        return {}
    internos, total = [], 0
    with zipfile.ZipFile(archivo) as z:
        candidatos = sorted((i for i in z.infolist() if not i.is_dir()
                             and Path(i.filename).suffix.lower() in EXT_INSTALADORES and i.file_size < 2 << 30),
                            key=lambda i: i.file_size, reverse=True)
        salida = carpeta / "_contenido"
        salida.mkdir(exist_ok=True)
        for n, info in enumerate(candidatos[:8]):
            total += info.file_size
            if total > 3 << 30:
                break
            nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(info.filename).name)
            destino = salida / f"{n}_{nombre}"
            with z.open(info) as origen, open(destino, "wb") as fh:
                shutil.copyfileobj(origen, fh, 1 << 20)
            internos.append((str(destino), info.filename))
    return {"internos": internos}


def comando_powershell(script: str) -> tuple[str, list[str]]:
    return POWERSHELL, ["-NoProfile", "-Command", PREAMBULO_PS + script]


def comando_winget(winget: str, args: list[str]) -> tuple[str, list[str]]:
    """Programa y argumentos para winget (o para el winget simulado de las pruebas, si es un .cmd)."""
    if winget.lower().endswith((".cmd", ".bat")):
        return CMD, ["/d", "/s", "/c", winget] + list(args)
    return winget, list(args)


def linea_de_comando(programa: str, args: list[str]) -> list[str] | str:
    """
    Lo que recibe Popen. Con «cmd /s /c» la orden completa va entre un par de comillas extra:
    si no, cmd quita las comillas equivocadas cuando hay rutas con espacios o paréntesis
    (ej. --location "C:\\Program Files (x86)\\...").
    """
    if programa == CMD and "/c" in args:
        i = args.index("/c") + 1
        return (subprocess.list2cmdline([programa] + args[:i])
                + ' "' + subprocess.list2cmdline(args[i:]) + '"')
    return [programa] + list(args)


def es_administrador() -> bool:
    if not ES_WINDOWS:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


# Al reabrir como administrador: la copia nueva va directo a Actualizaciones y vuelve a buscar
ARG_REABIERTO = "--actualizaciones"


def comando_de_la_app() -> tuple[str, list[str]]:
    """(programa, argumentos) para abrir otra copia de esta app, igual que se abrió esta."""
    args = [a for a in sys.argv[1:] if a not in (ARG_REABIERTO, "--autoprueba") and not a.startswith(ARG_ACTUALIZACION)]
    if getattr(sys, "frozen", False):                  # PyInstaller (también onefile)
        return sys.executable, args
    if "__compiled__" in globals():                    # Nuitka: argv[0] es el .exe real, no el extraído
        return str(Path(sys.argv[0]).resolve()), args
    python = Path(sys.executable)
    sin_consola = python.with_name("pythonw.exe")      # desde el código fuente, sin ventana de consola
    if python.name.lower() == "python.exe" and sin_consola.is_file():
        python = sin_consola
    return str(python), [str(Path(__file__).resolve())] + args


def reabrir_como_administrador() -> tuple[bool, str]:
    """
    Abre otra copia de la app con permisos de administrador (Windows muestra su aviso UAC).
    Devuelve (se abrió, motivo si no).
    """
    if not ES_WINDOWS:
        return False, "Solo funciona en Windows."
    import ctypes
    programa, args = comando_de_la_app()
    try:
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", programa, subprocess.list2cmdline(args + [ARG_REABIERTO]),
                                                str(carpeta_app()), 1)
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    if r > 32:
        return True, ""
    if r == 5:      # SE_ERR_ACCESSDENIED: se rechazó el aviso de Windows
        return False, "No se dio el permiso de administrador en el aviso de Windows."
    return False, f"Windows no pudo abrirla (código {r})."


def comando_visible(args: list[str]) -> str:
    """Cómo se escribiría en PowerShell (sin comillas si no hacen falta)."""
    return "winget " + " ".join(a if re.fullmatch(r"[\w.:+\-/<>=@]+", a) else ps_texto(a) for a in args)


def codigo_hex(codigo: int) -> str:
    return f"0x{codigo & 0xFFFFFFFF:08X}"


# Códigos de salida de winget (los mismos nombres que muestra «winget error <código>»)
CODIGOS_WINGET = {
    0x8A150006: ("error", "El instalador del programa terminó con error (o no se pudo abrir: aviso de permisos "
                          "de Windows rechazado, o bloqueado por el antivirus)."),
    0x8A150008: ("error", "No se pudo descargar el instalador (revisa tu conexión)."),
    0x8A150010: ("error", "No hay un instalador compatible con este equipo."),
    0x8A150011: ("error", "El SHA256 del instalador NO coincide con el manifiesto: winget lo bloqueó por seguridad."),
    0x8A150014: ("error", "No se encontró el paquete en el origen."),
    0x8A150019: ("error", "Necesita permisos de administrador."),
    0x8A15002B: ("aviso", "No hay una actualización aplicable (puede que ya esté al día o que el instalador cambió)."),
    0x8A15002D: ("error", "El instalador no pasó la comprobación de seguridad del antivirus."),
    0x8A150041: ("error", "No se aceptaron los acuerdos del paquete."),
    0x8A15005E: ("error", "El certificado del servidor no es el que se esperaba: un antivirus o un proxy está "
                          "inspeccionando tus conexiones HTTPS (en la tarjeta «Seguridad» puedes permitirlo)."),
    0x8A15005F: ("error", "El instalador pide la carpeta de instalación (--location) y no se pudo averiguar: "
                          "actualízalo desde el propio programa."),
    0x8A15007D: ("error", "Es un programa portable instalado solo para tu usuario y winget no lo actualiza con permisos "
                          "de administrador: abre la app normal (sin administrador) y actualízalo ahí."),
    0x8A150101: ("error", "El programa está abierto: ciérralo y vuelve a intentarlo."),
    0x8A150102: ("error", "Hay otra instalación en curso; espera a que termine."),
    0x8A150103: ("error", "Un archivo del programa está en uso."),
    0x8A150104: ("error", "Falta una dependencia."),
    0x8A150105: ("error", "El disco está lleno."),
    0x8A150106: ("error", "No hay memoria suficiente."),
    0x8A150107: ("error", "Sin conexión a internet."),
    0x8A150108: ("error", "El instalador falló (el fabricante recomienda contactar a soporte)."),
    0x8A150109: ("reinicio", "Actualizado: reinicia el equipo para terminar."),
    0x8A15010A: ("error", "Falló: reinicia el equipo y vuelve a intentarlo."),
    0x8A15010B: ("reinicio", "El instalador reinició (o reiniciará) el equipo."),
    0x8A15010C: ("aviso", "Cancelado en el instalador."),
    0x8A15010D: ("aviso", "Ya hay otra versión instalada y el instalador no la reemplaza."),
    0x8A15010E: ("aviso", "Ya hay una versión más nueva instalada."),
    0x8A15010F: ("error", "Bloqueado por una directiva del sistema."),
    0x8A150110: ("error", "Fallaron las dependencias del paquete."),
    0x8A150111: ("error", "Otra aplicación está usando el programa: ciérrala y vuelve a intentarlo."),
    0x8A150112: ("error", "El instalador recibió un parámetro no válido."),
    0x8A150113: ("error", "Este sistema no es compatible con el paquete."),
    0x8A150114: ("error", "Este instalador no permite actualizar: desinstala e instala de nuevo."),
    0x800704C7: ("aviso", "Cancelado (¿rechazaste el permiso de administrador?)."),
    0xFFFFFFFF: ("error", "No se pudo ejecutar winget (revisa el registro)."),
}


CODIGO_SHA_DISTINTO = 0x8A150011

# Lo que se lee en las columnas VERIFICACIÓN y ESTADO: ahí no cabe el mensaje entero, que sale al pasar el ratón, en
# los detalles y en el reporte. Cuenta la primera que encaje.
LARGO_TEXTO_CORTO = 24
TEXTOS_CORTOS = tuple((re.compile(patron, re.I | re.S), corto) for patron, corto in (
    # Omitidos y en cola
    (r"^no pasó la verificación|^omitido: no pasó", "Omitido"),
    (r"^omitido: (estaba|.*en uso)", "Omitido: abierto"),
    (r"^omitido.*conda", "Omitido: es de conda"),
    (r"^omitido.*desinstal", "Omitido: lo desinstala"),
    (r"^omitido.*winget|^omitido: está instalado como", "Omitido: no con winget"),
    (r"^omitido|^detenido", "Omitido"),
    (r"^no se ejecutó", "No se ejecutó"),
    (r"^en cola · no pasó", "Se omitirá"),
    (r"^en cola · ", "En cola, listo"),
    (r"^preparando: descargando (\d+ %)", r"Descargando \1"),
    (r"^preparando", "Preparando…"),
    # Terminaron
    (r"^se desinstaló", "¡Se desinstaló!"),
    (r"reinicia el equipo para terminar|reinició \(o reiniciará\)", "Falta reiniciar"),
    (r"^actualizado a .*otra más nueva", "Actualizado, hay otra"),
    (r"^actualizado", "Actualizado"),
    (r"^edge ya está al día", "Ya está al día"),
    (r"^winget terminó bien, pero", "Sigue igual"),
    (r"^su actualizador dice que terminó", "Reinicia Edge"),
    (r"^quedó a medias", "Quedó a medias"),
    (r"^tiempo agotado", "Tiempo agotado"),
    (r"^cancelado", "Cancelado"),
    # Verificación
    (r"no coincide con el que publica github", "Distinto al de GitHub"),
    (r"sha256.*no coincide", "SHA256 distinto"),
    (r"no trae sha256", "Sin SHA256"),
    (r"sin https", "Sin HTTPS"),
    (r"certificado del servidor", "Conexión inspeccionada"),
    (r"^firma válida|^firma del paquete msix válida|^dentro del comprimido: ", "Verificado"),
    (r"la firma .*(no es válida|no corresponde)", "Firma no válida"),
    (r"no confiable", "Firma dudosa"),
    (r"no se pudo revisar la firma", "Firma sin revisar"),
    (r"^sin firma", "Sin firma"),
    (r"ya no está en la release", "Ya no está en GitHub"),
    (r"distribución de conda", "Es de conda"),
    (r"desinstala primero", "Desinstala antes"),
    (r"^está instalado como|^edge se instaló con", "No con winget"),
    # Por qué falló
    (r"sin administrador\) y actualízalo", "Ábrela sin admin."),
    (r"permisos de administrador\.|necesita permisos de administrador|pidió permisos", "Pide administrador"),
    (r"falta el actualizador de edge", "Falta su actualizador"),
    (r"no se encontró el instalador descargado", "No se descargó"),
    (r"sin conexión a internet", "Sin internet"),
    (r"disco está lleno", "Disco lleno"),
    (r"no se pudo descargar", "No se descargó"),
    (r"^no hay un instalador compatible|no es compatible con el paquete", "No es compatible"),
    (r"no se encontró el paquete", "No está en winget"),
    (r"comprobación de seguridad del antivirus", "Lo paró el antivirus"),
    (r"^no se aceptaron los acuerdos", "Acuerdos sin aceptar"),
    (r"pide la carpeta de instalación", "Pide la carpeta"),
    (r"otra instalación en curso", "Hay otra instalándose"),
    (r"programa está abierto|en uso|está usando el programa", "Está abierto"),
    (r"dependencia", "Falta una dependencia"),
    (r"no hay memoria", "Falta memoria"),
    (r"^falló: reinicia", "Reinicia y reintenta"),
    (r"directiva del sistema", "Lo bloquea Windows"),
    (r"parámetro no válido", "Parámetro no válido"),
    (r"no permite actualizar", "Hay que reinstalarlo"),
    (r"^no hay una actualización aplicable", "No aplica aquí"),
    (r"ya hay una versión más nueva", "Tienes una más nueva"),
    (r"ya hay otra versión instalada", "Hay otra versión"),
    (r"no se pudo ejecutar winget", "No abrió winget"),
    (r"winget terminó con el código (0x\w+)", r"Código \1"),
    (r"instalador (del programa terminó con error|falló)|actualizador de edge no pudo", "Falló el instalador"),
))


def texto_corto(texto: str) -> str:
    """El mensaje en dos o tres palabras; si es uno que no se conoce, hasta su primera pausa."""
    texto = (texto or "").strip(" ¡!")
    for patron, corto in TEXTOS_CORTOS:
        m = patron.search(texto)
        if m:
            return m.expand(corto)
    return re.split(r"[:;(]|[.,] |\.$", texto, maxsplit=1)[0].strip() or texto


def verificacion_corta(v: dict) -> str:
    """Lo mismo para la columna VERIFICACIÓN: lo peor que se encontró, y cuántos avisos más hay."""
    if v["tipo"] == "ok":
        return "Verificado"
    peores = [x for x in v.get("partes") or [(v["tipo"], v["texto"])] if x[0] == v["tipo"]] or [(v["tipo"], v["texto"])]
    return texto_corto(peores[0][1]) + (f" (+{len(peores) - 1})" if len(peores) > 1 else "")


def ayuda_larga(texto: str) -> str:
    """Un mensaje largo para setToolTip: Qt solo parte en renglones los que tienen formato."""
    return "<qt>" + html.escape(texto).replace("\n", "<br>") + "</qt>"
RE_SALIDA_INSTALADOR = re.compile(r"(c[oó]digo de salida|exit code)\s*:?\s*(-?\d+)", re.I)


def codigo_salida_instalador(texto: str) -> int | None:
    """El código con el que terminó el instalador, si winget lo escribió (ej. «…con el código de salida: 2»)."""
    m = None
    for m in RE_SALIDA_INSTALADOR.finditer(texto or ""):
        pass
    return int(m.group(2)) if m else None


def describir_codigo_winget(codigo: int) -> tuple[str | None, str]:
    """(tipo, texto). tipo None = código desconocido (se pregunta a «winget error»)."""
    codigo &= 0xFFFFFFFF
    if codigo == 0:
        return "ok", "Actualizado correctamente."
    if codigo in CODIGOS_WINGET:
        return CODIGOS_WINGET[codigo]
    return None, f"winget terminó con el código {codigo_hex(codigo)}."


# ─── Lectura de la salida de winget ─────────────────────────────────────────

RE_GUIONES_WINGET = re.compile(r"^\s*-{10,}\s*$")
RE_SHA256 = re.compile(r"\b[0-9a-fA-F]{64}\b")
RE_URL = re.compile(r"https?://[^\s\"'<>]+")
RE_HASH_OK = re.compile(r"hash.*(verif|validat)|(verif|validat).*hash", re.I)    # «verificó» y «verified»
RE_SOLO_GIRO = re.compile(r"^\s*[-\\|/]?\s*$")
RE_TAMANOS = re.compile(r"([\d.,]+\s*[KMG]?B)\s*/\s*([\d.,]+\s*[KMG]?B)")
# Saltos de línea y redibujos (\r suelto, o la secuencia de consola «volver a la columna 1»)
RE_FIN_DE_LINEA = re.compile(r"(\r\n|\n|\r|\x1b\[\d*G)")
RE_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
RE_PORCENTAJE = re.compile(r"(\d{1,3})\s*%")
RE_UN_TAMANO = re.compile(r"([\d.,]+)\s*([KMG]?B)", re.I)
# Fases de «winget upgrade» (español e inglés)
RE_FASE_DESCARGA = re.compile(r"^\s*(descargando|downloading)\b.*?(https?://\S+)", re.I)
RE_FASE_INSTALA = re.compile(r"(inici\w*|start\w*)\b.*(instal|install)", re.I)
RE_FASE_EXTRAE = re.compile(r"\b(extray\w*|extract\w*)\b", re.I)
RE_FASE_LISTO = re.compile(r"(instalad[oa]|install\w*)\s+(correctamente|successfully)|"
                           r"successfully\s+install", re.I)


def bytes_de(texto: str) -> float | None:
    """«12,5 MB» → bytes (winget usa punto o coma según el idioma)."""
    m = RE_UN_TAMANO.search(texto)
    if not m:
        return None
    try:
        numero = float(m.group(1).replace(",", "."))
    except ValueError:
        return None
    return numero * {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}[m.group(2).upper()]


def leer_barra_winget(texto: str) -> tuple[float, float | None, float | None] | None:
    """
    De un redibujo de la barra de winget: (fracción 0‒1, bytes hechos, bytes totales).
    «█████▒▒▒  12.0 MB / 30.5 MB» o «█████▒▒▒  45%». None si no es una barra.
    """
    texto = RE_ANSI.sub("", texto)
    m = RE_TAMANOS.search(texto)
    if m:
        hecho, total = bytes_de(m.group(1)), bytes_de(m.group(2))
        if hecho is not None and total:
            return min(hecho / total, 1.0), hecho, total
    m = RE_PORCENTAJE.search(texto)
    if m and ("█" in texto or "▒" in texto):
        return min(int(m.group(1)), 100) / 100, None, None
    return None


def ancho_visual(c: str) -> int:
    """Columnas que ocupa un carácter en la consola (los ideogramas ocupan 2)."""
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1


def ancho_texto(texto: str) -> int:
    return sum(ancho_visual(c) for c in texto)


def inicios_de_columnas(cabecera: str) -> list[int]:
    inicios, col, tras_espacio = [], 0, True
    for c in cabecera:
        if not c.isspace() and tras_espacio:
            inicios.append(col)
        tras_espacio = c.isspace()
        col += ancho_visual(c)
    return inicios


def cortar_columnas(linea: str, inicios: list[int]) -> list[str]:
    """Corta una fila de la tabla de winget por columnas visuales."""
    celdas = [""] * len(inicios)
    col, idx = 0, 0
    for c in linea:
        while idx + 1 < len(inicios) and col >= inicios[idx + 1]:
            idx += 1
        celdas[idx] += c
        col += ancho_visual(c)
    return [c.strip() for c in celdas]


def _tokens_desde_la_derecha(linea: str, n: int) -> list[str] | None:
    """n columnas separadas por espacios; la primera (el nombre) puede llevar espacios."""
    tokens: list[str] = []
    for t in linea.split():
        if tokens and tokens[-1] in ("<", ">"):     # «< 1.2.3» es una sola versión
            tokens[-1] += " " + t
        else:
            tokens.append(t)
    if len(tokens) < n:
        return None
    return [" ".join(tokens[:len(tokens) - (n - 1)])] + tokens[len(tokens) - (n - 1):]


def _parece_version(v: str) -> bool:
    return v == "Unknown" or any(ch.isdigit() for ch in v)


def _validar_celdas(celdas: list[str], origenes: set, origen_unico: str | None) -> dict | None:
    if len(celdas) == 5:
        nombre, id_, instalada, disponible, origen = celdas
        if origen not in origenes:
            return None
    elif len(celdas) == 4 and origen_unico:
        nombre, id_, instalada, disponible = celdas
        origen = origen_unico
    else:
        return None
    if not nombre or not id_ or not re.fullmatch(r"\S+", id_):
        return None
    if not _parece_version(instalada) or not _parece_version(disponible):
        return None
    return {"nombre": nombre, "id": id_, "instalada": instalada, "disponible": disponible,
            "origen": origen, "id_cortado": id_.endswith("…"),
            "desconocida": instalada.strip().lower() == "unknown"}


def parsear_fila_winget(linea: str, inicios: list[int], origenes: set, origen_unico: str | None) -> dict | None:
    if not linea.strip():
        return None
    candidatos = []
    if len(inicios) in (4, 5):
        candidatos.append(cortar_columnas(linea, inicios))
    for n in ((len(inicios),) if len(inicios) in (4, 5) else (5, 4)):
        tokens = _tokens_desde_la_derecha(linea, n)
        if tokens:
            candidatos.append(tokens)
    for celdas in candidatos:
        fila = _validar_celdas(celdas, origenes, origen_unico)
        if fila:
            return fila
    return None


def parsear_lista_winget(texto: str, origenes: set, origen_unico: str | None = None) -> list[dict]:
    """
    Filas de «winget upgrade» (o «winget list»). No depende del idioma: busca la línea de
    guiones, toma la anterior como cabecera y lee filas hasta la primera que no encaje. Si hay
    una segunda tabla (paquetes que necesitan actualización explícita) se marca.
    """
    lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    filas, tabla, i = [], 0, 1
    while i < len(lineas):
        if RE_GUIONES_WINGET.match(lineas[i]) and lineas[i - 1].strip():
            tabla += 1
            inicios = inicios_de_columnas(lineas[i - 1])
            j = i + 1
            while j < len(lineas):
                fila = parsear_fila_winget(lineas[j], inicios, origenes, origen_unico)
                if fila is None:
                    break
                fila["explicito"] = tabla > 1
                filas.append(fila)
                j += 1
            i = j + 1
            continue
        i += 1
    return filas


def parsear_show(texto: str, id_: str) -> dict:
    """SHA256, URL del instalador, editor y versión de «winget show» (en cualquier idioma)."""
    lineas = [x.rstrip() for x in texto.replace("\r\n", "\n").split("\n")]
    info = {"sha256": None, "url": None, "editor": None, "version": None, "tipo_instalador": None}
    for linea in lineas:
        m = re.match(r"^\s*(tipo de instalador|installer type)\s*:\s*(.+)$", linea, re.I)
        if m:
            info["tipo_instalador"] = m.group(2).strip().lower()
            break
    # Tras «Encontrado Nombre [Id]» siempre vienen la versión y el editor
    for k, linea in enumerate(lineas):
        if f"[{id_}]".lower() in linea.lower():
            siguientes = [x for x in lineas[k + 1:k + 5] if x.strip()]
            if len(siguientes) >= 1 and ":" in siguientes[0]:
                info["version"] = siguientes[0].split(":", 1)[1].strip()
            if len(siguientes) >= 2 and ":" in siguientes[1]:
                info["editor"] = siguientes[1].split(":", 1)[1].strip()
            break
    # El SHA256 va en el bloque del instalador, justo después de su URL
    for k, linea in enumerate(lineas):
        m = RE_SHA256.search(linea)
        if m and "sha256" in linea.lower():
            info["sha256"] = m.group(0).lower()
            for kk in range(k - 1, max(k - 4, -1), -1):
                u = RE_URL.search(lineas[kk])
                if u:
                    info["url"] = u.group(0)
                    break
            break
    return info


RE_RUTA_WINDOWS = re.compile(r"^[A-Za-z]:\\")


def leer_ubicacion_instalada(texto: str) -> str | None:
    """
    Carpeta donde ya está instalado, de «winget list --id X --exact --details»
    («Ubicación instalada: C:\\...»; el nombre del campo cambia con el idioma, la ruta no).
    """
    for linea in texto.splitlines():
        _, sep, valor = linea.partition(": ")
        valor = valor.strip().strip('"')
        if sep and RE_RUTA_WINDOWS.match(valor) and os.path.isdir(valor):
            return valor
    return None


RE_ID_LOCAL = re.compile(r"^(ARP|MSIX)\\", re.I)
RE_ARP = re.compile(r"^ARP\\(Machine|User)\\(X64|X86|Arm64|Arm|Neutral)\\(.+)$", re.I)


def carpeta_valida(ruta: str | None) -> str | None:
    """Una carpeta de programa de verdad (no C:\\, ni Program Files, ni Windows ni el perfil completo)."""
    if not ruta:
        return None
    ruta = ruta.strip().strip('"').rstrip("\\/")
    if not RE_RUTA_WINDOWS.match(ruta + "\\") or not os.path.isdir(ruta):
        return None
    generales = {norm(x) for x in (os.environ.get("SystemRoot") or r"C:\Windows",
                                   os.environ.get("ProgramFiles") or r"C:\Program Files",
                                   os.environ.get("ProgramFiles(x86)") or r"C:\Program Files (x86)",
                                   os.environ.get("ProgramData") or r"C:\ProgramData",
                                   str(Path.home()), str(Path.home() / "AppData" / "Local"),
                                   str(Path.home() / "AppData" / "Local" / "Programs"),
                                   str(Path.home() / "AppData" / "Roaming"))}
    if len(Path(ruta).parts) < 2 or norm(ruta) in generales or esta_dentro(ruta, os.environ.get("SystemRoot") or r"C:\Windows"):
        return None
    return ruta


def carpeta_de_arp(id_local: str | None) -> str | None:
    """
    Carpeta del programa según su entrada de «Programas y características» (ARP), cuando winget no
    trae «Ubicación instalada» (le pasa a OBS): InstallLocation, o la carpeta del icono o del desinstalador.
    """
    m = RE_ARP.match(id_local or "")
    if not m or not ES_WINDOWS:
        return None
    import winreg
    ambito, arquitectura, clave = m.groups()
    if ambito.lower() == "user":
        raiz, ruta, vista = winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0
    else:
        raiz, ruta = winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
        vista = winreg.KEY_WOW64_32KEY if arquitectura.lower() == "x86" else winreg.KEY_WOW64_64KEY
    try:
        with winreg.OpenKey(raiz, ruta + "\\" + clave, 0, winreg.KEY_READ | vista) as k:
            valores = {}
            for nombre in ("InstallLocation", "DisplayIcon", "UninstallString"):
                try:
                    valores[nombre] = str(winreg.QueryValueEx(k, nombre)[0])
                except OSError:
                    pass
    except OSError:
        return None
    if carpeta_valida(valores.get("InstallLocation")):
        return carpeta_valida(valores["InstallLocation"])
    carpetas = []
    for nombre in ("UninstallString", "DisplayIcon"):
        texto = valores.get(nombre) or ""
        m = re.match(r'\s*"([^"]+)"', texto) or re.match(r"\s*([A-Za-z]:\\.+?\.(?:exe|ico|dll))\b", texto, re.I)
        if m and carpeta_valida(os.path.dirname(m.group(1).split(",")[0])):
            carpetas.append(carpeta_valida(os.path.dirname(m.group(1).split(",")[0])))
    if len(carpetas) == 2:
        # OBS: icono en …\obs-studio\bin\64bit y desinstalador en …\obs-studio: vale la carpeta común
        try:
            comun = carpeta_valida(os.path.commonpath(carpetas))
        except ValueError:
            comun = None
        if comun:
            return comun
    return carpetas[0] if carpetas else None


def leer_detalles_instalado(texto: str) -> dict:
    """
    De «winget list --id X --exact --details»: carpeta, tipo de instalador, identificador local,
    ámbito (machine/user) y arquitectura.
    """
    d = {"ubicacion": leer_ubicacion_instalada(texto), "categoria": None, "local": None, "ambito": None,
         "arquitectura": None}
    for linea in texto.splitlines():
        etiqueta, sep, valor = linea.partition(": ")
        valor = valor.strip()
        if not sep or not valor:
            continue
        if RE_ID_LOCAL.match(valor):
            d["local"] = valor
        e = etiqueta.strip().lower()
        if ("categor" in e and "instal" in e) or e in ("installer category", "installer type"):
            d["categoria"] = valor.lower()
        elif "mbito" in e or "scope" in e:
            d["ambito"] = valor.lower()
        elif "arquitectura" in e or "architecture" in e:
            d["arquitectura"] = valor.lower()
    d["carpeta"] = carpeta_valida(d["ubicacion"]) or carpeta_de_arp(d["local"])
    return d


# ─── Manifiesto del instalador (winget-pkgs) ────────────────────────────────
# «winget show» no dice cómo actualiza cada instalador. El manifiesto de winget-pkgs sí: con
# «UpgradeBehavior: uninstallPrevious» winget DESINSTALA primero la versión que tienes y luego
# instala la nueva; si la nueva falla, te quedas sin el programa (le pasó a Miniforge).
_CACHE_MANIFIESTOS: dict = {}


def leer_manifiesto_instalador(texto: str) -> dict:
    """
    Lo que importa de un manifiesto de instalador (YAML de winget-pkgs), sin depender de PyYAML:
    {"general": {clave: valor}, "instaladores": [{clave: valor}], "comandos": [...]}.
    """
    general, instaladores, comandos = {}, [], []
    seccion, actual, sangria_item, guion = None, None, 0, None
    for linea in texto.splitlines():
        contenido = linea.strip()
        if not contenido or contenido.startswith("#"):
            continue
        sangria = len(linea) - len(linea.lstrip(" "))
        if contenido.startswith("- "):
            if seccion == "Commands" and sangria <= 2:
                comandos.append(contenido[2:].strip().strip("'\""))
                continue
            if seccion != "Installers":
                continue
            if guion is None:
                guion = sangria                   # la sangría de los «- » de la lista de instaladores
            if sangria != guion:
                continue                          # una lista dentro de un instalador
            actual, sangria_item = {}, guion + 2  # un instalador nuevo
            instaladores.append(actual)
            contenido, sangria = contenido[2:].strip(), sangria_item
        elif sangria == 0:
            seccion = contenido.split(":", 1)[0]
            actual = None
        m = re.match(r"([A-Za-z]+):\s*(.*)$", contenido)
        if not m or not m.group(2):
            continue
        valor = m.group(2).strip().strip("'\"")
        if sangria == 0:
            general[m.group(1)] = valor
        elif actual is not None and sangria == sangria_item:
            actual[m.group(1)] = valor
    return {"general": general, "instaladores": instaladores, "comandos": comandos}


def manifiesto_instalador(id_: str, version: str) -> dict | None:
    """El manifiesto de instalador de esa versión en winget-pkgs (GitHub). Corre en otro hilo."""
    import urllib.error
    import urllib.request
    clave = (id_.lower(), version)
    if clave in _CACHE_MANIFIESTOS:
        return _CACHE_MANIFIESTOS[clave]
    ruta = "/".join(urllib.parse.quote(x) for x in id_.split("."))
    base = (f"https://raw.githubusercontent.com/microsoft/winget-pkgs/master/manifests/{id_[0].lower()}/"
            f"{ruta}/{urllib.parse.quote(version)}/")
    for archivo in (f"{id_}.installer.yaml", f"{id_}.yaml"):
        pedido = urllib.request.Request(base + urllib.parse.quote(archivo),
                                        headers={"User-Agent": f"{APP_ID}/{APP_VERSION}"})
        resultado = None
        for espera in (1, 3, None):             # GitHub a veces responde 503 y al momento ya va bien
            try:
                with urllib.request.urlopen(pedido, timeout=15) as r:
                    resultado = leer_manifiesto_instalador(r.read().decode("utf-8", errors="replace"))
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                if e.code < 500 or espera is None:
                    raise
                time.sleep(espera)
        if resultado is None:
            continue
        _CACHE_MANIFIESTOS[clave] = resultado
        return resultado
    _CACHE_MANIFIESTOS[clave] = None
    return None


def instaladores_aplicables(manifiesto: dict, ambito: str | None, arquitectura: str | None) -> list[dict]:
    """
    Los instaladores del manifiesto que winget podría usar para lo que tienes instalado (mismo ámbito
    y arquitectura). Cada uno con las claves generales del manifiesto ya aplicadas.
    """
    todos = [dict(manifiesto["general"], **i) for i in manifiesto["instaladores"]] or [dict(manifiesto["general"])]
    ambito = {"machine": "machine", "user": "user"}.get((ambito or "").lower())
    arquitectura = (arquitectura or "").lower() or None

    def encaja(i: dict, clave: str, valor: str | None) -> bool:
        return not valor or not i.get(clave) or i[clave].lower() in (valor, "neutral")
    elegidos = [i for i in todos if encaja(i, "Scope", ambito) and encaja(i, "Architecture", arquitectura)]
    return elegidos or todos


IDS_CONDA = ("condaforge.", "anaconda.miniconda", "anaconda.anaconda")


def es_distribucion_conda(id_: str) -> bool:
    """Miniforge, Mambaforge, Miniconda, Anaconda: su instalador trae el entorno base de conda."""
    return id_.lower().startswith(IDS_CONDA)


MOTIVO_CONDA = ("Es una distribución de conda: winget la actualiza desinstalando la anterior, y con ella se borran "
                "el entorno «base» y los entornos que estén dentro de su carpeta envs\\. Si el instalador nuevo "
                "falla, te quedas sin conda (le pasó a Miniforge). Actualízala desde conda, que no reinstala nada: "
                "conda update -n base --all")


def script_procesos_en(carpeta: str) -> str:
    """Procesos que tienen abierto un .exe o .dll de esa carpeta (ej. la cámara virtual de OBS en Chrome)."""
    return ("$u = " + ps_texto(carpeta.rstrip("\\") + "\\") + "; $yo = " + str(os.getpid()) + "; "
            "$r = @(Get-Process | Where-Object { $_.Id -ne $yo } | ForEach-Object { $p = $_; try { "
            "$m = @($p.Modules | Where-Object { $_.FileName -and "
            "$_.FileName.StartsWith($u, [StringComparison]::OrdinalIgnoreCase) } | Select-Object -First 1); "
            "if ($m.Count) { [ordered]@{ Nombre = $p.ProcessName; Id = $p.Id; Sesion = $p.SessionId; "
            "Descripcion = $(try { $p.Description } catch { $null }); Titulo = $p.MainWindowTitle; "
            "Archivo = $m[0].ModuleName; Ruta = $(try { $p.Path } catch { $null }) } } } catch {} }); "
            "'" + MARCA_JSON + "' + (ConvertTo-Json -InputObject $r -Compress)")


def agrupar_procesos(procesos: list) -> list[tuple[str, int, str]]:
    """[(nombre visible, cuántos procesos, archivo que tienen abierto)], el más numeroso primero."""
    grupos: dict[str, list] = {}
    for x in procesos or []:
        if not isinstance(x, dict):
            continue
        nombre = (x.get("Descripcion") or x.get("Nombre") or "?").strip()
        grupos.setdefault(nombre, []).append(x)
    return sorted(((n, len(xs), xs[0].get("Archivo") or "") for n, xs in grupos.items()), key=lambda g: (-g[1], g[0]))


# Nunca se finalizan desde Actualizaciones: Windows los necesita, o los vuelve a abrir al momento (el
# Explorador recarga la extensión de 7-Zip en cuanto lo usas; el instalador la reemplaza al reiniciar)
PROCESOS_PROTEGIDOS = frozenset({
    "system", "idle", "registry", "memory compression", "secure system", "smss", "csrss", "wininit", "winlogon",
    "services", "lsass", "lsaiso", "svchost", "dwm", "fontdrvhost", "explorer", "sihost", "ctfmon", "taskhostw",
    "runtimebroker", "dllhost", "conhost", "audiodg", "spoolsv", "searchhost", "searchindexer",
    "startmenuexperiencehost", "shellexperiencehost", "textinputhost", "lockapp", "userinit", "winget",
    "windowspackagemanagerserver", "appinstallercli", "msiexec", "trustedinstaller", "tiworker",
    "msmpeng", "nissrv", "securityhealthservice", "securityhealthsystray", "mpdefendercoreservice",
})


def dentro_de_carpeta(ruta: str, carpeta: str) -> bool:
    if not ruta or not carpeta:
        return False
    return os.path.normcase(ruta).startswith(os.path.normcase(carpeta.rstrip("\\/")) + os.sep)


def motivo_intocable(x: dict) -> str:
    """Por qué no se finaliza un proceso que separar_finalizables dejó fuera."""
    if str(x.get("Nombre") or "").lower() in PROCESOS_PROTEGIDOS or x.get("Sesion") != 0:
        return "de Windows"
    if not x.get("Ruta"):
        return "servicio del sistema"
    if dentro_de_carpeta(x["Ruta"], os.environ.get("SystemRoot", r"C:\Windows")):
        return "de Windows"
    return "servicio de otro programa"


def separar_finalizables(procesos: list, carpeta: str = "") -> tuple[list[dict], list[dict]]:
    """
    (los que se pueden finalizar, los que no). Nunca los de Windows (PROCESOS_PROTEGIDOS) ni los servicios
    (sesión 0) de fuera de la carpeta del programa. Los servicios del propio programa (los de Logitech G HUB,
    por ejemplo) sí: se detienen y al terminar se vuelven a iniciar. Antes contaban como «de Windows» y, si
    solo quedaban ellos, no salía la opción de finalizar.
    """
    si, no = [], []
    for x in procesos or []:
        if not isinstance(x, dict) or not x.get("Id"):
            continue
        protegido = str(x.get("Nombre") or "").lower() in PROCESOS_PROTEGIDOS or x.get("Id") == os.getpid()
        if x.get("Sesion") == 0 and not dentro_de_carpeta(str(x.get("Ruta") or ""), carpeta):
            protegido = True
        (no if protegido else si).append(x)
    return si, no


def script_finalizar_procesos(procesos: list[dict], espera: int = 10) -> str:
    """
    Pide a cada proceso que se cierre (como pulsar la X: un navegador guarda sus pestañas) y, si sigue
    abierto pasados `espera` segundos, lo finaliza (Stop-Process -Force). Los servicios (sesión 0) se
    detienen con el Administrador de servicios, que es lo limpio (matarlos puede hacer que Windows los
    reinicie). Solo toca el proceso si su Id sigue siendo del mismo programa.
    Devuelve [{Id, Nombre, Resultado: cerrado|detenido|finalizado|error, Servicio, Error}].
    """
    lista = json.dumps([{"Id": int(x["Id"]), "Nombre": str(x.get("Nombre") or ""), "Sesion": x.get("Sesion")}
                        for x in procesos])
    # Sin @(): en PowerShell 5.1, ConvertFrom-Json entrega la lista entera como un solo objeto
    return ("$o = ConvertFrom-Json " + ps_texto(lista) + "; "
            "function Vivo($x) { $p = Get-Process -Id $x.Id -ErrorAction SilentlyContinue; "
            "if ($p -and $p.ProcessName -eq $x.Nombre) { $p } else { $null } }; "
            "$pedido = $false; $serv = @{}; foreach ($x in $o) { $p = Vivo $x; if (-not $p) { continue }; "
            "if ($x.Sesion -eq 0) { "
            "foreach ($s in @(Get-CimInstance Win32_Service -Filter ('ProcessId = ' + $x.Id) -ErrorAction SilentlyContinue)) { "
            "try { (Get-Service -Name $s.Name -ErrorAction Stop).Stop(); $k = [string]$x.Id; "
            "if (-not $serv.ContainsKey($k)) { $serv[$k] = @() }; $serv[$k] += $s.Name; $pedido = $true } catch {} } } "
            "elseif ($p.MainWindowHandle -ne 0) { try { [void]$p.CloseMainWindow(); $pedido = $true } catch {} } }; "
            "$fin = (Get-Date).AddSeconds($(if ($pedido) { " + str(int(espera)) + " } else { 0 })); "
            "while ((Get-Date) -lt $fin -and @($o | Where-Object { Vivo $_ }).Count) { Start-Sleep -Milliseconds 300 }; "
            "$r = @(foreach ($x in $o) { $p = Vivo $x; $k = [string]$x.Id; "
            "$sv = $(if ($serv.ContainsKey($k)) { $serv[$k] -join ', ' } else { $null }); "
            "if (-not $p) { [ordered]@{ Id = $x.Id; Nombre = $x.Nombre; "
            "Resultado = $(if ($sv) { 'detenido' } else { 'cerrado' }); Servicio = $sv }; continue }; "
            "try { Stop-Process -Id $x.Id -Force -ErrorAction Stop; "
            "[ordered]@{ Id = $x.Id; Nombre = $x.Nombre; Resultado = 'finalizado'; Servicio = $sv } } "
            "catch { [ordered]@{ Id = $x.Id; Nombre = $x.Nombre; Resultado = 'error'; Servicio = $sv; "
            "Error = $_.Exception.Message } } }); "
            "Start-Sleep -Milliseconds 500; "
            "'" + MARCA_JSON + "' + (ConvertTo-Json -InputObject $r -Compress)")


def resumir_finalizados(resultado: list) -> tuple[list[str], list[str]]:
    """(«Chrome (3 procesos)»… que se cerraron, «nombre: motivo»… que no se pudieron finalizar)."""
    cerrados: dict[str, int] = {}
    fallos = []
    for x in resultado or []:
        if not isinstance(x, dict):
            continue
        if x.get("Resultado") in ("cerrado", "detenido", "finalizado"):
            nombre = (x.get("Nombre") or "?") + (f" (servicio {x['Servicio']})" if x.get("Servicio") else "")
            cerrados[nombre] = cerrados.get(nombre, 0) + 1
        else:
            motivo = str(x.get("Error") or "no se pudo").strip().rstrip(".")
            fallos.append(f"{x.get('Nombre') or '?'} ({x.get('Id')}): {motivo}")
    return [n + (f" ({c} procesos)" if c > 1 else "") for n, c in cerrados.items()], fallos


def servicios_detenidos(resultado: list) -> list[str]:
    """Los servicios que script_finalizar_procesos detuvo (para volver a iniciarlos al terminar)."""
    nombres = []
    for x in resultado or []:
        if isinstance(x, dict) and x.get("Servicio") and x.get("Resultado") in ("detenido", "finalizado"):
            nombres += [n.strip() for n in str(x["Servicio"]).split(",") if n.strip() and n.strip() not in nombres]
    return nombres


def script_iniciar_servicios(nombres: list[str]) -> str:
    """Vuelve a iniciar los servicios que se detuvieron. [{Nombre, Resultado: iniciado|ya|no existe|error, Error}]."""
    return ("$o = ConvertFrom-Json " + ps_texto(json.dumps(list(nombres))) + "; "
            "$r = @(foreach ($n in $o) { $s = Get-Service -Name $n -ErrorAction SilentlyContinue; "
            "if (-not $s) { [ordered]@{ Nombre = $n; Resultado = 'no existe' }; continue }; "
            "if ($s.Status -eq 'Running') { [ordered]@{ Nombre = $n; Resultado = 'ya' }; continue }; "
            "try { Start-Service -Name $n -ErrorAction Stop; [ordered]@{ Nombre = $n; Resultado = 'iniciado' } } "
            "catch { [ordered]@{ Nombre = $n; Resultado = 'error'; Error = $_.Exception.Message } } }); "
            "'" + MARCA_JSON + "' + (ConvertTo-Json -InputObject $r -Compress)")


# Un MSI puede ir «para todos los usuarios» o «solo para mi usuario». Si el nuevo trae lo segundo de fábrica y
# el que tienes está para todos, Windows Installer se niega (1603): hay que pasarle ALLUSERS=1.
CODIGOS_MSI_FALLO = (0x8A150049, 0x8A150006)
RE_RUTA_LOG = re.compile(r"[A-Za-z]:\\[^\r\n\"<>|?*]+?\.log\b", re.I)
RE_MSI_POR_USUARIO = re.compile(r"^Property\(S\): MSIINSTALLPERUSER = 1\s*$", re.M)


def registro_del_instalador(texto_winget: str, id_: str, version: str) -> str:
    """El registro que dejó el MSI: winget dice dónde está al fallar; si no, el último de ese paquete."""
    rutas = [Path(x) for x in RE_RUTA_LOG.findall(texto_winget or "")]
    if not any(r.is_file() for r in rutas):
        carpeta = (Path(os.environ.get("LOCALAPPDATA") or "") / "Packages" / "Microsoft.DesktopAppInstaller_8wekyb3d8bbwe"
                   / "LocalState" / "DiagOutputDir")
        try:
            rutas = [f for f in carpeta.iterdir() if f.name.lower().startswith(f"{id_}.{version}-".lower())]
            rutas.sort(key=lambda f: f.stat().st_mtime)
        except OSError:
            rutas = []
    for ruta in reversed(rutas):
        try:
            datos = ruta.read_bytes()[-20_000_000:]
            return datos.decode("utf-16" if datos[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", errors="replace")
        except OSError:
            continue
    return ""


def msi_se_nego_por_usuario(r: ResultadoProceso, p: dict, v: dict) -> bool:
    """¿Falló porque el MSI nuevo iba «solo para mi usuario» y el programa está instalado para todos?"""
    if r.codigo not in CODIGOS_MSI_FALLO or r.abortado or r.tiempo_agotado:
        return False
    if (p.get("instalado") or {}).get("ambito") != "machine" or tipo_base(v.get("tipo_instalador")) not in ("msi", "wix"):
        return False
    return bool(RE_MSI_POR_USUARIO.search(registro_del_instalador(r.texto, p["id"], p["disponible"]).replace("\r\n", "\n")))


# Los portables instalados para tu usuario (ej. FFmpeg) no se actualizan desde un programa con permisos de
# administrador: winget se niega. El Explorador corre sin ellos y puede lanzar winget por la app.
CODIGO_PORTABLE_ADMIN = 0x8A15007D
ESPERA_EXPLORADOR = 30      # segundos para que el Explorador empiece


def carpeta_para_explorador() -> Path:
    """
    Una carpeta temporal que también se puede leer sin permisos de administrador. mkdtemp la hace privada del
    dueño y, si la app corre como administrador, el dueño es «Administradores»: el Explorador no podía entrar.
    """
    carpeta = Path(tempfile.gettempdir()) / f"utilidades_sin_admin_{os.urandom(8).hex()}"
    carpeta.mkdir()                 # sin modo: hereda los permisos de %TEMP%
    return carpeta


def orden_sin_admin(winget: str, args: list[str], carpeta: Path) -> str:
    """El .cmd que abre el Explorador: corre winget y deja su salida y, al final, su código."""
    partes = [winget] + list(args)
    if any(re.search(r'["%\r\n]', x) for x in partes + [str(carpeta)]):
        raise ValueError("un argumento lleva comillas o %")
    # Entre comillas, para que un «&» sea texto. «call»: el winget simulado de las pruebas es otro .cmd
    orden = ("call " if winget.lower().endswith((".cmd", ".bat")) else "") + " ".join(f'"{x}"' for x in partes)
    return (f"@echo off\r\nchcp 65001 >nul\r\n{orden} > \"{carpeta}\\salida.txt\" 2>&1\r\n"
            f"> \"{carpeta}\\codigo.tmp\" echo %errorlevel%\r\n"
            f"move /y \"{carpeta}\\codigo.tmp\" \"{carpeta}\\codigo.txt\" >nul\r\n")


def script_sin_admin(carpeta: Path, privada: Path, espera: int = ESPERA_EXPLORADOR) -> str:
    """
    Le pide al Explorador (el escritorio) que abra orden.cmd, repite lo que winget va escribiendo y termina con
    su mismo código. Si no empieza a tiempo, termina con el código del que venía. Se le pide desde otro hilo: si el
    Explorador se queda con un aviso abierto, esa llamada no vuelve. privada: donde se apunta a quién cortar, fuera
    del alcance de lo que corre sin permisos.
    """
    return (f"$c = {ps_texto(str(carpeta))}; $no = {CODIGO_PORTABLE_ADMIN - (1 << 32)}; "
            f"$apunte = {ps_texto(str(privada / 'pid.txt'))}; "
            "$sal = Join-Path $c 'salida.txt'; $cod = Join-Path $c 'codigo.txt'; $n = 0; $t = Get-Date; $id = $null; "
            "$rs = [RunspaceFactory]::CreateRunspace(); $rs.ApartmentState = 'STA'; $rs.Open(); "
            "$p = [PowerShell]::Create(); $p.Runspace = $rs; "
            "[void]$p.AddScript({ param($f, $c) $h = 0; "
            "$d = (New-Object -ComObject Shell.Application).Windows().FindWindowSW(0, 0, 8, [ref]$h, 1); "
            "$d.Document.Application.ShellExecute($f, '', $c, 'open', 0) })"
            ".AddArgument((Join-Path $c 'orden.cmd')).AddArgument($c); [void]$p.BeginInvoke(); "
            "while ($true) { $fin = Test-Path -LiteralPath $cod; "
            "if (Test-Path -LiteralPath $sal) { "
            "if (-not $id -and -not $fin) { $id = Get-CimInstance Win32_Process -Filter \"Name='cmd.exe'\" "
            "-ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($c) } | "
            "Select-Object -First 1 -ExpandProperty ProcessId; "
            "if ($id) { [IO.File]::WriteAllText($apunte, [string]$id) } }; "
            "$fs = [IO.File]::Open($sal, 'Open', 'Read', 'ReadWrite'); "
            "[void]$fs.Seek($n, 'Begin'); $sr = New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8); "
            "$x = $sr.ReadToEnd(); $n = $fs.Position; $sr.Dispose(); if ($x) { [Console]::Out.Write($x) } } "
            "else { $mal = $p.InvocationStateInfo.State -eq 'Failed'; "
            f"if ($mal -or ((Get-Date) - $t).TotalSeconds -gt {espera}) {{ "
            "$por = if ($mal) { $p.InvocationStateInfo.Reason.Message } else { "
            f"'no respondió en {espera} segundos' }}; "
            "[Console]::Out.WriteLine('El Explorador de Windows no lo pudo abrir: ' + $por); [Environment]::Exit($no) } }; "
            "if ($fin) { break }; Start-Sleep -Milliseconds 300 }; "
            "[Environment]::Exit([int](Get-Content -LiteralPath $cod -TotalCount 1))")


# Tipos de instalador: winget no puede pasar un programa de MSIX (Store) a MSI/EXE ni al revés.
# Entre EXE y MSI a veces sí puede (7-Zip figura como EXE y se actualiza con su MSI), así que eso no se avisa.
TIPOS_MSIX = {"msix", "appx"}


def tipo_base(tipo: str | None) -> str:
    """«exe (zip)» → «exe»."""
    return (tipo or "").split("(")[0].strip().lower()


def motivo_no_aplicable(categoria: str | None, tipo: str | None, id_: str, seguro: bool) -> str | None:
    """
    Por qué winget no puede actualizarlo (0x8A15002B), si se ve en los tipos de instalador.
    seguro=False: winget ya dijo «no aplicable» y solo se explica la causa más probable.
    """
    a, b = tipo_base(categoria), tipo_base(tipo)
    if not a or not b or a == b:
        return None
    nombres = {"msix": "MSIX (Microsoft Store)", "appx": "MSIX (Microsoft Store)", "msi": "MSI", "wix": "MSI",
               "exe": "EXE", "inno": "EXE", "nullsoft": "EXE", "burn": "EXE", "portable": "portable"}
    if (a in TIPOS_MSIX) != (b in TIPOS_MSIX):
        texto = f"Está instalado como {nombres.get(a, a)} y winget solo ofrece {nombres.get(b, b)}: winget no puede cambiar de uno a otro."
    elif seguro or nombres.get(a, a) == nombres.get(b, b):
        return None
    else:
        texto = (f"Está instalado como {nombres.get(a, a)} y winget ofrece {nombres.get(b, b)}: probablemente por eso "
                 "no lo reconoce como actualización.")
    if id_.lower() == "microsoft.edge":
        consejo = "Edge se actualiza solo (edge://settings/help): puedes ignorarlo aquí."
    elif a in TIPOS_MSIX:
        consejo = "Actualízalo desde la Microsoft Store, o desinstálalo e instala la versión de winget."
    else:
        consejo = "Actualízalo desde el propio programa o la web del fabricante, o ignóralo aquí."
    return f"{texto} {consejo}"


URL_ACTUALIZAR_EDGE = "edge://settings/help"
MOTIVO_EDGE = ("Edge se instaló con su propio instalador (EXE) y winget solo ofrece el MSI para empresas, así que "
               "winget no puede actualizarlo. El botón de su fila usa el actualizador del propio Edge, el mismo de "
               f"{URL_ACTUALIZAR_EDGE}.")
# El actualizador de Edge (Microsoft Edge Update) se maneja con su interfaz «bajo demanda», la que usa la página
# edge://settings/help: solo toca Edge, lo instala su servicio de Windows (sin cerrar Edge) y dice cómo terminó.
# La orden «MicrosoftEdgeUpdate.exe /ua» no sirve: actualiza todo lo de Edge, casi siempre se salta la búsqueda
# («not needed at this time»), sin administrador no hace nada y aun así termina con código 0.
EDGE_APPID = "{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}"
EDGE_INSTALADO, EDGE_AL_DIA, EDGE_ERROR = 14, 16, 17       # estados finales (4 = hay versión nueva)
LIMITE_EDGE = 20 * 60


def script_edge() -> str:
    """Busca e instala la versión nueva de Edge con su actualizador; al final escribe el resultado en JSON."""
    return (
        "$ErrorActionPreference = 'Stop'; $r = [ordered]@{ Estado = 0; Disponible = ''; Codigo = ''; Mensaje = '' }; "
        "function Esperar($fines, $segundos) { "
        "$t = [Diagnostics.Stopwatch]::StartNew(); $antes = 0; "
        "while ($true) { $e = $app.currentState; $n = [int]$e.stateValue; "
        "if ($e.availableVersion) { $r.Disponible = [string]$e.availableVersion }; "
        "if ($n -eq 7 -and $e.totalBytesToDownload -gt 0) { "
        "'█ {0} KB / {1} KB' -f [int64]($e.bytesDownloaded / 1KB), [int64]($e.totalBytesToDownload / 1KB) } "
        "elseif ($n -eq 13 -and $antes -ne 13) { 'Iniciando la instalación de Edge…' }; "
        "$antes = $n; $r.Estado = $n; "
        "if ($fines -contains $n) { $r.Codigo = '0x{0:X8}' -f [int]$e.errorCode; "
        "$r.Mensaje = [string]$e.completionMessage; return }; "
        "if ($t.Elapsed.TotalSeconds -gt $segundos) { $r.Mensaje = 'no respondió a tiempo'; return }; "
        "Start-Sleep -Milliseconds 300 } }; "
        "try { $web = New-Object -ComObject 'MicrosoftEdgeUpdate.Update3WebMachine'; "
        "$lote = $web.createAppBundleWeb(); $lote.initialize(); "
        f"$lote.createInstalledApp({ps_texto(EDGE_APPID)}); $app = $lote.appWeb(0); "
        f"$lote.checkForUpdate(); Esperar @(4, {EDGE_AL_DIA}, {EDGE_ERROR}) 90; "
        "if ($r.Estado -eq 4) { ('Versión nueva: ' + $r.Disponible); $lote.install(); "
        f"Esperar @({EDGE_INSTALADO}, {EDGE_AL_DIA}, {EDGE_ERROR}) {LIMITE_EDGE - 120} }} "
        "} catch { $b = $_.Exception.GetBaseException(); $r.Estado = -1; "
        "$r.Codigo = '0x{0:X8}' -f $b.HResult; $r.Mensaje = [string]$b.Message }; "
        "'" + MARCA_JSON + "' + ($r | ConvertTo-Json -Compress)")


def version_edge() -> str:
    """La versión de Edge instalada, según su actualizador («» si no se sabe)."""
    if not ES_WINDOWS:
        return ""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{EDGE_APPID}", 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as k:
            return str(winreg.QueryValueEx(k, "pv")[0])
    except OSError:
        return ""


def interpretar_edge(datos: dict | None, antes: str, ahora: str) -> tuple[str, str]:
    """(tipo, explicación) de lo que respondió el actualizador. Solo es «ok» si la versión instalada lo confirma."""
    d = datos or {}
    estado, codigo = d.get("Estado"), str(d.get("Codigo") or "")
    if estado == EDGE_AL_DIA:
        return "ok", f"Edge ya está al día ({ahora})" if ahora else "Edge ya está al día"
    if estado == EDGE_INSTALADO:
        if ahora and ahora != antes:
            return "ok", f"Actualizado a {ahora}. Si Edge está abierto, reinícialo para usarla"
        return "aviso", "Su actualizador dice que terminó, pero la versión no cambió: reinicia Edge y vuelve a buscar"
    if codigo.upper() == "0X80070005":
        return "error", "El actualizador de Edge pidió permisos de administrador."
    if codigo.upper() == "0X80040154":
        return "error", "En este equipo falta el actualizador de Edge (Microsoft Edge Update)."
    detalle = " · ".join(x for x in (str(d.get("Mensaje") or "").strip(), codigo if codigo != "0x00000000" else "") if x)
    return "error", "El actualizador de Edge no pudo terminar" + (f": {detalle}" if detalle else ".")


def motivo_a_mano(id_: str) -> str | None:
    """Por qué winget no puede con este programa aunque lo liste (se actualiza desde el propio programa)."""
    return MOTIVO_EDGE if id_.lower() == "microsoft.edge" and edge_instalado_por_exe() else None


def edge_instalado_por_exe() -> bool:
    """El Edge normal (el que trae Windows). El MSI de empresas no deja visible esta entrada en el registro."""
    if not ES_WINDOWS:
        return False
    import winreg
    for vista in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Microsoft Edge", 0,
                                winreg.KEY_READ | vista) as k:
                try:
                    return winreg.QueryValueEx(k, "SystemComponent")[0] != 1
                except OSError:
                    return True
        except OSError:
            continue
    return False


def ruta_edge() -> str | None:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") as k:
            return winreg.QueryValueEx(k, "")[0].strip('"')
    except OSError:
        return None


def abrir_edge(*args: str) -> bool:
    """Una ventana de Edge; sin argumentos, en una pestaña nueva y con el cursor en la barra de direcciones."""
    exe = ruta_edge()
    if exe is None:
        return False
    try:
        subprocess.Popen([exe, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, cwd=os.path.dirname(exe))
        return True
    except OSError:
        return False


def ventana_al_frente() -> tuple[int, str, str]:
    """(ventana, ruta de su programa, título) de la ventana que recibe el teclado ahora mismo."""
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.WinDLL("user32")
    u32.GetForegroundWindow.restype = wintypes.HWND
    return datos_de_ventana(u32.GetForegroundWindow() or 0)


def datos_de_ventana(ventana: int) -> tuple[int, str, str]:
    import ctypes
    from ctypes import wintypes
    if not ventana:
        return 0, "", ""
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    k32.OpenProcess.restype = wintypes.HANDLE
    pid, titulo = wintypes.DWORD(), ctypes.create_unicode_buffer(512)
    u32.GetWindowThreadProcessId(wintypes.HWND(ventana), ctypes.byref(pid))
    u32.GetWindowTextW(wintypes.HWND(ventana), titulo, 512)
    ruta, proceso = "", k32.OpenProcess(0x1000, False, pid.value)       # PROCESS_QUERY_LIMITED_INFORMATION
    if proceso:
        texto, largo = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        if k32.QueryFullProcessImageNameW(wintypes.HANDLE(proceso), 0, texto, ctypes.byref(largo)):
            ruta = texto.value
        k32.CloseHandle(wintypes.HANDLE(proceso))
    return ventana, ruta, titulo.value


def ventanas_en_blanco(exe: str) -> set[int]:
    """Las ventanas de Edge que se ven y están en about:blank."""
    import ctypes
    from ctypes import wintypes
    u32, lista = ctypes.WinDLL("user32"), set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def ver(ventana, _):
        if u32.IsWindowVisible(wintypes.HWND(ventana)):
            _, ruta, titulo = datos_de_ventana(ventana)
            if titulo.startswith(PAGINA_EN_BLANCO) and os.path.normcase(ruta) == os.path.normcase(exe):
                lista.add(ventana)
        return True
    u32.EnumWindows(ver, 0)
    return lista


def traer_al_frente(ventana: int):
    import ctypes
    from ctypes import wintypes
    ctypes.WinDLL("user32").SetForegroundWindow(wintypes.HWND(ventana))


def pulsar_teclas(*teclas: int) -> bool:
    """Pulsa las teclas juntas (ej. Ctrl+V) y las suelta al revés. Van a la ventana que esté al frente."""
    import ctypes
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class UNION(ctypes.Union):                      # del tamaño del mayor de sus miembros (MOUSEINPUT)
        _fields_ = [("ki", KEYBDINPUT), ("relleno", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", UNION)]
    pasos = [(k, 0) for k in teclas] + [(k, 2) for k in reversed(teclas)]       # 2 = soltar
    lista = (INPUT * len(pasos))()
    for x, (tecla, accion) in zip(lista, pasos):
        x.type, x.u.ki = 1, KEYBDINPUT(tecla, 0, accion, 0, 0)
    return ctypes.WinDLL("user32").SendInput(len(pasos), lista, ctypes.sizeof(INPUT)) == len(pasos)


def modificador_pulsado() -> bool:
    """¿Está pulsada Mayús, Ctrl, Alt o Windows? (con una de ellas, Ctrl+V sería otro atajo)"""
    import ctypes
    estado = ctypes.WinDLL("user32").GetAsyncKeyState
    return any(estado(k) & 0x8000 for k in (0x10, 0x11, 0x12, 0x5B, 0x5C))


PAGINA_EN_BLANCO = "about:blank"


def abrir_pagina_en_edge(args: tuple[str, ...] = (), segundos: float = 12) -> str:
    """
    Edge no deja que otro programa le abra sus páginas internas, pero sí que se peguen en su barra: abre una ventana
    nueva de Edge en blanco, pega ahí la dirección (ya copiada en el portapapeles) y pulsa Entrar. Antes de cada tecla
    comprueba que esa misma ventana siga al frente: nunca escribe en otra.
    Devuelve «ok», «sin_edge», «sin_foco» (no pulsó nada, o te cambiaste de ventana) o «sin_confirmar».
    """
    exe = ruta_edge()
    if exe is None:
        return "sin_edge"
    tuyas = ventanas_en_blanco(exe)                 # las que ya tenías abiertas: esas no se tocan
    if not abrir_edge(*args, "--new-window", PAGINA_EN_BLANCO):
        return "sin_edge"
    limite = time.monotonic() + segundos
    while not (nueva := ventanas_en_blanco(exe) - tuyas):
        if time.monotonic() > limite:
            return "sin_foco"
        time.sleep(0.1)
    ventana = nueva.pop()
    intentos = 0
    while ventana_al_frente()[0] != ventana:        # como administrador, Edge puede abrirse detrás de la app
        if time.monotonic() > limite:
            return "sin_foco"
        intentos += 1
        if intentos % 5 == 0:
            traer_al_frente(ventana)
        time.sleep(0.1)
    time.sleep(0.6)                                 # que termine de dibujarse y atienda el teclado
    while modificador_pulsado():
        if time.monotonic() > limite:
            return "sin_foco"
        time.sleep(0.05)
    for teclas in ((0x11, 0x4C), (0x11, 0x56), (0x0D,)):        # Ctrl+L (barra de direcciones), Ctrl+V, Entrar
        if ventana_al_frente()[0] != ventana or not pulsar_teclas(*teclas):
            return "sin_foco"
        time.sleep(0.35)
    limite = time.monotonic() + 5
    while time.monotonic() < limite:
        v = ventana_al_frente()
        if v[0] == ventana and v[2] and not v[2].startswith(PAGINA_EN_BLANCO):
            return "ok"
        time.sleep(0.1)
    return "sin_confirmar"


# ¿Alguien abre las conexiones HTTPS por el camino? (inspección HTTPS de un antivirus o un proxy)
HOSTS_TLS = ("storeedgefd.dsx.mp.microsoft.com", "cdn.winget.microsoft.com")
SCRIPT_TLS = (
    "$r = [ordered]@{}; foreach ($h in @(" + ", ".join(ps_texto(h) for h in HOSTS_TLS) + ")) { "
    "try { $c = New-Object Net.Sockets.TcpClient; $a = $c.BeginConnect($h, 443, $null, $null); "
    "if (-not $a.AsyncWaitHandle.WaitOne(8000)) { throw 'sin respuesta' }; $c.EndConnect($a); "
    "$s = New-Object Net.Security.SslStream($c.GetStream(), $false, ({ $true })); $s.ReadTimeout = 8000; "
    "$s.AuthenticateAsClient($h); "
    "$r[$h] = ([Security.Cryptography.X509Certificates.X509Certificate2]$s.RemoteCertificate).Issuer; "
    "$s.Dispose(); $c.Close() } catch { $r[$h] = 'ERROR: ' + $_.Exception.Message } }; "
    "'" + MARCA_JSON + "' + ($r | ConvertTo-Json -Compress)"
)
INTERCEPTORES_HTTPS = {"avast": "Avast", "avg": "AVG", "kaspersky": "Kaspersky", "eset": "ESET",
                       "bitdefender": "Bitdefender", "norton": "Norton", "mcafee": "McAfee", "sophos": "Sophos",
                       "fortinet": "Fortinet", "fortigate": "Fortinet", "zscaler": "Zscaler", "netskope": "Netskope",
                       "trend micro": "Trend Micro", "webroot": "Webroot", "dr.web": "Dr.Web",
                       "check point": "Check Point", "palo alto": "Palo Alto", "cisco": "Cisco"}


# Opción de administrador de winget: acepta la Store aunque un antivirus o un proxy cambie el certificado
# (sigue comprobando que Windows confíe en él, pero ya no exige el de Microsoft)
AJUSTE_PINNING_STORE = "BypassCertificatePinningForMicrosoftStore"


def interceptor_https(emisor: str | None) -> str | None:
    """Quién firma el certificado que llega en lugar del de Microsoft, o None si es el normal."""
    if not emisor or emisor.startswith("ERROR"):
        return None
    bajo = emisor.lower()
    for clave, nombre in INTERCEPTORES_HTTPS.items():
        if re.search(r"(?<![a-z])" + re.escape(clave) + r"(?![a-z])", bajo):
            return nombre
    if "microsoft" in bajo or "digicert" in bajo:
        return None
    return "un antivirus o un proxy"


# SHA256 que GitHub calcula al subir cada archivo de una release: una segunda fuente, aparte del manifiesto
RE_GITHUB_RELEASE = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/releases/download/([^/]+)/([^/?#]+)", re.I)
_CACHE_GITHUB: dict = {}


def digest_de_github(url: str | None) -> dict | None:
    """
    {repo, archivo, digest} con el SHA256 que publica GitHub para ese archivo (None si no es una release
    de GitHub). Sin cuenta, la API de GitHub permite 60 consultas por hora: se guarda lo consultado.
    """
    m = RE_GITHUB_RELEASE.match(url or "")
    if not m:
        return None
    import urllib.request
    dueno, repo, tag, archivo = (urllib.parse.unquote(x) for x in m.groups())
    clave = (dueno.lower(), repo.lower(), tag)
    if clave not in _CACHE_GITHUB:
        pedido = urllib.request.Request(
            f"https://api.github.com/repos/{dueno}/{repo}/releases/tags/{urllib.parse.quote(tag)}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": f"{APP_ID}/{APP_VERSION}"})
        with urllib.request.urlopen(pedido, timeout=15) as r:
            datos = json.load(r)
        _CACHE_GITHUB[clave] = {a.get("name"): a.get("digest") for a in datos.get("assets") or []}
    activos = _CACHE_GITHUB[clave]
    return {"repo": f"{dueno}/{repo}", "archivo": archivo, "existe": archivo in activos,
            "digest": (activos.get(archivo) or "").lower().removeprefix("sha256:") or None}


def evaluar_github(gh, sha_manifiesto: str | None) -> tuple[str, str]:
    """(tipo, texto) de comparar el SHA256 del manifiesto con el que publica GitHub."""
    if isinstance(gh, Exception):
        codigo = getattr(gh, "code", None)
        motivo = ("se pasó el límite de consultas de GitHub; prueba en una hora" if codigo in (403, 429)
                  else "la release ya no existe en GitHub" if codigo == 404 else f"{type(gh).__name__}: {gh}")
        return "info", f"No se pudo comparar con GitHub ({motivo})"
    if not gh["existe"]:
        return "aviso", f"El archivo ya no está en la release de GitHub ({gh['repo']})"
    if not gh["digest"]:
        return "info", f"GitHub no publica el SHA256 de esta release ({gh['repo']})"
    if sha_manifiesto and gh["digest"] == sha_manifiesto.lower():
        return "ok", f"SHA256 igual al que publica GitHub ({gh['repo']})"
    return "error", f"¡El SHA256 del manifiesto NO coincide con el que publica GitHub ({gh['repo']})!"


def componer_verificacion(v: dict):
    """
    Junta lo revisado (manifiesto, GitHub, tipo de instalador, firma) en el tipo y el texto de la
    columna VERIFICACIÓN. Si algo dio error, ese texto va primero.
    """
    partes = [v["manifiesto"]] if v.get("manifiesto") else []
    if v.get("github"):
        partes.append(tuple(v["github"]))
    if v.get("incompatible"):
        partes.append(("aviso", v["incompatible"]))
    partes += [tuple(x) for x in v.get("riesgos") or []]
    if v.get("firma"):
        partes.append(("aviso" if v["firma"]["tipo"] == "sin_firma" else v["firma"]["tipo"], v["firma"]["texto"]))
    v["partes"] = partes
    tipos = {t for t, _ in partes}
    v["tipo"] = "error" if "error" in tipos else "aviso" if "aviso" in tipos else ("ok" if partes else None)
    errores = [x for t, x in partes if t == "error"]
    v["texto"] = errores[0] if errores else " · ".join(x for t, x in partes if t != "info" or len(partes) == 1)


def dominio(url: str | None) -> str:
    if not url:
        return ""
    try:
        return urllib.parse.urlparse(url).hostname or ""
    except ValueError:
        return ""


def nombre_del_certificado(sujeto: str | None) -> str:
    if not sujeto:
        return ""
    m = re.search(r'CN=("[^"]+"|[^,]+)', sujeto)
    return (m.group(1) if m else sujeto).strip().strip('"')


def evaluar_manifiesto(info: dict, codigo: int, estricto: bool) -> tuple[str, str]:
    """Resultado de «winget show»: (tipo, texto corto para la tabla)."""
    if codigo != 0 and not info.get("sha256"):
        return ("error" if estricto else "aviso"), f"No se pudo leer el manifiesto ({codigo_hex(codigo)})"
    if not info.get("sha256"):
        return ("error" if estricto else "aviso"), "El manifiesto no trae SHA256"
    sitio = dominio(info.get("url")) or "sitio desconocido"
    if (info.get("url") or "").lower().startswith("http://"):
        return "aviso", f"SHA256 · {sitio} (sin HTTPS)"
    return "ok", f"SHA256 · {sitio}"


def explicar_enlace_fijo(url: str | None, version: str) -> str:
    """
    El SHA256 no coincide y el enlace no lleva la versión (ej. …/gusetup.exe): el fabricante pone ahí cada
    archivo nuevo y el manifiesto de winget se queda con el SHA256 del anterior.
    """
    archivo = urllib.parse.unquote((url or "").split("?")[0])
    numeros = [str(n) for n in (numeros_de_version(version) or [])[:2]]
    if not archivo or not numeros or any(sep.join(numeros) in archivo for sep in (".", "", "_", "-")):
        return ""
    return (f" Lo más probable: su enlace ({dominio(url)}/…/{archivo.rsplit('/', 1)[-1]}) es siempre el mismo y el "
            "fabricante ya puso ahí otro archivo, que winget todavía no tiene registrado. Se arregla solo cuando "
            "actualicen el manifiesto; mientras, actualízalo desde el propio programa.")


def evaluar_firma(firma: dict | None, sha_manifiesto: str | None, codigo: int) -> tuple[str, str]:
    """Resultado de la descarga previa: (tipo, texto). tipo 'sin_firma' = descargado bien pero sin firmar."""
    if codigo != 0:
        tipo, texto = describir_codigo_winget(codigo)
        return "error", f"No se pudo descargar: {texto if tipo else codigo_hex(codigo)}"
    if not firma:
        return "error", "No se encontró el instalador descargado"
    if firma.get("Estado") == "SinRespuesta":
        return "aviso", "No se pudo revisar la firma: PowerShell no respondió (¿lo bloqueó el antivirus?)"
    if sha_manifiesto and (firma.get("Sha256") or "").lower() != sha_manifiesto.lower():
        return "error", "¡El SHA256 del archivo no coincide con el manifiesto!"
    estado = firma.get("Estado") or ""
    quien = nombre_del_certificado(firma.get("Firmante"))
    msix = firma.get("Msix")
    if isinstance(msix, dict) and estado != "Valid":
        quien_msix = nombre_del_certificado(msix.get("Firmante"))
        if msix.get("Estado") == "Valid":
            sello = f", con sello de tiempo del {msix['Sello']}" if msix.get("Sello") else ""
            return "ok", f"Firma del paquete MSIX válida: {quien_msix}{sello} (Windows la vuelve a comprobar al instalar)"
        if msix.get("Estado") == "NotTrusted":
            motivo = f": {msix['Fallas']}" if msix.get("Fallas") else ""
            return "aviso", f"El paquete MSIX está firmado por un certificado no confiable ({quien_msix}{motivo})"
        return "error", "¡La firma del paquete MSIX no es válida!"
    internos = [i for i in firma.get("Internos") or [] if isinstance(i, dict)]
    if internos and estado != "Valid":
        # El comprimido no lleva firma: cuenta la del instalador de dentro (el más grande va primero)
        principal = internos[0]
        nombre = principal.get("Nombre") or "el instalador"
        malo = next((i for i in internos if i.get("Estado") == "HashMismatch"), None)
        if malo:
            return "error", f"¡La firma de «{malo.get('Nombre')}» (dentro del comprimido) no corresponde al archivo!"
        if principal.get("Estado") == "Valid":
            return "ok", f"Dentro del comprimido: «{nombre}» firmado por {nombre_del_certificado(principal.get('Firmante'))}"
        if principal.get("Estado") == "NotSigned":
            return "sin_firma", f"Dentro del comprimido, «{nombre}» no tiene firma digital"
        return "aviso", f"Dentro del comprimido, «{nombre}»: firma no confiable ({principal.get('Estado')})"
    if estado == "Valid":
        return "ok", f"Firma válida: {quien}"
    if (firma.get("Archivo") or "").lower().endswith(EXT_COMPRIMIDOS + (".7z",)) and estado in ("NotSigned", "UnknownError"):
        return "sin_firma", "Archivo comprimido sin instaladores firmados dentro"
    if estado == "NotSigned":
        return "sin_firma", "El instalador no tiene firma digital"
    if estado == "HashMismatch":
        return "error", "¡La firma digital no corresponde al archivo!"
    return "aviso", f"Firma no confiable ({estado}){': ' + quien if quien else ''}"


NIVELES_SALTO = ["Mayor", "Menor", "Parche", "Compilación"]


def numeros_de_version(v: str | None) -> list[int] | None:
    if not v or v.strip().lower() == "unknown":
        return None
    numeros = [int(x) for x in re.findall(r"\d+", v)]
    return numeros or None


def salto_de_version(instalada: str, disponible: str) -> tuple[str, int]:
    """(texto, clave): a mayor clave, mayor salto. «Mayor +1» = cambió la primera cifra."""
    a, b = numeros_de_version(instalada), numeros_de_version(disponible)
    if a is None or b is None:
        return "?", 0
    n = max(len(a), len(b))
    a, b = a + [0] * (n - len(a)), b + [0] * (n - len(b))
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            if y < x:       # la nueva parece menor: el programa cambió de esquema de versiones
                return "Formato distinto", 1
            nivel = min(i, 3)
            texto = f"{NIVELES_SALTO[nivel]} +{y - x}" if nivel < 3 else NIVELES_SALTO[3]
            return texto, (5 - nivel) * 1_000_000 + min(y - x, 999_999)
    return "Igual", 1


def evaluar_seguridad(datos: dict) -> dict:
    """Convierte lo reunido (App Installer, ajustes y orígenes de winget) en comprobaciones [(tipo, texto)]."""
    seg = {"winget": datos.get("Usado"), "version": (datos.get("Version") or "").strip(),
           "admin": bool(datos.get("Admin")), "prueba": bool(datos.get("Prueba")),
           "genuino": False, "hash_obligatorio": False, "origenes": {}, "comprobaciones": []}
    c = seg["comprobaciones"]
    if not datos.get("Winget") and not seg["prueba"]:
        c.append(("error", "winget no está instalado. Instala «App Installer» desde la Microsoft Store."))
        return seg

    # 1. winget original de Microsoft
    appx = datos.get("Appx") or {}
    microsoft = "O=Microsoft Corporation"
    motivos = []
    if not appx:
        motivos.append(datos.get("AppxError") or "no se encontró el paquete App Installer")
    else:
        if appx.get("Status") != "Ok":
            motivos.append(f"estado del paquete: {appx.get('Status')}")
        if appx.get("SignatureKind") not in ("Store", "System"):
            motivos.append(f"tipo de firma: {appx.get('SignatureKind')}")
        if microsoft not in (appx.get("Publisher") or ""):
            motivos.append("el editor no es Microsoft")
        if appx.get("Firma") != "Valid" or microsoft not in (appx.get("Firmante") or ""):
            motivos.append(f"firma de winget.exe: {appx.get('Firma')}")
        # El que se ejecuta tiene que ser ese mismo: el alias de App Installer o el .exe de su paquete
        usado = str(datos.get("Winget") or "")
        suyas = [str(carpeta_alias_winget()), os.path.dirname(str(appx.get("Exe") or ""))]
        if usado and not any(dentro_de_carpeta(usado, c) for c in suyas if c):
            motivos.append(f"el winget que se ejecutaría no es el de App Installer: {usado}")
    seg["genuino"] = not motivos
    if seg["genuino"]:
        c.append(("ok", f"winget {seg['version']} es el original: App Installer {appx.get('Version')} "
                        "firmado por Microsoft (firma válida)."))
    else:
        c.append(("error", "No se pudo confirmar que winget sea el original de Microsoft ("
                           + "; ".join(motivos) + "). No se actualizará nada."))
    if seg["prueba"]:
        c.append(("aviso", f"MODO PRUEBA: se está usando un winget simulado ({seg['winget']})."))
    if datos.get("OtroWinget"):
        c.append(("aviso", f"En tu PATH hay otro «winget» antes que el de Microsoft ({datos['OtroWinget']}): la app "
                           "no lo usa, pero una terminal sí lo ejecutaría. Revisa de dónde salió."))

    # 2. Opciones de administrador de winget
    ajustes = {}
    try:
        ajustes = (json.loads(datos.get("Ajustes") or "{}").get("adminSettings") or {})
    except (ValueError, AttributeError):
        pass
    if ajustes.get("InstallerHashOverride") is False:
        seg["hash_obligatorio"] = True
        c.append(("ok", "Comprobación de SHA256 obligatoria: «InstallerHashOverride» está desactivado, "
                        "así que winget no instala nada cuyo SHA256 no coincida con el manifiesto."))
    elif ajustes.get("InstallerHashOverride") is True:
        c.append(("error", "«InstallerHashOverride» está ACTIVADO: se podría saltar la comprobación del SHA256. "
                           "Desactívalo (como administrador): winget settings --disable InstallerHashOverride"))
    else:
        c.append(("aviso", "No se pudo leer «InstallerHashOverride»; winget comprueba el SHA256 igual, "
                           "pero no se pudo confirmar que nadie lo haya desactivado."))
        seg["hash_obligatorio"] = True
    seg["sin_pinning_store"] = ajustes.get(AJUSTE_PINNING_STORE) is True
    for clave, texto in (("LocalManifestFiles", "permite instalar desde manifiestos locales"),
                         ("LocalArchiveMalwareScanOverride", "salta el análisis antivirus de los .zip")):
        if ajustes.get(clave) is True:
            c.append(("aviso", f"Opción de administrador «{clave}» activada: {texto}."))

    # 3. Orígenes
    for linea in datos.get("Origenes") or []:
        try:
            o = json.loads(linea)
        except ValueError:
            continue
        nombre = o.get("Name") or ""
        oficial = ORIGENES_OFICIALES.get(nombre)
        o["oficial"] = bool(oficial) and (o.get("Arg"), o.get("Identifier"), o.get("Type")) == oficial[:3]
        seg["origenes"][nombre] = o
    w = seg["origenes"].get("winget")
    if w and w["oficial"]:
        c.append(("ok", f"Origen «winget» oficial de Microsoft: {w.get('Arg')}"))
    elif w:
        c.append(("error", f"El origen «winget» NO es el oficial (apunta a {w.get('Arg')}). "
                           "Sus paquetes quedan para revisión manual."))
    else:
        c.append(("error", "No está configurado el origen oficial «winget»."))
    otros = []
    for nombre, o in seg["origenes"].items():
        if nombre == "winget":
            continue
        if o["oficial"]:
            otros.append(f"{nombre} ({ORIGENES_OFICIALES[nombre][3]})")
        else:
            c.append(("aviso", f"Origen de terceros «{nombre}» ({o.get('Arg')}): sus paquetes van a revisión manual."))
    if otros:
        c.append(("info", "Otros orígenes oficiales: " + ", ".join(otros) + "."))

    # 4. ¿Alguien abre las conexiones HTTPS por el camino?
    tls = datos.get("Tls") if isinstance(datos.get("Tls"), dict) else {}
    quien = next((q for q in (interceptor_https(e) for e in tls.values()) if q), None)
    protegido = ("Lo del repositorio winget sigue protegido: su catálogo va firmado por Microsoft y cada "
                 "instalador se comprueba con su SHA256.")
    if quien:
        emisor = next(e for e in tls.values() if interceptor_https(e))
        seg["https_interceptado"] = quien
        Quien = quien[0].upper() + quien[1:]
        if seg["sin_pinning_store"]:
            c.append(("aviso", f"{Quien} inspecciona tus conexiones HTTPS (pone su certificado, "
                               f"«{nombre_del_certificado(emisor)}»), y la Microsoft Store funciona igual porque "
                               f"activaste «{AJUSTE_PINNING_STORE}»: winget comprueba que Windows confíe en el "
                               "certificado, pero ya no exige el de Microsoft. " + protegido))
        else:
            # Una excepción de sitio web no basta: Avast sigue abriendo la conexión con su propio certificado
            # (solo deja de revisar el contenido), y winget compara el certificado con el de Microsoft
            en_antivirus = ("en Avast, desmarca solo «Análisis HTTPS» del Escudo web (Menú → Configuración → "
                            "Protección → Escudos principales → Escudo web); no hace falta apagar todo el escudo. "
                            "Agregar el sitio a las excepciones de Avast no basta: sigue poniendo su certificado"
                            if quien in ("Avast", "AVG") else
                            f"en {quien}, excluye storeedgefd.dsx.mp.microsoft.com de la inspección HTTPS")
            c.append(("aviso", f"{Quien} inspecciona tus conexiones HTTPS: pone su propio certificado "
                               f"(«{nombre_del_certificado(emisor)}») en lugar del de Microsoft, y winget exige el "
                               "original para la Microsoft Store (error 0x8A15005E): por eso no salen sus "
                               f"actualizaciones. {protegido} Para usar la Store: 1) permítelo en winget con el botón "
                               "«Permitir la Store con la inspección HTTPS» (como administrador), o 2) "
                               f"{en_antivirus}, o 3) actualiza esas apps desde la propia Microsoft Store."))
    elif seg["sin_pinning_store"]:
        c.append(("aviso", f"Opción de administrador «{AJUSTE_PINNING_STORE}» activada: winget no exige el "
                           "certificado de Microsoft para la Store, y ya no hay nada que inspeccione tu HTTPS. "
                           "Puedes volver a exigirlo con el botón «Volver a exigir el certificado de la Store»."))

    # 5. Permisos
    if seg["admin"]:
        c.append(("info", "La app corre como administrador: los instaladores no pedirán permiso."))
    else:
        c.append(("info", "Sin permisos de administrador: si un instalador los necesita, Windows mostrará "
                          "su aviso (UAC) y tendrás que aceptarlo."))
    return seg


def clasificar_paquete(p: dict, seg: dict) -> tuple[str, str]:
    """('lote' | 'manual', motivo). Solo va en lote lo verificable del origen oficial."""
    if p["id_cortado"]:
        return "manual", "winget recortó el Id en su salida: no se puede identificar con seguridad."
    if es_distribucion_conda(p["id"]):
        return "manual", MOTIVO_CONDA
    origen = p["origen"]
    info = seg["origenes"].get(origen)
    if origen in ORIGENES_EN_LOTE:
        if info and info.get("oficial"):
            return "lote", ""
        return "manual", f"El origen «{origen}» no coincide con el oficial de Microsoft."
    if origen == "msstore" and info and info.get("oficial"):
        return "manual", ("Microsoft Store: la Store firma el paquete, pero su manifiesto no trae un "
                          "SHA256 que winget pueda comprobar.")
    return "manual", f"Origen de terceros «{origen}»: no es de Microsoft."


# ─── Pasos especiales de los flujos de Actualizaciones ──────────────────────

class Pausa:
    """Un flujo la cede para esperar sin trabar la ventana (ej. a que Windows Installer quede libre)."""

    def __init__(self, segundos: float):
        self.segundos = segundos


class EnHilo:
    """Un flujo la cede para correr `funcion` en otro hilo (red, zip…); recibe lo que devuelva o la excepción."""

    def __init__(self, funcion):
        self.funcion = funcion


def windows_installer_ocupado() -> bool:
    """
    True si hay una instalación MSI en curso (de Windows Update, del actualizador de otro programa…):
    Windows Installer tiene creado su mutex «_MSIExecute». Si winget lanza un MSI entonces, falla con
    0x8A150102 (error 1618 de MSI).
    """
    if not ES_WINDOWS:
        return False
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenMutexW.restype = ctypes.c_void_p
        k.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenMutexW(0x00100000, False, "Global\\_MSIExecute")      # SYNCHRONIZE
        if h:
            k.CloseHandle(h)
            return True
        return ctypes.get_last_error() == 5     # existe, pero sin permiso para abrirlo: también está ocupado
    except Exception:
        return False


# ─── Descarga por adelantado ────────────────────────────────────────────────
# Antes de descargar, «winget upgrade» busca el instalador en su carpeta temporal,
# %TEMP%\WinGet\<Id>.<Versión>\<sha256>: si está y su SHA256 coincide con el del manifiesto, lo usa
# sin volver a bajarlo (y si no coincide, lo borra y descarga). Ahí se deja lo que bajó «winget download».
ADELANTO_PREPARACION = 3        # cuántos paquetes, como mucho, se preparan por delante del que se instala
RE_NOMBRE_INVALIDO = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def carpeta_temporal_winget() -> Path:
    """%TEMP%\\WinGet, con la misma carpeta temporal que usa winget (GetTempPath)."""
    if ES_WINDOWS:
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.kernel32.GetTempPathW(1024, buf):
                return Path(buf.value) / "WinGet"
        except Exception:
            pass
    return Path(tempfile.gettempdir()) / "WinGet"


def guardar_para_winget(archivo: Path, id_: str, version: str) -> dict | None:
    """
    Mueve un instalador bajado con «winget download» a donde «winget upgrade» lo busca.
    {ruta, sha256}, o None si «Id.Versión» no sirve como nombre de carpeta.
    """
    import hashlib
    nombre = f"{id_}.{version}"
    if RE_NOMBRE_INVALIDO.search(nombre) or nombre != nombre.rstrip(". ") or nombre.strip(".") == "":
        return None
    h = hashlib.sha256()
    with open(archivo, "rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    carpeta = carpeta_temporal_winget() / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / h.hexdigest()
    if destino.exists():
        destino.unlink()
    shutil.move(str(archivo), str(destino))
    return {"ruta": str(destino), "sha256": h.hexdigest()}


def borrar_guardado_winget(guardado: dict | None):
    """Lo que se dejó para winget y no llegó a usar (se omitió, falló o se canceló)."""
    if not guardado:
        return
    ruta = Path(guardado["ruta"])
    try:
        ruta.unlink(missing_ok=True)
        ruta.parent.rmdir()             # solo si quedó vacía
    except OSError:
        pass


# ─── Ejecutor de PowerShell ─────────────────────────────────────────────────

class ResultadoProceso:
    def __init__(self, codigo: int, lineas: list[str], datos, arranco: bool, abortado: bool, tiempo: bool):
        self.codigo, self.lineas, self.datos = codigo, lineas, datos
        self.arranco, self.abortado, self.tiempo_agotado = arranco, abortado, tiempo

    @property
    def texto(self) -> str:
        return "\n".join(self.lineas)


class ProcesoExterno(QObject):
    """
    Un programa a la vez (winget o PowerShell), sin trabar la interfaz. Se lanza desde un hilo:
    si un antivirus retiene el arranque (Avast lo hace a veces con programas sin firma), espera
    ese hilo y no la ventana. La salida llega línea a línea por señales, en orden.
    winget dibuja su barra de descarga reescribiendo la misma línea con \r (sin salto de línea):
    cada redibujo sale al momento por «avance», sin esperar a que la línea termine.
    """
    linea = Signal(str)
    avance = Signal(str)                    # texto que se va a sobrescribir (barra de progreso)
    terminado = Signal(object, bool)        # código de salida, si llegó a arrancar
    _linea_hilo = Signal(int, str)          # (corrida, línea) desde el hilo
    _avance_hilo = Signal(int, str)         # (corrida, texto) desde el hilo
    _fin_hilo = Signal(int, object, bool)   # (corrida, código, arrancó) desde el hilo

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lineas: list[str] = []
        self._corrida = 0                       # descarta señales atrasadas de una corrida anterior
        self._popen: subprocess.Popen | None = None
        self._hilo: threading.Thread | None = None
        self._matar_al_arrancar = False
        self._candado = threading.Lock()
        self._linea_hilo.connect(self._recibir_linea)
        self._avance_hilo.connect(self._recibir_avance)
        self._fin_hilo.connect(self._recibir_fin)

    def activo(self) -> bool:
        return self._hilo is not None

    def iniciar(self, programa: str, args: list[str]):
        self._corrida += 1
        self.lineas = []
        self._popen = None
        self._matar_al_arrancar = False
        self._hilo = threading.Thread(target=self._trabajar, args=(self._corrida, programa, list(args)),
                                      daemon=True, name="proceso_externo")
        self._hilo.start()

    def _trabajar(self, corrida: int, programa: str, args: list[str]):
        env = entorno_powershell() if programa == POWERSHELL else None
        try:
            proc = subprocess.Popen(linea_de_comando(programa, args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, creationflags=FLAGS_SIN_VENTANA, env=env)
        except OSError:
            self._fin_hilo.emit(corrida, 0xFFFFFFFF, False)
            return
        with self._candado:                     # matar() mira lo mismo desde la ventana: que no se crucen
            self._popen = proc
            matar = self._matar_al_arrancar
        if matar:                               # se canceló mientras arrancaba
            self._matar_arbol(proc.pid)
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        resto = ""
        while True:
            bloque = proc.stdout.read1(65536)
            if not bloque:
                break
            texto = resto + decoder.decode(bloque)
            # Un \r al final puede ser la mitad de un \r\n: se decide con el siguiente bloque
            corte = len(texto) - 1 if texto.endswith("\r") else len(texto)
            resto = self._repartir(corrida, texto[:corte]) + texto[corte:]
            if resto.strip("\r"):
                # Lo \u00faltimo que se dibuj\u00f3 tras un \r (la barra en curso) se ve ya, aunque siga incompleto
                self._avance_hilo.emit(corrida, resto.rstrip("\r"))
        resto += decoder.decode(b"", final=True)
        resto = RE_FIN_DE_LINEA.split(resto.rstrip("\r"))[-1]
        if resto.strip():
            self._linea_hilo.emit(corrida, resto.lstrip("\ufeff"))
        proc.stdout.close()
        self._fin_hilo.emit(corrida, proc.wait() & 0xFFFFFFFF, True)

    def _repartir(self, corrida: int, texto: str) -> str:
        """
        Emite las l\u00edneas completas (lo que qued\u00f3 en pantalla tras el \u00faltimo \r) y los redibujos
        (lo escrito antes de un \r suelto). Devuelve lo que falta por terminar.
        """
        partes = RE_FIN_DE_LINEA.split(texto)
        for segmento, separador in zip(partes[0::2], partes[1::2]):
            if separador in ("\r\n", "\n"):
                self._linea_hilo.emit(corrida, segmento.lstrip("\ufeff"))
            elif segmento.strip():
                self._avance_hilo.emit(corrida, segmento)
        return partes[-1]

    def _recibir_linea(self, corrida: int, linea: str):
        if corrida == self._corrida:
            self.lineas.append(linea)
            self.linea.emit(linea)

    def _recibir_avance(self, corrida: int, texto: str):
        if corrida == self._corrida:
            self.avance.emit(texto)

    def _recibir_fin(self, corrida: int, codigo, arranco: bool):
        if corrida != self._corrida:
            return
        self._hilo = self._popen = None
        self.terminado.emit(codigo, arranco)

    @staticmethod
    def _matar_arbol(pid: int):
        try:
            subprocess.Popen([TASKKILL, "/PID", str(pid), "/T", "/F"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=FLAGS_SIN_VENTANA)
        except OSError:
            pass

    def matar(self):
        """Termina el proceso y todo lo que lanzó (winget y el instalador)."""
        if self._hilo is None:
            return
        with self._candado:
            p = self._popen
            if p is None:
                self._matar_al_arrancar = True
                return
        self._matar_arbol(p.pid)

        def rematar():
            if p.poll() is None:
                try:
                    p.kill()
                except OSError:
                    pass
        QTimer.singleShot(3000, rematar)

    def esperar(self, ms: int):
        if self._hilo is not None:
            self._hilo.join(ms / 1000)


# ─── Página ─────────────────────────────────────────────────────────────────

MODOS_INSTALACION = [
    ("silencioso", "Silencioso", ["--silent"]),
    ("normal", "Con su ventana", []),
    ("interactivo", "Interactivo", ["--interactive"]),
]

DEFAULT_ACTUALIZAR = {
    "actualizar_origenes": True,
    "incluir_desconocidas": True,
    "incluir_ancladas": True,
    "mostrar_ignorados": False,
    "modo": "silencioso",
    "verificar_antes": True,
    "comprobar_firma": False,
    "omitir_sin_firma": False,
    "reanalizar": True,
    "detener_si_falla": False,
    "sugerir_admin": True,
    "avisar_abiertos": True,
    "finalizar_abiertos": False,
    "preparar_en_paralelo": True,
    "comparar_github": True,
    "tiempo_max": 30,
    "guardar_reporte": True,
    "avisar_sonido": True,
    "ignorados": [],
    "sin_firma_aceptados": [],
    "orden": 0,
}

COL_NOMBRE, COL_ID, COL_INSTALADA, COL_DISPONIBLE, COL_SALTO, COL_ORIGEN, COL_VERIF, COL_ESTADO = range(8)
COLUMNAS_ACTUALIZAR = ["NOMBRE", "ID", "INSTALADA", "DISPONIBLE", "SALTO", "ORIGEN", "VERIFICACIÓN", "ESTADO"]
COLUMNAS_MANUAL = ["NOMBRE", "ID", "INSTALADA", "DISPONIBLE", "ORIGEN", "MOTIVO"]
ORDENES_ACTUALIZAR = [
    ("Nombre (A → Z)", COL_NOMBRE, Qt.SortOrder.AscendingOrder),
    ("Nombre (Z → A)", COL_NOMBRE, Qt.SortOrder.DescendingOrder),
    ("Mayor salto de versión primero", COL_SALTO, Qt.SortOrder.DescendingOrder),
    ("Menor salto de versión primero", COL_SALTO, Qt.SortOrder.AscendingOrder),
    ("Id (A → Z)", COL_ID, Qt.SortOrder.AscendingOrder),
    ("Origen", COL_ORIGEN, Qt.SortOrder.AscendingOrder),
    ("Estado", COL_ESTADO, Qt.SortOrder.AscendingOrder),
]
ROL_CLAVE = Qt.ItemDataRole.UserRole
ROL_ORDEN = Qt.ItemDataRole.UserRole + 1
ICONOS_TIPO = {"ok": "✓", "aviso": "⚠", "error": "✗", "info": "•", "reinicio": "⟳", "sin_firma": "⚠",
               "omitido": "↷", "cancelado": "■", "pendiente": "…"}
ORDEN_ESTADOS = {"error": 0, "aviso": 1, "sin_firma": 1, "reinicio": 2, "cancelado": 3, "omitido": 4,
                 "info": 5, "pendiente": 6, "ok": 7}
ORDEN_SIN_ESTADO = 9        # celda vacía: siempre después de «En cola» (antes empataban y salían intercaladas)


def orden_de_estado(tipo: str | None) -> int:
    return ORDEN_ESTADOS.get(tipo, 8) if tipo else ORDEN_SIN_ESTADO


def color_de(tipo: str | None) -> QColor | None:
    color = {"ok": "ok", "reinicio": "ok", "aviso": "aviso", "sin_firma": "aviso", "error": "error",
             "cancelado": "aviso", "omitido": "suave", "info": "titulo"}.get(tipo or "")
    return QColor(COLOR_LOG[color]) if color else None


class PestanasAjustadas(QTabWidget):
    """QTabWidget que mide solo la pestaña visible: no deja un hueco del alto de la más grande."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.currentChanged.connect(lambda *_: self.updateGeometry())

    def _medida(self, base: QSize, pagina: QSize) -> QSize:
        return QSize(base.width(), self.tabBar().sizeHint().height() + pagina.height())

    def sizeHint(self) -> QSize:
        w = self.currentWidget()
        return self._medida(super().sizeHint(), w.sizeHint()) if w is not None else super().sizeHint()

    def minimumSizeHint(self) -> QSize:
        w = self.currentWidget()
        if w is None:
            return super().minimumSizeHint()
        return self._medida(super().minimumSizeHint(), w.minimumSizeHint().expandedTo(w.minimumSize()))


class ItemOrden(QTableWidgetItem):
    """Celda que ordena por su clave (ROL_ORDEN) en vez de por el texto; si empatan, por el nombre de la fila."""

    def __lt__(self, otro):
        a, b = self.data(ROL_ORDEN), otro.data(ROL_ORDEN)
        if a is not None and b is not None:
            try:
                if a != b:
                    return a < b
                return self._nombre_de_fila(self) < self._nombre_de_fila(otro)
            except TypeError:
                pass
        return self.text().lower() < otro.text().lower()

    @staticmethod
    def _nombre_de_fila(it: QTableWidgetItem) -> str:
        t = it.tableWidget()
        primera = t.item(it.row(), 0) if t is not None else None
        return primera.text().lower() if primera is not None else ""


def tabla_paquetes(columnas: list[str], estirar: int) -> QTableWidget:
    t = QTableWidget(0, len(columnas))
    t.setHorizontalHeaderLabels(columnas)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(36)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    t.setShowGrid(False)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setWordWrap(False)
    t.setTextElideMode(Qt.TextElideMode.ElideRight)
    cab = t.horizontalHeader()
    for i in range(len(columnas)):
        cab.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
    cab.setSectionResizeMode(estirar, QHeaderView.ResizeMode.Stretch)
    cab.setSortIndicatorShown(True)
    cab.setSectionsClickable(True)
    return t


def fuente_mono() -> QFont:
    f = QFont(elegir_fuente(FUENTES_MONO))
    f.setPixelSize(TXT_LABEL_MD)
    return f


def version_visible(v: str | None) -> str:
    return "desconocida" if not v or v == "Unknown" else v


class DialogoTexto(QDialog):
    """
    Ventana con un texto largo (licencia, salida de winget) y botones de copiar/guardar.
    datos: filas (ETIQUETA, valor[, clase]) que se muestran arriba como ficha.
    ajustar_ancho: la ventana toma el ancho justo del texto (hasta 100 columnas).
    copiables: botones (texto, valor) que copian ese valor, junto a «Copiar».
    """

    def __init__(self, parent, titulo: str, subtitulo: str = "", texto: str = "",
                 nombre_archivo: str | None = None, datos: list | None = None,
                 titulo_texto: str | None = None, ajustar_ancho: bool = False,
                 copiables: list[tuple[str, str]] | None = None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self._texto, self._nombre = texto, nombre_archivo
        v = QVBoxLayout(self)
        v.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        v.setSpacing(SPACING_MD)
        cab = QVBoxLayout()
        cab.setSpacing(SPACING_XS)
        t = QLabel(titulo)
        t.setProperty("class", "titulo-pagina")
        cab.addWidget(t)
        if subtitulo:
            s = etiqueta(subtitulo, "suave")
            s.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            cab.addWidget(s)
        v.addLayout(cab)
        if datos:
            ficha = QFrame()
            ficha.setProperty("class", "dato-reporte")
            g = grid_opciones()
            g.setContentsMargins(SPACING_MD, SPACING_SM + SPACING_XS, SPACING_MD, SPACING_SM + SPACING_XS)
            ficha.setLayout(g)
            for i, (nombre, valor, *clase) in enumerate(datos):
                g.addWidget(etiqueta(nombre), i, 0, Qt.AlignmentFlag.AlignTop)
                lbl = QLabel(valor)
                lbl.setWordWrap(True)
                lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                if clase and clase[0]:
                    lbl.setProperty("class", clase[0])
                g.addWidget(lbl, i, 1)
            v.addWidget(ficha)
        if titulo_texto:
            v.addWidget(etiqueta(titulo_texto))
        caja = QPlainTextEdit()
        caja.setObjectName("consola")
        caja.setReadOnly(True)
        caja.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        caja.setPlainText(texto)
        v.addWidget(caja, 1)
        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        for i, (nombre, valor) in enumerate(copiables or []):
            b = boton(nombre, "primario" if i == 0 else None, valor)
            b.clicked.connect(lambda _=False, b=b, n=nombre, v=valor: self._copiar(b, n, v))
            fila.addWidget(b)
        nombre_copiar = "Copiar todo" if copiables else "Copiar"
        b = boton(nombre_copiar)
        b.clicked.connect(lambda _=False, b=b, n=nombre_copiar: self._copiar(b, n, self._texto))
        fila.addWidget(b)
        if nombre_archivo:
            b = boton("Guardar como…")
            b.clicked.connect(self._guardar)
            fila.addWidget(b)
        fila.addStretch(1)
        b = boton("Cerrar", "primario")
        b.clicked.connect(self.accept)
        fila.addWidget(b)
        v.addLayout(fila)
        self._dimensionar(texto, ajustar_ancho, con_ficha=bool(datos))

    def _dimensionar(self, texto: str, ajustar_ancho: bool, con_ficha: bool):
        padre = self.parentWidget()
        pantalla = ((padre.screen() if padre is not None else None) or QApplication.primaryScreen()).availableGeometry()
        ancho, alto = 920, (720 if con_ficha else 640)
        if ajustar_ancho:
            # Ancho del renglón más largo (la licencia GPL tiene ~78 columnas) + márgenes y barra
            columnas = max((len(x.expandtabs(8)) for x in texto.splitlines()), default=60)
            columnas = min(max(columnas, 60), 100)
            ancho = (QFontMetrics(fuente_mono()).horizontalAdvance("0" * columnas)
                     + 2 * SPACING_LG + 2 * SPACING_SM + 44)
            alto = int(pantalla.height() * 0.85)
        self.resize(min(ancho, int(pantalla.width() * 0.95)), min(alto, int(pantalla.height() * 0.9)))

    @staticmethod
    def _copiar(b: QPushButton, nombre: str, valor: str):
        """Copia y lo confirma en el propio botón un momento."""
        QApplication.clipboard().setText(valor)
        b.setText("✓ Copiado")
        QTimer.singleShot(1500, lambda: b.setText(nombre))

    def _guardar(self):
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar", str(CARPETA_REGISTROS / self._nombre),
                                              "Texto (*.txt);;Todos (*)")
        if ruta:
            try:
                with open(ruta, "w", encoding="utf-8", newline="\r\n") as fh:
                    fh.write(normalizar_saltos(self._texto))
            except OSError as e:
                QMessageBox.warning(self, APP_NOMBRE, f"No se pudo guardar: {e}")


# Resultados que se pueden volver a intentar desde el reporte
TIPOS_REINTENTABLES = ("error", "cancelado", "omitido")
# Fallos que se arreglan cerrando el programa
CODIGOS_PROGRAMA_ABIERTO = (0x8A150101, 0x8A150103, 0x8A150111)


class DialogoProgramaAbierto(QDialog):
    """
    «Este programa está en uso»: quién lo usa y qué hacer antes de instalarlo. Antes era un QMessageBox:
    sus cuatro botones largos salían cortados y, si solo lo usaban sus servicios, no ofrecía finalizarlos.
    respuesta: revisar | finalizar | seguir | omitir.
    """

    def __init__(self, parent, nombre: str, carpeta: str, finalizables: list, intocables: list, es_admin: bool):
        super().__init__(parent)
        self.respuesta = "omitir"           # cerrar la ventana es saltar este programa
        self.setWindowTitle(APP_NOMBRE)
        v = QVBoxLayout(self)
        v.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        v.setSpacing(SPACING_SM)
        t = QLabel(f"«{nombre}» está en uso")
        t.setProperty("class", "titulo-pagina")
        t.setWordWrap(True)
        v.addWidget(t)
        v.addWidget(etiqueta("Si sigue abierto, el instalador puede fallar («otra aplicación lo está usando») o "
                             "dejar la actualización a medias.", "suave"))

        def renglones(procesos: list, notas: dict | None = None) -> str:
            return "\n".join(f"•  {n}" + (f" ({c} procesos)" if c > 1 else "") + (f" — usa {a}" if a else "")
                             + (f" — {notas[n]}" if notas and notas.get(n) else "")
                             for n, c, a in agrupar_procesos(procesos)[:8])
        programas = [x for x in finalizables if x.get("Sesion") != 0]
        servicios = [x for x in finalizables if x.get("Sesion") == 0]
        motivos = {(x.get("Descripcion") or x.get("Nombre") or "?").strip(): motivo_intocable(x) for x in intocables}
        for titulo, procesos, notas in (("PROGRAMAS ABIERTOS", programas, None), ("SUS SERVICIOS", servicios, None),
                                        ("NO SE TOCAN", intocables, motivos)):
            if procesos:
                v.addSpacing(SPACING_XS)
                v.addWidget(etiqueta(titulo))
                lista = QLabel(renglones(procesos, notas))
                lista.setWordWrap(True)
                lista.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                v.addWidget(lista)

        v.addSpacing(SPACING_XS)
        if finalizables:
            que = ([] if not programas else ["a los programas se les pide cerrarse y, si siguen abiertos a los 10 s, "
                                             "se finalizan (pierdes lo que no hayas guardado en ellos)"]) \
                + ([] if not servicios else ["los servicios se detienen y, al terminar la instalación, se vuelven a "
                                             "iniciar"])
            v.addWidget(etiqueta("«Finalizarlos y seguir»: " + "; ".join(que) + ".", "suave"))
        else:
            v.addWidget(etiqueta("Ninguno se puede finalizar desde aquí. El instalador suele reemplazar esos archivos "
                                 "o pedir que reinicies: «Actualizar de todos modos» lo intenta.", "suave"))
        nota = f"Carpeta revisada: {carpeta}"
        if not es_admin:
            nota += ("\nSin permisos de administrador no se ven ni se pueden finalizar los programas y servicios que "
                     "corren como administrador.")
        v.addWidget(etiqueta(nota, "suave"))

        v.addSpacing(SPACING_SM)
        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        botones = [("Saltar este programa", "fantasma", "omitir"), (None, None, None),
                   ("Actualizar de todos modos", None, "seguir"),
                   ("Ya los cerré: revisar otra vez", None, "revisar")]
        if finalizables:
            botones.append(("Finalizarlos y seguir", "peligro", "finalizar"))
        for texto, clase, respuesta in botones:
            if texto is None:
                fila.addStretch(1)
                continue
            b = boton(texto, clase)
            b.clicked.connect(lambda _=False, r=respuesta: self._responder(r))
            if respuesta == "revisar":
                b.setDefault(True)
            elif respuesta == "omitir":
                self.btn_omitir = b
            fila.addWidget(b)
        v.addLayout(fila)

    def _responder(self, respuesta: str):
        self.respuesta = respuesta
        self.accept()


def contestar_solo(dialogo: QDialog, b: QPushButton, al_vencer=None, segundos: int = SEGUNDOS_APAGADO):
    """
    Con «Apagar al terminar» puede no haber nadie: si no contestas a tiempo, se pulsa ese botón (el que no
    arriesga nada), que muestra los segundos que quedan. Cuenta de uno en uno, no por la hora: si la PC se
    suspende a la mitad, al despertar sigue donde iba.
    """
    texto, faltan = b.text(), segundos
    reloj = QTimer(dialogo)

    def pasar():
        nonlocal faltan
        faltan -= 1
        b.setText(f"{texto} ({faltan})")
        if faltan <= 0:
            reloj.stop()
            if al_vencer is not None:
                al_vencer()
            b.click()
    b.setText(f"{texto} ({faltan})")
    reloj.timeout.connect(pasar)
    dialogo.finished.connect(reloj.stop)
    reloj.start(1000)


class DialogoApagar(QDialog):
    """
    Cuenta regresiva antes de apagar el equipo. Solo se acepta al llegar a cero o con «Apagar ya»; Esc, Intro,
    la X y «Cancelar» lo dejan encendido.
    """

    def __init__(self, parent, resumen: str, avisar=None, segundos: int = SEGUNDOS_APAGADO):
        super().__init__(parent)
        self.setWindowTitle(APP_NOMBRE)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.faltan, self._avisar = segundos, avisar
        v = QVBoxLayout(self)
        v.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        v.setSpacing(SPACING_MD)
        self.titulo = QLabel()
        self.titulo.setProperty("class", "titulo-pagina")
        v.addWidget(self.titulo)
        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.setRange(0, segundos)
        v.addWidget(self.barra)
        v.addWidget(etiqueta(f"Terminaron las actualizaciones: {resumen}."))
        v.addWidget(etiqueta("Guarda lo que tengas abierto. Si algún programa tiene cambios sin guardar, Windows no lo "
                             "cierra a la fuerza: te lo muestra y espera.", "suave"))
        v.addSpacing(SPACING_XS)
        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        self.btn_ya = boton("Apagar ya", "peligro")
        self.btn_ya.setAutoDefault(False)
        self.btn_ya.clicked.connect(self.accept)
        self.btn_no = boton("Cancelar apagado", "primario")
        self.btn_no.setDefault(True)
        self.btn_no.clicked.connect(self.reject)
        fila.addWidget(self.btn_ya)
        fila.addStretch(1)
        fila.addWidget(self.btn_no)
        v.addLayout(fila)
        self.setMinimumWidth(460)
        self._pintar()
        self.btn_no.setFocus()
        self.reloj = QTimer(self)           # cuenta de uno en uno: ver contestar_solo
        self.reloj.timeout.connect(self._pasar)
        self.finished.connect(self.reloj.stop)
        self.reloj.start(1000)

    def _pintar(self):
        self.titulo.setText(f"El equipo se apaga en {self.faltan} s")
        self.barra.setValue(self.faltan)

    def _pasar(self):
        self.faltan -= 1
        self._pintar()
        if self.faltan <= 0:
            self.reloj.stop()
            self.accept()
        elif self.faltan == 10 and self._avisar is not None:
            self._avisar()


class DialogoReporte(QDialog):
    """Reporte al terminar de actualizar: cifras de lo que salió bien o mal y el detalle de cada programa."""

    CIFRAS = [("ok", "Actualizados"), ("reinicio", "Piden reiniciar"), ("aviso", "Con avisos"),
              ("error", "Fallaron"), ("omitido", "Omitidos"), ("cancelado", "Cancelados")]

    def __init__(self, pagina, reporte: dict):
        super().__init__(pagina)
        self.pagina, self.reporte = pagina, reporte
        self.setWindowTitle(f"Reporte de actualizaciones · {APP_NOMBRE}")
        filas = [reporte["filas"][c] for c in reporte["orden"]]
        cuenta = defaultdict(int)
        for f in filas:
            cuenta[f["tipo"]] += 1

        v = QVBoxLayout(self)
        v.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        v.setSpacing(SPACING_MD)

        # ─── Cabecera ───
        cab = QHBoxLayout()
        cab.setSpacing(SPACING_MD)
        textos = QVBoxLayout()
        textos.setSpacing(SPACING_XS)
        t = QLabel("Reporte de actualizaciones")
        t.setProperty("class", "titulo-pagina")
        textos.addWidget(t)
        textos.addWidget(etiqueta(self._cuando(), "suave"))
        cab.addLayout(textos, 1)
        if cuenta["error"]:
            texto, clase = f"✗ {cuenta['error']} con fallo", "chip-error"
        elif cuenta["cancelado"] or cuenta["omitido"] or cuenta["aviso"]:
            texto, clase = "⚠ Revisa los avisos", "chip-aviso"
        else:
            texto, clase = "✓ Todo salió bien", "chip-ok"
        chip = QLabel(texto)
        chip.setProperty("class", clase)
        cab.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addLayout(cab)

        # ─── Cifras ───
        cifras = QHBoxLayout()
        cifras.setSpacing(SPACING_SM)
        cifras.addWidget(self._cifra(len(filas), "Programas", None), 1)
        for tipo, nombre in self.CIFRAS:
            if cuenta[tipo]:
                cifras.addWidget(self._cifra(cuenta[tipo], nombre, tipo), 1)
        v.addLayout(cifras)

        # ─── Detalle por programa ───
        columnas = ["", "PROGRAMA", "ANTES", "DESPUÉS", "SEGURIDAD", "RESULTADO"]
        tabla = tabla_paquetes(columnas, len(columnas) - 1)
        tabla.verticalHeader().setDefaultSectionSize(36)
        tabla.horizontalHeader().setSortIndicatorShown(False)
        tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        for col, ancho in ((0, 40), (1, 220), (2, 110), (3, 110), (4, 170)):
            tabla.setColumnWidth(col, ancho)
        for f in filas:
            self._agregar_fila(tabla, f)
        tabla.setWordWrap(True)
        self.tabla = tabla
        PaginaActualizar._ajustar_alto(tabla, min_filas=1, max_filas=10)
        v.addWidget(tabla)

        pistas = []
        if any(f.get("codigo") in CODIGOS_PROGRAMA_ABIERTO for f in filas):
            pistas.append("Algunos fallaron porque el programa estaba abierto: ciérralo y pulsa «Reintentar».")
        if any(f.get("ubicacion") for f in filas):
            pistas.append("A los que pedían la carpeta de instalación se les pasó la que ya tenían (--location).")
        if cuenta["reinicio"]:
            pistas.append("Reinicia el equipo para terminar las actualizaciones marcadas con ⟳.")
        if pistas:
            caja = QVBoxLayout()
            caja.setSpacing(SPACING_XS)
            for texto in pistas:
                caja.addWidget(etiqueta("• " + texto, "suave"))
            v.addLayout(caja)
        v.addStretch(1)

        # ─── Pie ───
        if reporte.get("archivo"):
            fila = QHBoxLayout()
            fila.setSpacing(SPACING_SM)
            lbl = QLabel(f"Guardado en registros\\{Path(reporte['archivo']).name}")
            lbl.setProperty("class", "suave")
            lbl.setToolTip(reporte["archivo"])
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            fila.addWidget(lbl, 1)
            b = boton("Abrir carpeta", "fantasma")
            b.clicked.connect(lambda: abrir_en_sistema(Path(reporte["archivo"]).parent))
            fila.addWidget(b)
            v.addLayout(fila)
        botones = QHBoxLayout()
        botones.setSpacing(SPACING_SM)
        b = boton("Copiar texto", tooltip="El mismo reporte en texto, para pegarlo donde quieras")
        b.clicked.connect(lambda: QApplication.clipboard().setText(pagina._texto_reporte(reporte)))
        botones.addWidget(b)
        b = boton("Guardar como…")
        b.clicked.connect(self._guardar)
        botones.addWidget(b)
        botones.addStretch(1)
        self._pendientes = self._ids_pendientes()
        if self._pendientes:
            b = boton(f"Reintentar ({len(self._pendientes)})",
                      tooltip="Vuelve a intentar los que fallaron, se cancelaron o se omitieron "
                              "(pide confirmación antes)")
            b.clicked.connect(self._reintentar)
            botones.addWidget(b)
        b = boton("Cerrar", "primario")
        b.clicked.connect(self.accept)
        botones.addWidget(b)
        v.addLayout(botones)

        area = (pagina.screen() or QApplication.primaryScreen()).availableGeometry()
        self.resize(min(1060, int(area.width() * 0.95)), min(self.sizeHint().height() + 20, int(area.height() * 0.9)))

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._primer_ajuste)

    def _primer_ajuste(self):
        """Ya con el ancho real: filas a su medida y la ventana del alto justo."""
        self._ajustar_filas()
        area = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        self.resize(self.width(), min(self.sizeHint().height(), int(area.height() * 0.9)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.isVisible():
            self._ajustar_filas()

    def _ajustar_filas(self):
        """Filas del alto justo de su texto (el resultado puede ocupar dos líneas)."""
        t = self.tabla
        t.resizeRowsToContents()
        alto = t.horizontalHeader().sizeHint().height() + 2 * t.frameWidth() + 4
        for r in range(t.rowCount()):
            t.setRowHeight(r, max(t.rowHeight(r) + SPACING_SM, 36))
            if r < 10:
                alto += t.rowHeight(r)
        t.setFixedHeight(alto)

    def _cuando(self) -> str:
        r = self.reporte
        try:
            inicio = time.mktime(time.strptime(r["inicio"], "%Y-%m-%d %H:%M:%S"))
            fin = time.mktime(time.strptime(r.get("fin") or r["inicio"], "%Y-%m-%d %H:%M:%S"))
        except (KeyError, ValueError):
            return r.get("inicio", "")
        return (f"{time.strftime('%d/%m/%Y', time.localtime(inicio))} · de "
                f"{time.strftime('%H:%M', time.localtime(inicio))} a {time.strftime('%H:%M', time.localtime(fin))}"
                f" ({formatear_duracion(fin - inicio)})")

    @staticmethod
    def _cifra(numero: int, nombre: str, tipo: str | None) -> QFrame:
        marco = QFrame()
        marco.setProperty("class", "dato-reporte")
        lay = QVBoxLayout(marco)
        lay.setContentsMargins(SPACING_MD, SPACING_SM + SPACING_XS, SPACING_MD, SPACING_SM + SPACING_XS)
        lay.setSpacing(0)
        n = QLabel(str(numero))
        n.setProperty("class", "numero-reporte")
        color = color_de(tipo)
        if color is not None:
            n.setStyleSheet(f"color: {color.name()};")
        lay.addWidget(n)
        texto = etiqueta(nombre.upper())
        texto.setWordWrap(False)
        lay.addWidget(texto)
        return marco

    @staticmethod
    def _agregar_fila(tabla: QTableWidget, f: dict):
        r = tabla.rowCount()
        tabla.insertRow(r)
        color = color_de(f["tipo"])

        def celda(col: int, texto: str, color_texto: QColor | None = None, tip: str | None = None,
                  negrita: bool = False) -> QTableWidgetItem:
            it = QTableWidgetItem(texto)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if color_texto is not None:
                it.setForeground(color_texto)
            if negrita:
                fuente = it.font()
                fuente.setBold(True)
                it.setFont(fuente)
            it.setToolTip(tip or texto)
            tabla.setItem(r, col, it)
            return it

        icono = celda(0, ICONOS_TIPO.get(f["tipo"], "•"), color, negrita=True)
        icono.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        celda(1, f["nombre"], None, f"{f['nombre']}\n{f['id']} · origen {f['origen']}")
        antes = version_visible(f["antes"])
        despues = f["despues"] or "—"
        cambio = despues not in ("—", f["antes"], "(sin comprobar)", "ya no aparece", "desconocida")
        celda(2, antes)
        celda(3, version_visible(despues) if despues != "—" else despues,
              color_de("ok") if cambio else color_de("omitido"))
        if f.get("hash"):
            celda(4, "✓ SHA256 comprobado", color_de("ok"),
                  "winget comprobó el SHA256 del instalador antes de ejecutarlo")
        elif f.get("verificacion"):
            celda(4, "Manifiesto revisado", color_de("omitido"), f["verificacion"])
        else:
            celda(4, "—", color_de("omitido"))
        detalle = [f["texto"]]
        if f.get("verificacion"):
            detalle.append(f"Verificación: {f['verificacion']}")
        if f.get("ubicacion"):
            detalle.append(f"Carpeta de instalación: {f['ubicacion']}")
        if f.get("codigo"):
            detalle.append(f"Código de winget: {codigo_hex(f['codigo'])}")
        celda(5, f["texto"], color, "\n".join(detalle))

    def _ids_pendientes(self) -> list[str]:
        en_lista = {p["id"].lower() for p in self.pagina._paquetes.values() if p["grupo"] == "lote"}
        filas = [self.reporte["filas"][c] for c in self.reporte["orden"]]
        return [f["id"] for f in filas if f["tipo"] in TIPOS_REINTENTABLES and f["id"].lower() in en_lista]

    def _reintentar(self):
        ids = list(self._pendientes)
        self.accept()
        QTimer.singleShot(0, lambda: self.pagina.reintentar(ids))

    def _guardar(self):
        nombre = (Path(self.reporte["archivo"]).name if self.reporte.get("archivo")
                  else time.strftime("actualizaciones_%Y-%m-%d.txt"))
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar", str(CARPETA_REGISTROS / nombre),
                                              "Texto (*.txt);;Todos (*)")
        if ruta:
            try:
                Path(ruta).write_text(self.pagina._texto_reporte(self.reporte), encoding="utf-8")
            except OSError as e:
                QMessageBox.warning(self, APP_NOMBRE, f"No se pudo guardar: {e}")


def comprobar_fila_reporte(f: dict, actual: dict | None):
    """
    Una fila del reporte frente al análisis de después: qué versión quedó instalada de verdad.
    actual: el paquete tal como sale ahora en «winget upgrade» (None si ya no tiene actualización).
    """
    if actual is None:
        if f["tipo"] in ("ok", "reinicio"):
            f["despues"] = f["objetivo"]
            if f["tipo"] == "ok":
                f["texto"] = "Actualizado y comprobado: ya no tiene actualización pendiente."
        else:
            f["despues"] = "ya no aparece"
        return
    f["despues"] = "desconocida" if actual["desconocida"] else actual["instalada"]
    if f["tipo"] != "ok":
        return
    if actual["instalada"] == f["antes"]:
        f["tipo"] = "aviso"
        f["texto"] = ("winget terminó bien, pero sigue apareciendo con la misma versión"
                      + (" (winget no sabe leer su versión)." if actual["desconocida"] else
                         ": revisa después de reiniciar; si sigue igual, el instalador del fabricante no "
                         "la actualiza en silencio (actualízalo desde el programa o su web)."))
    elif actual["disponible"] == f["objetivo"]:
        # Pasa si el programa estaba abierto: el instalador deja la nueva preparada (le pasó a VS Code)
        f["tipo"] = "aviso"
        f["texto"] = (f"Quedó a medias: ahora tiene {actual['instalada']}, pero {f['objetivo']} sigue "
                      "pendiente. Suele pasar si el programa estaba abierto: termina al cerrarlo (o al "
                      "reiniciar el equipo).")
    else:
        f["texto"] = (f"Actualizado a {actual['instalada']}; mientras tanto salió otra más nueva "
                      f"({actual['disponible']}).")


class CarrilFondo(QObject):
    """
    Un segundo flujo que corre a la par del principal, con su propio proceso: Actualizaciones lo usa
    para ir verificando y descargando los siguientes paquetes mientras se instala otro. Entiende los
    mismos pasos (winget o PowerShell, Pausa, EnHilo), pero no escribe la salida de los programas:
    solo pasa el avance de las descargas a al_avance.
    """
    _resultado_hilo = Signal(int, object)      # (turno, resultado) de un paso EnHilo

    def __init__(self, parent=None):
        super().__init__(parent)
        self._flujo = None
        self._turno = 0
        self._datos = None
        self._tiempo_agotado = False
        self.abortado = False
        self.al_avance = None                       # función(texto de la barra de winget)
        self._al_terminar = None
        self._proceso = ProcesoExterno(self)
        self._proceso.linea.connect(self._linea)
        self._proceso.avance.connect(self._avance)
        self._proceso.terminado.connect(self._terminado)
        self._resultado_hilo.connect(self._recibir_hilo)
        self._limite = QTimer(self)
        self._limite.setSingleShot(True)
        self._limite.timeout.connect(self._limite_superado)

    def activo(self) -> bool:
        return self._flujo is not None

    def iniciar(self, generador, al_terminar=None):
        self.detener()
        self._flujo, self._al_terminar = generador, al_terminar
        self.abortado = False
        turno = self._turno
        QTimer.singleShot(0, lambda: turno == self._turno and self._avanzar(None))

    def _avanzar(self, valor):
        if self._flujo is None:
            return
        try:
            paso = self._flujo.send(valor)
        except StopIteration:
            self._fin()
            return
        except Exception:
            import traceback
            escribir_fallo(f"[Error en Actualizaciones, segundo plano]\n{traceback.format_exc()}")
            self._fin()
            return
        self._turno += 1
        turno = self._turno
        if isinstance(paso, Pausa):
            QTimer.singleShot(int(paso.segundos * 1000), lambda: turno == self._turno and self._avanzar(None))
            return
        if isinstance(paso, EnHilo):
            def trabajar(funcion=paso.funcion):
                try:
                    resultado = funcion()
                except Exception as e:
                    resultado = e
                self._resultado_hilo.emit(turno, resultado)
            threading.Thread(target=trabajar, daemon=True, name="carril_fondo").start()
            return
        programa, args, _, limite = paso
        self._datos, self._tiempo_agotado = None, False
        if limite:
            self._limite.start(int(limite * 1000))
        self._proceso.iniciar(programa, args)

    def _recibir_hilo(self, turno: int, resultado):
        if turno == self._turno:
            QTimer.singleShot(0, lambda: turno == self._turno and self._avanzar(resultado))

    def _linea(self, linea: str):
        if linea.startswith(MARCA_JSON):
            try:
                self._datos = json.loads(linea[len(MARCA_JSON):])
            except ValueError:
                pass

    def _avance(self, texto: str):
        visible = texto.split("\r")[-1]
        if self.al_avance is not None and ("█" in visible or "▒" in visible):
            self.al_avance(visible)

    def _terminado(self, codigo: int, arranco: bool):
        self._limite.stop()
        if self._flujo is None:
            return
        codigo = 0xFFFFFFFF if not arranco else codigo & 0xFFFFFFFF
        resultado = ResultadoProceso(codigo, list(self._proceso.lineas), self._datos, arranco, self.abortado,
                                     self._tiempo_agotado)
        turno = self._turno
        QTimer.singleShot(0, lambda: turno == self._turno and self._avanzar(resultado))

    def _limite_superado(self):
        self._tiempo_agotado = True
        self._proceso.matar()

    def _fin(self):
        self._flujo = None
        accion, self._al_terminar = self._al_terminar, None
        if accion is not None:
            accion()

    def detener(self):
        """Corta ya: mata el programa en curso y cierra el flujo (sus «finally» limpian lo temporal)."""
        if self._flujo is None:
            return
        self.abortado = True
        self._turno += 1                    # lo que llegue tarde ya no despierta a nadie
        self._limite.stop()
        self._proceso.matar()
        flujo, self._flujo = self._flujo, None
        try:
            flujo.close()
        except Exception:
            pass
        accion, self._al_terminar = self._al_terminar, None
        if accion is not None:
            accion()

    def esperar(self, ms: int = 3000):
        self._proceso.esperar(ms)


class FilaOpcion(QWidget):
    """Un renglón de la ventana de opciones: qué hace, explicado en una línea, y su control a la derecha."""

    def __init__(self, titulo: str, ayuda: str, control: QWidget, detalle: str = "", depende: bool = False):
        super().__init__()
        self.control = control
        h = QHBoxLayout(self)
        h.setContentsMargins(SPACING_LG if depende else 0, SPACING_SM + SPACING_XS, 0, SPACING_SM + SPACING_XS)
        h.setSpacing(SPACING_LG)
        self.textos = QWidget()
        v = QVBoxLayout(self.textos)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        v.addWidget(etiqueta(titulo, "opcion"))
        v.addWidget(etiqueta(ayuda, "opcion-ayuda"))
        h.addWidget(self.textos, 1)
        h.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setToolTip(ayuda_larga(detalle or ayuda))
        control.setAccessibleName(titulo)
        control.setAccessibleDescription(detalle or ayuda)
        if isinstance(control, QCheckBox):
            control.setProperty("class", "interruptor")
            control.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        control.installEventFilter(self)

    def eventFilter(self, objeto, e):
        if e.type() == QEvent.Type.EnabledChange and objeto is self.control:
            self.textos.setEnabled(objeto.isEnabled())
        return False

    def mouseReleaseEvent(self, e):
        """Todo el renglón enciende y apaga su interruptor, no solo el dibujo."""
        if isinstance(self.control, QCheckBox) and self.control.isEnabled() and self.rect().contains(e.position().toPoint()):
            self.control.toggle()


ARCHIVO_REPORTE_PENDIENTE = CARPETA_DATOS / "reporte_pendiente.json"


class PaginaActualizar(QWidget):
    """
    Busca actualizaciones con winget, las muestra en una tabla (seleccionar, ordenar, filtrar),
    verifica cada paquete y lo actualiza uno por uno, con reporte final.
    """
    pendientes_cambiaron = Signal(int)             # cuántas faltan: el número del menú lateral
    _resultado_hilo = Signal(int, object)      # (turno, resultado) de un paso EnHilo

    def __init__(self, ventana):
        super().__init__()
        self.setObjectName("pagina")
        self.ventana = ventana
        self.config: Config = ventana.config
        self.sec = self.config.seccion("actualizar")
        for clave, valor in DEFAULT_ACTUALIZAR.items():
            self.sec.setdefault(clave, copy.deepcopy(valor))
        self.sin_dialogos = False        # la autoprueba no puede esperar clics
        self.salio_bien = True
        self.es_admin = es_administrador()
        # Lo que estaba marcado en la copia que se reabrió como administrador (solo vale para esa copia)
        apagar = self.sec.pop("apagar_al_reabrir", False)
        reabierta = self.sec.pop("seleccion_al_reabrir", None)
        self._seleccion_reabierta = ({str(i).lower() for i in reabierta}
                                     if ARG_REABIERTO in sys.argv and isinstance(reabierta, list) else None)

        self._seguridad: dict | None = None
        self._paquetes: dict[str, dict] = {}      # clave → paquete
        self._seleccion: set[str] = set()
        self._analizado = False
        self._origenes_actualizados = ""
        self._reporte: dict | None = None
        self.apagando = False               # ya acabó y falta apagar: que la PC no se duerma antes
        self._resumen_apagado = ""
        self._reloj_apagar = QTimer(self)
        self._reloj_apagar.setSingleShot(True)
        self._reloj_apagar.timeout.connect(self._apagar_si_libre)
        self._flujo = None
        self._al_terminar = None
        self._modo_flujo = ""
        self._abortado = self._detener = self._tiempo_agotado = False
        self._mostrar_salida = False
        self._datos_ps = None
        self._programa = ""
        self._en_curso: dict | None = None
        self._ordenando = False

        self._turno = 0
        self._resultado_hilo.connect(self._recibir_hilo)
        self._proceso = ProcesoExterno(self)
        self._proceso.linea.connect(self._linea_proceso)
        self._proceso.avance.connect(self._avance_proceso)
        self._proceso.terminado.connect(self._proceso_terminado)
        # Segundo plano: prepara (verifica y descarga) los siguientes mientras se instala uno
        self._carril = CarrilFondo(self)
        self._carril.al_avance = self._avance_fondo
        self._preparados: dict[str, dict] = {}      # clave → {"verifico": bool, "ok": bool}
        self._servicios_detenidos: list[str] = []   # para instalar; se vuelven a iniciar al acabar el paquete
        self._fondo_en: str | None = None           # el que se está preparando ahora
        self._indice_instalando = -1                # su posición en el lote
        self._siguiendo_fondo = False               # la barra muestra la preparación (se espera a que acabe)
        self._pct_fondo = -1
        self._hubo_descarga = False                 # winget descargó en este paso (no reutilizó nada)
        # Fase del paso en curso (qué hace winget ahora), para la barra y el texto de estado
        self._prefijo = ""                  # «[2/5] Firefox»
        self._fase: str | None = None       # None = el estado lo puso otro texto
        self._texto_fase = ""
        self._inicio_fase = 0.0
        self._paso_instala = False          # el paso actual instala (o solo descarga para revisar la firma)
        self._sitio_descarga = ""
        self._descarga: dict | None = None  # para la velocidad y el tiempo restante
        self._reloj_fase = QTimer(self)     # el tiempo transcurrido avanza aunque winget no diga nada
        self._reloj_fase.setInterval(1000)
        self._reloj_fase.timeout.connect(self._refrescar_fase)
        self._limite = QTimer(self)
        self._limite.setSingleShot(True)
        self._limite.timeout.connect(self._limite_superado)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        # Toda la pestaña se desplaza hacia abajo; la barra de acciones queda fija abajo
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido = QWidget()
        contenido.setObjectName("contenidoScroll")
        self.scroll.setWidget(contenido)
        raiz.addWidget(self.scroll, 1)
        cuerpo = QVBoxLayout(contenido)
        cuerpo.setContentsMargins(SPACING_LG, SPACING_MD, SPACING_LG, SPACING_LG)
        cuerpo.setSpacing(SPACING_LG)

        # ─── Cabecera ───
        self.cab = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.cab.setSpacing(SPACING_SM + SPACING_XS)
        textos = QVBoxLayout()
        textos.setSpacing(SPACING_XS)
        t = QLabel("Actualizaciones (winget)")
        t.setProperty("class", "titulo-pagina")
        self.fila_titulo = QHBoxLayout()
        self.fila_titulo.setSpacing(SPACING_SM)
        self.fila_titulo.addWidget(t)
        self.fila_titulo.addSpacing(SPACING_SM)
        textos.addLayout(self.fila_titulo)
        textos.addWidget(etiqueta("Busca actualizaciones con winget, comprueba que cada instalador sea el original "
                                  "y actualiza solo los programas que elijas.", "suave"))
        self.cab.addLayout(textos, 1)
        self.chip_admin = QLabel()
        self.fila_titulo.addWidget(self.chip_admin, 0, Qt.AlignmentFlag.AlignVCenter)
        self.chip_seguridad = QLabel("Seguridad: sin revisar")
        self.chip_seguridad.setProperty("class", "chip-info")
        self.fila_titulo.addWidget(self.chip_seguridad, 0, Qt.AlignmentFlag.AlignVCenter)
        self.fila_titulo.addStretch(1)
        self.botones_cab = cab = QHBoxLayout()
        cab.setSpacing(SPACING_SM)
        self.btn_admin = boton("Reabrir como administrador", tooltip=(
            "Cierra la app y la vuelve a abrir con permisos de administrador (Windows lo pide con su aviso). "
            "Vuelve aquí, busca de nuevo y conserva lo que tengas marcado."))
        self.btn_admin.clicked.connect(self._reabrir_admin)
        cab.addWidget(self.btn_admin, 0, Qt.AlignmentFlag.AlignVCenter)
        self.btn_opciones = boton(" Opciones", tooltip="Modo de instalación, verificación, firma digital, "
                                                       "paquetes ignorados…")
        self.btn_opciones.setObjectName("btnOpciones")
        self.btn_opciones.clicked.connect(self._abrir_opciones)
        cab.addWidget(self.btn_opciones, 0, Qt.AlignmentFlag.AlignVCenter)
        self.btn_analizar = boton("Buscar actualizaciones", "primario",
                                  "winget source update (si está activado) y winget upgrade")
        self.btn_analizar.clicked.connect(lambda: self.analizar())
        cab.addWidget(self.btn_analizar, 0, Qt.AlignmentFlag.AlignVCenter)
        cab.addStretch(1)
        self.cab.addLayout(cab)
        cuerpo.addLayout(self.cab)

        # ─── Paquetes ───
        card, lay = tarjeta()
        lay.setSpacing(SPACING_MD)
        self.filtros = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.filtros.setSpacing(SPACING_SM)
        barra = QHBoxLayout()
        barra.setSpacing(SPACING_SM)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar por nombre o Id…")
        self.buscar.setClearButtonEnabled(True)
        self.buscar.textChanged.connect(lambda *_: self._filtrar())
        barra.addWidget(self.buscar, 3)
        barra.addSpacing(SPACING_SM)
        barra.addWidget(etiqueta("ORDEN"))
        self.combo_orden = ComboSinRueda()
        for texto, _, _ in ORDENES_ACTUALIZAR:
            self.combo_orden.addItem(texto)
        self.combo_orden.setCurrentIndex(min(max(int(self.sec.get("orden", 0)), 0), len(ORDENES_ACTUALIZAR) - 1))
        self.combo_orden.currentIndexChanged.connect(self._orden_elegido)
        barra.addWidget(self.combo_orden, 2)
        self.filtros.addLayout(barra, 1)
        barra = QHBoxLayout()
        barra.setSpacing(SPACING_SM)
        barra.addSpacing(SPACING_SM)
        barra.addStretch(1)
        barra.addWidget(etiqueta("MARCAR"))
        self.btn_todas = boton("Todas", "fantasma", "Marca todos los paquetes visibles (también los marcados ⚠)")
        self.btn_recomendadas = boton("Recomendadas", "fantasma",
                                      "Marca solo los que tienen versión conocida y no están anclados")
        self.btn_ninguna = boton("Ninguna", "fantasma")
        self.btn_invertir = boton("Invertir", "fantasma")
        self.btn_todas.clicked.connect(lambda: self._marcar("todas"))
        self.btn_recomendadas.clicked.connect(lambda: self._marcar("recomendadas"))
        self.btn_ninguna.clicked.connect(lambda: self._marcar("ninguna"))
        self.btn_invertir.clicked.connect(lambda: self._marcar("invertir"))
        for b in (self.btn_todas, self.btn_recomendadas, self.btn_ninguna, self.btn_invertir):
            barra.addWidget(b)
        self.filtros.addLayout(barra)
        lay.addLayout(self.filtros)

        # Antes de buscar (o si todo está al día) se ve un mensaje en vez de la tabla vacía
        self.vacio = QWidget()
        vv = QVBoxLayout(self.vacio)
        vv.setContentsMargins(SPACING_LG, SPACING_LG + SPACING_MD, SPACING_LG, SPACING_LG + SPACING_MD)
        vv.setSpacing(SPACING_SM)
        self.lbl_vacio_titulo = QLabel()
        self.lbl_vacio_titulo.setProperty("class", "titulo-card")
        self.lbl_vacio_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vv.addWidget(self.lbl_vacio_titulo)
        self.lbl_vacio = etiqueta("", "suave")
        self.lbl_vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vv.addWidget(self.lbl_vacio)
        lay.addWidget(self.vacio)

        self.pestanas = PestanasAjustadas()
        self.pestanas.setObjectName("pestanasPaquetes")
        self.pestanas.setDocumentMode(True)
        self.pestanas.tabBar().setDrawBase(False)
        self.tabla = tabla_paquetes(COLUMNAS_ACTUALIZAR, COL_ESTADO)
        self.tabla.itemChanged.connect(self._item_cambiado)
        self.tabla.itemDoubleClicked.connect(lambda it: self._detalles(self._clave_de_fila(self.tabla, it.row())))
        self.tabla.horizontalHeader().sectionClicked.connect(self._cabecera_clic)
        self.tabla.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabla.customContextMenuRequested.connect(lambda pos: self._menu_tabla(self.tabla, pos))
        self.tabla.setColumnHidden(COL_ORIGEN, True)        # aquí siempre es winget: lo demás va en «Revisión manual»
        self.pestanas.addTab(self.tabla, "Actualizables")

        manual = QWidget()
        vm = QVBoxLayout(manual)
        vm.setContentsMargins(0, SPACING_SM, 0, 0)
        vm.setSpacing(SPACING_SM)
        vm.addWidget(etiqueta("Estos paquetes no vienen del repositorio oficial de winget (o no se pudieron "
                              "identificar bien), así que NUNCA se actualizan junto con los demás. Revisa cada "
                              "uno y, si confías en él, actualízalo por separado.", "suave"))
        self.tabla_manual = tabla_paquetes(COLUMNAS_MANUAL, len(COLUMNAS_MANUAL) - 1)
        self.tabla_manual.itemSelectionChanged.connect(self._actualizar_botones)
        self.tabla_manual.itemDoubleClicked.connect(
            lambda it: self._detalles(self._clave_de_fila(self.tabla_manual, it.row())))
        self.tabla_manual.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabla_manual.customContextMenuRequested.connect(lambda pos: self._menu_tabla(self.tabla_manual, pos))
        vm.addWidget(self.tabla_manual)
        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        self.btn_manual_detalles = boton("Ver detalles")
        self.btn_manual_detalles.clicked.connect(
            lambda: self._detalles(self._clave_seleccionada(self.tabla_manual)))
        self.btn_manual_actualizar = boton("Actualizar solo este…", tooltip="Pide confirmación antes de empezar")
        self.btn_manual_actualizar.clicked.connect(self._actualizar_manual)
        self.btn_manual_copiar = boton("Copiar comando", "fantasma")
        self.btn_manual_copiar.clicked.connect(self._copiar_comando_manual)
        for b in (self.btn_manual_detalles, self.btn_manual_actualizar, self.btn_manual_copiar):
            fila.addWidget(b)
        fila.addStretch(1)
        vm.addLayout(fila)
        self.pestanas.addTab(manual, "Revisión manual")
        lay.addWidget(self.pestanas)
        self.fila_resumen = QHBoxLayout()
        self.fila_resumen.setSpacing(SPACING_SM)
        lay.addLayout(self.fila_resumen)
        cuerpo.addWidget(card)

        # ─── Comandos ───
        card, lay = tarjeta()
        cab_c = QHBoxLayout()
        self.btn_plegar = boton(" Comandos que se van a ejecutar", "plegar", "Mostrar u ocultar los comandos")
        self.btn_plegar.setCheckable(True)
        cab_c.addWidget(self.btn_plegar)
        cab_c.addStretch(1)
        b = boton("Copiar comandos", "fantasma", "Copia todos los comandos para pegarlos en PowerShell")
        b.clicked.connect(lambda: QApplication.clipboard().setText(self._texto_comandos(completo=True)))
        cab_c.addWidget(b)
        lay.addLayout(cab_c)
        self.lbl_modo = etiqueta("", "suave")
        lay.addWidget(self.lbl_modo)
        self.lbl_comando = QLabel()
        self.lbl_comando.setProperty("class", "comando")
        self.lbl_comando.setWordWrap(True)
        self.lbl_comando.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.lbl_comando)
        for w in (self.lbl_modo, self.lbl_comando):
            w.setVisible(False)
            self.btn_plegar.toggled.connect(w.setVisible)
        cuerpo.addWidget(card)

        # ─── Registro ───
        card, lay = tarjeta()
        cab_r = QHBoxLayout()
        cab_r.addWidget(titulo_card("Registro"))
        cab_r.addStretch(1)
        b = boton("Limpiar", "fantasma")
        cab_r.addWidget(b)
        lay.addLayout(cab_r)
        self.consola = Consola()
        self.consola.setMinimumHeight(300)
        b.clicked.connect(self.consola.limpiar)
        lay.addWidget(self.consola, 1)
        cuerpo.addWidget(card, 1)

        # ─── Seguridad ───
        card, lay = tarjeta()
        cab_s = QHBoxLayout()
        cab_s.addWidget(titulo_card("Seguridad"))
        cab_s.addStretch(1)
        self.btn_store = boton("Permitir la Store con la inspección HTTPS…", "fantasma")
        self.btn_store.clicked.connect(self._cambiar_pinning_store)
        self.btn_store.setVisible(False)
        cab_s.addWidget(self.btn_store)
        self.btn_como = boton("¿Cómo se protege cada actualización?", "fantasma")
        self.btn_como.setCheckable(True)
        cab_s.addWidget(self.btn_como)
        lay.addLayout(cab_s)
        self.caja_seguridad = QVBoxLayout()
        self.caja_seguridad.setSpacing(SPACING_SM)
        lay.addLayout(self.caja_seguridad)
        como = etiqueta(
            "• winget descarga el instalador y calcula su SHA256; si no coincide con el del manifiesto oficial, "
            "lo rechaza y no lo ejecuta.\n"
            "• «Verificar» lee el manifiesto (winget show): muestra el SHA256 y desde qué sitio se descarga.\n"
            "• Si se descarga de una release de GitHub, su SHA256 se compara además con el que GitHub calculó "
            "cuando el autor subió el archivo (segunda fuente, aparte del manifiesto).\n"
            "• «Revisar la firma digital» (en Opciones) descarga el instalador aparte y comprueba con PowerShell "
            "quién lo firmó (Get-AuthenticodeSignature). Si viene en .zip/.nupkg revisa los instaladores de dentro; "
            "si es MSIX, la firma del paquete.\n"
            "• Antes de instalar revisa si el programa está abierto y espera si Windows Installer está ocupado con "
            "otra instalación.\n"
            "• Lo de la Microsoft Store, de otros orígenes o mal identificado queda en «Revisión manual».", "suave")
        como.setVisible(False)
        self.btn_como.toggled.connect(como.setVisible)
        lay.addWidget(como)
        cuerpo.addWidget(card)
        self._mostrar_seguridad(None)

        # ─── Acciones (fijas abajo, siempre a la vista) ───
        barra_acciones = QFrame()
        barra_acciones.setObjectName("barraAcciones")
        self.rejilla_acciones = QGridLayout(barra_acciones)
        self.rejilla_acciones.setHorizontalSpacing(SPACING_LG)
        self.rejilla_acciones.setVerticalSpacing(SPACING_SM)
        self.rejilla_acciones.setColumnStretch(1, 1)
        self.rejilla_acciones.setContentsMargins(SPACING_LG, SPACING_SM + SPACING_XS, SPACING_LG, SPACING_SM + SPACING_XS)
        self.zonas_acciones = [QWidget(), QWidget(), QWidget()]       # lo principal, el progreso y lo que detiene
        acciones = QHBoxLayout(self.zonas_acciones[0])
        acciones.setContentsMargins(0, 0, 0, 0)
        acciones.setSpacing(SPACING_SM)
        self.btn_actualizar = boton("Actualizar seleccionadas", "primario")
        self.btn_actualizar.clicked.connect(self.actualizar_seleccionadas)
        self.btn_verificar = boton("Verificar selección",
                                   tooltip="winget show de cada paquete marcado (y su firma, si la opción está activa)")
        self.btn_verificar.clicked.connect(self.verificar_seleccion)
        self.btn_reporte = boton("Ver último reporte", "fantasma")
        self.btn_reporte.clicked.connect(self._ver_reporte)
        self.chk_apagar = QCheckBox("Apagar al terminar")
        self.chk_apagar.setToolTip(ayuda_larga(
            f"Apaga el equipo cuando acaben las actualizaciones, con {SEGUNDOS_APAGADO} segundos para cancelarlo. "
            "Puedes marcarla o quitarla también mientras actualiza.\n\nPara no quedarse esperando, si un programa está "
            f"abierto y no contestas en {SEGUNDOS_APAGADO} segundos, se salta. El reporte se guarda y lo ves al volver a "
            "abrir la app. Solo vale para esta vez."))
        self.chk_apagar.setVisible(ES_WINDOWS)
        for b in (self.btn_actualizar, self.chk_apagar, self.btn_verificar, self.btn_reporte):
            acciones.addWidget(b)
        acciones.insertSpacing(2, SPACING_SM)
        acciones.insertSpacing(1, SPACING_XS)
        progreso = QVBoxLayout(self.zonas_acciones[1])
        progreso.setContentsMargins(0, 0, 0, 0)
        progreso.setSpacing(SPACING_XS)
        fila_estado = QHBoxLayout()
        fila_estado.setSpacing(SPACING_SM)
        self.lbl_estado = QLabel("Listo.")
        self.lbl_estado.setProperty("class", "suave")
        self.lbl_estado.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        fila_estado.addWidget(self.lbl_estado, 1)
        self.lbl_porcentaje = QLabel()           # % real de la descarga (de la barra de winget)
        self.lbl_porcentaje.setProperty("class", "dato")
        self.lbl_porcentaje.setVisible(False)
        fila_estado.addWidget(self.lbl_porcentaje)
        progreso.addLayout(fila_estado)
        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.setRange(0, 1)
        self.barra.setValue(0)
        progreso.addWidget(self.barra)
        acciones = QHBoxLayout(self.zonas_acciones[2])
        acciones.setContentsMargins(0, 0, 0, 0)
        acciones.setSpacing(SPACING_SM)
        self.btn_detener = boton("Detener tras el actual", tooltip="Termina el paquete en curso y no sigue con los demás")
        self.btn_detener.clicked.connect(self.detener_tras_actual)
        self.btn_cancelar = boton("Cancelar ya", "peligro", "Corta también el paquete que se está instalando")
        self.btn_cancelar.clicked.connect(self._cancelar_confirmando)
        acciones.addWidget(self.btn_detener)
        acciones.addWidget(self.btn_cancelar)
        raiz.addWidget(barra_acciones)
        self._angosta = self._acciones_partidas = None
        self._columnas_a_mano = False
        self.tabla.horizontalHeader().sectionResized.connect(lambda col, *_: self._columna_movida(col))
        self._acomodar()

        self._crear_opciones()

        # Opciones guardadas
        self.chk_origenes.setChecked(bool(self.sec["actualizar_origenes"]))
        self.chk_desconocidas.setChecked(bool(self.sec["incluir_desconocidas"]))
        self.chk_ancladas.setChecked(bool(self.sec["incluir_ancladas"]))
        self.chk_ignorados.setChecked(bool(self.sec["mostrar_ignorados"]))
        modos = [m for m, _, _ in MODOS_INSTALACION]
        self.combo_modo.setCurrentIndex(modos.index(self.sec["modo"]) if self.sec["modo"] in modos else 0)
        self.chk_verificar.setChecked(bool(self.sec["verificar_antes"]))
        self.chk_firma.setChecked(bool(self.sec["comprobar_firma"]))
        self.chk_sin_firma.setChecked(bool(self.sec["omitir_sin_firma"]))
        self.chk_reanalizar.setChecked(bool(self.sec["reanalizar"]))
        self.chk_detener.setChecked(bool(self.sec["detener_si_falla"]))
        self.chk_sugerir_admin.setChecked(bool(self.sec["sugerir_admin"]))
        self.chk_abiertos.setChecked(bool(self.sec["avisar_abiertos"]))
        self.chk_finalizar.setChecked(bool(self.sec["finalizar_abiertos"]))
        self.chk_paralelo.setChecked(bool(self.sec["preparar_en_paralelo"]))
        self.chk_github.setChecked(bool(self.sec["comparar_github"]))
        self.sp_limite.setValue(int(self.sec["tiempo_max"]))
        self.chk_reporte.setChecked(bool(self.sec["guardar_reporte"]))
        self.chk_sonido.setChecked(bool(self.sec["avisar_sonido"]))
        self.lista_ignorados.establecer(self.sec.get("ignorados") or [])
        self.lista_sin_firma.establecer(self.sec.get("sin_firma_aceptados") or [])
        for sig in (self.chk_origenes.toggled, self.chk_desconocidas.toggled, self.chk_ancladas.toggled,
                    self.chk_ignorados.toggled, self.combo_modo.currentIndexChanged, self.chk_verificar.toggled,
                    self.chk_firma.toggled, self.chk_sin_firma.toggled, self.chk_reanalizar.toggled,
                    self.chk_detener.toggled, self.chk_sugerir_admin.toggled, self.chk_abiertos.toggled,
                    self.chk_finalizar.toggled, self.chk_paralelo.toggled,
                    self.chk_github.toggled, self.sp_limite.valueChanged, self.chk_reporte.toggled,
                    self.chk_sonido.toggled):
            sig.connect(self._opciones_cambiadas)
        self.lista_ignorados.cambiado.connect(self._ignorados_cambiados)
        self.lista_sin_firma.cambiado.connect(self._sin_firma_cambiados)
        self.chk_apagar.setChecked(bool(apagar) and ARG_REABIERTO in sys.argv)
        self.chk_apagar.toggled.connect(self._apagar_cambiado)
        self._opciones_cambiadas()
        self._ajustar_alto(self.tabla)
        self._ajustar_alto(self.tabla_manual)
        self._mostrar_vacio()
        self._mostrar_admin()
        self._leer_reporte_pendiente()
        self._actualizar_botones()
        if not ES_WINDOWS:
            self.consola.agregar("winget solo existe en Windows.", "aviso")

    # ─── según el ancho de la ventana ───
    ANCHO_HOLGADO = 1020        # con menos, los filtros no caben en un solo renglón

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._acomodar)        # ya con los estilos puestos: antes mediría de menos

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._acomodar()

    def _acomodar(self):
        """En una ventana angosta, la cabecera, los filtros y las acciones se parten en dos renglones."""
        abajo, al_lado = QBoxLayout.Direction.TopToBottom, QBoxLayout.Direction.LeftToRight
        # La cabecera se mide: sus avisos cambian de largo («Seguridad: sin revisar», «con avisos»…)
        self.fila_titulo.invalidate()       # si no, Qt da la medida del texto anterior
        self.botones_cab.invalidate()
        cabecera = self.fila_titulo.sizeHint().width() + self.cab.spacing() + self.botones_cab.sizeHint().width()
        self.cab.setDirection(al_lado if cabecera <= self.width() - 2 * SPACING_LG - SPACING_MD else abajo)
        angosta = self.width() < self.ANCHO_HOLGADO
        if angosta != self._angosta:
            self._angosta = angosta
            self.filtros.setDirection(abajo if angosta else al_lado)
        principal, progreso, detener = self.zonas_acciones
        partidas = principal.sizeHint().width() + detener.sizeHint().width() + 4 * SPACING_LG + 200 > self.width()
        if partidas != self._acciones_partidas:
            self._acciones_partidas = partidas
            g = self.rejilla_acciones
            if partidas:
                g.addWidget(progreso, 0, 0, 1, 2)
                g.addWidget(detener, 0, 2)
                g.addWidget(principal, 1, 0, 1, 3, Qt.AlignmentFlag.AlignLeft)
            else:
                g.addWidget(principal, 0, 0)
                g.addWidget(progreso, 0, 1)
                g.addWidget(detener, 0, 2)
        self._repartir_columnas()

    def _repartir_columnas(self):
        """
        Cada columna al ancho de lo que tiene dentro, y lo que sobra repartido. Si no caben todas se esconden el Id, el
        salto y la instalada, en ese orden (salen al pasar el ratón por el nombre). Si mueves una a mano, se quedan así.
        """
        if self._columnas_a_mano or self.width() < 100:
            return
        util = self.width() - 2 * (SPACING_LG + SPACING_MD) - SPACING_MD
        t, fm = self.tabla, self.tabla.fontMetrics()

        def medir(tabla: QTableWidget, col: int, tope: int, muestra: str = "") -> int:
            titulo = tabla.horizontalHeader().fontMetrics().horizontalAdvance(tabla.horizontalHeaderItem(col).text())
            dentro = max((fm.horizontalAdvance(it.text()) + (28 if col == 0 else 0) for r in range(tabla.rowCount())
                          if (it := tabla.item(r, col)) is not None), default=0)
            return min(max(titulo + 34, dentro + 22, fm.horizontalAdvance(muestra) + 22), tope)

        # La verificación y el estado cambian sobre la marcha: se les guarda sitio para el texto más largo
        muestra = "✗ " + max((x for _, x in TEXTOS_CORTOS), key=fm.horizontalAdvance)
        anchos = {COL_NOMBRE: medir(t, COL_NOMBRE, 280), COL_ID: medir(t, COL_ID, 260),
                  COL_INSTALADA: medir(t, COL_INSTALADA, 150), COL_DISPONIBLE: medir(t, COL_DISPONIBLE, 160) + 6,
                  COL_SALTO: medir(t, COL_SALTO, 140), COL_VERIF: medir(t, COL_VERIF, 240, muestra),
                  COL_ESTADO: medir(t, COL_ESTADO, 260, muestra)}
        ocultas = set()
        for col in (COL_ID, COL_SALTO):
            if sum(w for c, w in anchos.items() if c not in ocultas) > util:
                ocultas.add(col)
        minimos = {COL_VERIF: min(medir(t, COL_VERIF, 240), anchos[COL_VERIF]), COL_NOMBRE: min(150, anchos[COL_NOMBRE])}
        faltan = sum(w for c, w in anchos.items() if c not in ocultas) - util
        if faltan > sum(anchos[c] - x for c, x in minimos.items()):
            ocultas.add(COL_INSTALADA)
            faltan -= anchos[COL_INSTALADA]
        for col, minimo in minimos.items():         # y si aún falta, apretar estas dos
            if faltan > 0:
                quitar = min(faltan, anchos[col] - minimo)
                anchos[col] -= quitar
                faltan -= quitar
        pesos = {COL_NOMBRE: 4, COL_ID: 3, COL_INSTALADA: 1, COL_DISPONIBLE: 1, COL_SALTO: 1, COL_VERIF: 2, COL_ESTADO: 4}
        pesos = {c: x for c, x in pesos.items() if c not in ocultas}
        for col in (COL_ID, COL_SALTO, COL_INSTALADA):
            t.setColumnHidden(col, col in ocultas)
        for col, peso in pesos.items():
            if col != COL_ESTADO:       # la última se queda con el resto
                t.setColumnWidth(col, anchos[col] + max(-faltan, 0) * peso // sum(pesos.values()))

        m = self.tabla_manual
        anchos = [medir(m, 0, 260), medir(m, 1, 260), medir(m, 2, 150), medir(m, 3, 150), medir(m, 4, 120)]
        m.setColumnHidden(1, util - sum(anchos) < 260)      # el motivo necesita sitio
        for col, w in enumerate(anchos):
            m.setColumnWidth(col, w)

    def _columna_movida(self, col: int):
        """Solo cuenta si la arrastraste tú: la última se estira sola con la ventana."""
        if col != COL_ESTADO and QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self._columnas_a_mano = True

    def pintar_iconos(self):
        self.btn_plegar.setIcon(icono("plegado", "desplegado"))
        for b, dibujo in self.iconos_opciones:
            b.setIcon(icono(dibujo, f"{dibujo}_activo"))

    def pendientes(self) -> int:
        """Actualizaciones que faltan por hacer (las que ya salieron bien no cuentan)."""
        return sum(1 for p in self._paquetes.values()
                   if p["grupo"] == "lote" and self._visible_en_lote(p)
                   and (p.get("resultado") or ("",))[0] not in ("ok", "reinicio"))

    # ─── interfaz común con las demás páginas ───
    def ocupada(self) -> bool:
        return self._flujo is not None

    def cancelar(self):
        """Al cerrar la ventana: corta ya (la ventana ya pidió confirmación)."""
        if self._flujo is not None:
            self._abortado = True
            self._carril.detener()
            self._proceso.matar()

    def esperar(self, ms: int = 3000):
        self._proceso.esperar(ms)
        self._carril.esperar(ms)
        if self._flujo is not None:         # al salir, el flujo ya no llega a su final: se limpia aquí
            self._reiniciar_servicios_al_salir()
            self._parar_preparacion()

    def estado(self, texto: str):
        self._fase = None
        self.lbl_estado.setText(texto)
        self.lbl_porcentaje.setVisible(False)

    # ─── progreso real de cada paso ───
    def _empezar_paso(self, prefijo: str, texto: str, instala: bool = False):
        """Paso nuevo de un paquete: la barra gira hasta que winget diga cuánto lleva."""
        self._prefijo, self._paso_instala = prefijo, instala
        self._descarga, self._sitio_descarga = None, ""
        self._poner_fase("espera", texto, None)

    def _poner_fase(self, fase: str, texto: str, fraccion: float | None):
        """fraccion None = no se sabe cuánto falta (la barra gira); 0‒1 = avance real."""
        if fase != self._fase:
            self._inicio_fase = time.monotonic()
        self._fase, self._texto_fase = fase, texto
        if fraccion is None:
            self.barra.setRange(0, 0)
            self.lbl_porcentaje.setVisible(False)
        else:
            self.barra.setRange(0, 1000)
            self.barra.setValue(int(fraccion * 1000))
            self.lbl_porcentaje.setText(f"{fraccion * 100:.0f} %")
            self.lbl_porcentaje.setVisible(True)
        self._refrescar_fase()

    def _refrescar_fase(self):
        if self._fase is None or self._flujo is None:
            return
        texto = self._texto_fase
        segundos = time.monotonic() - self._inicio_fase
        if self._fase != "descarga" and segundos >= 3:      # que se note que sigue trabajando
            texto += f" · {formatear_duracion(segundos)}"
        self.lbl_estado.setText(f"{self._prefijo} · {texto}" if self._prefijo else texto)

    def _avance_proceso(self, texto: str):
        """Redibujo de la barra de winget: % real, tamaño, velocidad y tiempo restante."""
        if self._mostrar_salida:
            self._mostrar_avance(texto)

    def _avance_fondo(self, texto: str):
        """La descarga que va en segundo plano: en su fila y, si se está esperando a que acabe, en la barra."""
        if self._siguiendo_fondo:
            self._mostrar_avance(texto)
        lectura = leer_barra_winget(texto)
        p = self._paquetes.get(self._fondo_en or "")
        if lectura is None or p is None:
            return
        pct = int(lectura[0] * 100)
        if pct // 5 != self._pct_fondo // 5:            # sin redibujar la tabla en cada redibujo de winget
            self._pct_fondo = pct
            self._poner_estado(p, "info", f"Preparando: descargando {pct} %")

    def _mostrar_avance(self, texto: str):
        lectura = leer_barra_winget(texto)
        if lectura is None:
            return
        fraccion, hecho, total = lectura
        verbo = f"Descargando de {self._sitio_descarga}" if self._sitio_descarga else "Descargando"
        if hecho is None:
            self._poner_fase("descarga", verbo + "…", fraccion)
            return
        ahora = time.monotonic()
        d = self._descarga
        if d is None or d["total"] != total or hecho < d["hecho"]:          # descarga nueva
            d = self._descarga = {"total": total, "inicio": ahora, "base": hecho, "hecho": hecho}
        d["hecho"] = hecho
        partes = [f"{verbo} · {formatear_bytes(hecho)} de {formatear_bytes(total)}"]
        transcurrido = ahora - d["inicio"]
        if transcurrido >= 1 and hecho > d["base"]:
            velocidad = (hecho - d["base"]) / transcurrido
            partes.append(f"{formatear_bytes(velocidad)}/s")
            if hecho < total:
                partes.append(f"quedan {formatear_duracion((total - hecho) / velocidad)}")
        self._poner_fase("descarga", " · ".join(partes), fraccion)

    def _fase_por_linea(self, visible: str):
        """Lo que winget va diciendo (descargando, hash comprobado, instalando…) pasa a la barra y al estado."""
        m = RE_FASE_DESCARGA.search(visible)
        if m:
            self._hubo_descarga = True
            self._descarga, self._sitio_descarga = None, dominio(m.group(2))
            self._poner_fase("descarga", f"Descargando de {self._sitio_descarga}…", 0.0)
        elif RE_HASH_OK.search(visible):
            if self._paso_instala:
                self._poner_fase("instala", "SHA256 comprobado · iniciando la instalación…", None)
            else:
                self._poner_fase("descargado", "Descargado y SHA256 comprobado", 1.0)
        elif RE_FASE_EXTRAE.search(visible):
            self._poner_fase("instala", "Extrayendo…", None)
        elif RE_FASE_INSTALA.search(visible):
            self._poner_fase("instala", "Instalando (el instalador no informa su avance)…", None)
        elif RE_FASE_LISTO.search(visible):
            self._poner_fase("listo", "Instalado", 1.0)

    def error(self, texto: str):
        if not self.sin_dialogos:
            QMessageBox.warning(self, APP_NOMBRE, texto)
        else:
            self.consola.agregar(texto, "aviso")

    # ─── permisos de administrador ───
    def _mostrar_admin(self):
        if self.es_admin:
            self.chip_admin.setText("✓ Administrador")
            self.chip_admin.setProperty("class", "chip-ok")
            self.chip_admin.setToolTip("La app corre como administrador: los instaladores no pedirán permiso.\n"
                                       "Mientras tanto, Windows no deja arrastrar archivos desde el Explorador "
                                       "a esta ventana.")
        else:
            self.chip_admin.setText("Sin administrador")
            self.chip_admin.setProperty("class", "chip-aviso")
            self.chip_admin.setToolTip("Sin permisos de administrador: varios instaladores pedirán permiso (UAC) a "
                                       "mitad de la actualización y, en modo silencioso, algunos fallan "
                                       "(«Necesita permisos de administrador») o se quedan esperando.")
        refrescar_estilo(self.chip_admin)
        self.chip_admin.setVisible(ES_WINDOWS)
        self.btn_admin.setVisible(ES_WINDOWS and not self.es_admin)

    def _reabrir_admin(self):
        if self._flujo is not None:
            return
        # La copia nueva vuelve a buscar y marca lo mismo que tenías marcado aquí
        if self._analizado:
            self.sec["seleccion_al_reabrir"] = [self._paquetes[c]["id"] for c in self._claves_marcadas()]
        self.sec["apagar_al_reabrir"] = self.chk_apagar.isChecked()
        self.config.guardar()
        if not self.ventana.reabrir_como_admin():
            self.sec.pop("seleccion_al_reabrir", None)
            self.sec.pop("apagar_al_reabrir", None)
            self.config.guardar()

    def tras_reabrir(self):
        """Esta copia se abrió con «Reabrir como administrador»: busca de nuevo sin que tengas que pulsar nada."""
        if self.es_admin:
            self.consola.agregar("App reabierta como administrador: se vuelve a buscar"
                                 + (" y se marca lo que tenías marcado." if self._seleccion_reabierta is not None
                                    else "."), "ok")
        if ES_WINDOWS:
            QTimer.singleShot(300, lambda: self.analizar())

    def _aviso_finalizar(self, opciones: dict) -> str | None:
        """Con «Finalizarlos sin preguntar» activo, la advertencia que se acepta antes de empezar."""
        if not (opciones["avisar_abiertos"] and opciones["finalizar_abiertos"]):
            return None
        return ("⚠ Está activado «Finalizar sin preguntar los programas abiertos»: si alguno de estos programas "
                "(o algo que use sus archivos, como un navegador con la cámara virtual de OBS) está abierto, se le "
                "pide cerrarse y, si sigue abierto a los 10 s, se finaliza. Perderás lo que no hayas guardado en "
                "él: guarda tu trabajo antes de aceptar. Los procesos de Windows nunca se tocan.")

    def _confirmar_inicio(self, texto: str, aviso: str | None = None) -> bool:
        """
        Pregunta antes de instalar. Sin permisos de administrador (y con la opción activa) ofrece
        reabrir la app así antes de empezar. aviso: advertencia que va primero (ej. finalizar programas).
        True = empezar ya.
        """
        if self.sin_dialogos:
            return True
        if self.chk_apagar.isChecked():
            texto += (f"\n\nAl terminar se apaga el equipo, con {SEGUNDOS_APAGADO} segundos para cancelarlo. Guarda tu "
                      "trabajo antes de irte.")
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning if aviso else QMessageBox.Icon.Question)
        caja.setWindowTitle(APP_NOMBRE)
        if aviso:
            texto = f"{aviso}\n\n{texto}"
        if self.es_admin or not ES_WINDOWS or not self.chk_sugerir_admin.isChecked():
            if not self.es_admin:
                texto += "\n\nAlgunos instaladores pueden pedir permiso de administrador."
            caja.setText(texto + "\n\n¿Continuar?")
            si = caja.addButton(QMessageBox.StandardButton.Yes)
            caja.addButton(QMessageBox.StandardButton.No)
            caja.exec()
            return caja.clickedButton() is si
        caja.setText(texto + "\n\n⚠ La app NO tiene permisos de administrador: varios instaladores pedirán "
                             "permiso (UAC) a mitad de la actualización y, en modo silencioso, algunos fallan "
                             "o se quedan esperando.\n\nRecomendado: reabrirla como administrador. Vuelve a esta "
                             "página y conserva lo que marcaste.")
        b_admin = caja.addButton("Reabrir como administrador", QMessageBox.ButtonRole.AcceptRole)
        b_seguir = caja.addButton("Seguir sin permisos", QMessageBox.ButtonRole.ActionRole)
        caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(b_admin)
        no_sugerir = QCheckBox("No volver a sugerirlo (se cambia en «Opciones»)")
        caja.setCheckBox(no_sugerir)
        caja.exec()
        if no_sugerir.isChecked():
            self.chk_sugerir_admin.setChecked(False)
        if caja.clickedButton() is b_admin:
            self._reabrir_admin()
            return False
        return caja.clickedButton() is b_seguir

    # ─── opciones ───
    def _crear_opciones(self):
        """Las opciones van en su propia ventana (botón «Opciones»), por secciones y con pocas en cada una."""
        d = QDialog(self)
        d.setWindowTitle(f"Opciones de Actualizaciones · {APP_NOMBRE}")
        self.dlg_opciones = d
        d.setMinimumSize(640, 440)
        raiz = QHBoxLayout(d)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        lado = QFrame()
        lado.setObjectName("menuLateral")
        lado.setFixedWidth(188)
        menu = QVBoxLayout(lado)
        menu.setContentsMargins(SPACING_SM, SPACING_MD, SPACING_SM, SPACING_SM + SPACING_XS)
        menu.setSpacing(2)
        titulo = QLabel("Opciones")
        titulo.setProperty("class", "titulo-pagina")
        titulo.setContentsMargins(SPACING_SM + SPACING_XS, 0, 0, SPACING_SM)
        menu.addWidget(titulo)
        raiz.addWidget(lado)
        derecha = QVBoxLayout()
        derecha.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_MD)
        derecha.setSpacing(SPACING_MD)
        raiz.addLayout(derecha, 1)
        self.hojas_opciones = QStackedWidget()
        derecha.addWidget(self.hojas_opciones, 1)
        self.grupo_opciones = QButtonGroup(d)
        self.grupo_opciones.setExclusive(True)
        self.iconos_opciones: list[tuple[QPushButton, str]] = []

        def hoja(nombre: str, dibujo: str, titulo_hoja: str, explicacion: str) -> QVBoxLayout:
            """Una sección: su botón a la izquierda y su contenido (con barra propia si no cabe) a la derecha."""
            b = boton(f"  {nombre}", "menu", explicacion)
            b.setAccessibleName(nombre)
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.setIconSize(QSize(18, 18))
            self.grupo_opciones.addButton(b, self.hojas_opciones.count())
            self.iconos_opciones.append((b, dibujo))
            menu.addWidget(b)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            contenido = QWidget()
            contenido.setObjectName("contenidoScroll")
            scroll.setWidget(contenido)
            v = QVBoxLayout(contenido)
            v.setContentsMargins(0, 0, SPACING_SM, 0)
            v.setSpacing(SPACING_XS)
            t = QLabel(titulo_hoja)
            t.setProperty("class", "titulo-card")
            v.addWidget(t)
            v.addWidget(etiqueta(explicacion, "suave"))
            v.addSpacing(SPACING_SM)
            self.hojas_opciones.addWidget(scroll)
            return v

        def renglones(v: QVBoxLayout, *filas: FilaOpcion):
            card, lay = tarjeta()
            lay.setContentsMargins(SPACING_MD, SPACING_XS, SPACING_MD, SPACING_XS)
            lay.setSpacing(0)
            for i, f in enumerate(filas):
                if i:
                    linea = QFrame()
                    linea.setProperty("class", "linea-opcion")
                    lay.addWidget(linea)
                lay.addWidget(f)
            v.addWidget(card)
            v.addStretch(1)

        self.chk_origenes, self.chk_desconocidas, self.chk_ancladas, self.chk_ignorados = (QCheckBox() for _ in range(4))
        renglones(
            hoja("Búsqueda", "buscar", "Al buscar", "Qué programas salen en la lista."),
            FilaOpcion("Actualizar el catálogo antes", "Así salen las versiones más recientes.", self.chk_origenes,
                       "Usa «winget source update» antes de cada búsqueda."),
            FilaOpcion("Incluir los de versión desconocida", "Salen con ⚠ y sin marcar.", self.chk_desconocidas,
                       "--include-unknown: winget no sabe qué versión tienes instalada."),
            FilaOpcion("Incluir los anclados", "Los que fijaste con «winget pin». Salen con ‖ y sin marcar.",
                       self.chk_ancladas, "--include-pinned: programas que anclaste para que no se actualicen."),
            FilaOpcion("Mostrar los ignorados", "Salen con ⊘ en la tabla, para que los veas.", self.chk_ignorados,
                       "Son los de la sección «Ignorados»."))

        self.chk_verificar, self.chk_github, self.chk_firma, self.chk_sin_firma = (QCheckBox() for _ in range(4))
        renglones(
            hoja("Seguridad", "seguridad", "Seguridad", "Qué se comprueba antes de instalar cada programa."),
            FilaOpcion("Verificar cada programa", "Que tenga su SHA256 y de qué sitio se descarga.", self.chk_verificar,
                       "Lee el manifiesto con «winget show»: comprueba que tenga SHA256 y de qué sitio se descarga."),
            FilaOpcion("Comparar con GitHub", "Que su SHA256 sea el mismo que publica ahí el autor.", self.chk_github,
                       "Si el instalador se descarga de una release de github.com, se compara el SHA256 del manifiesto "
                       "con el que GitHub calculó cuando el autor subió el archivo."),
            FilaOpcion("Revisar la firma digital", "Mira quién firmó el instalador. Tarda un poco más.", self.chk_firma,
                       "Lo descarga antes a una carpeta temporal y revisa quién lo firmó con PowerShell."),
            FilaOpcion("No instalar los que no tengan firma", "Se omiten, salvo los de «Sin firma».", self.chk_sin_firma,
                       "Si el instalador no está firmado, se omite, salvo los que agregaste a «Sin firma».", depende=True))

        self.combo_modo = ComboSinRueda()
        for _, texto, _ in MODOS_INSTALACION:
            self.combo_modo.addItem(texto)
        self.sp_limite = SpinSinRueda()
        self.sp_limite.setRange(0, 600)
        self.sp_limite.setSuffix(" min")
        self.sp_limite.setSpecialValueText("Sin límite")
        for w in (self.combo_modo, self.sp_limite):
            w.setFixedWidth(180)
        (self.chk_paralelo, self.chk_abiertos, self.chk_finalizar, self.chk_sugerir_admin,
         self.chk_detener) = (QCheckBox() for _ in range(5))
        renglones(
            hoja("Instalación", "instalar", "Al actualizar", "Cómo se instalan. Siempre es de uno en uno."),
            FilaOpcion("Modo de instalación", "Cuánto se ve de cada instalador.", self.combo_modo,
                       "Silencioso (--silent): sin ventanas. Con su ventana: se ve el avance. Interactivo "
                       "(--interactive): el instalador te pregunta todo."),
            FilaOpcion("Tiempo máximo por programa", "Si uno se cuelga, se cancela y sigue el otro.", self.sp_limite,
                       "Si un instalador se queda colgado más tiempo, se cancela y se sigue con el siguiente. "
                       "0 = sin límite."),
            FilaOpcion("Adelantar los siguientes", "Se descargan y verifican mientras se instala otro.",
                       self.chk_paralelo,
                       f"Mientras se instala uno, se preparan los siguientes (hasta {ADELANTO_PREPARACION} por delante): "
                       "manifiesto, SHA256, firma y descarga. winget reutiliza esa descarga (vuelve a comprobar su "
                       "SHA256). Las instalaciones siguen siendo de una en una."),
            FilaOpcion("Revisar si está abierto", "Te dice qué cerrar antes de actualizarlo.", self.chk_abiertos,
                       "Busca qué programas tienen abiertos archivos de su carpeta (ej. la cámara virtual de OBS en "
                       "Chrome o Claude) y te dice cuáles cerrar; desde ese aviso también puedes finalizarlos."),
            FilaOpcion("Finalizarlos sin preguntar", "⚠ Pierdes lo que no hayas guardado en ellos.", self.chk_finalizar,
                       "Si un programa a actualizar está abierto, se le pide cerrarse y, si sigue abierto a los 10 s, se "
                       "finaliza a la fuerza. Nunca se tocan los procesos de Windows (Explorador, servicios…). Al pulsar "
                       "«Actualizar» se avisa antes.", depende=True),
            FilaOpcion("Sugerir abrir como administrador", "Así no piden permiso a cada rato.", self.chk_sugerir_admin,
                       "Si la app no tiene permisos de administrador, al pulsar «Actualizar» ofrece reabrirla así: los "
                       "instaladores no pedirán permiso a mitad del lote."),
            FilaOpcion("Detener todo si uno falla", "Los que falten quedan como omitidos.", self.chk_detener,
                       "Los que falten quedan como «omitidos» en el reporte."))

        self.chk_reanalizar, self.chk_reporte, self.chk_sonido = (QCheckBox() for _ in range(3))
        renglones(
            hoja("Al terminar", "terminar", "Al terminar", "Qué pasa cuando acaba de actualizar."),
            FilaOpcion("Comprobar las versiones", "Busca otra vez, para ver qué quedó instalado.", self.chk_reanalizar,
                       "Así el reporte dice qué versión quedó instalada de verdad."),
            FilaOpcion("Guardar el reporte", "En la carpeta «registros».", self.chk_reporte, str(CARPETA_REGISTROS)),
            FilaOpcion("Avisar con sonido", "Al terminar y cuando necesite algo de ti.", self.chk_sonido,
                       "Si se queda esperando una respuesta tuya (ej. un programa abierto que hay que cerrar) y estás en "
                       "otra ventana, además el icono de la app parpadea en naranja en la barra de tareas."))

        def lista(v: QVBoxLayout, ejemplo: str) -> ListaEditable:
            w = ListaEditable("", "", f"Agregar Id, ej. {ejemplo}")
            w.lista.setMaximumHeight(16777215)          # la lista llena su sección
            card, lay = tarjeta()
            lay.addWidget(w)
            v.addWidget(card, 1)
            return w

        self.lista_ignorados = lista(hoja(
            "Ignorados", "ignorar", "Programas ignorados", "No se muestran ni se actualizan. También puedes hacer clic "
            "derecho en un programa → Ignorar."), "Mozilla.Firefox")
        self.lista_sin_firma = lista(hoja(
            "Sin firma", "firma", "Sin firma, pero confío", "Su autor no firma los instaladores: no salen como aviso ni "
            "se omiten. Su SHA256 se sigue comprobando. También: clic derecho → Aceptar sin firma."), "7zip.7zip")
        menu.addStretch(1)
        self.grupo_opciones.idClicked.connect(self.hojas_opciones.setCurrentIndex)
        self.grupo_opciones.button(0).setChecked(True)

        botones = QHBoxLayout()
        botones.setSpacing(SPACING_MD)
        b = boton("Restablecer", "fantasma", "Vuelve a las opciones de fábrica (las listas no se tocan)")
        b.clicked.connect(self._restablecer_opciones)
        botones.addWidget(b)
        botones.addWidget(etiqueta("Los cambios se guardan solos.", "suave"), 1)
        b = boton("Listo", "primario")
        b.clicked.connect(d.accept)
        botones.addWidget(b)
        derecha.addLayout(botones)
        for b in d.findChildren(QPushButton):       # si no, Intro en el campo de una lista también pulsaría un botón
            b.setAutoDefault(False)

    def _abrir_opciones(self):
        if self._flujo is not None:
            return
        d = self.dlg_opciones
        if not d.property("dimensionado"):
            d.setProperty("dimensionado", True)
            pantalla = (self.screen() or QApplication.primaryScreen()).availableGeometry()
            d.resize(min(800, int(pantalla.width() * 0.9)), min(640, int(pantalla.height() * 0.9)))
        if self.sin_dialogos:
            return
        d.exec()

    def _restablecer_opciones(self):
        o = DEFAULT_ACTUALIZAR
        self.chk_origenes.setChecked(o["actualizar_origenes"])
        self.chk_desconocidas.setChecked(o["incluir_desconocidas"])
        self.chk_ancladas.setChecked(o["incluir_ancladas"])
        self.chk_ignorados.setChecked(o["mostrar_ignorados"])
        self.combo_modo.setCurrentIndex([m for m, _, _ in MODOS_INSTALACION].index(o["modo"]))
        self.chk_verificar.setChecked(o["verificar_antes"])
        self.chk_firma.setChecked(o["comprobar_firma"])
        self.chk_sin_firma.setChecked(o["omitir_sin_firma"])
        self.chk_reanalizar.setChecked(o["reanalizar"])
        self.chk_detener.setChecked(o["detener_si_falla"])
        self.chk_sugerir_admin.setChecked(o["sugerir_admin"])
        self.chk_abiertos.setChecked(o["avisar_abiertos"])
        self.chk_finalizar.setChecked(o["finalizar_abiertos"])
        self.chk_paralelo.setChecked(o["preparar_en_paralelo"])
        self.chk_github.setChecked(o["comparar_github"])
        self.sp_limite.setValue(o["tiempo_max"])
        self.chk_reporte.setChecked(o["guardar_reporte"])
        self.chk_sonido.setChecked(o["avisar_sonido"])

    def _resumen_opciones(self) -> str:
        """Cómo se van a ejecutar (va debajo de «Comandos»)."""
        o = self.opciones()
        modo = {"silencioso": "modo silencioso", "normal": "con la ventana del instalador",
                "interactivo": "modo interactivo"}.get(o["modo"], o["modo"])
        partes = ["Uno por uno, en el orden de la tabla", modo]
        if o["preparar_en_paralelo"]:
            partes.append("prepara los siguientes mientras instala")
        if o["verificar_antes"]:
            partes.append("verifica el manifiesto antes")
        if o["comprobar_firma"]:
            partes.append("revisa la firma digital" + (" (omite los que no tengan)" if o["omitir_sin_firma"] else ""))
        if o["avisar_abiertos"] and o["finalizar_abiertos"]:
            partes.append("⚠ finaliza sin preguntar los programas abiertos")
        partes.append(f"máx. {o['tiempo_max']} min por paquete" if o["tiempo_max"] else "sin límite de tiempo")
        if o["detener_si_falla"]:
            partes.append("se detiene si uno falla")
        return " · ".join(partes) + ". Se cambia en «Opciones»."

    def opciones(self) -> dict:
        return {
            "actualizar_origenes": self.chk_origenes.isChecked(),
            "incluir_desconocidas": self.chk_desconocidas.isChecked(),
            "incluir_ancladas": self.chk_ancladas.isChecked(),
            "mostrar_ignorados": self.chk_ignorados.isChecked(),
            "modo": MODOS_INSTALACION[max(self.combo_modo.currentIndex(), 0)][0],
            "verificar_antes": self.chk_verificar.isChecked(),
            "comprobar_firma": self.chk_firma.isChecked(),
            "omitir_sin_firma": self.chk_sin_firma.isChecked(),
            "reanalizar": self.chk_reanalizar.isChecked(),
            "detener_si_falla": self.chk_detener.isChecked(),
            "sugerir_admin": self.chk_sugerir_admin.isChecked(),
            "avisar_abiertos": self.chk_abiertos.isChecked(),
            "finalizar_abiertos": self.chk_finalizar.isChecked(),
            "preparar_en_paralelo": self.chk_paralelo.isChecked(),
            "comparar_github": self.chk_github.isChecked(),
            "tiempo_max": self.sp_limite.value(),
            "guardar_reporte": self.chk_reporte.isChecked(),
            "avisar_sonido": self.chk_sonido.isChecked(),
        }

    def _opciones_cambiadas(self, *_):
        self.chk_sin_firma.setEnabled(self.chk_firma.isChecked())
        self.chk_finalizar.setEnabled(self.chk_abiertos.isChecked())
        self.sec.update(self.opciones())
        self.config.guardar()
        if self._paquetes:
            self._llenar_tablas()      # mostrar u ocultar desconocidas / ancladas / ignoradas
        self.lbl_modo.setText(self._resumen_opciones())
        self._actualizar_comando()

    def _ignorados(self) -> set[str]:
        return {x.lower() for x in self.lista_ignorados.activos()}

    def _ignorados_cambiados(self):
        self.sec["ignorados"] = self.lista_ignorados.valores()
        self.config.guardar()
        if self._paquetes:
            self._llenar_tablas()

    def _sin_firma_aceptados(self) -> set[str]:
        return {x.lower() for x in self.lista_sin_firma.activos()}

    def _sin_firma_cambiados(self):
        self.sec["sin_firma_aceptados"] = self.lista_sin_firma.valores()
        self.config.guardar()

    def _aceptar_sin_firma(self, id_: str):
        valores = [v for v in self.lista_sin_firma.valores() if v[0].lower() != id_.lower()] + [[id_, True]]
        self.lista_sin_firma.establecer(valores)
        self._sin_firma_cambiados()
        p = next((x for x in self._paquetes.values() if x["id"].lower() == id_.lower()), None)
        firma = (p or {}).get("verif", {}).get("firma")
        if p and firma and firma["tipo"] == "sin_firma":
            self._aplicar_sin_firma_aceptado(p)
            self._refrescar_fila(p)
        self.consola.agregar(f"«{id_}» queda en «Sin firma, pero confío».", "ok")

    def _aplicar_sin_firma_aceptado(self, p: dict):
        """El autor no firma (ej. 7-Zip) y lo aceptaste: cuenta como bien, con su SHA256 comprobado."""
        firma = p["verif"]["firma"]
        firma["tipo"], firma["aceptado"] = "ok", True
        firma["texto"] = "Sin firma (el autor no firma; aceptado por ti)"
        componer_verificacion(p["verif"])

    def _orden_elegido(self, idx: int):
        self.sec["orden"] = idx
        self.config.guardar()
        self._aplicar_orden()

    # ─── argumentos de winget ───
    def _args_lista(self) -> list[str]:
        args = ["upgrade"]
        if self.chk_desconocidas.isChecked():
            args.append("--include-unknown")
        if self.chk_ancladas.isChecked():
            args.append("--include-pinned")
        return args + ["--accept-source-agreements", "--disable-interactivity"]

    @staticmethod
    def _args_show(p: dict) -> list[str]:
        return ["show", "--id", p["id"], "--exact", "--source", p["origen"], "--version", p["disponible"],
                "--accept-source-agreements", "--disable-interactivity"]

    def _args_actualizar(self, p: dict, opciones: dict | None = None, ubicacion: str | None = None) -> list[str]:
        opciones = opciones or self.opciones()
        args = ["upgrade", "--id", p["id"], "--exact", "--source", p["origen"]]
        if _parece_version(p["disponible"]) and p["disponible"] != "Unknown":
            args += ["--version", p["disponible"]]      # justo la versión que se revisó
        if ubicacion:
            args += ["--location", ubicacion]
        if p["desconocida"]:
            args.append("--include-unknown")
        if p["anclado"]:
            args.append("--include-pinned")
        modo = next((m for m in MODOS_INSTALACION if m[0] == opciones["modo"]), MODOS_INSTALACION[0])
        return args + modo[2] + ["--accept-package-agreements", "--accept-source-agreements",
                                 "--disable-interactivity"]

    # ─── lanzador de flujos (generadores que piden programas: winget o PowerShell) ───
    @staticmethod
    def _winget(winget: str, args: list[str], mostrar: bool, limite: float | None):
        return (*comando_winget(winget, args), mostrar, limite)

    @staticmethod
    def _powershell(script: str, limite: float | None):
        return (*comando_powershell(script), False, limite)

    def _iniciar_flujo(self, generador, modo: str, texto_estado: str, al_terminar=None):
        if self._flujo is not None:
            return
        self._flujo, self._modo_flujo, self._al_terminar = generador, modo, al_terminar
        self._abortado = self._detener = False
        self.salio_bien = True
        self._prefijo = ""
        self._set_ocupado(True)
        self.estado(texto_estado)
        self._reloj_fase.start()
        QTimer.singleShot(0, lambda: self._avanzar(None))

    def _avanzar(self, valor):
        if self._flujo is None:
            return
        try:
            paso = self._flujo.send(valor)
        except StopIteration:
            self._terminar_flujo()
            return
        except Exception as e:
            import traceback
            escribir_fallo(f"[Error en Actualizaciones]\n{traceback.format_exc()}")
            self.consola.agregar(f"Error interno: {type(e).__name__}: {e}", "error")
            self.salio_bien = False
            self._terminar_flujo()
            return
        # El turno evita que un temporizador o un hilo atrasado despierte a otro paso (u otro flujo)
        self._turno += 1
        turno = self._turno
        if isinstance(paso, Pausa):
            QTimer.singleShot(int(paso.segundos * 1000), lambda: turno == self._turno and self._avanzar(None))
            return
        if isinstance(paso, EnHilo):
            def trabajar(funcion=paso.funcion):
                try:
                    resultado = funcion()
                except Exception as e:
                    resultado = e
                self._resultado_hilo.emit(turno, resultado)
            threading.Thread(target=trabajar, daemon=True, name="flujo_actualizaciones").start()
            return
        programa, args, mostrar, limite = paso
        self._mostrar_salida, self._programa = mostrar, programa
        self._datos_ps, self._tiempo_agotado = None, False
        if limite:
            self._limite.start(int(limite * 1000))
        self._proceso.iniciar(programa, args)

    def _recibir_hilo(self, turno: int, resultado):
        if turno == self._turno:
            QTimer.singleShot(0, lambda: self._avanzar(resultado))

    def _proceso_terminado(self, codigo: int, arranco: bool):
        self._limite.stop()
        if self._mostrar_salida:
            self.consola.cerrar_linea()
        # La señal de Qt lo entrega como entero con signo: 0x8A150014 llega como -1978335212
        codigo &= 0xFFFFFFFF
        if not arranco:
            self.consola.agregar(f"No se pudo iniciar {self._programa}.", "error")
            codigo = 0xFFFFFFFF
        resultado = ResultadoProceso(codigo, list(self._proceso.lineas), self._datos_ps, arranco,
                                     self._abortado, self._tiempo_agotado)
        QTimer.singleShot(0, lambda: self._avanzar(resultado))

    def _limite_superado(self):
        self._tiempo_agotado = True
        self.consola.agregar("Se superó el tiempo máximo: se cancela este paso.", "aviso")
        self._proceso.matar()

    def _terminar_flujo(self):
        self._flujo = None
        self._en_curso = None
        self._reiniciar_servicios_al_salir()
        self._parar_preparacion()
        self._reloj_fase.stop()
        self._fase, self._prefijo = None, ""
        if self._abortado:
            self.salio_bien = False
            self.estado("Cancelado.")
        self._set_ocupado(False)
        accion, self._al_terminar = self._al_terminar, None
        if accion is not None:
            QTimer.singleShot(0, accion)

    def _set_ocupado(self, ocupado: bool):
        if ocupado:
            self.barra.setRange(0, 0)
        else:
            self.barra.setRange(0, 1)
            self.barra.setValue(1 if self.salio_bien else 0)
        self.lbl_porcentaje.setVisible(False)
        self._actualizar_botones()

    def detener_tras_actual(self):
        if self._flujo is not None:
            self._detener = True
            self.btn_detener.setEnabled(False)
            if self._carril.activo():
                self._carril.detener()          # ya no hace falta preparar los siguientes
            self.consola.agregar("Se detendrá al terminar el paquete actual.", "aviso")

    def _cancelar_confirmando(self):
        if self._flujo is None:
            return
        if self._en_curso is not None and not self.sin_dialogos:
            r = QMessageBox.question(
                self, APP_NOMBRE,
                f"Se está instalando «{self._en_curso['nombre']}». Cortarlo a la mitad puede dejar ese "
                "programa dañado.\n\n¿Cancelar ya? (Para no arriesgar, usa «Detener tras el actual»).")
            if r != QMessageBox.StandardButton.Yes:
                return
        self._abortado = True
        self.estado("Cancelando…")
        self._carril.detener()
        self._proceso.matar()

    # ─── salida de winget y de PowerShell ───
    def _linea_proceso(self, linea: str):
        if linea.startswith(MARCA_JSON):
            try:
                self._datos_ps = json.loads(linea[len(MARCA_JSON):])
            except ValueError:
                pass
            return
        if not self._mostrar_salida:
            return
        visible = linea.split("\r")[-1]            # lo que quedaría en pantalla tras los \r
        if RE_SOLO_GIRO.match(visible):
            return
        if "█" in visible or "▒" in visible:       # barra de progreso: a la barra, no al registro
            self._avance_proceso(visible)
            return
        self.consola.alimentar(visible + "\n")
        self._fase_por_linea(visible)
        if RE_HASH_OK.search(visible):
            self.consola.agregar("✓ SHA256 del instalador comprobado por winget: coincide con el manifiesto.", "ok")
            if self._en_curso is not None:
                self._en_curso["hash_winget"] = True

    # ─── flujos ───
    def analizar(self, actualizar_origenes: bool | None = None):
        if not ES_WINDOWS:
            self.error("winget solo existe en Windows.")
            return
        if actualizar_origenes is None:
            actualizar_origenes = self.chk_origenes.isChecked()
        self._iniciar_flujo(self._flujo_analizar(actualizar_origenes), "analizar", "Buscando actualizaciones…")

    def _flujo_analizar(self, actualizar_origenes: bool, reporte: dict | None = None):
        self.consola.agregar("Revisando que winget sea el original y sus orígenes oficiales…", "titulo")
        real, otro = ruta_winget()
        prueba = variable_de_prueba("UTILIDADES_WINGET_PRUEBA")
        datos = {"Winget": real, "Usado": prueba or real, "Prueba": bool(prueba), "Admin": es_administrador(),
                 "OtroWinget": otro}
        r = yield self._powershell(SCRIPT_APPX, 120)
        if r.abortado:
            return
        if r.datos is None:
            datos["AppxError"] = "PowerShell no respondió al revisar la firma de winget (¿lo bloqueó el antivirus?)"
            for linea in r.lineas[-5:]:
                self.consola.agregar(linea, "suave")
        else:
            datos["Appx"] = r.datos
        if datos["Usado"]:
            for clave, args in (("Version", ["--version"]), ("Ajustes", ["settings", "export"]),
                                ("Origenes", ["source", "export"])):
                r = yield self._winget(datos["Usado"], args, False, 60)
                if r.abortado:
                    return
                datos[clave] = ([x for x in r.lineas if x.strip().startswith("{")] if clave == "Origenes"
                                else r.texto.strip())
        # Quién firma el certificado HTTPS que llega (Microsoft, o un antivirus que inspecciona el tráfico)
        r = yield self._powershell(SCRIPT_TLS, 60)
        if r.abortado:
            return
        datos["Tls"] = r.datos
        seg = evaluar_seguridad(datos)
        self._seguridad = seg
        self._mostrar_seguridad(seg)
        for tipo, texto in seg["comprobaciones"]:
            self.consola.agregar(f"{ICONOS_TIPO[tipo]} {texto}", tipo if tipo != "info" else "suave")
        if not seg["winget"]:
            self.salio_bien = False
            return
        w = seg["winget"]

        if actualizar_origenes:
            args = ["source", "update", "--disable-interactivity"]
            self.consola.agregar("▶ " + comando_visible(args), "titulo")
            self.estado("Actualizando los orígenes de winget…")
            r = yield self._winget(w, args, True, 600)
            if r.abortado:
                return
            if r.codigo == 0:
                self._origenes_actualizados = time.strftime("%H:%M")
                self.consola.agregar("Orígenes al día: el análisis usa el catálogo más reciente.", "ok")
            else:
                self.consola.agregar(f"No se pudieron actualizar los orígenes ({codigo_hex(r.codigo)}); "
                                     "se usará el catálogo que ya tenías.", "aviso")
            self._mostrar_seguridad(seg)

        args = self._args_lista()
        self.consola.agregar("▶ " + comando_visible(args), "titulo")
        self.estado("Buscando actualizaciones…")
        r = yield self._winget(w, args, True, 600)
        if r.abortado:
            return
        nombres = set(seg["origenes"])
        implicitos = [n for n, o in seg["origenes"].items() if not o.get("Explicit")]
        filas = parsear_lista_winget(r.texto, nombres, implicitos[0] if len(implicitos) == 1 else None)
        for linea in r.lineas:
            if any(linea.rstrip().endswith(": " + n) for n in nombres) and not RE_GUIONES_WINGET.match(linea):
                self.consola.agregar(f"Aviso de winget: {linea.strip()}", "aviso")

        anclados = ""
        if filas:
            r2 = yield self._winget(w, ["pin", "list", "--accept-source-agreements", "--disable-interactivity"],
                                    False, 120)
            if r2.abortado:
                return
            anclados = r2.texto
        self._cargar_paquetes(filas, anclados, seg)
        if not filas:
            if r.codigo in (0, 0x8A15002B):
                self.consola.agregar("✓ Todo al día: winget no encontró actualizaciones.", "ok")
            else:
                self.salio_bien = False
                self.consola.agregar(f"No se pudo leer la lista de winget ({codigo_hex(r.codigo)}). "
                                     "Revisa su salida arriba.", "error")
        else:
            lote = [p for p in self._paquetes.values() if p["grupo"] == "lote"]
            manual = [p for p in self._paquetes.values() if p["grupo"] == "manual"]
            marcados = [p for p in lote if p["desconocida"] or p["anclado"]]
            self.consola.agregar(f"{len(filas)} actualizaciones: {len(lote)} del repositorio oficial"
                                 + (f" ({len(marcados)} marcadas)" if marcados else "")
                                 + f", {len(manual)} para revisión manual.", "ok")
        if reporte is not None:
            self._completar_reporte(reporte)
        self.estado("Listo." if self.salio_bien else "Terminó con avisos.")

    def verificar_seleccion(self):
        claves = self._claves_a_usar("verificar")
        if claves is None:
            return
        if not claves:
            self.error("Marca al menos un paquete.")
            return
        con_firma = self.chk_firma.isChecked()
        self._iniciar_flujo(self._flujo_verificar(claves, con_firma), "verificar", "Verificando…")

    def _flujo_verificar(self, claves: list[str], con_firma: bool):
        self.consola.agregar(f"Verificando {len(claves)} paquete(s)…", "titulo")
        for i, clave in enumerate(claves, 1):
            if self._abortado or self._detener:
                return
            p = self._paquetes.get(clave)
            if p is None:
                continue
            self._empezar_paso(f"[{i}/{len(claves)}] {p['nombre']}", "Leyendo el manifiesto (winget show)…")
            yield from self._pasos_verificar(p, con_firma, estricto=p["grupo"] == "lote")
        self.estado("Verificación terminada.")

    def _pasos_verificar(self, p: dict, con_firma: bool, estricto: bool, guardar: bool = False,
                         fondo: bool = False):
        """
        Devuelve True si el paquete se puede instalar (con estricto=False, solo informa).
        guardar: lo que se descargue se deja para que «winget upgrade» no lo vuelva a bajar.
        fondo: corre en segundo plano (CarrilFondo): no toca la barra ni el estado, y descarga por
        adelantado aunque no haya que revisar la firma.
        """
        w = self._seguridad["winget"]
        fase = (lambda *_: None) if fondo else self._poner_fase
        args = self._args_show(p)
        self.consola.agregar(f"🔍 {p['nombre']}: " + comando_visible(args), "suave")
        r = yield self._winget(w, args, False, 180)
        if r.abortado:
            return False
        info = parsear_show(r.texto, p["id"])
        v = p["verif"]
        for clave in ("github", "incompatible", "firma", "riesgos", "como"):
            v.pop(clave, None)
        v.update(info)
        v["show"] = r.texto
        v["manifiesto"] = evaluar_manifiesto(info, r.codigo, estricto)
        componer_verificacion(v)
        tipo_m, texto_m = v["manifiesto"]
        self.consola.agregar(f"{ICONOS_TIPO[tipo_m]} {p['nombre']}: {texto_m}"
                             + (f" · editor: {info['editor']}" if info.get("editor") else "")
                             + (f"\n   SHA256 {info['sha256']}\n   {info['url']}" if info.get("sha256") else ""),
                             tipo_m)
        self._refrescar_fila(p)
        if v["tipo"] == "error":
            return False

        # Segunda fuente del SHA256: el que GitHub calculó cuando el autor subió el archivo a la release
        if self.chk_github.isChecked() and info.get("sha256") and RE_GITHUB_RELEASE.match(info.get("url") or ""):
            fase("github", "Comparando el SHA256 con el que publica GitHub…", None)
            gh = yield EnHilo(lambda: digest_de_github(info["url"]))
            if self._abortado:
                return False
            v["github"] = evaluar_github(gh, info["sha256"])
            self.consola.agregar(f"{ICONOS_TIPO[v['github'][0]]} {p['nombre']}: {v['github'][1]}",
                                 v["github"][0] if v["github"][0] != "info" else "suave")
            componer_verificacion(v)
            self._refrescar_fila(p)
            if v["tipo"] == "error":
                return False

        # ¿winget puede pasar de lo instalado a lo que ofrece? (de MSIX a MSI/EXE, o al revés, no puede)
        fase("detalles", "Leyendo cómo está instalado (winget list --details)…", None)
        detalles = yield from self._detalles_instalado(w, p)
        if self._abortado:
            return False
        motivo = motivo_no_aplicable(detalles.get("categoria"), info.get("tipo_instalador"), p["id"], seguro=True)
        if motivo:
            v["incompatible"] = motivo
            self.consola.agregar(f"⚠ {p['nombre']}: {motivo}", "aviso")
            componer_verificacion(v)
            self._refrescar_fila(p)

        # ¿Cómo actualiza? (manifiesto de winget-pkgs): desinstalar antes, permisos de administrador, conda
        fase("detalles", "Leyendo cómo actualiza su instalador (manifiesto de winget-pkgs)…", None)
        como = yield from self._como_actualiza(w, p)
        if self._abortado:
            return False
        riesgos = []
        if como.get("conda") and not es_distribucion_conda(p["id"]):
            riesgos.append(("error" if estricto else "aviso", MOTIVO_CONDA))
        elif como.get("desinstala_antes"):
            riesgos.append(("aviso", "Al actualizar, winget DESINSTALA primero la versión que tienes: si la nueva "
                                     "falla, te quedas sin el programa (se pregunta antes de hacerlo)"))
        if como.get("eleva") and not self.es_admin:
            riesgos.append(("aviso", "Su instalador necesita permisos de administrador: abre la app como administrador"))
        if riesgos:
            v["riesgos"] = riesgos
            for tipo, texto in riesgos:
                self.consola.agregar(f"{ICONOS_TIPO[tipo]} {p['nombre']}: {texto}", tipo)
            componer_verificacion(v)
            self._refrescar_fila(p)
            if v["tipo"] == "error":
                return False

        if p["origen"] in ORIGENES_EN_LOTE and (con_firma or (fondo and self._vale_descargar(p))):
            ok = yield from self._descargar_y_revisar(p, con_firma, guardar, fondo)
            if not ok:
                return False
        return True

    def _vale_descargar(self, p: dict) -> bool:
        """¿Sirve bajarlo por adelantado? (winget no usa la descarga de un MSIX ni se actualiza conda así)."""
        v = p["verif"]
        if p["origen"] not in ORIGENES_EN_LOTE or es_distribucion_conda(p["id"]) or (v.get("como") or {}).get("conda"):
            return False
        if tipo_base(v.get("tipo_instalador")) in TIPOS_MSIX:
            return False
        guardado = p.get("descargado")
        return not (guardado and os.path.isfile(guardado["ruta"]))

    def _descargar_y_revisar(self, p: dict, con_firma: bool, guardar: bool, fondo: bool = False):
        """
        «winget download» a una carpeta temporal (winget comprueba el SHA256 al descargar).
        con_firma: PowerShell revisa la firma y recalcula el SHA256; devuelve False si no pasa.
        guardar: deja el instalador donde «winget upgrade» lo reutiliza (p["descargado"]).
        La carpeta temporal se borra siempre, aunque se cancele.
        """
        w = self._seguridad["winget"]
        v = p["verif"]
        fase = (lambda *_: None) if fondo else self._poner_fase
        carpeta = Path(tempfile.mkdtemp(prefix="utilidades_winget_"))
        firma = None
        codigo = None
        try:
            # El mismo ámbito y arquitectura que lo instalado: así se baja el instalador que usará «upgrade»
            detalles = p.get("instalado") or {}
            ambito = {"machine": "machine", "user": "user"}.get((detalles.get("ambito") or "").lower())
            arquitectura = (detalles.get("arquitectura") or "").lower()
            filtros = (["--scope", ambito] if ambito else []) + (
                ["--architecture", arquitectura] if arquitectura in ("x86", "x64", "arm", "arm64") else [])
            for intento in (filtros, []):
                args = (["download", "--id", p["id"], "--exact", "--source", p["origen"], "--version", p["disponible"]]
                        + intento + ["--download-directory", str(carpeta), "--accept-package-agreements",
                                     "--accept-source-agreements", "--disable-interactivity"])
                self.consola.agregar(f"⬇ {p['nombre']}: " + comando_visible(args), "suave")
                if not fondo:
                    self._empezar_paso(self._prefijo or p["nombre"], "Descargando el instalador para revisar su firma…"
                                       if con_firma else "Descargando el instalador…")
                r = yield self._winget(w, args, True, 1800)
                if r.abortado or r.tiempo_agotado:
                    return False
                if r.codigo != 0x8A150010 or not intento:      # 0x8A150010: ningún instalador con esos filtros
                    break
            codigo = r.codigo
            if r.codigo == 0:
                archivos = [f for f in carpeta.rglob("*")
                            if f.is_file() and f.suffix.lower() not in (".yaml", ".yml")]
                archivo = max(archivos, key=lambda f: f.stat().st_size, default=None)
                if archivo is not None and con_firma:
                    # Lo que Get-AuthenticodeSignature no sabe leer: lo de dentro de un zip/nupkg, o un MSIX
                    interno = {}
                    if archivo.suffix.lower() in EXT_COMPRIMIDOS + EXT_PAQUETE_MSIX:
                        fase("firma", f"Abriendo «{archivo.name}» para revisar lo de dentro…", None)
                        interno = yield EnHilo(lambda: preparar_revision_interna(archivo, carpeta))
                        if self._abortado:
                            return False
                        if isinstance(interno, Exception):
                            self.consola.agregar(f"No se pudo abrir «{archivo.name}» para revisar lo de dentro: "
                                                 f"{interno}", "aviso")
                            interno = {}
                    internos = interno.get("internos") or []
                    extra = (f" y de los {len(internos)} instalador(es) de dentro" if internos
                             else " y la firma del paquete MSIX" if interno.get("msix") else "")
                    self.consola.agregar(f"🔏 {p['nombre']}: Get-AuthenticodeSignature y Get-FileHash "
                                         f"de «{archivo.name}»{extra}", "suave")
                    fase("firma", "Revisando la firma digital (PowerShell)…", None)
                    r2 = yield self._powershell(script_firma_archivo(str(archivo), [x[0] for x in internos],
                                                                     interno.get("msix")), 300)
                    if r2.abortado:
                        return False
                    firma = dict(r2.datos or {"Estado": "SinRespuesta"}, Archivo=archivo.name,
                                 Bytes=archivo.stat().st_size)
                    datos_internos = firma.get("Internos")
                    if isinstance(datos_internos, dict):         # PowerShell 5.1 devuelve uno solo sin lista
                        firma["Internos"] = datos_internos = [datos_internos]
                    for dato, (_, nombre) in zip(datos_internos or [], internos):
                        if isinstance(dato, dict):
                            dato["Nombre"] = nombre
                if archivo is not None and guardar:
                    guardado = yield EnHilo(lambda: guardar_para_winget(archivo, p["id"], p["disponible"]))
                    if self._abortado:
                        return False
                    if isinstance(guardado, dict):
                        previo = p.get("descargado")
                        if previo and previo["ruta"] != guardado["ruta"]:
                            borrar_guardado_winget(previo)
                        p["descargado"] = guardado
                    elif isinstance(guardado, Exception):
                        self.consola.agregar(f"No se pudo dejar la descarga de {p['nombre']} lista para winget "
                                             f"({guardado}): la bajará otra vez al instalar.", "suave")
            elif not con_firma:
                self.consola.agregar(f"No se pudo descargar {p['nombre']} por adelantado ({codigo_hex(r.codigo)}): "
                                     "winget lo descargará al instalar.", "suave")
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)
        if not con_firma:
            return True
        tipo, texto = evaluar_firma(firma, v.get("sha256"), codigo)
        if codigo == CODIGO_SHA_DISTINTO:
            texto += explicar_enlace_fijo(v.get("url"), p["disponible"])
        v["firma"] = {"tipo": tipo, "texto": texto, "datos": firma}
        if tipo == "sin_firma" and p["id"].lower() in self._sin_firma_aceptados():
            self._aplicar_sin_firma_aceptado(p)
        else:
            componer_verificacion(v)
        tipo, texto = v["firma"]["tipo"], v["firma"]["texto"]
        self.consola.agregar(f"{ICONOS_TIPO[tipo]} {p['nombre']}: {texto}"
                             + (f" (emitido por {nombre_del_certificado((firma or {}).get('Emisor'))})"
                                if tipo == "ok" and (firma or {}).get("Estado") == "Valid" else ""),
                             tipo if tipo != "sin_firma" else "aviso")
        self._refrescar_fila(p)
        return not (tipo == "error" or (tipo == "sin_firma" and self.chk_sin_firma.isChecked()))

    def actualizar_seleccionadas(self):
        if not self._seguridad or not self._seguridad.get("genuino"):
            self.error("No se pudo confirmar que winget sea el original de Microsoft: no se actualizará nada.")
            return
        if not self._seguridad.get("hash_obligatorio"):
            self.error("La comprobación de SHA256 de winget está desactivada (InstallerHashOverride). "
                       "Desactiva esa opción antes de actualizar en lote.")
            return
        claves = self._claves_a_usar("actualizar")
        if claves is None:
            return
        if not claves:
            self.error("Marca al menos un paquete.")
            return
        opciones = self.opciones()
        lineas = [f"• {self._paquetes[c]['nombre']}: {self._paquetes[c]['instalada']} → "
                  f"{self._paquetes[c]['disponible']}" for c in claves[:12]]
        if len(claves) > 12:
            lineas.append(f"… y {len(claves) - 12} más")
        aviso = self._aviso_finalizar(opciones)
        if not self._confirmar_inicio(f"Se van a actualizar {len(claves)} programa(s), uno por uno:\n\n"
                                      + "\n".join(lineas)
                                      + ("" if aviso else "\n\nCierra esos programas antes de empezar."), aviso):
            return
        self._iniciar_flujo(self._flujo_actualizar(claves, opciones), "actualizar", "Actualizando…",
                            al_terminar=self._al_terminar_actualizacion)

    def _flujo_actualizar(self, claves: list[str], opciones: dict):
        w = self._seguridad["winget"]
        reporte = {"inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "orden": list(claves), "filas": {}}
        for c in claves:
            p = self._paquetes[c]
            reporte["filas"][c] = {"nombre": p["nombre"], "id": p["id"], "origen": p["origen"],
                                   "antes": p["instalada"], "objetivo": p["disponible"], "despues": "",
                                   "tipo": "pendiente", "texto": "No se ejecutó.", "codigo": None,
                                   "hash": False, "verificacion": ""}
            self._poner_estado(p, "pendiente", "En cola")
        self._reporte = reporte
        total = len(claves)
        # Mientras se instala uno, otro carril va verificando y descargando los siguientes
        self._preparados, self._fondo_en, self._indice_instalando = {}, None, -1
        if opciones["preparar_en_paralelo"] and total > 1:
            self._carril.iniciar(self._flujo_preparar(claves, opciones))
        prefijo = ""
        for i, clave in enumerate(claves, 1):
            # Los servicios que se detuvieron para el paquete anterior vuelven a iniciarse (también si se omitió)
            yield from self._reiniciar_servicios(prefijo)
            p = self._paquetes[clave]
            fila = reporte["filas"][clave]
            self._indice_instalando = i - 1
            if self._abortado:
                break
            if self._detener:
                fila["tipo"], fila["texto"] = "omitido", "Detenido antes de empezar."
                self._poner_estado(p, "omitido", "Omitido (detenido)")
                continue
            prefijo = f"[{i}/{total}] {p['nombre']}"

            # 0. Si se está preparando en segundo plano, se espera a que acabe (la barra muestra su descarga)
            if self._fondo_en == clave:
                self._empezar_paso(prefijo, "Terminando de prepararlo (verificar y descargar)…")
                self._siguiendo_fondo = True
                while self._fondo_en == clave and not self._abortado:
                    yield Pausa(0.5)
                self._siguiendo_fondo = False
                if self._abortado:
                    break

            # 1. Verificación previa (si ya se hizo en segundo plano, se usa su resultado)
            v = p["verif"]
            preparado = self._preparados.get(clave) or {}
            if preparado.get("verifico") or self._necesita_verificar(p, opciones):
                if preparado.get("verifico"):
                    ok = preparado["ok"]
                else:
                    self._poner_estado(p, "info", "Verificando…")
                    self._empezar_paso(prefijo, "Leyendo el manifiesto (winget show)…")
                    ok = yield from self._pasos_verificar(p, opciones["comprobar_firma"],
                                                          estricto=p["grupo"] == "lote", guardar=True)
                    if self._abortado:
                        break
                if not ok:
                    fila["tipo"], fila["texto"] = "omitido", f"No pasó la verificación: {v.get('texto')}"
                    fila["verificacion"] = v.get("texto") or ""
                    self._poner_estado(p, "omitido", "Omitido: no pasó la verificación")
                    if opciones["detener_si_falla"]:
                        self._detener = True
                    continue
            elif v.get("tipo") == "error" and p["grupo"] == "lote":
                fila["tipo"], fila["texto"] = "omitido", f"No pasó la verificación: {v.get('texto')}"
                self._poner_estado(p, "omitido", "Omitido: no pasó la verificación")
                continue
            fila["verificacion"] = v.get("texto") or ""
            if v.get("incompatible"):       # ya se sabe que winget no puede: no se cierra nada para intentarlo
                fila["tipo"], fila["texto"] = "omitido", f"Omitido: {v['incompatible']}"
                self._poner_estado(p, "omitido", "Omitido: winget no puede actualizarlo")
                self.consola.agregar(f"↷ {p['nombre']}: {v['incompatible']}", "aviso")
                continue

            # 2. ¿Está abierto? (el instalador fallaría o dejaría la actualización a medias)
            p.pop("abierto_por", None)
            p.pop("finalizados", None)
            if opciones["avisar_abiertos"]:
                respuesta = yield from self._revisar_abiertos(w, p, prefijo, opciones["finalizar_abiertos"])
                if self._abortado:
                    break
                if respuesta == "omitir":
                    fila["tipo"], fila["texto"] = "omitido", f"Omitido: estaba en uso por {p.get('abierto_por')}."
                    self._poner_estado(p, "omitido", "Omitido: estaba abierto")
                    continue
            # 3. ¿winget lo desinstalará antes de instalar la nueva? Si falla, te quedarías sin el programa
            self._empezar_paso(prefijo, "Leyendo cómo actualiza su instalador…")
            como = yield from self._como_actualiza(w, p)
            if self._abortado:
                break
            if como.get("conda") or es_distribucion_conda(p["id"]):
                fila["tipo"], fila["texto"] = "omitido", f"Omitido: {MOTIVO_CONDA}"
                self._poner_estado(p, "omitido", "Omitido: distribución de conda")
                self.consola.agregar(f"↷ {p['nombre']}: {MOTIVO_CONDA}", "aviso")
                continue
            if como.get("desinstala_antes"):
                self.consola.agregar(f"⚠ {p['nombre']}: winget desinstala primero la versión que tienes "
                                     "(UpgradeBehavior: uninstallPrevious).", "aviso")
                if not self._confirmar_desinstala_antes(p, como):
                    fila["tipo"], fila["texto"] = "omitido", ("Omitido: winget lo desinstalaría antes de instalar la "
                                                              "nueva y, si fallaba, te quedabas sin el programa.")
                    self._poner_estado(p, "omitido", "Omitido: se desinstalaría antes")
                    continue
            # 4. Si Windows Installer está ocupado con otra instalación, se espera (si no, falla con 1618)
            yield from self._esperar_windows_installer(prefijo)
            if self._abortado:
                break

            # 5. Actualización
            args = self._args_actualizar(p, opciones)
            self.consola.agregar(f"▶ [{i}/{total}] {p['nombre']}: {p['instalada']} → {p['disponible']}", "titulo")
            self.consola.agregar(comando_visible(args), "suave")
            guardado = p.get("descargado")
            if guardado and os.path.isfile(guardado["ruta"]):
                self.consola.agregar("⚡ Su instalador ya está descargado: winget lo usa sin volver a bajarlo si es el "
                                     "que elige (antes comprueba otra vez su SHA256).", "suave")
            self._poner_estado(p, "info", "Actualizando…")
            self._empezar_paso(prefijo, f"Preparando {version_visible(p['instalada'])} → {p['disponible']}…",
                               instala=True)
            p["hash_winget"] = False
            self._hubo_descarga = False
            self._en_curso = p
            limite = opciones["tiempo_max"] * 60 if opciones["tiempo_max"] else None
            r = yield self._winget(w, args, True, limite)
            self._en_curso = None
            if guardado and p["hash_winget"] and not self._hubo_descarga:
                fila["descarga_previa"] = True
                self.consola.agregar("⚡ winget usó la descarga hecha por adelantado.", "ok")
            if r.codigo == 0x8A15005F and not (r.abortado or r.tiempo_agotado):
                # Algunos instaladores (ej. Battle.net) piden la carpeta: se usa en la que ya está instalado
                ubicacion = yield from self._ubicacion_instalada(w, p)
                if ubicacion and not self._abortado:
                    self.consola.agregar(f"winget pide la carpeta de instalación: se reintenta con la que ya "
                                         f"tiene ({ubicacion}).", "aviso")
                    args = self._args_actualizar(p, opciones, ubicacion)
                    self.consola.agregar(comando_visible(args), "suave")
                    fila["ubicacion"] = ubicacion
                    self._empezar_paso(prefijo, "Reintentando en la carpeta donde ya está instalado…", instala=True)
                    self._en_curso = p
                    r = yield self._winget(w, args, True, limite)
                    self._en_curso = None
            # Chocó con otra instalación MSI que empezó justo entonces: se espera a que acabe y se reintenta
            for intento in (1, 2):
                if r.codigo != 0x8A150102 or r.abortado or r.tiempo_agotado or self._abortado:
                    break
                self.consola.agregar(f"Chocó con otra instalación de Windows Installer: se reintenta ({intento}/2) "
                                     "cuando termine.", "aviso")
                yield from self._esperar_windows_installer(prefijo)
                self._empezar_paso(prefijo, f"Esperando unos segundos antes de reintentar ({intento}/2)…")
                yield Pausa(8)
                if self._abortado:
                    break
                self._empezar_paso(prefijo, f"Reintentando ({intento}/2)…", instala=True)
                self._en_curso = p
                r = yield self._winget(w, args, True, limite)
                self._en_curso = None
                fila["reintentos"] = intento
            if msi_se_nego_por_usuario(r, p, v) and not self._abortado:
                self.consola.agregar("Su instalador nuevo va, si no se le dice otra cosa, «solo para tu usuario», y tú "
                                     "lo tienes para todos los usuarios: se reintenta diciéndoselo (ALLUSERS=1).", "aviso")
                args = args + ["--custom", "ALLUSERS=1"]
                self.consola.agregar(comando_visible(args), "suave")
                self._empezar_paso(prefijo, "Reintentando para todos los usuarios…", instala=True)
                self._en_curso = p
                r = yield self._winget(w, args, True, limite)
                self._en_curso = None
                fila["ajuste"] = "instalado para todos los usuarios, como ya lo tenías"
            if r.codigo == CODIGO_PORTABLE_ADMIN and self.es_admin and not (r.abortado or r.tiempo_agotado
                                                                           or self._abortado):
                self.consola.agregar("Es un programa portable de tu usuario y winget no lo actualiza con permisos de "
                                     "administrador: se reintenta sin ellos (a través del Explorador de Windows).",
                                     "aviso")
                self._empezar_paso(prefijo, "Reintentando sin permisos de administrador…", instala=True)
                self._en_curso = p
                r = yield from self._winget_sin_admin(w, args, limite)
                self._en_curso = None
                fila["ajuste"] = "sin permisos de administrador, como pide winget"
            motivo = None
            if r.codigo == 0x8A15002B and not (r.abortado or r.tiempo_agotado or self._abortado):
                detalles = yield from self._detalles_instalado(w, p)
                motivo = v.get("incompatible") or motivo_no_aplicable(
                    detalles.get("categoria"), v.get("tipo_instalador"), p["id"], seguro=False)
            fila["hash"] = bool(p.get("hash_winget"))
            if r.tiempo_agotado:
                fila["tipo"], fila["texto"] = "error", f"Tiempo agotado ({opciones['tiempo_max']} min): se canceló."
            elif r.abortado:
                fila["tipo"], fila["texto"] = "cancelado", "Cancelado mientras se instalaba."
            else:
                tipo, texto = describir_codigo_winget(r.codigo)
                if tipo is None:        # código que no está en la tabla: se le pregunta a winget
                    r2 = yield self._winget(w, ["error", codigo_hex(r.codigo)], False, 60)
                    explicacion = [x.strip() for x in r2.lineas if x.strip()]
                    tipo = "error"
                    if len(explicacion) >= 2:
                        texto = f"{explicacion[1]} ({codigo_hex(r.codigo)})"
                if motivo:
                    texto = f"No hay una actualización aplicable. {motivo}"
                if r.codigo == CODIGO_SHA_DISTINTO:
                    texto += explicar_enlace_fijo(v.get("url"), p["disponible"])
                if p.get("abierto_por") and r.codigo in CODIGOS_PROGRAMA_ABIERTO:
                    texto += f" Estaba en uso por: {p['abierto_por']}."
                if p.get("finalizados"):
                    texto += f" (Antes se cerraron: {', '.join(p['finalizados'])}.)"
                    fila["finalizados"] = list(p["finalizados"])
                if fila.get("reintentos") and tipo in ("ok", "reinicio"):
                    texto += f" (a la {fila['reintentos'] + 1}.ª: antes chocó con otra instalación)"
                if fila.get("ajuste") and tipo in ("ok", "reinicio"):
                    texto += f" ({fila['ajuste']})"
                salida_instalador = codigo_salida_instalador(r.texto) if tipo == "error" else None
                if salida_instalador is not None:
                    texto += f" Código de salida del instalador: {salida_instalador}."
                    fila["salida_instalador"] = salida_instalador
                carpeta = (p.get("instalado") or {}).get("carpeta")
                if tipo == "error" and como.get("desinstala_antes") and carpeta and not os.path.isdir(carpeta):
                    # winget desinstaló la anterior y la nueva no se instaló: dilo claro y cómo reinstalarlo
                    reinstalar = comando_visible(["install", "--id", p["id"], "--exact", "--source", p["origen"]]
                                                 + (["--scope", "machine"] if como.get("ambito") == "machine" else []))
                    texto = (f"Se DESINSTALÓ la versión anterior y la nueva no se instaló: «{p['nombre']}» ya no está "
                             f"instalado ({carpeta} ya no existe). {texto} Para reinstalarlo: {reinstalar}")
                    fila["desinstalado"] = True
                fila["tipo"], fila["texto"], fila["codigo"] = tipo, texto, r.codigo
            self._poner_estado(p, fila["tipo"], fila["texto"])
            self.consola.agregar(f"{ICONOS_TIPO.get(fila['tipo'], '•')} {p['nombre']}: {fila['texto']}",
                                 {"ok": "ok", "reinicio": "ok", "error": "error"}.get(fila["tipo"], "aviso"))
            if fila["tipo"] == "error":
                self.salio_bien = False
                if opciones["detener_si_falla"]:
                    self._detener = True
                    self.consola.agregar("Se detiene: falló una actualización y la opción lo pide.", "aviso")
            if self._abortado:
                break
        yield from self._reiniciar_servicios(prefijo)
        self._parar_preparacion()
        for clave in claves:
            fila = reporte["filas"][clave]
            if fila["tipo"] == "pendiente":
                fila["tipo"], fila["texto"] = "cancelado", "Cancelado antes de empezar."
                if clave in self._paquetes:
                    self._poner_estado(self._paquetes[clave], "cancelado", "Cancelado")
        self.barra.setRange(0, 0)
        if opciones["reanalizar"] and not self._abortado:
            self.consola.agregar("Comprobando cómo quedaron las versiones…", "titulo")
            yield from self._flujo_analizar(False, reporte)
        else:
            self._completar_reporte(reporte, comprobado=False)
        reporte["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
        if opciones["guardar_reporte"] or self.chk_apagar.isChecked():
            self._guardar_reporte(reporte)

    @staticmethod
    def _necesita_verificar(p: dict, opciones: dict) -> bool:
        v = p["verif"]
        falta_firma = opciones["comprobar_firma"] and not v.get("firma") and p["origen"] in ORIGENES_EN_LOTE
        return bool((opciones["verificar_antes"] and v.get("tipo") is None) or falta_firma)

    def _winget_sin_admin(self, w: str, args: list[str], limite: float | None):
        """El mismo winget, pero lanzado por el Explorador (que corre sin permisos de administrador)."""
        privada = Path(tempfile.mkdtemp(prefix="utilidades_"))
        carpeta = None
        try:
            try:
                carpeta = carpeta_para_explorador()
                (carpeta / "orden.cmd").write_text(orden_sin_admin(w, args, carpeta), encoding="utf-8", newline="")
            except (OSError, ValueError) as e:
                self.consola.agregar(f"No se pudo preparar: {e}", "aviso")
                return ResultadoProceso(CODIGO_PORTABLE_ADMIN, [], None, True, False, False)
            r = yield (*comando_powershell(script_sin_admin(carpeta, privada)), True, limite)
            if r.abortado or r.tiempo_agotado:          # PowerShell solo miraba: hay que cortar a winget aparte
                try:
                    pid = int((privada / "pid.txt").read_text(encoding="ascii", errors="ignore").strip())
                    subprocess.run([os.path.join(os.path.dirname(CMD), "taskkill.exe"), "/T", "/F", "/PID", str(pid)],
                                   stdin=subprocess.DEVNULL, capture_output=True, creationflags=FLAGS_SIN_VENTANA,
                                   timeout=10)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
            return r
        finally:
            for x in (carpeta, privada):
                if x is not None:
                    shutil.rmtree(x, ignore_errors=True)

    def _siguiente_a_preparar(self, claves: list[str], opciones: dict) -> str | None:
        """El primero sin preparar de los que vienen (como mucho ADELANTO_PREPARACION por delante)."""
        inicio = self._indice_instalando + 1
        for clave in claves[inicio:inicio + ADELANTO_PREPARACION]:
            if clave in self._preparados:
                continue
            p = self._paquetes.get(clave)
            if p is None or p.get("id_cortado") or (p["verif"].get("tipo") == "error" and p["grupo"] == "lote") \
                    or not (self._necesita_verificar(p, opciones) or self._vale_descargar(p)):
                self._preparados[clave] = {"verifico": False, "ok": None}      # no hay nada que adelantar
                continue
            return clave
        return None

    def _flujo_preparar(self, claves: list[str], opciones: dict):
        """
        Segundo plano del lote: verifica y descarga los que vienen mientras se instala otro. No instala
        ni pregunta nada (las preguntas y la instalación van en el flujo principal, de una en una).
        """
        w = self._seguridad["winget"]
        while not (self._abortado or self._detener):
            clave = self._siguiente_a_preparar(claves, opciones)
            if clave is None:
                if all(c in self._preparados for c in claves[self._indice_instalando + 1:]):
                    return
                yield Pausa(1)          # ya hay bastantes preparados: espera a que se instale el actual
                continue
            p = self._paquetes[clave]
            verificar = self._necesita_verificar(p, opciones)
            self._fondo_en, self._pct_fondo = clave, -1
            terminado = False
            try:
                self._poner_estado(p, "info", "Preparando en segundo plano…")
                self.consola.agregar(f"⇣ {p['nombre']}: se prepara en segundo plano ("
                                     + ("verificar y descargar" if verificar else "descargar") + ").", "suave")
                if verificar:
                    ok = yield from self._pasos_verificar(p, opciones["comprobar_firma"], estricto=p["grupo"] == "lote",
                                                          guardar=True, fondo=True)
                else:
                    yield from self._detalles_instalado(w, p)
                    ok = yield from self._descargar_y_revisar(p, False, True, fondo=True)
                terminado = not (self._abortado or self._carril.abortado)
            finally:
                self._fondo_en = None
                if terminado:
                    self._preparados[clave] = {"verifico": verificar, "ok": ok}
                else:
                    # Se cortó a medias: el flujo principal lo verificará entero
                    self._preparados[clave] = {"verifico": False, "ok": None}
                    if verificar:
                        p["verif"].pop("tipo", None)
                    if self._reporte and self._reporte["filas"].get(clave, {}).get("tipo") == "pendiente":
                        self._poner_estado(p, "pendiente", "En cola")
            listo = (["verificado"] if verificar else []) + (["descargado"] if p.get("descargado") else [])
            if ok:
                self._poner_estado(p, "pendiente", "En cola · " + " y ".join(listo) if listo else "En cola")
            else:
                self._poner_estado(p, "aviso", "En cola · no pasó la verificación (se omitirá)")

    def _parar_preparacion(self):
        """Corta el segundo plano y borra lo descargado por adelantado que winget no llegó a usar."""
        self._carril.detener()
        self._fondo_en, self._siguiendo_fondo = None, False
        for p in self._paquetes.values():
            borrar_guardado_winget(p.pop("descargado", None))

    def _ubicacion_instalada(self, w: str, p: dict):
        detalles = yield from self._detalles_instalado(w, p)
        return detalles.get("ubicacion") or detalles.get("carpeta")

    def _detalles_instalado(self, w: str, p: dict):
        """«winget list --id X --details» (una vez por análisis): carpeta, tipo de instalador, identificador local."""
        if p.get("instalado") is None:
            args = ["list", "--id", p["id"], "--exact", "--details", "--accept-source-agreements",
                    "--disable-interactivity"]
            self.consola.agregar(comando_visible(args), "suave")
            r = yield self._winget(w, args, False, 120)
            if r.abortado:
                return {}
            p["instalado"] = leer_detalles_instalado(r.texto) if r.codigo == 0 else {}
        return p["instalado"]

    def _como_actualiza(self, w: str, p: dict):
        """
        Del manifiesto en winget-pkgs, para el ámbito y la arquitectura que tienes instalados: si winget
        desinstalará la versión anterior antes de instalar, si el instalador pide administrador y si
        trae conda. {} si no se pudo saber. Se guarda en la verificación del paquete.
        """
        v = p["verif"]
        if v.get("como") is not None:
            return v["como"]
        detalles = yield from self._detalles_instalado(w, p)
        version = p["disponible"]
        manifiesto = yield EnHilo(lambda: manifiesto_instalador(p["id"], version))
        if isinstance(manifiesto, Exception) or manifiesto is None:
            if isinstance(manifiesto, Exception):
                self.consola.agregar(f"No se pudo leer el manifiesto de {p['nombre']} en winget-pkgs ({manifiesto}).",
                                     "suave")
            v["como"] = {}
            return v["como"]
        aplicables = instaladores_aplicables(manifiesto, detalles.get("ambito"), detalles.get("arquitectura"))
        comportamientos = {(i.get("UpgradeBehavior") or "install") for i in aplicables}
        v["como"] = {"desinstala_antes": "uninstallPrevious" in comportamientos,
                     "eleva": any(i.get("ElevationRequirement") == "elevationRequired" for i in aplicables),
                     "conda": "conda" in [c.lower() for c in manifiesto["comandos"]],
                     "ambito": detalles.get("ambito")}
        return v["como"]

    def _confirmar_desinstala_antes(self, p: dict, como: dict) -> bool:
        """winget va a desinstalar la versión actual antes de instalar la nueva: ¿seguir? (no, por defecto)."""
        if self.sin_dialogos:
            return False
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setWindowTitle(APP_NOMBRE)
        caja.setText(f"Para actualizar «{p['nombre']}», winget primero DESINSTALA la versión que tienes "
                     f"({version_visible(p['instalada'])}) y después instala la {p['disponible']}.\n\n"
                     "Si el instalador nuevo falla, el programa se queda desinstalado.")
        caja.setInformativeText("Su instalador necesita permisos de administrador: si no abriste la app como "
                                "administrador, es más probable que falle." if como.get("eleva") and not self.es_admin
                                else "Si prefieres no arriesgarte, actualízalo desde el propio programa o su web.")
        b_saltar = caja.addButton("Saltar este programa", QMessageBox.ButtonRole.RejectRole)
        b_seguir = caja.addButton("Desinstalar y actualizar", QMessageBox.ButtonRole.DestructiveRole)
        caja.setDefaultButton(caja.buttons()[0])
        if self.chk_apagar.isChecked():
            contestar_solo(caja, b_saltar, lambda: self._sin_respuesta(p))
        self._avisar("atencion")
        caja.exec()
        return caja.clickedButton() is b_seguir

    def _esperar_windows_installer(self, prefijo: str, maximo: float = 900):
        """Si otra instalación MSI está en curso (Windows Update, el actualizador de otro programa…), espera."""
        if not windows_installer_ocupado():
            return
        self.consola.agregar("Windows Installer está ocupado con otra instalación (de Windows o de otro programa): "
                             "se espera a que termine para no chocar con ella.", "aviso")
        self._empezar_paso(prefijo, "Esperando a que termine otra instalación (Windows Installer)…")
        inicio = time.monotonic()
        while windows_installer_ocupado():
            if self._abortado:
                return
            if time.monotonic() - inicio > maximo:
                self.consola.agregar(f"Windows Installer siguió ocupado {formatear_duracion(maximo)}: se intenta de "
                                     "todos modos.", "aviso")
                return
            yield Pausa(2)
        self.consola.agregar("Windows Installer quedó libre: se sigue.", "suave")

    def _revisar_abiertos(self, w: str, p: dict, prefijo: str, auto: bool = False):
        """
        Antes de instalar: qué programas tienen abiertos archivos de su carpeta. Devuelve «seguir» u «omitir».
        auto: los finaliza sin preguntar (una sola vez: si queda alguno, de Windows o sin permiso, se sigue igual).
        """
        detalles = yield from self._detalles_instalado(w, p)
        carpeta = detalles.get("carpeta")
        if not carpeta or self._abortado:
            return "seguir"
        finalizo = False
        while True:
            self._empezar_paso(prefijo, "Revisando si el programa está abierto…")
            r = yield self._powershell(script_procesos_en(carpeta), 90)
            if r.abortado:
                return "omitir"
            datos = r.datos if isinstance(r.datos, list) else [r.datos] if isinstance(r.datos, dict) else None
            if datos is None:
                self.consola.agregar(f"No se pudo revisar si {p['nombre']} está abierto (PowerShell no respondió).", "suave")
                return "seguir"
            grupos = agrupar_procesos(datos)
            if not grupos:
                if finalizo:
                    self.consola.agregar(f"✓ {p['nombre']} ya no está en uso: se sigue.", "ok")
                p.pop("abierto_por", None)
                return "seguir"
            p["abierto_por"] = ", ".join(n + (f" ({c} procesos)" if c > 1 else "") for n, c, _ in grupos)
            archivos = sorted({a for _, _, a in grupos if a})
            self.consola.agregar(f"⚠ {p['nombre']} está en uso por: {p['abierto_por']}"
                                 + (f" (tienen abierto {', '.join(archivos[:3])})" if archivos else "") + ".", "aviso")
            finalizables, intocables = separar_finalizables(datos, carpeta)
            if auto and finalizables and not finalizo:
                respuesta = "finalizar"
            elif auto or self.sin_dialogos:
                if intocables:
                    self.consola.agregar("No se finalizan (son de Windows o de otro programa; el instalador se "
                                         "encarga): " + ", ".join(n for n, _, _ in agrupar_procesos(intocables)) + ".",
                                         "suave")
                return "seguir"
            else:
                respuesta = self._preguntar_abiertos(p, carpeta, finalizables, intocables)
            if respuesta == "finalizar":
                yield from self._finalizar_procesos(p, finalizables, prefijo)
                if self._abortado:
                    return "omitir"
                finalizo = True
                continue
            if respuesta != "revisar":
                return respuesta

    def _finalizar_procesos(self, p: dict, procesos: list, prefijo: str):
        """Cierra (o finaliza) los procesos que tienen abierto el programa y dice cuáles no se pudo."""
        programas = ", ".join(n for n, _, _ in agrupar_procesos([x for x in procesos if x.get("Sesion") != 0]))
        servicios = ", ".join(n for n, _, _ in agrupar_procesos([x for x in procesos if x.get("Sesion") == 0]))
        partes = ([f"se cierran {programas} (si no se cierran solos en 10 s, se finalizan)"] if programas else []) \
            + ([f"se detienen sus servicios ({servicios}; al terminar se vuelven a iniciar)"] if servicios else [])
        self.consola.agregar(f"⏹ {p['nombre']}: " + " y ".join(partes) + "…", "aviso")
        self._empezar_paso(prefijo, "Cerrando los programas que lo tienen abierto…")
        r = yield self._powershell(script_finalizar_procesos(procesos), 120)
        if r.abortado:
            return
        datos = r.datos if isinstance(r.datos, list) else [r.datos] if isinstance(r.datos, dict) else None
        if datos is None:
            self.consola.agregar("No se pudieron cerrar (PowerShell no respondió).", "aviso")
            return
        cerrados, fallos = resumir_finalizados(datos)
        self._servicios_detenidos += [n for n in servicios_detenidos(datos) if n not in self._servicios_detenidos]
        if cerrados:
            self.consola.agregar("✓ Se cerraron: " + ", ".join(cerrados) + ".", "ok")
            p.setdefault("finalizados", []).extend(cerrados)
        if fallos:
            self.consola.agregar("No se pudieron finalizar: " + "; ".join(fallos[:6])
                                 + ("" if self.es_admin else ". Sin permisos de administrador no se pueden finalizar "
                                                             "los que corren como administrador") + ".", "aviso")

    def _preguntar_abiertos(self, p: dict, carpeta: str, finalizables: list, intocables: list) -> str:
        dialogo = DialogoProgramaAbierto(self, p["nombre"], carpeta, finalizables, intocables, self.es_admin)
        if self.chk_apagar.isChecked():
            contestar_solo(dialogo, dialogo.btn_omitir, lambda: self._sin_respuesta(p))
        self._avisar("atencion")
        dialogo.exec()
        return dialogo.respuesta

    def _sin_respuesta(self, p: dict):
        self.consola.agregar(f"↷ {p['nombre']}: no contestaste en {SEGUNDOS_APAGADO} segundos y se apaga al terminar, "
                             "así que se salta.", "aviso")

    def _reiniciar_servicios(self, prefijo: str):
        """Vuelve a iniciar los servicios que se detuvieron para instalar (si el instalador no lo hizo ya)."""
        nombres, self._servicios_detenidos = self._servicios_detenidos, []
        if not nombres:
            return
        self._empezar_paso(prefijo, "Volviendo a iniciar los servicios que se detuvieron…")
        r = yield self._powershell(script_iniciar_servicios(nombres), 90)
        datos = r.datos if isinstance(r.datos, list) else [r.datos] if isinstance(r.datos, dict) else []
        hechos = {x.get("Nombre"): x for x in datos if isinstance(x, dict)}
        iniciados = [n for n in nombres if (hechos.get(n) or {}).get("Resultado") == "iniciado"]
        ya = [n for n in nombres if (hechos.get(n) or {}).get("Resultado") in ("ya", "no existe")]
        fallos = [n + (f": {hechos[n]['Error']}" if (hechos.get(n) or {}).get("Error") else "")
                  for n in nombres if n not in iniciados and n not in ya]
        if iniciados:
            self.consola.agregar("▶ Se volvieron a iniciar los servicios: " + ", ".join(iniciados) + ".", "ok")
        if ya:
            self.consola.agregar("Los servicios ya estaban en marcha (los inició el instalador): " + ", ".join(ya)
                                 + ".", "suave")
        if fallos:
            self.consola.agregar("⚠ No se pudieron volver a iniciar (se inician al reiniciar Windows, o desde "
                                 "services.msc): " + "; ".join(fallos) + ".", "aviso")

    def _reiniciar_servicios_al_salir(self):
        """Si el flujo se cortó sin volver a iniciarlos (error o cierre), se inician sin esperar."""
        nombres, self._servicios_detenidos = self._servicios_detenidos, []
        if not nombres:
            return
        programa, args = comando_powershell(script_iniciar_servicios(nombres))
        try:
            subprocess.Popen([programa] + args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=FLAGS_SIN_VENTANA, env=entorno_powershell())
            self.consola.agregar("Se vuelven a iniciar los servicios que se detuvieron: " + ", ".join(nombres) + ".",
                                 "suave")
        except OSError as e:
            self.consola.agregar(f"⚠ No se pudieron volver a iniciar {', '.join(nombres)}: {e}. Se inician al "
                                 "reiniciar Windows.", "aviso")

    def _avisar(self, sonido: str):
        """
        «terminado» o «atencion» (la app se queda esperando tu respuesta: además, si estás en otra ventana, su
        icono parpadea en naranja). Se llama justo antes de abrir la ventana que lo explica y suena un momento
        después: Windows toca su propio sonido al abrir un aviso, y el segundo cortaría al primero.
        """
        if self.sin_dialogos or not self.chk_sonido.isChecked():
            return
        QTimer.singleShot(350, lambda: reproducir_sonido(sonido))
        if sonido != "atencion" or QApplication.applicationState() == Qt.ApplicationState.ApplicationActive:
            return
        ventana = self.window()
        parpadear_en_barra(ventana)

        def al_volver(estado):
            if estado == Qt.ApplicationState.ApplicationActive:
                QApplication.instance().applicationStateChanged.disconnect(al_volver)
                parpadear_en_barra(ventana, False)
        QApplication.instance().applicationStateChanged.connect(al_volver)

    def _al_terminar_actualizacion(self):
        if self._reporte:
            resumen = self._resumen_reporte(self._reporte)
            self.consola.agregar(f"Reporte: {resumen}", "titulo")
            self.estado(resumen)
            if self._abortado and self.chk_apagar.isChecked():
                self.chk_apagar.setChecked(False)
                self.consola.agregar("Cancelaste: el equipo no se apaga.", "aviso")
            if not self.sin_dialogos:
                if self.chk_apagar.isChecked():
                    self._programar_apagado(resumen)
                    return
                if not self._abortado:
                    self._avisar("terminado")
                self._ver_reporte()

    # ─── apagar al terminar ───
    def _apagar_cambiado(self, activo: bool):
        if self._flujo is not None and self._modo_flujo == "actualizar":
            self.consola.agregar(f"Al terminar se apaga el equipo (con {SEGUNDOS_APAGADO} segundos para cancelarlo)."
                                 if activo else "Al terminar ya no se apaga el equipo.", "aviso" if activo else "suave")
        elif self.apagando and not activo and self._reloj_apagar.isActive():    # esperaba a otra sección
            self._reloj_apagar.stop()
            self.apagando = False
            self.estado("Ya no se apaga el equipo.")

    def _programar_apagado(self, resumen: str):
        self._resumen_apagado, self.apagando = resumen, True
        self._reloj_apagar.start(0)

    def _apagar_si_libre(self):
        """La cuenta regresiva, cuando ya no haya nada en curso (ej. una copia en «Copiar»)."""
        if not self.chk_apagar.isChecked():
            self.apagando = False
            return
        ocupadas = self.ventana.tareas_en_curso()
        if ocupadas:
            if self._flujo is None:
                self.estado(f"El equipo se apaga cuando termine: {', '.join(ocupadas)}.")
            self._reloj_apagar.start(2000)
            return
        dialogo = DialogoApagar(self, self._resumen_apagado, lambda: self._avisar("atencion"))
        QTimer.singleShot(0, self.ventana.mostrarse)        # aunque estuviera minimizada
        self._avisar("atencion")
        apagar = dialogo.exec() == QDialog.DialogCode.Accepted
        self.apagando = False
        self.chk_apagar.setChecked(False)
        motivo = None
        if apagar:
            self.consola.agregar("Apagando el equipo…", "aviso")
            self.estado("Apagando el equipo…")
            self._dejar_reporte_pendiente()
            self.ventana._guardar_ventana()
            motivo = apagar_equipo()
            if motivo is None:
                return
            ARCHIVO_REPORTE_PENDIENTE.unlink(missing_ok=True)
        else:
            self.consola.agregar("Apagado cancelado.", "suave")
        self.estado(self._resumen_apagado)
        if motivo:
            self.error(f"No se pudo apagar el equipo.\n\n{motivo}")
        self._ver_reporte()

    def _dejar_reporte_pendiente(self):
        """El reporte que no vas a alcanzar a ver: sale al volver a abrir la app."""
        try:
            ARCHIVO_REPORTE_PENDIENTE.write_text(json.dumps(self._reporte, ensure_ascii=False), encoding="utf-8")
        except (OSError, TypeError, ValueError) as e:
            self.consola.agregar(f"No se pudo dejar el reporte para después: {e}", "aviso")

    def _leer_reporte_pendiente(self):
        try:
            datos = json.loads(ARCHIVO_REPORTE_PENDIENTE.read_text(encoding="utf-8"))
            ARCHIVO_REPORTE_PENDIENTE.unlink()
            resumen = self._resumen_reporte(datos)
            self._texto_reporte(datos)              # si le falta algo, truena aquí y no al abrirlo
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return
        self._reporte = datos
        self.estado(f"Antes de apagar: {resumen}. Míralo en «Ver último reporte».")
        self.consola.agregar(f"Resultado de la última vez, antes de apagar el equipo: {resumen}. Los detalles están en "
                             "«Ver último reporte».", "titulo")

    def _actualizar_manual(self):
        clave = self._clave_seleccionada(self.tabla_manual)
        p = self._paquetes.get(clave or "")
        if p is None:
            return
        if not self._seguridad or not self._seguridad.get("genuino"):
            self.error("No se pudo confirmar que winget sea el original de Microsoft.")
            return
        if p["id_cortado"]:
            self.error("winget recortó el Id de este paquete: no se puede actualizar con seguridad desde aquí.")
            return
        if es_distribucion_conda(p["id"]):
            # Nunca con winget: desinstala la anterior (con el entorno base) y, si falla, te quedas sin conda
            if not self.sin_dialogos:
                caja = QMessageBox(self)
                caja.setIcon(QMessageBox.Icon.Information)
                caja.setWindowTitle(APP_NOMBRE)
                caja.setText(f"«{p['nombre']}» no se actualiza desde aquí.\n\n{MOTIVO_CONDA}")
                caja.setInformativeText("Abre «Miniforge Prompt» (o «Anaconda Prompt») y escribe el comando.")
                b_copiar = caja.addButton("Copiar el comando de conda", QMessageBox.ButtonRole.AcceptRole)
                caja.addButton("Cerrar", QMessageBox.ButtonRole.RejectRole)
                caja.exec()
                if caja.clickedButton() is b_copiar:
                    self._copiar("conda update -n base --all", "Comando de conda copiado")
            return
        comando = comando_visible(self._args_actualizar(p))
        opciones = self.opciones()
        if not self._confirmar_inicio(
                f"«{p['nombre']}» ({p['id']})\nOrigen: {p['origen']} · {p['instalada']} → {p['disponible']}\n\n"
                f"Motivo de la revisión manual:\n{p['motivo']}\n\nSe ejecutará:\n{comando}\n\n"
                "Actualízalo solo si confías en este paquete.", self._aviso_finalizar(opciones)):
            return
        opciones["verificar_antes"] = True
        self._iniciar_flujo(self._flujo_actualizar([clave], opciones), "actualizar", "Actualizando…",
                            al_terminar=self._al_terminar_actualizacion)

    def _detalles(self, clave: str | None):
        p = self._paquetes.get(clave or "")
        if p is None:
            return
        if p["verif"].get("show"):
            self._abrir_detalles(p)
        elif self._flujo is None and self._seguridad:
            def flujo():
                yield from self._pasos_verificar(p, False, estricto=False)
            self._iniciar_flujo(flujo(), "detalles", f"Leyendo el manifiesto de {p['nombre']}…",
                                al_terminar=lambda: self._abrir_detalles(p))

    def _dialogo_detalles(self, p: dict) -> DialogoTexto:
        v = p["verif"]
        oficial = (self._seguridad or {}).get("origenes", {}).get(p["origen"], {}).get("oficial")
        datos = [("ID", p["id"], "mono"),
                 ("ORIGEN", p["origen"] + (" (oficial de Microsoft)" if oficial else "")),
                 ("VERSIÓN", f"{version_visible(p['instalada'])}  →  {p['disponible']}")]
        if v.get("editor"):
            datos.append(("EDITOR", v["editor"]))
        if v.get("url"):
            datos.append(("INSTALADOR", v["url"], "mono"))
        if v.get("sha256"):
            datos.append(("SHA256", v["sha256"], "mono"))
        if v.get("tipo"):
            datos.append(("VERIFICACIÓN", f"{ICONOS_TIPO[v['tipo']]} {v['texto']}",
                          {"ok": "ok", "aviso": "aviso", "sin_firma": "aviso", "error": "error-texto"}.get(v["tipo"])))
        if p.get("resultado"):
            tipo, texto = p["resultado"]
            datos.append(("ESTADO", f"{ICONOS_TIPO.get(tipo, '')} {texto}",
                          {"ok": "ok", "reinicio": "ok", "error": "error-texto", "info": None}.get(tipo, "aviso")))
        if p["grupo"] == "manual":
            datos.append(("REVISIÓN MANUAL", p["motivo"], "aviso"))
        copiables = [("Copiar enlace de descarga", v["url"])] if v.get("url") else []
        copiables += [("Copiar comando", comando_visible(self._args_actualizar(p))), ("Copiar Id", p["id"])]
        return DialogoTexto(self, p["nombre"], "Datos del manifiesto oficial que winget va a usar.", v["show"],
                            datos=datos, titulo_texto="SALIDA COMPLETA DE WINGET SHOW", copiables=copiables)

    def _abrir_detalles(self, p: dict):
        if self.sin_dialogos or not p["verif"].get("show"):
            return
        self._dialogo_detalles(p).exec()

    # ─── modelo y tablas ───
    def _cargar_paquetes(self, filas: list[dict], anclados_texto: str, seg: dict):
        previos = self._paquetes
        nuevos: dict[str, dict] = {}
        for f in filas:
            clave = f"{f['id']}|{f['instalada']}".lower()
            if clave in nuevos:
                continue
            p = dict(f)
            p["clave"] = clave
            p["anclado"] = bool(re.search(r"(?<!\S)" + re.escape(f["id"]) + r"(?!\S)", anclados_texto))
            p["grupo"], p["motivo"] = clasificar_paquete(p, seg)
            p["salto"] = salto_de_version(p["instalada"], p["disponible"])
            p["a_mano"] = motivo_a_mano(p["id"]) if p["grupo"] == "lote" else None
            anterior = previos.get(clave)
            p["verif"] = anterior["verif"] if anterior and anterior["disponible"] == p["disponible"] else {"tipo": None, "texto": ""}
            p["resultado"] = anterior.get("resultado") if anterior else None
            nuevos[clave] = p
        if self._seleccion_reabierta is not None:
            # Recién reabierta como administrador: lo mismo que estaba marcado en la otra copia
            self._seleccion = {c for c, p in nuevos.items()
                               if p["id"].lower() in self._seleccion_reabierta and p["grupo"] == "lote"
                               and not p["a_mano"]}
            self._seleccion_reabierta = None
        elif not self._analizado:
            self._seleccion = {c for c, p in nuevos.items() if self._recomendado(p)}
        else:
            # Se conserva lo que marcaste; lo nuevo se marca según la recomendación
            self._seleccion = {c for c, p in nuevos.items()
                               if c in self._seleccion or (c not in previos and self._recomendado(p))}
        self._paquetes = nuevos
        self._analizado = True
        self.btn_analizar.setText("Volver a analizar")
        self._llenar_tablas()

    def _recomendado(self, p: dict) -> bool:
        return (p["grupo"] == "lote" and not p["desconocida"] and not p["anclado"] and not p.get("a_mano")
                and p["id"].lower() not in self._ignorados())

    def _visible_en_lote(self, p: dict) -> bool:
        if p["grupo"] != "lote":
            return False
        if p["id"].lower() in self._ignorados() and not self.chk_ignorados.isChecked():
            return False
        return True

    def _llenar_tablas(self):
        ignorados = self._ignorados()
        t = self.tabla
        t.blockSignals(True)
        t.setRowCount(0)
        for p in self._paquetes.values():
            if not self._visible_en_lote(p):
                continue
            r = t.rowCount()
            t.insertRow(r)
            nombre = ItemOrden(p["nombre"])
            nombre.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            if p["a_mano"]:                 # sin casilla: winget no puede actualizarlo
                nombre.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            else:
                nombre.setCheckState(Qt.CheckState.Checked if p["clave"] in self._seleccion
                                     else Qt.CheckState.Unchecked)
            nombre.setData(ROL_CLAVE, p["clave"])
            nombre.setData(ROL_ORDEN, p["nombre"].lower())
            nombre.setToolTip(f"{p['nombre']}\nId: {p['id']}\n{version_visible(p['instalada'])} → {p['disponible']}"
                              f" ({p['salto'][0]})")
            t.setItem(r, COL_NOMBRE, nombre)
            self._celda(t, r, COL_ID, p["id"], p["id"].lower())
            self._celda(t, r, COL_INSTALADA, "desconocida" if p["desconocida"] else p["instalada"],
                        tuple(numeros_de_version(p["instalada"]) or ()),
                        "aviso" if p["desconocida"] else None,
                        "winget no puede leer la versión instalada: al actualizar instala la disponible"
                        if p["desconocida"] else None)
            self._celda(t, r, COL_DISPONIBLE, p["disponible"], tuple(numeros_de_version(p["disponible"]) or ()))
            fuerte = t.item(r, COL_DISPONIBLE).font()
            fuerte.setBold(True)
            t.item(r, COL_DISPONIBLE).setFont(fuerte)
            salto = p["salto"][0]
            self._celda(t, r, COL_SALTO, salto, p["salto"][1],
                        "aviso" if salto in ("?", "Formato distinto") or salto.startswith("Mayor") else None)
            oficial = (self._seguridad or {}).get("origenes", {}).get(p["origen"], {}).get("oficial")
            self._celda(t, r, COL_ORIGEN, p["origen"] + (" ✓" if oficial else ""), p["origen"],
                        None, ORIGENES_OFICIALES.get(p["origen"], ("", "", "", "origen"))[3])
            self._celda(t, r, COL_VERIF, "", 0)
            self._celda(t, r, COL_ESTADO, "", 0)
            self._pintar_fila(t, r, p, p["id"].lower() in ignorados)
            if p["a_mano"]:
                self._boton_edge(r, p)
        self._aplicar_orden()
        t.blockSignals(False)

        m = self.tabla_manual
        m.setRowCount(0)
        for p in self._paquetes.values():
            if p["grupo"] != "manual":
                continue
            r = m.rowCount()
            m.insertRow(r)
            nombre = ItemOrden(p["nombre"])
            nombre.setData(ROL_CLAVE, p["clave"])
            m.setItem(r, 0, nombre)
            self._celda(m, r, 1, p["id"], p["id"].lower(), "aviso" if p["id_cortado"] else None)
            self._celda(m, r, 2, "desconocida" if p["desconocida"] else p["instalada"], None,
                        "aviso" if p["desconocida"] else None)
            self._celda(m, r, 3, p["disponible"], None)
            self._celda(m, r, 4, p["origen"], None)
            self._celda(m, r, 5, p["motivo"].split(":")[0].rstrip("."), None, "aviso", ayuda_larga(p["motivo"]))
        n_manual = m.rowCount()
        self.pestanas.setTabText(0, f"Actualizables ({t.rowCount()})")
        self.pestanas.setTabText(1, f"Revisión manual ({n_manual})")
        self._repartir_columnas()
        self._ajustar_alto(t)
        self._ajustar_alto(m)
        self._mostrar_vacio()
        self._filtrar()
        self._actualizar_resumen()
        self._actualizar_comando()
        self._actualizar_botones()

    @staticmethod
    def _celda(t: QTableWidget, r: int, col: int, texto: str, orden, tipo: str | None = None,
               tooltip: str | None = None):
        it = ItemOrden(texto)
        it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        if orden is not None:
            it.setData(ROL_ORDEN, orden)
        color = color_de(tipo)
        if color is not None:
            it.setForeground(color)
        it.setToolTip(tooltip or texto)
        t.setItem(r, col, it)

    def _pintar_fila(self, t: QTableWidget, r: int, p: dict, ignorado: bool):
        """Columnas de verificación y estado (con las marcas de desconocida/anclado/ignorado)."""
        v = p["verif"]
        it = t.item(r, COL_VERIF)
        if v.get("tipo"):
            it.setText(f"{ICONOS_TIPO[v['tipo']]} {verificacion_corta(v)}")
            partes = [f"{ICONOS_TIPO.get(t, '•')} {x}" for t, x in v.get("partes") or [(v["tipo"], v["texto"])]]
            if v.get("editor"):
                partes.append(f"Editor: {v['editor']}")
            if v.get("url"):
                partes.append(f"Instalador: {v['url']}")
            if v.get("sha256"):
                partes.append(f"SHA256: {v['sha256']}")
            it.setToolTip(ayuda_larga("\n".join(partes)))
        elif p.get("a_mano"):
            it.setText("No con winget")
            it.setToolTip(ayuda_larga(p["a_mano"]))
        else:
            it.setText("Sin verificar")
            it.setToolTip("Se verifica al actualizar (o con «Verificar selección»).")
        it.setData(ROL_ORDEN, orden_de_estado(v.get("tipo")))
        color = color_de(v.get("tipo"))
        it.setForeground(color if color is not None else color_de("omitido"))

        estado = t.item(r, COL_ESTADO)
        res = p.get("resultado")
        if res:
            tipo, texto = res
        else:
            marcas = []
            if p["desconocida"]:
                marcas.append(("⚠ Versión desconocida", "⚠ winget no sabe qué versión tienes"))
            if p["anclado"]:
                marcas.append(("‖ Anclado", "‖ Anclado con winget pin"))
            if p.get("explicito"):
                marcas.append(("Solo a mano", "Pide que lo actualices a propósito: winget no lo incluye con los demás"))
            if ignorado:
                marcas.append(("⊘ Ignorado", "⊘ Está en tu lista de ignorados"))
            tipo, texto = ("aviso", "\n".join(m for _, m in marcas)) if marcas else (None, "")
        estado.setText(f"{ICONOS_TIPO.get(tipo, '')} {texto_corto(texto)}" if res else " · ".join(m for m, _ in marcas))
        estado.setToolTip(ayuda_larga(texto) if texto else "")
        estado.setData(ROL_ORDEN, orden_de_estado(tipo))
        color = color_de(tipo)
        estado.setForeground(color if color is not None else color_de("omitido"))

    def _fila_de(self, clave: str) -> int:
        for r in range(self.tabla.rowCount()):
            it = self.tabla.item(r, COL_NOMBRE)
            if it is not None and it.data(ROL_CLAVE) == clave:
                return r
        return -1

    def _boton_edge(self, r: int, p: dict):
        """En la columna de estado: el botón, o el resultado en cuanto lo haya."""
        if p.get("resultado"):
            self.tabla.removeCellWidget(r, COL_ESTADO)
        elif self.tabla.cellWidget(r, COL_ESTADO) is None:
            b = boton("Actualizar Edge", "en-tabla", p["a_mano"])
            b.clicked.connect(lambda _=False, c=p["clave"]: self._actualizar_edge(c))
            self.tabla.setCellWidget(r, COL_ESTADO, b)

    def _refrescar_fila(self, p: dict):
        r = self._fila_de(p["clave"])
        if r >= 0:
            self.tabla.blockSignals(True)
            self._pintar_fila(self.tabla, r, p, p["id"].lower() in self._ignorados())
            if p.get("a_mano"):
                self._boton_edge(r, p)
            self.tabla.blockSignals(False)

    def _poner_estado(self, p: dict, tipo: str, texto: str):
        p["resultado"] = (tipo, texto)
        self._refrescar_fila(p)
        self.pendientes_cambiaron.emit(self.pendientes())

    @staticmethod
    def _clave_de_fila(t: QTableWidget, r: int) -> str | None:
        it = t.item(r, 0)
        return it.data(ROL_CLAVE) if it is not None else None

    def _clave_seleccionada(self, t: QTableWidget) -> str | None:
        filas = t.selectionModel().selectedRows()
        return self._clave_de_fila(t, filas[0].row()) if filas else None

    def _claves_marcadas(self) -> list[str]:
        """Las marcadas, en el orden en que se ven en la tabla."""
        claves = []
        for r in range(self.tabla.rowCount()):
            it = self.tabla.item(r, COL_NOMBRE)
            if it is not None and it.checkState() == Qt.CheckState.Checked:
                claves.append(it.data(ROL_CLAVE))
        return claves

    def _ocultas_por_buscador(self) -> set[str]:
        """Las marcadas que no se ven porque el buscador las esconde."""
        return {self._clave_de_fila(self.tabla, r) for r in range(self.tabla.rowCount())
                if self.tabla.isRowHidden(r)} & set(self._claves_marcadas())

    def _claves_a_usar(self, accion: str) -> list[str] | None:
        """Las marcadas; si el buscador esconde alguna, pregunta si también cuentan (None = cancelar)."""
        claves = self._claves_marcadas()
        escondidas = self._ocultas_por_buscador()
        ocultas = [c for c in claves if c in escondidas]
        if not ocultas or self.sin_dialogos:
            return claves
        a_la_vista = [c for c in claves if c not in ocultas]
        nombres = [f"• {self._paquetes[c]['nombre']}" for c in ocultas[:10]]
        if len(ocultas) > 10:
            nombres.append(f"… y {len(ocultas) - 10} más")
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setWindowTitle(APP_NOMBRE)
        caja.setText(f"El buscador esconde {len(ocultas)} que también marcaste:\n\n" + "\n".join(nombres)
                     + f"\n\n¿Qué quieres {accion}?")
        solo = caja.addButton(f"Solo lo que se ve ({len(a_la_vista)})", QMessageBox.ButtonRole.AcceptRole)
        solo.setEnabled(bool(a_la_vista))
        todas = caja.addButton(f"Todo lo marcado ({len(claves)})", QMessageBox.ButtonRole.ActionRole)
        cancelar = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(solo if a_la_vista else cancelar)
        caja.setEscapeButton(cancelar)
        caja.exec()
        return {solo: a_la_vista, todas: claves}.get(caja.clickedButton())

    def _item_cambiado(self, it: QTableWidgetItem):
        if it.column() != COL_NOMBRE:
            return
        clave = it.data(ROL_CLAVE)
        marcado = it.checkState() == Qt.CheckState.Checked
        if self._flujo is not None:            # durante una operación no se cambia la selección
            self.tabla.blockSignals(True)
            it.setCheckState(Qt.CheckState.Checked if clave in self._seleccion else Qt.CheckState.Unchecked)
            self.tabla.blockSignals(False)
            return
        if marcado:
            self._seleccion.add(clave)
        else:
            self._seleccion.discard(clave)
        self._actualizar_resumen()
        self._actualizar_comando()
        self._actualizar_botones()

    def _marcar(self, como: str):
        if self._flujo is not None:
            return
        self.tabla.blockSignals(True)
        for r in range(self.tabla.rowCount()):
            if self.tabla.isRowHidden(r):
                continue
            it = self.tabla.item(r, COL_NOMBRE)
            clave = it.data(ROL_CLAVE)
            p = self._paquetes[clave]
            if p["a_mano"]:
                continue
            actual = it.checkState() == Qt.CheckState.Checked
            nuevo = {"todas": True, "ninguna": False, "invertir": not actual,
                     "recomendadas": self._recomendado(p)}[como]
            it.setCheckState(Qt.CheckState.Checked if nuevo else Qt.CheckState.Unchecked)
            (self._seleccion.add if nuevo else self._seleccion.discard)(clave)
        self.tabla.blockSignals(False)
        self._actualizar_resumen()
        self._actualizar_comando()
        self._actualizar_botones()

    def _filtrar(self):
        texto = self.buscar.text().strip().lower()
        for t in (self.tabla, self.tabla_manual):
            for r in range(t.rowCount()):
                nombre, id_ = t.item(r, 0), t.item(r, 1)
                visible = not texto or any(texto in (x.text().lower() if x else "") for x in (nombre, id_))
                t.setRowHidden(r, not visible)
        if self._analizado:
            self._actualizar_resumen()

    def _aplicar_orden(self):
        _, col, orden = ORDENES_ACTUALIZAR[max(self.combo_orden.currentIndex(), 0)]
        self.tabla.sortItems(col, orden)
        self.tabla.horizontalHeader().setSortIndicator(col, orden)
        self.tabla_manual.sortItems(0, Qt.SortOrder.AscendingOrder)
        self._actualizar_comando()

    def _cabecera_clic(self, col: int):
        cab = self.tabla.horizontalHeader()
        orden = cab.sortIndicatorOrder()
        self.tabla.sortItems(col, orden)
        self._actualizar_comando()

    def _menu_tabla(self, t: QTableWidget, pos):
        it = t.itemAt(pos)
        if it is None:
            return
        clave = self._clave_de_fila(t, it.row())
        p = self._paquetes.get(clave)
        if p is None:
            return
        t.selectRow(it.row())
        v = p["verif"]
        menu = QMenu(self)
        if p.get("a_mano"):
            menu.addAction("Actualizar Edge", lambda: self._actualizar_edge(clave)).setEnabled(self._flujo is None)
            menu.addAction("Abrir su página de actualización en Edge",
                           self._abrir_pagina_edge).setEnabled(self._flujo is None)
            menu.addAction("Actualizar a mano…", lambda: self._actualizar_a_mano(clave))
            menu.addSeparator()
        if v.get("url"):
            a = menu.addAction(f"Copiar enlace de descarga ({dominio(v['url'])})",
                               lambda: self._copiar(v["url"], "Enlace de descarga copiado"))
            a.setToolTip(v["url"])
        elif v.get("show"):
            menu.addAction("Sin enlace de descarga (el manifiesto no lo trae)").setEnabled(False)
        else:
            a = menu.addAction("Copiar enlace de descarga (lee el manifiesto)", lambda: self._copiar_enlace(clave))
            a.setEnabled(self._flujo is None and bool(self._seguridad))
        if not p.get("a_mano"):
            menu.addAction("Copiar comando", lambda: self._copiar(comando_visible(self._args_actualizar(p)),
                                                                   "Comando copiado"))
        menu.addAction("Copiar Id", lambda: self._copiar(p["id"], "Id copiado"))
        menu.addSeparator()
        menu.addAction("Ver detalles (winget show)", lambda: self._detalles(clave))
        if (v.get("firma") or {}).get("tipo") == "sin_firma":
            menu.addAction("Aceptar sin firma (el autor no firma)", lambda: self._aceptar_sin_firma(p["id"]))
        if t is self.tabla:
            menu.addSeparator()
            if p["id"].lower() in self._ignorados():
                menu.addAction("Dejar de ignorar", lambda: self._ignorar(p["id"], False))
            else:
                menu.addAction("Ignorar este paquete", lambda: self._ignorar(p["id"], True))
        menu.setToolTipsVisible(True)
        menu.exec(t.viewport().mapToGlobal(pos))

    def _actualizar_edge(self, clave: str):
        """Edge con su propio actualizador. Si no se puede, explica por qué y cómo hacerlo a mano."""
        p = self._paquetes.get(clave)
        if p is None:
            return
        if self._flujo is not None:
            self.estado("Espera a que termine lo que está en curso.")
            return
        self._res_edge = None

        def al_terminar():
            if self._res_edge is None:                  # cancelado
                return
            tipo, texto = self._res_edge
            self.estado(f"{ICONOS_TIPO[tipo]} {p['nombre']}: {texto}")
            if self.chk_apagar.isChecked() and not self.sin_dialogos:
                self._programar_apagado(f"{p['nombre']}, {texto_corto(texto).lower()}")
            elif tipo == "error":
                self._avisar("atencion")
                self._actualizar_a_mano(clave, texto)
            else:
                self._avisar("terminado")
        self._iniciar_flujo(self._flujo_edge(p), "edge", "Preguntando al actualizador de Edge…", al_terminar)

    def _flujo_edge(self, p: dict):
        antes = version_edge()
        self.consola.agregar(f"▶ {p['nombre']}: con su propio actualizador, el de {URL_ACTUALIZAR_EDGE}", "titulo")
        self._poner_estado(p, "info", "Actualizando…")
        self._descarga, self._sitio_descarga = None, ""
        self._en_curso = p
        programa, args = comando_powershell(script_edge())
        r = yield programa, args, True, LIMITE_EDGE
        self._en_curso = None
        if r.abortado:
            p["resultado"] = None
            self._refrescar_fila(p)
            self.consola.agregar("Cancelado. Si Edge ya se estaba instalando, su servicio termina por su cuenta.", "aviso")
            return
        if r.datos is None:
            for linea in r.lineas[-5:]:
                self.consola.agregar(linea, "suave")
        tipo, texto = self._res_edge = interpretar_edge(r.datos, antes, version_edge())
        self.salio_bien = tipo != "error"
        self.consola.agregar(f"{ICONOS_TIPO[tipo]} {p['nombre']}: {texto}", tipo)
        if tipo == "error":
            p["resultado"] = None                       # vuelve el botón, para reintentar
            self._refrescar_fila(p)
        else:
            self._poner_estado(p, tipo, texto)

    def _abrir_pagina_edge(self):
        """Abre Edge, pega edge://settings/help en su barra y pulsa Entrar."""
        if self._flujo is not None:
            self.estado("Espera a que termine lo que está en curso.")
            return
        resultado = {}

        def flujo():
            QApplication.clipboard().setText(URL_ACTUALIZAR_EDGE)
            r = yield EnHilo(abrir_pagina_en_edge)
            resultado["r"] = r if isinstance(r, str) else f"error: {r}"
            self.salio_bien = r == "ok"

        def al_terminar():
            r = resultado.get("r")
            if r == "ok":
                self.estado("✓ Edge abierto en su página de actualización: ahí busca la versión nueva y la instala.")
            elif r == "sin_edge":
                self.error(f"No se pudo abrir Edge. Ábrelo tú y pega {URL_ACTUALIZAR_EDGE} en su barra.")
            elif r is not None:
                self._avisar("atencion")
                self.error("No se pudo confirmar que la página se abriera (¿cambiaste de ventana?).\n\n"
                           f"La dirección está copiada: pégala en la barra de Edge (Ctrl+V) y pulsa Entrar.\n{URL_ACTUALIZAR_EDGE}")
        self._iniciar_flujo(flujo(), "edge", "Abriendo Edge: no toques el teclado un momento…", al_terminar)

    def _actualizar_a_mano(self, clave: str, motivo: str = ""):
        """
        La página de Edge, por si su botón falla. Edge no deja que otro programa se la abra (al pasarle
        edge://settings/help abre una pestaña vacía): se pega en su barra, aquí mismo o a mano.
        """
        p = self._paquetes.get(clave)
        if p is None or self.sin_dialogos:
            return
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Information)
        caja.setWindowTitle(APP_NOMBRE)
        caja.setText((f"{motivo}\n\nPuedes hacerlo desde Edge" if motivo
                      else f"«{p['nombre']}» también se actualiza desde el propio Edge") +
                     f", en {URL_ACTUALIZAR_EDGE}:\n\n"
                     "• Abrirla por mí: abre Edge, pega la dirección y pulsa Entrar. No toques el teclado unos segundos.\n"
                     "• Copiar y abrir Edge: la pegas tú en la barra (Ctrl+V) y pulsas Entrar.")
        caja.setInformativeText("Edge busca ahí su versión nueva y la instala; al final pide reiniciarse.")
        b_sola = caja.addButton("Abrirla por mí", QMessageBox.ButtonRole.AcceptRole)
        b_copiar = caja.addButton("Copiar y abrir Edge", QMessageBox.ButtonRole.ActionRole)
        caja.addButton("Cerrar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(b_sola)
        caja.exec()
        if caja.clickedButton() is b_sola:
            self._abrir_pagina_edge()
        elif caja.clickedButton() is b_copiar:
            self._copiar(URL_ACTUALIZAR_EDGE, "Copiado, pégalo en la barra de Edge")
            if not abrir_edge():
                self.error(f"No se pudo abrir Edge. Ábrelo tú y pega {URL_ACTUALIZAR_EDGE} en su barra.")

    def _copiar(self, texto: str, aviso: str):
        QApplication.clipboard().setText(texto)
        self.estado(f"✓ {aviso}: {texto}")

    def _copiar_enlace(self, clave: str):
        """Si el manifiesto aún no se leyó, lo lee (winget show) y luego copia el enlace del instalador."""
        p = self._paquetes.get(clave)
        if p is None or self._flujo is not None or not self._seguridad:
            return

        def copiar():
            url = p["verif"].get("url")
            if url:
                self._copiar(url, "Enlace de descarga copiado")
                self.consola.agregar(f"Enlace de descarga de {p['nombre']} copiado: {url}", "ok")
            else:
                self.estado(f"El manifiesto de {p['nombre']} no trae un enlace de descarga.")

        def flujo():
            yield from self._pasos_verificar(p, False, estricto=False)
        self._iniciar_flujo(flujo(), "detalles", f"Leyendo el manifiesto de {p['nombre']}…", al_terminar=copiar)

    def _ignorar(self, id_: str, ignorar: bool):
        valores = [v for v in self.lista_ignorados.valores() if v[0].lower() != id_.lower()]
        if ignorar:
            valores.append([id_, True])
            self._seleccion = {c for c in self._seleccion if not c.startswith(id_.lower() + "|")}
        self.lista_ignorados.establecer(valores)
        self._ignorados_cambiados()

    @staticmethod
    def _ajustar_alto(t: QTableWidget, min_filas: int = 5, max_filas: int = 14):
        """La tabla crece con los paquetes (hasta 14 filas; más allá tiene su propia barra)."""
        filas = min(max(t.rowCount(), min_filas), max_filas)
        alto = (t.horizontalHeader().sizeHint().height() + filas * t.verticalHeader().defaultSectionSize()
                + 2 * t.frameWidth() + 4)
        t.setFixedHeight(alto)

    def _mostrar_vacio(self):
        hay = bool(self._paquetes)
        self.pestanas.setVisible(hay)
        self.vacio.setVisible(not hay)
        if hay:
            return
        if not self._analizado:
            self.lbl_vacio_titulo.setText("Todavía no se ha buscado")
            self.lbl_vacio.setText("Pulsa «Buscar actualizaciones»: primero se revisa que winget sea el original "
                                   "de Microsoft y se actualiza su catálogo; luego verás aquí cada programa con "
                                   "la versión que tienes y la nueva.")
        else:
            self.lbl_vacio_titulo.setText("✓ Todo al día")
            self.lbl_vacio.setText("winget no encontró actualizaciones para tus programas.")

    def _poner_chips(self, chips: list[tuple[str, str]]):
        while self.fila_resumen.count():
            item = self.fila_resumen.takeAt(0)
            if item.widget():
                item.widget().hide()            # deleteLater() espera: sin esto podría verse un instante
                item.widget().deleteLater()
        for texto, clase in chips:
            c = QLabel(texto)
            c.setProperty("class", clase)
            self.fila_resumen.addWidget(c)
        self.fila_resumen.addStretch(1)

    def _actualizar_resumen(self):
        self.pendientes_cambiaron.emit(self.pendientes())
        if not self._analizado:
            self._poner_chips([])
            return
        lote = [p for p in self._paquetes.values() if p["grupo"] == "lote"]
        visibles = [p for p in lote if self._visible_en_lote(p)]
        ignorados = self._ignorados()
        n_ign = sum(1 for p in lote if p["id"].lower() in ignorados)
        marcados = sum(1 for p in visibles if p["desconocida"] or p["anclado"])
        manual = sum(1 for p in self._paquetes.values() if p["grupo"] == "manual")
        sel = len(self._claves_marcadas())
        chips = []
        if self._paquetes:
            chips = [(f"{len(visibles)} actualizables", "chip-info"), (f"{sel} seleccionadas", "chip-primario")]
            ocultas = len(self._ocultas_por_buscador())
            if ocultas:
                chips.append((f"⚠ {ocultas} seleccionadas que el buscador no muestra", "chip-aviso"))
            if marcados:
                chips.append((f"⚠ {marcados} marcadas", "chip-aviso"))
            if manual:
                chips.append((f"{manual} en revisión manual", "chip-aviso"))
            if n_ign:
                chips.append((f"⊘ {n_ign} ignoradas", "chip-info"))
        if self._origenes_actualizados:
            chips.append((f"✓ Catálogo actualizado a las {self._origenes_actualizados}", "chip-ok"))
        self._poner_chips(chips)

    def _texto_comandos(self, completo: bool = False) -> str:
        lineas = []
        if self.chk_origenes.isChecked():
            lineas.append("# Antes de analizar:")
            lineas.append(comando_visible(["source", "update", "--disable-interactivity"]))
            lineas.append(comando_visible(self._args_lista()))
        claves = self._claves_marcadas()
        if claves:
            opciones = self.opciones()
            lineas.append(f"# Actualizar {len(claves)} paquete(s), uno por uno:")
            if opciones["verificar_antes"]:
                lineas.append("#   (antes de cada uno: winget show --id <Id> --exact → SHA256 del manifiesto)")
            if opciones["comprobar_firma"]:
                lineas.append("#   (y winget download + Get-AuthenticodeSignature para revisar la firma)")
            limite = len(claves) if completo else 6
            for c in claves[:limite]:
                lineas.append(comando_visible(self._args_actualizar(self._paquetes[c], opciones)))
            if len(claves) > limite:
                lineas.append(f"# … y {len(claves) - limite} más («Copiar comandos» los copia todos)")
        elif self._analizado:
            lineas.append("# Marca los paquetes que quieras actualizar.")
        return "\n".join(lineas)

    def _actualizar_comando(self):
        self.lbl_comando.setText(self._texto_comandos() or comando_visible(self._args_lista()))

    def _actualizar_botones(self):
        libre = self._flujo is None
        seguro = bool(self._seguridad and self._seguridad.get("genuino"))
        marcadas = len(self._claves_marcadas()) if self._analizado else 0
        self.btn_analizar.setEnabled(libre and ES_WINDOWS)
        self.btn_admin.setEnabled(libre)
        self.btn_store.setEnabled(libre)
        self.btn_opciones.setEnabled(libre)
        self.btn_actualizar.setEnabled(libre and seguro and marcadas > 0)
        self.btn_actualizar.setText(f"Actualizar seleccionadas ({marcadas})" if marcadas else "Actualizar seleccionadas")
        self.btn_verificar.setEnabled(libre and seguro and marcadas > 0)
        self.btn_reporte.setEnabled(libre and self._reporte is not None)
        for b in (self.btn_todas, self.btn_recomendadas, self.btn_ninguna, self.btn_invertir):
            b.setEnabled(libre and self._analizado)
        hay_manual = self._clave_seleccionada(self.tabla_manual) is not None
        self.btn_manual_detalles.setEnabled(libre and seguro and hay_manual)
        self.btn_manual_actualizar.setEnabled(libre and seguro and hay_manual)
        self.btn_manual_copiar.setEnabled(hay_manual)
        self.btn_detener.setEnabled(not libre and self._modo_flujo == "actualizar" and not self._detener)
        self.btn_cancelar.setEnabled(not libre)

    def _cambiar_pinning_store(self):
        """Activa o quita BypassCertificatePinningForMicrosoftStore (opción de administrador de winget)."""
        seg = self._seguridad or {}
        if self._flujo is not None or not seg.get("winget"):
            return
        activar = not seg.get("sin_pinning_store")
        args = ["settings", "--enable" if activar else "--disable", AJUSTE_PINNING_STORE]
        if not self.sin_dialogos:
            caja = QMessageBox(self)
            caja.setWindowTitle(APP_NOMBRE)
            if not self.es_admin:
                caja.setIcon(QMessageBox.Icon.Information)
                caja.setText("Es una opción de administrador de winget: abre la app como administrador y vuelve a "
                             "pulsar el botón.\n\nO, en una terminal como administrador:\nwinget " + " ".join(args))
                b_admin = caja.addButton("Reabrir como administrador", QMessageBox.ButtonRole.AcceptRole)
                caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
                caja.exec()
                if caja.clickedButton() is b_admin:
                    self._reabrir_admin()
                return
            quien = seg.get("https_interceptado") or "tu antivirus"
            if activar:
                caja.setIcon(QMessageBox.Icon.Warning)
                caja.setText(f"winget dejará de exigir el certificado propio de Microsoft para la Microsoft Store "
                             f"(«{AJUSTE_PINNING_STORE}»). Seguirá comprobando que Windows confíe en el certificado, "
                             f"que ahora es el de {quien}.\n\nAsí vuelven a salir y a actualizarse las apps de la "
                             "Store, pero si alguien suplantara la Store con un certificado que tu equipo acepte, "
                             "winget ya no lo notaría. El repositorio winget no cambia: su catálogo va firmado y "
                             "cada instalador se comprueba con su SHA256.")
                caja.setInformativeText("Se puede revertir con el mismo botón. Es lo mismo que ejecutar, como "
                                        "administrador: winget " + " ".join(args))
                b_si = caja.addButton("Permitirlo", QMessageBox.ButtonRole.AcceptRole)
            else:
                caja.setIcon(QMessageBox.Icon.Question)
                caja.setText("winget volverá a exigir el certificado de Microsoft para la Store "
                             f"(«{AJUSTE_PINNING_STORE}» desactivado)."
                             + (f"\n\nComo {quien} sigue inspeccionando tu HTTPS, la Store volverá a dar el error "
                                "0x8A15005E." if seg.get("https_interceptado") else ""))
                b_si = caja.addButton("Volver a exigirlo", QMessageBox.ButtonRole.AcceptRole)
            caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
            caja.exec()
            if caja.clickedButton() is not b_si:
                return
        elif not self.es_admin:
            return

        def flujo():
            self.consola.agregar("▶ " + comando_visible(args), "titulo")
            r = yield self._winget(seg["winget"], args, True, 60)
            if r.abortado:
                return
            if r.codigo == 0:
                self.consola.agregar(f"✓ «{AJUSTE_PINNING_STORE}» " + ("activado" if activar else "desactivado")
                                     + ": se vuelve a buscar para leerlo y ver la Store.", "ok")
            else:
                self.salio_bien = False
                self.consola.agregar(f"winget no pudo cambiar el ajuste ({codigo_hex(r.codigo)}).", "error")
        self._iniciar_flujo(flujo(), "ajuste", "Cambiando el ajuste de winget…",
                            al_terminar=lambda: self.salio_bien and self.analizar(False))

    def _copiar_comando_manual(self):
        p = self._paquetes.get(self._clave_seleccionada(self.tabla_manual) or "")
        if p is not None:
            QApplication.clipboard().setText(comando_visible(self._args_actualizar(p)))

    def _mostrar_seguridad(self, seg: dict | None):
        while self.caja_seguridad.count():
            item = self.caja_seguridad.takeAt(0)
            if item.layout():
                while item.layout().count():
                    sub = item.layout().takeAt(0)
                    if sub.widget():
                        sub.widget().deleteLater()
            if item.widget():
                item.widget().deleteLater()
        sin_pinning = bool(seg and seg.get("sin_pinning_store"))
        self.btn_store.setVisible(bool(seg and seg.get("winget") and (seg.get("https_interceptado") or sin_pinning)))
        self.btn_store.setText("Volver a exigir el certificado de la Store…" if sin_pinning
                               else "Permitir la Store con la inspección HTTPS…")
        self.btn_store.setToolTip(f"winget settings --{'disable' if sin_pinning else 'enable'} {AJUSTE_PINNING_STORE}"
                                  " (necesita administrador)")
        if seg is None:
            self.caja_seguridad.addWidget(etiqueta("Se revisa al buscar actualizaciones.", "suave"))
            return
        comprobaciones = list(seg["comprobaciones"])
        if self._origenes_actualizados:
            comprobaciones.append(("ok", f"Orígenes actualizados a las {self._origenes_actualizados} "
                                         "(winget source update)."))
        for tipo, texto in comprobaciones:
            fila = QHBoxLayout()
            fila.setSpacing(SPACING_SM)
            icono = QLabel(ICONOS_TIPO[tipo])
            icono.setProperty("class", {"ok": "ok", "aviso": "aviso", "error": "error-texto"}.get(tipo, "suave"))
            icono.setFixedWidth(16)
            icono.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
            fila.addWidget(icono)
            lbl = etiqueta(texto, "suave" if tipo == "info" else "normal")
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            fila.addWidget(lbl, 1)
            self.caja_seguridad.addLayout(fila)
        tipos = {t for t, _ in seg["comprobaciones"]}
        if "error" in tipos:
            texto, clase = "✗ Seguridad: revisa los avisos", "chip-error"
        elif "aviso" in tipos:
            texto, clase = "⚠ Seguridad: con avisos", "chip-aviso"
        else:
            texto, clase = "✓ Seguridad: todo bien", "chip-ok"
        self.chip_seguridad.setText(texto)
        self.chip_seguridad.setToolTip("Los detalles están abajo, en «Seguridad»")
        self.chip_seguridad.setProperty("class", clase)
        refrescar_estilo(self.chip_seguridad)
        self._acomodar()

    # ─── reporte ───
    def _completar_reporte(self, reporte: dict, comprobado: bool = True):
        """Compara con el análisis nuevo: qué versión quedó realmente instalada."""
        ahora = {}
        for p in self._paquetes.values():
            ahora.setdefault(p["id"].lower(), p)
        for clave in reporte["orden"]:
            f = reporte["filas"][clave]
            actual = ahora.get(f["id"].lower())
            if not comprobado:
                f["despues"] = "(sin comprobar)"
                continue
            comprobar_fila_reporte(f, actual)
            if actual is None:
                continue
            # el paquete sigue en la tabla: muestra el resultado de esta vez
            actual["resultado"] = (f["tipo"], f["texto"])
        self._llenar_tablas()

    @staticmethod
    def _resumen_reporte(reporte: dict) -> str:
        cuenta = defaultdict(int)
        for f in reporte["filas"].values():
            cuenta[f["tipo"]] += 1
        partes = []
        for tipo, texto in (("ok", "actualizados"), ("reinicio", "con reinicio pendiente"), ("aviso", "con avisos"),
                            ("error", "con fallo"), ("omitido", "omitidos"), ("cancelado", "cancelados")):
            if cuenta[tipo]:
                partes.append(f"{cuenta[tipo]} {texto}")
        return ", ".join(partes) or "sin cambios"

    def _texto_reporte(self, reporte: dict) -> str:
        filas = [dict(reporte["filas"][c]) for c in reporte["orden"]]
        for f in filas:
            f["antes"], f["despues"] = version_visible(f["antes"]), f["despues"] or "—"
        anchos = {k: max([ancho_texto(t)] + [ancho_texto(str(f[k])) for f in filas])
                  for k, t in (("nombre", "PROGRAMA"), ("id", "ID"), ("antes", "ANTES"),
                               ("despues", "DESPUÉS"), ("objetivo", "OBJETIVO"))}
        anchos = {k: min(v, 40) for k, v in anchos.items()}

        def celda(texto, k):
            texto = str(texto)
            while ancho_texto(texto) > anchos[k]:
                texto = texto[:-2] + "…"
            return texto + " " * (anchos[k] - ancho_texto(texto))

        lineas = [f"REPORTE DE ACTUALIZACIONES · {APP_NOMBRE} {APP_VERSION}",
                  f"Inicio: {reporte['inicio']}   Fin: {reporte.get('fin', '—')}",
                  f"Resultado: {self._resumen_reporte(reporte)}", ""]
        cab = "  ".join([celda("PROGRAMA", "nombre"), celda("ID", "id"), celda("ANTES", "antes"),
                         celda("DESPUÉS", "despues"), celda("OBJETIVO", "objetivo"), "RESULTADO"])
        lineas += [cab, "-" * len(cab)]
        for f in filas:
            lineas.append("  ".join([celda(f["nombre"], "nombre"), celda(f["id"], "id"), celda(f["antes"], "antes"),
                                     celda(f["despues"], "despues"), celda(f["objetivo"], "objetivo"),
                                     f"{ICONOS_TIPO.get(f['tipo'], '•')} {f['texto']}"]))
        lineas += ["", "Detalle por paquete:"]
        for f in filas:
            lineas.append(f"· {f['nombre']} ({f['id']}, origen {f['origen']})")
            if f.get("verificacion"):
                lineas.append(f"    Verificación: {f['verificacion']}")
            if f.get("hash"):
                lineas.append("    winget comprobó el SHA256 del instalador antes de ejecutarlo.")
            if f.get("ubicacion"):
                lineas.append(f"    Carpeta de instalación (--location): {f['ubicacion']}")
            if f.get("codigo"):
                lineas.append(f"    Código de winget: {codigo_hex(f['codigo'])}")
        return "\n".join(lineas) + "\n"

    def _guardar_reporte(self, reporte: dict):
        ruta = CARPETA_REGISTROS / time.strftime("actualizaciones_%Y-%m-%d_%H-%M-%S.txt")
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(self._texto_reporte(reporte), encoding="utf-8")
            reporte["archivo"] = str(ruta)
            self.consola.agregar(f"Reporte guardado en «{ruta}».", "ok")
        except OSError as e:
            self.consola.agregar(f"No se pudo guardar el reporte: {e}", "aviso")

    def _ver_reporte(self):
        if not self._reporte or self.sin_dialogos:
            return
        DialogoReporte(self, self._reporte).exec()

    def reintentar(self, ids: list[str]):
        """Desde el reporte: vuelve a marcar solo esos paquetes y pide confirmación para actualizarlos."""
        buscados = {i.lower() for i in ids}
        if not self._analizado and self._flujo is None:     # un reporte de antes de apagar: primero hay que buscar
            self._seleccion_reabierta = buscados
            self.consola.agregar("Primero se busca de nuevo; al terminar quedan marcados los que faltaron.", "suave")
            self.analizar()
            return
        claves = [c for c, p in self._paquetes.items() if p["id"].lower() in buscados and p["grupo"] == "lote"]
        if not claves or self._flujo is not None:
            return
        self._seleccion = set(claves)
        self._llenar_tablas()
        self.actualizar_seleccionadas()


# ═════════════════════════════════════════════════════════════════════════════
# 7. ACERCA DE
# ═════════════════════════════════════════════════════════════════════════════

# ═════════════════════════════════════════════════════════════════════════════
# ACTUALIZAR LA APP (releases de GitHub)
# ═════════════════════════════════════════════════════════════════════════════

DEFAULT_ACTUALIZAR_APP = {
    "buscar_al_abrir": True,
    "ultima_revision": 0.0,     # time.time() de la última vez que GitHub respondió
    "etag": "",                 # con él, GitHub responde 304 si nada cambió (y no gasta de su límite)
    "release": None,            # lo último que se leyó de GitHub (ver leer_release)
    "omitida": "",              # versión de la que pediste no volver a avisar
}
INTERVALO_REVISION_APP = 24 * 3600
ESPERA_REVISION_AL_ABRIR = 4000         # ms: que la ventana ya esté lista antes de consultar
RE_VERSION_RELEASE = re.compile(r"\d[\w.+-]*")
RE_INSTALADOR_APP = re.compile(rf"^{APP_ID}_Setup_v?(\d[\w.]*)\.exe$", re.I)
HOSTS_DESCARGA_APP = ("github.com", "githubusercontent.com")
CARPETA_DESCARGA_APP = CARPETA_DATOS / "actualizacion"
ARG_ACTUALIZACION = "--actualizacion="  # «--actualizacion=1.4.0:0»: el ayudante la volvió a abrir tras instalar
VARIABLE_RELEASE_PRUEBA = "UTILIDADES_RELEASE_URL"     # pruebas: un JSON local en vez de la API de GitHub

# Cómo terminó el instalador: códigos de salida de Inno Setup y los del ayudante («hash», «falta», «inicio»)
CODIGOS_INSTALADOR = {
    "1": "el instalador no pudo arrancar (o no se dio el permiso de administrador)",
    "2": "se canceló antes de instalar",
    "3": "el instalador falló al prepararse",
    "4": "el instalador falló a mitad de la instalación",
    "5": "se canceló a mitad de la instalación",
    "7": "el instalador no pudo seguir (algún programa tenía sus archivos en uso)",
    "8": "Windows necesita reiniciarse antes de instalar",
    "hash": "el instalador cambió después de descargarlo (su SHA256 ya no coincidía) y no se abrió",
    "falta": "el instalador descargado ya no estaba (¿lo puso en cuarentena el antivirus?)",
    "inicio": "Windows o el antivirus no dejaron abrir el instalador",
}


def repo_de_github() -> str:
    """«dueño/repositorio» de APP_REPO."""
    return APP_REPO.rstrip("/").split("github.com/", 1)[-1]


def url_ultima_release() -> str:
    return variable_de_prueba(VARIABLE_RELEASE_PRUEBA) or f"https://api.github.com/repos/{repo_de_github()}/releases/latest"


def comparar_versiones(a: str | None, b: str | None) -> int | None:
    """-1, 0 o 1 según «a» sea menor, igual o mayor que «b» (1.3 = 1.3.0). None si alguna no se entiende."""
    x, y = numeros_de_version(a), numeros_de_version(b)
    if x is None or y is None:
        return None
    n = max(len(x), len(y))
    x, y = x + [0] * (n - len(x)), y + [0] * (n - len(y))
    return (x > y) - (x < y)


def fecha_legible(marca: float) -> str:
    """«hoy 21:55», «ayer 09:10» o «2026-10-28 09:10»."""
    import datetime
    d = datetime.datetime.fromtimestamp(marca)
    dia = {0: "hoy", 1: "ayer"}.get((datetime.date.today() - d.date()).days, f"{d:%Y-%m-%d}")
    return f"{dia} {d:%H:%M}"


def leer_release(datos: dict) -> dict | None:
    """
    Lo que la app usa de una release de GitHub: versión, notas, página y el instalador con su tamaño y el
    SHA256 que publica GitHub. None si es borrador, prerelease o su etiqueta no es una versión.
    """
    if not isinstance(datos, dict) or datos.get("draft") or datos.get("prerelease"):
        return None
    version = str(datos.get("tag_name") or "").strip().lstrip("vV")
    if not RE_VERSION_RELEASE.fullmatch(version):
        return None
    instalador = None
    for a in datos.get("assets") or []:
        m = RE_INSTALADOR_APP.match(str(a.get("name") or ""))
        if not m or not a.get("browser_download_url"):
            continue
        sha = str(a.get("digest") or "").lower().removeprefix("sha256:")
        candidato = {"nombre": a["name"], "url": str(a["browser_download_url"]), "tamano": int(a.get("size") or 0),
                     "sha256": sha if re.fullmatch(r"[0-9a-f]{64}", sha) else None}
        if instalador is None or comparar_versiones(m.group(1), version) == 0:
            instalador = candidato
    return {"version": version, "titulo": str(datos.get("name") or f"v{version}"),
            "notas": str(datos.get("body") or ""), "fecha": str(datos.get("published_at") or "")[:10],
            "pagina": str(datos.get("html_url") or f"{APP_REPO}/releases"), "instalador": instalador}


def consultar_ultima_release(etag: str = "") -> dict:
    """
    La última release publicada (corre en otro hilo): {"codigo", "release", "etag"}. Código 304 = nada
    cambió desde la consulta de ese etag; 404 = el repositorio aún no tiene releases.
    """
    import urllib.error
    import urllib.request
    cabeceras = {"Accept": "application/vnd.github+json", "User-Agent": f"{APP_ID}/{APP_VERSION}"}
    if etag:
        cabeceras["If-None-Match"] = etag
    try:
        with urllib.request.urlopen(urllib.request.Request(url_ultima_release(), headers=cabeceras), timeout=10) as r:
            datos = json.loads(r.read().decode("utf-8"))
            return {"codigo": 200, "release": leer_release(datos), "etag": r.headers.get("ETag") or ""}
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return {"codigo": 304, "release": None, "etag": etag}
        if e.code == 404:
            return {"codigo": 404, "release": None, "etag": ""}
        if e.code in (403, 429):
            raise RuntimeError("GitHub limitó las consultas desde tu conexión; se reintenta más tarde") from None
        raise


def describir_error_red(e: Exception) -> str:
    import socket
    import ssl
    import urllib.error
    motivo = e.reason if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError) else e
    if isinstance(motivo, TimeoutError):
        return "GitHub tardó demasiado en responder"
    if isinstance(motivo, ssl.SSLError):
        return f"falló la conexión segura con GitHub (¿un antivirus revisa HTTPS?): {motivo}"
    if isinstance(motivo, (socket.gaierror, ConnectionError)):
        return "sin conexión a internet (o GitHub no responde)"
    if isinstance(e, urllib.error.HTTPError):
        return f"GitHub respondió {e.code} {e.reason}"
    return str(e) if isinstance(e, (RuntimeError, ValueError)) else f"{type(e).__name__}: {e}"


def host_permitido(url: str) -> bool:
    """El instalador solo se baja de GitHub (github.com y sus servidores de descargas, siempre por HTTPS)."""
    p = urllib.parse.urlparse(url)
    if p.scheme == "file":
        return bool(variable_de_prueba(VARIABLE_RELEASE_PRUEBA))    # solo en las pruebas
    host = (p.hostname or "").lower()
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in HOSTS_DESCARGA_APP)


def instalada_con_instalador() -> bool:
    """La app corre desde donde la dejó su instalador de Inno Setup (que pone ahí unins000.exe)."""
    return forma_de_ejecucion() == "PyInstaller" and (carpeta_app() / "unins000.exe").is_file()


def control_inteligente_activo() -> bool:
    """El Control inteligente de aplicaciones de Windows 11, activado: bloquea programas sin firma reconocida."""
    if not ES_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy") as k:
            return winreg.QueryValueEx(k, "VerifiedAndReputablePolicyState")[0] == 1
    except OSError:
        return False


def script_firmas(rutas: list[str]) -> str:
    """Estado, firmante y huella del certificado de cada archivo (Get-AuthenticodeSignature)."""
    return ("$r = @(foreach ($f in @(" + ", ".join(ps_texto(x) for x in rutas) + ")) { "
            "$s = Get-AuthenticodeSignature -LiteralPath $f; [ordered]@{ Estado = [string]$s.Status; "
            "Firmante = if ($s.SignerCertificate) { $s.SignerCertificate.Subject } else { $null }; "
            "Huella = if ($s.SignerCertificate) { $s.SignerCertificate.Thumbprint } else { $null } } }); "
            "'" + MARCA_JSON + "' + (ConvertTo-Json -InputObject $r -Compress)")


def descargar_instalador_app(t: Tarea, instalador: dict, carpeta: Path) -> dict:
    """
    Descarga el instalador de la versión nueva (en otro hilo) y lo comprueba: que venga de GitHub, su tamaño,
    el SHA256 que publica GitHub y su firma digital (junto con la de esta versión, para compararlas). Se baja
    a un .part que solo se renombra si todo coincide. Devuelve {"ruta", "sha256", "firmas"}.
    """
    import hashlib
    import urllib.request
    sha_esperado = str(instalador.get("sha256") or "").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha_esperado):
        raise ValueError("GitHub no publicó el SHA256 de este instalador: sin él no se puede comprobar")
    if not host_permitido(instalador.get("url") or ""):
        raise ValueError(f"El enlace del instalador no es de GitHub: {instalador.get('url')}")
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.iterdir():             # lo de otras veces: descargas a medias o versiones viejas
        if viejo.is_file():
            try:
                viejo.unlink()
            except OSError:
                pass
    destino = carpeta / instalador["nombre"]
    parcial = destino.with_name(destino.name + ".part")
    esperado = int(instalador.get("tamano") or 0)
    h, hecho = hashlib.sha256(), 0
    try:
        pedido = urllib.request.Request(instalador["url"], headers={"User-Agent": f"{APP_ID}/{APP_VERSION}"})
        with urllib.request.urlopen(pedido, timeout=30) as r, open(parcial, "wb") as fh:
            if not host_permitido(r.geturl()):
                raise ValueError(f"La descarga se desvió a un sitio que no es de GitHub ({dominio(r.geturl())})")
            total = esperado or int(r.headers.get("Content-Length") or 0)
            while True:
                t.revisar()
                bloque = r.read(1 << 17)
                if not bloque:
                    break
                fh.write(bloque)
                h.update(bloque)
                hecho += len(bloque)
                t.progreso(hecho, total, f"Descargando… {formatear_bytes(hecho)}"
                                         + (f" de {formatear_bytes(total)}" if total else ""))
        if esperado and hecho != esperado:
            raise ValueError(f"Se descargaron {hecho:,} bytes y GitHub dice {esperado:,}: la descarga quedó incompleta")
        if h.hexdigest() != sha_esperado:
            raise ValueError("El SHA256 de lo descargado no coincide con el que publica GitHub (se borró)")
        os.replace(parcial, destino)
    finally:
        if parcial.exists():
            try:
                parcial.unlink()
            except OSError:
                pass
    t.progreso(0, 0, "Revisando la firma digital…")
    rutas = [str(destino)] + ([sys.executable] if forma_de_ejecucion() == "PyInstaller" else [])
    firmas = None
    try:
        programa, args = comando_powershell(script_firmas(rutas))
        salida = ejecutar_cancelable(t, [programa] + args, timeout=90, env=entorno_powershell()).stdout
        linea = next((x for x in salida.splitlines() if x.startswith(MARCA_JSON)), None)
        firmas = json.loads(linea[len(MARCA_JSON):]) if linea else None
    except Cancelado:
        raise
    except Exception:
        pass
    return {"ruta": str(destino), "sha256": sha_esperado, "firmas": firmas if isinstance(firmas, list) else None}


def evaluar_firma_instalador(firmas: list | None) -> tuple[str, str]:
    """
    (tipo, texto) de la firma del instalador, comparada con la de esta versión (si está compilada).
    «error» = no se instala: lo alteraron después de firmarlo, o tu versión está firmada y él no lo está
    con el mismo certificado.
    """
    if not firmas:
        return "aviso", "No se pudo revisar la firma digital (PowerShell no respondió); el SHA256 sí coincide."
    inst = firmas[0] or {}
    actual = (firmas[1] or {}) if len(firmas) > 1 else None
    nombre = nombre_del_certificado(inst.get("Firmante"))
    if inst.get("Estado") == "HashMismatch":
        return "error", "La firma digital del instalador no corresponde a su contenido: lo modificaron después de firmarlo."
    if actual and actual.get("Huella"):
        if inst.get("Huella") == actual["Huella"]:
            return "ok", f"Firmado con el mismo certificado que tu versión ({nombre})."
        return "error", (f"Tu versión está firmada por {nombre_del_certificado(actual.get('Firmante'))} y el "
                         "instalador " + (f"por otro certificado ({nombre})." if inst.get("Huella") else "no tiene firma."))
    if inst.get("Estado") == "Valid":
        return "ok", f"Firma digital válida: {nombre}."
    if inst.get("Huella"):
        return "info", f"Firmado por {nombre}, con un certificado que Windows no reconoce ({inst.get('Estado')})."
    return "info", "Sin firma digital" + (", igual que tu versión actual." if actual is not None else ".")


def argumentos_instalador(silencioso: bool, registro: Path) -> str:
    """
    Parámetros de Inno Setup. /SILENT: sin preguntas, solo la ventana de progreso, en la misma carpeta y con
    las opciones de la instalación anterior. /CLOSEAPPLICATIONS por si la app aún no terminó de cerrarse, y
    /NORESTARTAPPLICATIONS porque la vuelve a abrir el ayudante (si no, se abriría dos veces).
    """
    args = (["/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/NORESTARTAPPLICATIONS"] if silencioso else [])
    return " ".join(args + ["/SP-", "/NORESTART", f'/LOG="{registro}"'])


def script_ayudante_actualizar(instalador: str, sha256: str, argumentos: str, pid: int, app: str,
                               version: str, silencioso: bool) -> str:
    """
    El PowerShell aparte (sin ventana) que sigue vivo cuando la app se cierra: espera a que se cierre,
    vuelve a comprobar el SHA256 justo antes de abrir el instalador (Inno Setup pide el permiso de
    administrador) y al terminar vuelve a abrir la app con tus permisos normales, diciéndole cómo fue
    («--actualizacion=versión:código»). Con el asistente, si terminó bien, la abre el propio instalador.
    El instalador se deja abierto solo para lectura desde que se calcula su SHA256 hasta que termina: así
    nadie puede cambiarlo ni borrarlo entre la comprobación y el momento en que Windows pide el permiso.
    """
    return (f"try {{ Wait-Process -Id {int(pid)} -Timeout 60 -ErrorAction Stop }} catch {{ }}; "
            f"$f = {ps_texto(instalador)}; $codigo = 'inicio'; $fs = $null; "
            f"try {{ if (-not (Test-Path -LiteralPath $f)) {{ $codigo = 'falta' }} else {{ "
            f"$fs = [IO.File]::Open($f, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read); "
            f"$sha = [Security.Cryptography.SHA256]::Create(); "
            f"$h = [BitConverter]::ToString($sha.ComputeHash($fs)).Replace('-', ''); $sha.Dispose(); "
            f"if ($h -ne {ps_texto(sha256.upper())}) {{ $codigo = 'hash' }} "
            f"else {{ $p = Start-Process -FilePath $f -ArgumentList {ps_texto(argumentos)} -PassThru -Wait; "
            f"$codigo = [string]$p.ExitCode }} }} }} catch {{ }} finally {{ if ($fs) {{ $fs.Dispose() }} }}; "
            f"if ({'$true' if silencioso else '$false'} -or $codigo -ne '0') {{ Start-Process -FilePath {ps_texto(app)} "
            f"-ArgumentList ({ps_texto(f'{ARG_ACTUALIZACION}{version}:')} + $codigo) }}")


def lanzar_ayudante_actualizar(script: str) -> str | None:
    """Arranca el ayudante sin ventana y separado de la app (sigue vivo al cerrarla). None = arrancó."""
    programa, args = comando_powershell(script)
    flags = FLAGS_SIN_VENTANA | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    error: OSError | None = None
    # Fuera del «job» de la app si se puede (si la abrió otro programa que cierra todo lo suyo al salir)
    for separar in (getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0), 0):
        try:
            # El ayudante no se queda en la carpeta de la app (el instalador la reemplaza) ni en la de la
            # descarga (al volver a abrirse, la app la borra y con el ayudante dentro quedaba vacía)
            CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
            subprocess.Popen([programa] + args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=flags | separar, env=entorno_powershell(),
                             cwd=str(CARPETA_DATOS))
            return None
        except OSError as e:
            error = e
    return f"{type(error).__name__}: {error}"


def resultado_de_actualizacion(argv: list[str]) -> tuple[str, str] | None:
    """(versión que se instalaba, código) si el ayudante volvió a abrir la app tras el instalador."""
    for a in argv:
        if a.startswith(ARG_ACTUALIZACION):
            version, _, codigo = a[len(ARG_ACTUALIZACION):].partition(":")
            return version, codigo
    return None


class ActualizadorApp(QObject):
    """
    ¿Hay una versión nueva de la app en GitHub? Se consulta al abrir (si está activado y pasó un día desde
    la última vez) o con «Buscar ahora»: una sola consulta pequeña, en otro hilo y con ETag (si nada cambió,
    GitHub responde 304 y no gasta de su límite de 60 por hora). Sin internet no dice nada al abrir.
    """
    cambio = Signal()
    _respuesta = Signal(object)

    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self.config = config
        self.cfg = config.seccion("actualizar_app")
        for clave, valor in DEFAULT_ACTUALIZAR_APP.items():
            self.cfg.setdefault(clave, copy.deepcopy(valor))
        self.buscando = False
        self.error = ""
        self.pospuesta = False          # «Más tarde»: no vuelve a avisar en esta sesión
        self._respuesta.connect(self._recibir)

    def release(self) -> dict | None:
        """La última release que se leyó de GitHub (aunque no sea más nueva)."""
        r = self.cfg.get("release")
        return r if isinstance(r, dict) and numeros_de_version(r.get("version")) else None

    def nueva(self) -> dict | None:
        """La release de GitHub, si es más nueva que esta versión."""
        r = self.release()
        return r if r and comparar_versiones(r["version"], APP_VERSION) == 1 else None

    def debe_avisar(self) -> bool:
        r = self.nueva()
        return r is not None and not self.pospuesta and r["version"] != self.cfg.get("omitida")

    def al_abrir(self):
        """Avisa con lo que ya se sabía y, si toca, consulta GitHub unos segundos después (sin trabar nada)."""
        self.cambio.emit()
        transcurrido = time.time() - float(self.cfg.get("ultima_revision") or 0)
        if self.cfg.get("buscar_al_abrir") and not 0 <= transcurrido < INTERVALO_REVISION_APP:
            QTimer.singleShot(ESPERA_REVISION_AL_ABRIR, self.buscar)

    def buscar(self):
        if self.buscando:
            return
        self.buscando, self.error = True, ""
        self.cambio.emit()
        etag = str(self.cfg.get("etag") or "")

        def trabajar():
            try:
                r = consultar_ultima_release(etag)
            except Exception as e:
                r = {"error": describir_error_red(e)}
            try:
                self._respuesta.emit(r)
            except RuntimeError:            # la app ya se cerró
                pass
        threading.Thread(target=trabajar, daemon=True, name="buscar_version_app").start()

    def _recibir(self, r: dict):
        self.buscando = False
        if "error" in r:
            self.error = r["error"]
        else:
            self.cfg["ultima_revision"] = time.time()
            if r["codigo"] != 304:
                self.cfg["release"], self.cfg["etag"] = r["release"], r["etag"]
            self.config.guardar()
        self.cambio.emit()

    def cambiar_buscar_al_abrir(self, activo: bool):
        self.cfg["buscar_al_abrir"] = bool(activo)
        self.config.guardar()

    def posponer(self):
        self.pospuesta = True
        self.cambio.emit()

    def omitir(self):
        r = self.nueva()
        if r is not None:
            self.cfg["omitida"] = r["version"]
            self.config.guardar()
        self.cambio.emit()

    def texto_estado(self) -> tuple[str, str]:
        """(texto, clase del QLabel) para «Acerca de»."""
        if self.buscando:
            return "Buscando en GitHub…", "suave"
        cuando = float(self.cfg.get("ultima_revision") or 0)
        revisado = f" Revisado: {fecha_legible(cuando)}." if cuando else ""
        if self.error:
            return f"No se pudo revisar: {self.error}.{revisado}", "aviso"
        r = self.nueva()
        if r is not None:
            omitida = " (pediste no avisar de esta)" if r["version"] == self.cfg.get("omitida") else ""
            return f"Hay una versión nueva: {r['version']}{omitida}. Tienes la {APP_VERSION}.{revisado}", "ok"
        if not cuando:
            return "Aún no se ha revisado.", "suave"
        ultima = self.release()
        if ultima is None:
            return f"Aún no hay versiones publicadas en GitHub.{revisado}", "suave"
        if comparar_versiones(APP_VERSION, ultima["version"]) == 1:
            return (f"Tienes la {APP_VERSION}, más nueva que la última publicada en GitHub "
                    f"({ultima['version']}).{revisado}"), "suave"
        return f"Tienes la versión más reciente ({APP_VERSION}).{revisado}", "suave"


class AvisoApp(QFrame):
    """Franja bajo la barra superior: hay una versión nueva, o cómo terminó la actualización."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("avisoApp")
        h = QHBoxLayout(self)
        h.setContentsMargins(SPACING_LG, SPACING_SM, SPACING_LG, SPACING_SM)
        h.setSpacing(SPACING_SM)
        self.lbl = QLabel()
        self.lbl.setWordWrap(True)
        self.lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        h.addWidget(self.lbl, 1)
        self._botones = QHBoxLayout()
        self._botones.setSpacing(SPACING_SM)
        h.addLayout(self._botones)
        self.tipo = ""
        self.hide()

    def mostrar(self, texto: str, tipo: str, botones: list[tuple]):
        """tipo: «info» (versión nueva), «ok» o «aviso». botones: [(texto, clase, al pulsar)]."""
        self.tipo = tipo
        self.setProperty("tipo", tipo)
        refrescar_estilo(self)
        refrescar_estilo(self.lbl)
        self.lbl.setText(texto)
        while self._botones.count():
            w = self._botones.takeAt(0).widget()
            if w is not None:
                w.hide()            # deleteLater no lo quita hasta volver al bucle de eventos
                w.deleteLater()
        for nombre, clase, accion in botones:
            b = boton(nombre, clase)
            b.clicked.connect(accion)
            self._botones.addWidget(b)
        self.show()

    def ocultar(self):
        self.tipo = ""
        self.hide()


def navegador_notas(release: dict) -> QTextBrowser:
    """Las notas de una release (Markdown de GitHub) con sus enlaces."""
    notas = QTextBrowser()
    notas.setObjectName("notasRelease")
    notas.setOpenLinks(False)           # solo se abren en el navegador los enlaces web (no file:, ni otros)
    notas.anchorClicked.connect(lambda url: url.scheme() in ("http", "https") and QDesktopServices.openUrl(url))
    notas.setMarkdown(release.get("notas") or "_Esta versión no trae notas._")
    return notas


def ver_novedades(parent: QWidget, release: dict):
    d = QDialog(parent)
    d.setWindowTitle(f"Novedades de la versión {release['version']}")
    v = QVBoxLayout(d)
    v.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
    v.setSpacing(SPACING_MD)
    t = QLabel(f"{APP_NOMBRE} {release['version']}")
    t.setProperty("class", "titulo-pagina")
    v.addWidget(t)
    v.addWidget(navegador_notas(release), 1)
    fila = QHBoxLayout()
    fila.addStretch(1)
    b = boton("Cerrar", "primario")
    b.clicked.connect(d.accept)
    fila.addWidget(b)
    v.addLayout(fila)
    d.resize(720, 560)
    d.exec()


class DialogoActualizarApp(QDialog):
    """
    Novedades de la versión nueva y cómo instalarla: descarga el instalador de GitHub, lo comprueba
    (tamaño, SHA256 y firma) y deja un ayudante instalándolo mientras la app se cierra.
    """

    def __init__(self, ventana, release: dict):
        super().__init__(ventana)
        self.ventana, self.release = ventana, release
        self.tarea: Tarea | None = None
        self.setWindowTitle(f"Actualizar a la versión {release['version']}")
        v = QVBoxLayout(self)
        v.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        v.setSpacing(SPACING_MD)
        t = QLabel(f"{APP_NOMBRE} {release['version']}")
        t.setProperty("class", "titulo-pagina")
        v.addWidget(t)
        inst = release.get("instalador") or {}
        datos = [f"Tienes la {APP_VERSION}"]
        if release.get("fecha"):
            datos.append(f"publicada el {release['fecha']}")
        if inst.get("tamano"):
            datos.append(f"instalador de {formatear_bytes(inst['tamano'])}")
        v.addWidget(etiqueta(" · ".join(datos), "suave"))
        v.addWidget(etiqueta("NOVEDADES"))
        v.addWidget(navegador_notas(release), 1)

        # Cómo se instala: sola solo si esta copia la dejó su instalador y GitHub publica el SHA256
        self.instalable = False
        self.rb_sola = self.rb_asistente = self.btn_instalar = None
        if not instalada_con_instalador():
            motivo = ("corre desde el código fuente" if forma_de_ejecucion() == "Código fuente"
                      else "no se instaló con su instalador (es un .exe suelto)")
            v.addWidget(etiqueta(f"Esta copia {motivo}: descarga la versión nueva desde su página de GitHub.", "aviso"))
        elif not inst:
            v.addWidget(etiqueta("Esta versión no trae el instalador en GitHub: revísala en su página.", "aviso"))
        elif not inst.get("sha256"):
            v.addWidget(etiqueta("GitHub no publicó el SHA256 de este instalador y sin él no se instala sola: "
                                 "descárgalo desde su página.", "aviso"))
        else:
            self.instalable = True
            self.rb_sola = QRadioButton("Instalar sola (recomendado)")
            self.rb_asistente = QRadioButton("Con el asistente del instalador")
            grupo = QButtonGroup(self)
            for rb in (self.rb_sola, self.rb_asistente):
                grupo.addButton(rb)
            self.rb_sola.setChecked(True)
            explicaciones = (
                (self.rb_sola, "La app se cierra, Windows pide permiso de administrador una vez (se instala en Archivos "
                               "de programa) y se instala sin preguntas, en la misma carpeta y con tus mismas opciones. "
                               "Al terminar, la app se vuelve a abrir sola. Instalar implica aceptar el contrato de "
                               "licencia (EULA) de la versión nueva, que queda en la carpeta de la app."),
                (self.rb_asistente, "Ves cada paso: contrato, carpeta y accesos directos. Al final, el instalador "
                                    "ofrece abrir la app."))
            for rb, texto in explicaciones:
                v.addWidget(rb)
                lbl = etiqueta(texto, "suave")
                lbl.setContentsMargins(SPACING_LG, 0, 0, 0)
                v.addWidget(lbl)
            if control_inteligente_activo():
                v.addWidget(etiqueta("El Control inteligente de aplicaciones de Windows está activado: bloquea los "
                                     "instaladores que no tienen una firma reconocida.", "aviso"))

        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.hide()
        v.addWidget(self.barra)
        self.lbl_estado = etiqueta("", "suave")
        self.lbl_estado.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_estado.hide()
        v.addWidget(self.lbl_estado)

        fila = QHBoxLayout()
        fila.setSpacing(SPACING_SM)
        pagina = release.get("pagina") or f"{APP_REPO}/releases"
        b = boton("Ver en GitHub", None if self.instalable else "primario", pagina)
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(pagina)))
        fila.addWidget(b)
        fila.addStretch(1)
        self.btn_cerrar = boton("Cerrar")
        self.btn_cerrar.clicked.connect(self.reject)
        fila.addWidget(self.btn_cerrar)
        if self.instalable:
            self.btn_instalar = boton("Descargar e instalar", "primario")
            self.btn_instalar.clicked.connect(self._descargar)
            fila.addWidget(self.btn_instalar)
        v.addLayout(fila)

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._drenar)
        pantalla = (ventana.screen() or QApplication.primaryScreen()).availableGeometry()
        self.resize(min(760, int(pantalla.width() * 0.95)), min(700, int(pantalla.height() * 0.9)))

    def _estado(self, texto: str, clase: str):
        self.lbl_estado.setText(texto)
        self.lbl_estado.setProperty("class", clase)
        refrescar_estilo(self.lbl_estado)
        self.lbl_estado.show()

    def _activar(self, activo: bool):
        for w in (self.rb_sola, self.rb_asistente, self.btn_instalar):
            w.setEnabled(activo)
        self.btn_cerrar.setText("Cerrar" if activo else "Cancelar")

    def _descargar(self):
        ocupadas = self.ventana.tareas_en_curso()
        if ocupadas:
            QMessageBox.information(self, APP_NOMBRE, "Para instalar, la app se cierra: espera a que termine lo que "
                                                      f"está en curso ({', '.join(ocupadas)}).")
            return
        self._activar(False)
        self.barra.setRange(0, 0)
        self.barra.show()
        self._estado("Conectando con GitHub…", "suave")
        self.tarea = Tarea(descargar_instalador_app, self.release["instalador"], CARPETA_DESCARGA_APP, parent=self)
        self.tarea.listo.connect(self._descargado)
        self.tarea.fallo.connect(lambda m: self._detenido(f"✗ No se descargó: {m}", "error-texto"))
        self.tarea.cancelado.connect(lambda: self._detenido("Descarga cancelada.", "suave"))
        self.tarea.start()
        self._timer.start()

    def _drenar(self):
        if self.tarea is None:
            return
        _, avance = self.tarea.tomar()
        if avance:
            actual, total, texto = avance
            if total:
                self.barra.setRange(0, 1000)
                self.barra.setValue(int(actual * 1000 / total))
            else:
                self.barra.setRange(0, 0)
            if texto:
                self._estado(texto, "suave")

    def _fin_tarea(self):
        self._timer.stop()
        if self.tarea is not None:
            self.tarea.wait()
            self.tarea = None
        self.barra.hide()

    def _detenido(self, texto: str, clase: str):
        self._fin_tarea()
        self._estado(texto, clase)
        self._activar(True)
        self.btn_instalar.setText("Reintentar")

    def _descargado(self, r: dict):
        self._fin_tarea()
        tipo, texto_firma = evaluar_firma_instalador(r["firmas"])
        marca = {"ok": "✓", "info": "•", "aviso": "⚠", "error": "✗"}[tipo]
        lineas = "✓ Tamaño y SHA256 iguales a los que publica GitHub.\n" + f"{marca} {texto_firma}"
        if tipo == "error":
            try:
                Path(r["ruta"]).unlink()
            except OSError:
                pass
            self._detenido(lineas + "\nNo se instala.", "error-texto")
            self.btn_instalar.setEnabled(False)
            return
        firma_valida = bool(r["firmas"]) and (r["firmas"][0] or {}).get("Estado") == "Valid"
        if control_inteligente_activo() and not firma_valida and QMessageBox.question(
                self, APP_NOMBRE, "El Control inteligente de aplicaciones de Windows está activado y el instalador "
                                  "no tiene una firma que Windows reconozca: lo más probable es que lo bloquee.\n\n"
                                  "¿Intentarlo de todos modos?") != QMessageBox.StandardButton.Yes:
            self._detenido(lineas + "\nNo se instaló: descárgalo desde su página de GitHub.", "aviso")
            return
        self._estado(lineas + "\nCerrando la app para instalar…", "ok")
        self._instalar(r)

    def _instalar(self, r: dict):
        silencioso = self.rb_sola.isChecked()
        version = self.release["version"]
        try:
            CARPETA_REGISTROS.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        script = script_ayudante_actualizar(
            r["ruta"], r["sha256"], argumentos_instalador(silencioso, CARPETA_REGISTROS / f"instalacion_v{version}.log"),
            os.getpid(), comando_de_la_app()[0], version, silencioso)
        motivo = lanzar_ayudante_actualizar(script)
        if motivo:
            self._detenido(f"✗ No se pudo abrir el instalador: {motivo}", "error-texto")
            return
        self.accept()
        QTimer.singleShot(0, self.ventana.cerrar_para_actualizar)

    def reject(self):
        if self.tarea is not None:          # primero se cancela la descarga; el diálogo sigue abierto
            self.tarea.cancelar()
            return
        super().reject()


HERRAMIENTAS = [
    ("Copiar", "Robocopy con exclusiones, % y tiempo restante, multihilo según el disco."),
    ("Organizar", "Mueve o copia archivos a una carpeta por extensión, sin sobrescribir."),
    ("Listar rutas", "Un .txt con las rutas de archivos y carpetas, con filtros."),
    ("Info entorno", "Versiones de Python y de cada librería de un venv o del global."),
    ("Licencias", "THIRD_PARTY_NOTICES.txt de un venv, con JSON extra opcional."),
    ("Actualizaciones", "winget upgrade con SHA256, firma digital (PowerShell) y reporte de cada paquete."),
]


class PaginaAcerca(QWidget):
    def __init__(self, ventana):
        super().__init__()
        self.setObjectName("pagina")
        self.ventana = ventana
        dpr = ventana.devicePixelRatioF() or 1.0

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        contenido = QWidget()
        contenido.setObjectName("contenidoScroll")
        scroll.setWidget(contenido)
        raiz.addWidget(scroll)
        v = QVBoxLayout(contenido)
        v.setContentsMargins(SPACING_LG, SPACING_MD, SPACING_LG, SPACING_LG)
        v.setSpacing(SPACING_MD)

        lbl = QLabel("Acerca de")
        lbl.setProperty("class", "titulo-pagina")
        v.addWidget(lbl)

        # ─── Presentación + creador ───
        fila = QHBoxLayout()
        fila.setSpacing(SPACING_MD)
        heroe, lay = tarjeta()
        lay.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        cabeza = QHBoxLayout()
        cabeza.setSpacing(SPACING_LG)
        logo = QLabel()
        logo.setPixmap(pixmap_escalado("logo_app.png", 96, dpr))
        cabeza.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        textos = QVBoxLayout()
        textos.setSpacing(SPACING_SM)
        nombre = QLabel(APP_NOMBRE)
        nombre.setProperty("class", "titulo-pagina")
        textos.addWidget(nombre)
        version = QLabel(f"Versión {APP_VERSION}")
        version.setProperty("class", "version")
        textos.addWidget(version, 0, Qt.AlignmentFlag.AlignLeft)
        textos.addWidget(etiqueta("Varias utilidades en una sola ventana: copiar, organizar, listar rutas, "
                                  "revisar entornos de Python y sus licencias, y actualizar programas con winget.",
                                  "suave"))
        textos.addStretch(1)
        cabeza.addLayout(textos, 1)
        lay.addLayout(cabeza)
        fila.addWidget(heroe, 3)

        autor, lay = tarjeta()
        lay.setContentsMargins(SPACING_LG, SPACING_LG, SPACING_LG, SPACING_LG)
        avatar = QLabel()
        avatar.setPixmap(pixmap_circular("avatar_DoMiN.jpg", 88, dpr))
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(avatar)
        for texto, clase in (("CREADO POR", "etiqueta"), (APP_AUTOR, "autor"),
                             (f"{APP_AUTOR_NOMBRE} · © {APP_ANIO}", "suave")):
            w = etiqueta(texto, clase)
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(w)
        fila.addWidget(autor, 2)
        v.addLayout(fila)

        # ─── Versión nueva en GitHub ───
        act = ventana.actualizador
        card, lay = tarjeta("Actualizaciones de la app")
        self.lbl_version_app = etiqueta("", "suave")
        self.lbl_version_app.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.lbl_version_app)
        self.chk_buscar_al_abrir = QCheckBox("Buscar versiones nuevas al abrir la app (una consulta a GitHub, "
                                             "como mucho una vez al día)")
        self.chk_buscar_al_abrir.setChecked(bool(act.cfg.get("buscar_al_abrir")))
        self.chk_buscar_al_abrir.toggled.connect(act.cambiar_buscar_al_abrir)
        lay.addWidget(self.chk_buscar_al_abrir)
        botones = QHBoxLayout()
        botones.setSpacing(SPACING_SM)
        self.btn_buscar_version = boton("Buscar ahora", tooltip="Consulta la última versión publicada en GitHub")
        self.btn_buscar_version.clicked.connect(act.buscar)
        botones.addWidget(self.btn_buscar_version)
        self.btn_ver_version = boton("Ver y actualizar", "primario")
        self.btn_ver_version.clicked.connect(ventana.abrir_actualizacion)
        botones.addWidget(self.btn_ver_version)
        b = boton("Versiones en GitHub", "fantasma", f"{APP_REPO}/releases")
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(f"{APP_REPO}/releases")))
        botones.addWidget(b)
        botones.addStretch(1)
        lay.addLayout(botones)
        v.addWidget(card)
        act.cambio.connect(self._refrescar_version)
        self._refrescar_version()

        # ─── Herramientas ───
        card, lay = tarjeta("Herramientas")
        g = grid_opciones()
        for i, (nombre_h, desc) in enumerate(HERRAMIENTAS):
            n = QLabel(nombre_h)
            n.setProperty("class", "dato")
            g.addWidget(n, i, 0)
            g.addWidget(etiqueta(desc, "suave"), i, 1)
        lay.addLayout(g)
        v.addWidget(card)

        # ─── Información técnica ───
        card, lay = tarjeta("Información")
        g = grid_opciones()
        datos = [
            ("VERSIÓN", APP_VERSION),
            ("EJECUCIÓN", forma_de_ejecucion()),
            ("PYTHON", sys.version.split()[0]),
            ("INTERFAZ", f"PySide6 {PYSIDE_VERSION} · Qt {qVersion()} (LGPL v3)"),
            ("CONFIGURACIÓN", str(CONFIG_PATH)),
            ("REGISTROS", str(CARPETA_REGISTROS)),
        ]
        for i, (nombre_d, valor) in enumerate(datos):
            g.addWidget(etiqueta(nombre_d), i, 0)
            lbl = QLabel(valor)
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            g.addWidget(lbl, i, 1)
        lay.addLayout(g)
        botones = QHBoxLayout()
        botones.setSpacing(SPACING_SM)
        b = boton("Abrir registros", tooltip="Reportes de Actualizaciones y registros completos de robocopy")
        b.clicked.connect(self._abrir_registros)
        botones.addWidget(b)
        b = boton("Abrir carpeta de datos", "fantasma",
                  "Configuración, sesiones guardadas, registros y fallo_grave.log")
        b.clicked.connect(lambda: abrir_en_sistema(CARPETA_DATOS))
        botones.addWidget(b)
        botones.addStretch(1)
        lay.addLayout(botones)
        v.addWidget(card)

        # ─── Licencia (avisos legales que pide la GPL v3 en programas interactivos) ───
        card, lay = tarjeta(f"Licencia: {APP_LICENCIA}")
        lay.addWidget(etiqueta(
            f"© {APP_ANIO} {APP_AUTOR_NOMBRE} ({APP_AUTOR}). Este programa es software libre: puedes "
            "redistribuirlo y/o modificarlo bajo los términos de la Licencia Pública General de GNU, versión 3 "
            "o (a tu elección) cualquier versión posterior. Se distribuye con la esperanza de que sea útil, pero "
            "SIN NINGUNA GARANTÍA; ni siquiera la garantía implícita de COMERCIABILIDAD o IDONEIDAD PARA UN "
            "PROPÓSITO PARTICULAR.", "suave"))
        lay.addWidget(etiqueta(
            f"El logo de la app y el avatar de {APP_AUTOR} NO están bajo la GPL: tienen condiciones propias (botón "
            "«Logo y avatar»). Se pueden compartir sin modificar junto con este programa y mostrar en capturas y "
            "reseñas; las versiones modificadas deben usar imágenes propias. El dibujo original del avatar es de "
            "Nathan Brown (Room122).", "suave"))
        lay.addWidget(etiqueta(
            f"Usa PySide6 {PYSIDE_VERSION} y Qt {qVersion()}, de The Qt Company, bajo la GNU LGPL v3. Robocopy, PowerShell "
            "y winget son programas de Windows que la app solo ejecuta; no van incluidos.", "suave"))
        botones = QHBoxLayout()
        botones.setSpacing(SPACING_SM)
        b = boton("Ver licencia", tooltip="Texto completo de la GNU GPL v3")
        b.clicked.connect(lambda: self._ver_archivo_legal(
            "LICENSE", "Licencia Pública General de GNU v3", "https://www.gnu.org/licenses/gpl-3.0.html",
            "Texto oficial (en inglés) de la licencia del código · archivo LICENSE"))
        botones.addWidget(b)
        b = boton("Logo y avatar", "fantasma", "Condiciones de uso del logo y del avatar (no están bajo la GPL)")
        b.clicked.connect(lambda: self._ver_archivo_legal(
            "LICENCIA_LOGO_Y_AVATAR.txt", "Logo y avatar: condiciones de uso", None))
        b.setVisible(archivo_legal("LICENCIA_LOGO_Y_AVATAR.txt") is not None)
        botones.addWidget(b)
        b = boton("Avisos de terceros", "fantasma", "Licencias de PySide6, Qt y Python incluidos en el .exe")
        b.clicked.connect(lambda: self._ver_archivo_legal("THIRD_PARTY_NOTICES.txt", "Avisos de terceros", None))
        b.setVisible(archivo_legal("THIRD_PARTY_NOTICES.txt") is not None)   # solo existe en la versión compilada
        botones.addWidget(b)
        b = boton("Código fuente", "fantasma", APP_REPO)
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(APP_REPO)))
        botones.addWidget(b)
        botones.addStretch(1)
        lay.addLayout(botones)
        v.addWidget(card)

        v.addStretch(1)
        pie = etiqueta(f"© {APP_ANIO} {APP_AUTOR_NOMBRE} ({APP_AUTOR}) · {APP_LICENCIA}", "suave")
        pie.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(pie)

    def _refrescar_version(self):
        act = self.ventana.actualizador
        texto, clase = act.texto_estado()
        self.lbl_version_app.setText(texto)
        self.lbl_version_app.setProperty("class", clase)
        refrescar_estilo(self.lbl_version_app)
        self.btn_buscar_version.setEnabled(not act.buscando)
        nueva = act.nueva()
        self.btn_ver_version.setVisible(nueva is not None)
        if nueva is not None:
            self.btn_ver_version.setText(f"Ver y actualizar a la {nueva['version']}")

    @staticmethod
    def _abrir_registros():
        try:
            CARPETA_REGISTROS.mkdir(parents=True, exist_ok=True)     # aún no hay registros la primera vez
        except OSError:
            pass
        abrir_en_sistema(CARPETA_REGISTROS)

    def _ver_archivo_legal(self, nombre: str, titulo: str, url_respaldo: str | None, subtitulo: str = ""):
        ruta = archivo_legal(nombre)
        if ruta is None:
            if url_respaldo:
                QDesktopServices.openUrl(QUrl(url_respaldo))
            else:
                QMessageBox.information(self, APP_NOMBRE, f"No se encontró {nombre}.")
            return
        DialogoTexto(self, titulo, subtitulo or f"Archivo {ruta.name}", leer_texto(ruta), ajustar_ancho=True).exec()

    # Misma interfaz que las demás páginas (la ventana las recorre al cerrar)
    def ocupada(self) -> bool:
        return False

    def cancelar(self):
        pass

    def esperar(self, ms: int = 0):
        pass


# ═════════════════════════════════════════════════════════════════════════════
# VENTANA PRINCIPAL
# ═════════════════════════════════════════════════════════════════════════════

class VentanaPrincipal(QMainWindow):
    def __init__(self, app: QApplication, config: Config):
        super().__init__()
        self.app, self.config = app, config
        self.actualizador = ActualizadorApp(config, self)
        # Como cmd: «Administrador:» delante del título si tiene esos permisos
        self.setWindowTitle(("Administrador: " if es_administrador() else "") + f"{APP_NOMBRE} {APP_VERSION}")
        self.setMinimumSize(900, 560)
        self._ajustar_a_pantalla()

        self.f_cuerpo = elegir_fuente(FUENTES_CUERPO)
        self.f_titulo = elegir_fuente(FUENTES_TITULO)
        self.f_mono = elegir_fuente(FUENTES_MONO)
        app.setFont(QFont(self.f_cuerpo, 10))

        self.partes_registro: dict[float, float] = {}       # las que cambiaste arrastrando (ver Pagina.PARTE_REGISTRO)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setVisible(False)        # se cambia de página con el menú de la izquierda
        self.paginas = [
            ("Copiar", PaginaCopiar(self)),
            ("Organizar", PaginaOrganizar(self)),
            ("Listar rutas", PaginaRutas(self)),
            ("Info entorno", PaginaEntorno(self)),
            ("Licencias", PaginaLicencias(self)),
            ("Actualizaciones", PaginaActualizar(self)),
        ]
        self.pagina_acerca = PaginaAcerca(self)
        self.paginas.append(("Acerca de", self.pagina_acerca))
        for nombre, pagina in self.paginas:
            self.tabs.addTab(pagina, nombre)

        raiz = QWidget()
        raiz.setObjectName("raiz")
        h = QHBoxLayout(raiz)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._crear_menu())
        v = QVBoxLayout()
        v.setSpacing(0)
        self.aviso_app = AvisoApp()
        v.addWidget(self.aviso_app)
        self.actualizador.cambio.connect(self._refrescar_aviso_app)
        v.addWidget(self.tabs, 1)
        h.addLayout(v, 1)
        self.setCentralWidget(raiz)
        self.tabs.currentChanged.connect(self._marcar_en_menu)
        self._marcar_en_menu(self.tabs.currentIndex())

        idx = self.config.datos.get("pestana", 0)
        if isinstance(idx, int) and 0 <= idx < self.tabs.count():
            self.tabs.setCurrentIndex(idx)
        self.aplicar_tema(self.config.datos["tema"])
        self._despierta = False
        self._reloj_suspension = QTimer(self)
        self._reloj_suspension.setInterval(3000)
        self._reloj_suspension.timeout.connect(self._cuidar_suspension)
        self._reloj_suspension.start()
        if self.config.error:
            self.paginas[0][1].consola.agregar(self.config.error, "aviso")

    # Menú: (título del grupo, [(página, icono, ayuda)]). «ESTA APP» va aparte, abajo: así las actualizaciones de
    # tus programas no se confunden con las de la propia app, que están en «Acerca de»
    ANCHO_MENU = 212
    GRUPOS_MENU = (
        ("ARCHIVOS", (("Copiar", "copiar", "Copiar carpetas con robocopy"),
                      ("Organizar", "organizar", "Reunir archivos en una carpeta por extensión"),
                      ("Listar rutas", "rutas", "Guardar en un .txt las rutas de una carpeta"))),
        ("PYTHON", (("Info entorno", "entorno", "Versiones de los paquetes de un entorno"),
                    ("Licencias", "licencias", "Licencias de los paquetes de un entorno"))),
        ("PROGRAMAS DE TU PC", (("Actualizaciones", "actualizar", "Actualizar con winget los programas instalados "
                                                                  "en tu PC. El número es cuántas faltan."),)),
        ("ESTA APP", (("Acerca de", "acerca", "Versión, licencia y actualizaciones de Utilidades de archivos"),)),
    )

    def _crear_menu(self) -> QFrame:
        menu = QFrame()
        menu.setObjectName("menuLateral")
        menu.setFixedWidth(self.ANCHO_MENU)
        m = QVBoxLayout(menu)
        m.setContentsMargins(SPACING_SM, SPACING_MD, SPACING_SM, SPACING_SM + SPACING_XS)
        m.setSpacing(2)
        dpr = self.devicePixelRatioF() or 1.0
        marca = QHBoxLayout()
        marca.setContentsMargins(SPACING_SM, 0, 0, 0)
        marca.setSpacing(SPACING_SM + SPACING_XS)
        logo = QLabel()
        logo.setPixmap(pixmap_escalado("logo_app.png", 32, dpr))
        marca.addWidget(logo)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        nombre = QLabel("Utilidades")
        nombre.setProperty("class", "titulo-card")
        textos.addWidget(nombre)
        version = etiqueta(f"de archivos · {APP_VERSION}", "suave")
        version.setWordWrap(False)
        textos.addWidget(version)
        marca.addLayout(textos, 1)
        m.addLayout(marca)

        indices = {nombre: i for i, (nombre, _) in enumerate(self.paginas)}
        self.grupo_menu = QButtonGroup(self)            # siempre hay uno marcado, aunque pulses el mismo
        self.grupo_menu.setExclusive(True)
        self.iconos_menu: list[tuple[QPushButton, str]] = []
        for titulo, paginas in self.GRUPOS_MENU:
            if titulo == "ESTA APP":
                m.addStretch(1)
                linea = QFrame()
                linea.setObjectName("lineaMenu")
                m.addWidget(linea)
            m.addWidget(etiqueta(titulo, "grupo-menu"))
            for pagina, dibujo, ayuda in paginas:
                b = boton(f"  {pagina}", "menu", ayuda)
                b.setAccessibleName(pagina)
                b.setCheckable(True)
                b.setFocusPolicy(Qt.FocusPolicy.TabFocus)       # el marco de foco, solo con el teclado
                b.setIconSize(QSize(18, 18))
                self.grupo_menu.addButton(b, indices[pagina])
                self.iconos_menu.append((b, dibujo))
                m.addWidget(b)
        self.grupo_menu.idClicked.connect(self.tabs.setCurrentIndex)

        # Cuántas actualizaciones faltan, dentro del botón y a la derecha
        b = self.grupo_menu.button(indices["Actualizaciones"])
        dentro = QHBoxLayout(b)
        dentro.setContentsMargins(0, 0, SPACING_SM + SPACING_XS, 0)
        dentro.addStretch(1)
        self.insignia = QLabel()
        self.insignia.setProperty("class", "insignia")
        self.insignia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.insignia.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.insignia.setVisible(False)
        dentro.addWidget(self.insignia)
        self.paginas[indices["Actualizaciones"]][1].pendientes_cambiaron.connect(self._poner_insignia)

        self.btn_tema = boton("", "menu", "Cambiar entre tema claro y oscuro")
        self.btn_tema.setIconSize(QSize(18, 18))
        self.btn_tema.clicked.connect(self.alternar_tema)
        m.addWidget(self.btn_tema)
        m.addSpacing(SPACING_XS)
        self.btn_creador = boton(f"  {APP_AUTOR}", "creador",
                                 f"Creado por {APP_AUTOR_NOMBRE} ({APP_AUTOR}) · Acerca de")
        avatar = pixmap_circular("avatar_DoMiN.jpg", 24, dpr)
        if not avatar.isNull():
            self.btn_creador.setIcon(QIcon(avatar))
            self.btn_creador.setIconSize(QSize(24, 24))
        self.btn_creador.clicked.connect(lambda: self.tabs.setCurrentWidget(self.pagina_acerca))
        m.addWidget(self.btn_creador)
        return menu

    def _marcar_en_menu(self, indice: int):
        b = self.grupo_menu.button(indice)
        if b is not None:
            b.setChecked(True)

    def _poner_insignia(self, faltan: int):
        self.insignia.setText(str(faltan))
        self.insignia.setVisible(faltan > 0)

    def _pintar_iconos(self):
        for b, dibujo in self.iconos_menu:
            b.setIcon(icono(dibujo, f"{dibujo}_activo"))
        oscuro = self.config.datos["tema"] == "oscuro"
        self.btn_tema.setIcon(icono("sol" if oscuro else "luna"))
        self.btn_tema.setText("  Tema claro" if oscuro else "  Tema oscuro")
        dict(self.paginas)["Actualizaciones"].pintar_iconos()

    def aplicar_tema(self, tema: str):
        self.config.datos["tema"] = tema
        p = PALETAS[tema]
        self.app.setPalette(paleta_qt(p))
        self.app.setStyleSheet(construir_qss(p, preparar_iconos(p, tema),
                                             self.f_cuerpo, self.f_titulo, self.f_mono))
        self._pintar_iconos()

    def alternar_tema(self):
        self.aplicar_tema("claro" if self.config.datos["tema"] == "oscuro" else "oscuro")
        self.config.guardar()

    def _ajustar_a_pantalla(self):
        """Tamaño inicial que siempre cabe en la pantalla (o el último que usaste)."""
        geometria = self.config.datos.get("ventana")
        if isinstance(geometria, str) and geometria:
            try:
                if self.restoreGeometry(QByteArray.fromBase64(geometria.encode("ascii"))):
                    return
            except Exception:
                pass
        pantalla = QApplication.primaryScreen()
        if pantalla is None:
            self.resize(1280, 800)
            return
        area = pantalla.availableGeometry()
        ancho = min(1320, int(area.width() * 0.92))
        alto = min(860, int(area.height() * 0.90))
        self.resize(ancho, alto)
        self.move(area.x() + (area.width() - ancho) // 2, area.y() + (area.height() - alto) // 2)

    def mostrarse(self):
        """Se abrió la app otra vez: en vez de otra copia, esta pasa al frente (también si estaba minimizada)."""
        self.setWindowState((self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive)
        self.show()
        ventana = QApplication.activeModalWidget() or self
        ventana.raise_()
        ventana.activateWindow()
        if ES_WINDOWS:
            traer_al_frente(int(ventana.winId()))

    def _cuidar_suspension(self):
        """Mientras haya algo en curso en cualquier sección (o falte apagarla), la PC no se duerme sola."""
        ocupada = bool(self.tareas_en_curso()) or any(getattr(p, "apagando", False) for _, p in self.paginas)
        if ocupada != self._despierta:
            self._despierta = ocupada
            mantener_despierta(ocupada)

    def tareas_en_curso(self) -> list[str]:
        return [n for n, p in self.paginas if p.ocupada()]

    def closeEvent(self, e):
        ocupadas = self.tareas_en_curso()
        if ocupadas:
            r = QMessageBox.question(
                self, APP_NOMBRE,
                f"Hay tareas en curso ({', '.join(ocupadas)}). ¿Cancelarlas y salir?")
            if r != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            for _, p in self.paginas:
                p.cancelar()
            for _, p in self.paginas:
                p.esperar()
        self._guardar_ventana()
        e.accept()

    def _guardar_ventana(self):
        self.config.datos["pestana"] = self.tabs.currentIndex()
        self.config.datos["ventana"] = bytes(self.saveGeometry().toBase64()).decode("ascii")
        self.config.guardar()

    def reabrir_como_admin(self) -> bool:
        """Abre otra copia con permisos de administrador y cierra esta. False si no se pudo (o se rechazó)."""
        ocupadas = self.tareas_en_curso()
        if ocupadas:
            QMessageBox.information(self, APP_NOMBRE, f"Espera a que termine lo que está en curso "
                                                      f"({', '.join(ocupadas)}) para reabrir la app.")
            return False
        self._guardar_ventana()     # antes de abrir la otra: que arranque con el mismo tamaño y pestaña
        ok, motivo = reabrir_como_administrador()
        if not ok:
            QMessageBox.warning(self, APP_NOMBRE, f"No se reabrió como administrador.\n\n{motivo}")
            return False
        self.close()
        return True

    def tras_reabrir(self):
        pagina = dict(self.paginas)["Actualizaciones"]
        self.tabs.setCurrentWidget(pagina)
        pagina.tras_reabrir()

    # ─── Versión nueva de la app ───
    def _refrescar_aviso_app(self):
        if self.aviso_app.tipo in ("ok", "aviso"):      # cómo terminó la actualización: se queda hasta cerrarlo
            return
        nueva = self.actualizador.nueva()
        if nueva is None or not self.actualizador.debe_avisar():
            self.aviso_app.ocultar()
            return
        self.aviso_app.mostrar(
            f"⬆  Hay una versión nueva: {nueva['version']} (tienes la {APP_VERSION}).", "info",
            [("Ver y actualizar", "primario", self.abrir_actualizacion),
             ("Más tarde", None, self.actualizador.posponer),
             ("Omitir esta versión", None, self.actualizador.omitir)])

    def abrir_actualizacion(self):
        nueva = self.actualizador.nueva()
        if nueva is not None:
            DialogoActualizarApp(self, nueva).exec()

    def cerrar_para_actualizar(self):
        """El ayudante ya espera a que la app se cierre para abrir el instalador."""
        self.close()

    def tras_actualizar(self, version: str, codigo: str):
        """Al volver a abrirse tras el instalador: si quedó la versión nueva o qué pasó."""
        if (comparar_versiones(APP_VERSION, version) or 0) >= 0 and numeros_de_version(version):
            shutil.rmtree(CARPETA_DESCARGA_APP, ignore_errors=True)
            release = self.actualizador.release()
            botones = []
            if release is not None and comparar_versiones(release["version"], APP_VERSION) == 0:
                botones.append(("Novedades", None, lambda: ver_novedades(self, release)))
            self.aviso_app.mostrar(f"✓  Se actualizó a la versión {APP_VERSION}.", "ok",
                                   botones + [("Cerrar", None, self.aviso_app.ocultar)])
            return
        motivo = CODIGOS_INSTALADOR.get(codigo) or (f"el instalador terminó con el código {codigo}" if codigo
                                                    else "no se supo cómo terminó el instalador")
        registro = CARPETA_REGISTROS / f"instalacion_v{version}.log"
        botones = []
        if registro.is_file():
            botones.append(("Ver registro", None, lambda: abrir_en_sistema(registro)))
        if self.actualizador.nueva() is not None:
            botones.append(("Reintentar", "primario", self.abrir_actualizacion))
        self.aviso_app.mostrar(f"⚠  No se actualizó a la {version}: {motivo}. Sigues con la {APP_VERSION}.", "aviso",
                               botones + [("Cerrar", None, self.aviso_app.ocultar)])


# ═════════════════════════════════════════════════════════════════════════════
# AUTOPRUEBA (para revisar los .exe compilados sin mostrar la ventana)
# ═════════════════════════════════════════════════════════════════════════════

def autoprueba(app: QApplication, ventana: VentanaPrincipal) -> int:
    """
    `UtilidadesArchivos.exe --autoprueba`: con la ventana oculta y una configuración
    temporal, prueba recursos, complementos de Qt y cada pestaña con archivos de prueba
    (incluido el JSON extra de Licencias). Mide cuánto se llega a trabar la interfaz.
    Deja autoprueba.json en UTILIDADES_DATOS o junto al .exe. Código de salida 0 = todo bien.
    """
    import faulthandler
    from PySide6.QtGui import QImageReader

    if _REGISTRO_FALLOS["archivo"] is not None:
        # Si algo se queda colgado, deja la pila en fallo_grave.log y termina
        faulthandler.dump_traceback_later(240, exit=True, file=_REGISTRO_FALLOS["archivo"])
    ventana.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    ventana.show()
    pag = dict(ventana.paginas)
    for pagina in pag.values():
        pagina.sin_dialogos = True
    pruebas: dict[str, dict] = {}
    # Latido cada 10 ms mientras la app trabaja: si tarda mucho más en llegar, la
    # interfaz estuvo trabada ese tiempo
    bloqueos: list[int] = []
    por_prueba: dict[str, int] = {}          # el peor bloqueo de cada prueba, para saber dónde fue
    prueba_actual = {"nombre": ""}
    reloj = QElapsedTimer()
    latido = QTimer()
    latido.setInterval(10)

    def latir():
        ms = reloj.restart()
        bloqueos.append(ms)
        nombre = prueba_actual["nombre"]
        por_prueba[nombre] = max(por_prueba.get(nombre, 0), ms)
    latido.timeout.connect(latir)

    def esperar(pagina, segundos: float) -> bool:
        limite = time.monotonic() + segundos
        reloj.start()
        latido.start()
        while pagina.ocupada() and time.monotonic() < limite:
            app.processEvents()
            time.sleep(0.005)
        latido.stop()
        for _ in range(20):           # que la consola termine de escribir
            app.processEvents()
            time.sleep(0.005)
        return not pagina.ocupada()

    def registrar(nombre: str, ok: bool, **detalle):
        pruebas[nombre] = {"ok": bool(ok), **detalle}

    # Bitácora paso a paso: si el proceso muere de golpe, dice en qué prueba iba
    bitacora = CARPETA_DATOS / "autoprueba_pasos.txt"

    def paso(texto: str):
        try:
            with open(bitacora, "a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%H:%M:%S')} {texto}\n")
        except OSError:
            pass

    def probar(nombre: str, funcion):
        prueba_actual["nombre"] = nombre
        paso(f"inicio {nombre}")
        try:
            funcion()
        except Exception as e:
            registrar(nombre, False, error=f"{type(e).__name__}: {e}")
        paso(f"fin {nombre}: {pruebas.get(nombre)}")

    try:
        bitacora.unlink()
    except OSError:
        pass
    paso("inicio de la autoprueba")
    formatos = {bytes(f).decode().lower() for f in QImageReader.supportedImageFormats()}
    # Desde GitHub se puede compilar sin la carpeta recursos (el logo y el avatar no van en el repositorio)
    hay_recursos = carpeta_recursos().is_dir()
    if hay_recursos:
        registrar("recursos", not imagen("logo_app.png").isNull() and not imagen("avatar_DoMiN.jpg").isNull(),
                  carpeta=str(carpeta_recursos()))
    else:
        registrar("recursos", True, omitida="compilado sin la carpeta recursos (sin logo ni avatar)")
    registrar("formatos_imagen", {"png", "jpg", "svg"} <= formatos,
              encontrados=sorted(formatos & {"png", "jpg", "jpeg", "svg", "ico"}))
    registrar("menus_en_espanol", app.property("traduccion_es") is True)
    registrar("avisos_legales", archivo_legal("LICENSE") is not None
              and (not hay_recursos or archivo_legal("LICENCIA_LOGO_Y_AVATAR.txt") is not None))
    ventana.config.guardar()
    registrar("configuracion", CONFIG_PATH.exists() and ventana.config.error is None, ruta=str(CONFIG_PATH))

    tmp = Path(tempfile.mkdtemp(prefix="utilidades_autoprueba_"))
    try:
        origen = tmp / "origen con espacios (ñ)"
        for i in range(300):
            carpeta = origen / f"sub{i % 10}"
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / f"archivo{i}.txt").write_bytes(b"x" * 1024)
        (origen / "__pycache__").mkdir()
        (origen / "__pycache__" / "cache.pyc").write_bytes(b"c")
        (origen / "documento.pdf").write_bytes(b"%PDF")
        (origen / "foto.JPG").write_bytes(b"jpg")

        # 0. Sesiones: «sin guardar» solo si de verdad cambió algo respecto a la sesión elegida
        def sesiones():
            for _ in range(100):            # que termine la detección de discos de Copiar
                app.processEvents()
                time.sleep(0.01)
            detalle = {}
            for nombre in ("Copiar", "Listar rutas", "Licencias"):
                if nombre not in pag:
                    continue
                b = pag[nombre].sesiones
                al_abrir = b.modificado()
                b._sesiones()["autoprueba"] = b.obtener_estado()
                b._rellenar("autoprueba")
                b._aplicar("autoprueba")
                cargada = b.modificado()
                campo = pag[nombre].nombre_salida if hasattr(pag[nombre], "nombre_salida") else pag[nombre].txt_extra
                antes = campo.text()
                campo.setText(antes + "_x")
                cambiada = b.modificado()
                campo.setText(antes)
                deshecha = b.modificado()
                campo.setText(antes + "_y")
                b.guardar()
                guardada = b.modificado()
                campo.setText(antes)
                b._sesiones().pop("autoprueba", None)
                b._rellenar(PREDETERMINADA)
                b._aplicar(PREDETERMINADA)
                detalle[nombre] = [al_abrir, cargada, cambiada, deshecha, guardada]
            p = pag["Copiar"]
            p.chk_mt.setChecked(True)
            p.chk_auto.setChecked(True)
            p.sesiones._tomar_referencia()
            p.sp_hilos.setValue(p.sp_hilos.value() % 16 + 1)     # lo que hace la detección del disco
            detalle["hilos_auto"] = p.sesiones.modificado()
            p.sesiones._aplicar(PREDETERMINADA)
            esperado = [False, False, True, False, False]
            registrar("sesiones", all(v == esperado for k, v in detalle.items() if k != "hilos_auto")
                      and detalle["hilos_auto"] is False,
                      orden="al abrir, cargada, cambiada, deshecha, guardada", **detalle)
        probar("sesiones", sesiones)

        # 0b. La tabla final de robocopy en palabras (sin /BYTES: «29.371 g»)
        def tabla_robocopy():
            t = leer_tabla_robocopy(
                "               Total   Copiado   OmitidoNo coincidencia     ERROR    Extras\n"
                "Director.:      1866      1817       271         0         0       845\n"
                " Archivos:     12675      9713      2962         0         0      5766\n"
                "    Bytes:  29.371 g  26.965 g   2.406 g         0         0  14.887 g\n"
                "   Tiempo:   0:00:03   0:00:00                       0:00:00   0:00:03\n")
            filas = {}
            if t:
                for linea in resumen_robocopy(t, True, None)[0]:
                    celdas = [x.strip() for x in "".join(texto for texto, _ in linea).split("│")[1:-1]]
                    if celdas:
                        filas[celdas[0]] = celdas[1:]
            tiempos = leer_tiempos_robocopy("   Tiempo:   0:01:03   0:00:40                       0:00:00   0:00:03\n"
                                            "   Finalizado: viernes, 30 de octubre de 2026 04:55:30 p. m.\n")
            registrar("robocopy_tabla", bool(t) and filas.get("se copiaría (nuevo o cambiado)") == ["1,595", "9,713", "27.0 GB"]
                      and filas.get("Solo en el destino: se queda") == ["845", "5,766", "14.9 GB"]
                      and filas.get("CÓMO QUEDARÍA EL DESTINO") == ["2,711", "18,441", "44.3 GB"]
                      and bool(tiempos) and tiempos["total"] == 63 and tiempos["copiando"] == 40
                      and "2026" in (tiempos["fin"] or ""), filas=filas, tiempos=tiempos)
        probar("robocopy_tabla", tabla_robocopy)

        # 1. Copiar (robocopy)
        def copiar():
            p = pag["Copiar"]
            destino = tmp / "destino"
            p.origen.establecer(str(origen))
            p.destino.establecer(str(destino))
            p.chk_simular.setChecked(False)
            p.iniciar()
            terminado = esperar(p, 120)
            copia = destino / origen.name
            n = sum(1 for _ in copia.rglob("*.txt")) if copia.exists() else 0
            registrar("copiar", terminado and p.salio_bien and n == 300 and not (copia / "__pycache__").exists(),
                      archivos_copiados=n, estado=p.lbl_estado.text())
        if ES_WINDOWS:
            probar("copiar", copiar)

        # 1b. Copiar con /MIR: borra del destino lo que no está en el origen (menos lo omitido
        # con /XD) y el registro dice cuánto borró
        def copiar_mir():
            p = pag["Copiar"]
            destino = tmp / "destino_mir"
            (destino / "carpeta_sobra").mkdir(parents=True)
            (destino / "carpeta_sobra" / "sobra.txt").write_bytes(b"s" * 10)
            (destino / "__pycache__").mkdir()                    # omitida con /XD: no se borra
            (destino / "__pycache__" / "cache.pyc").write_bytes(b"c")
            p.sin_dialogos = True
            p.origen.establecer(str(origen))
            p.destino.establecer(str(destino))
            p.chk_carpeta.setChecked(False)
            p.chk_simular.setChecked(False)
            p.txt_extra.setText("/MIR")
            p.consola.limpiar()
            p.iniciar()
            terminado = esperar(p, 120)
            p.consola._vaciar()
            texto = p.consola.toPlainText()
            p.txt_extra.setText("")
            fila_borrado = next((linea for linea in texto.splitlines() if "se BORRÓ (/MIR)" in linea), "")
            registrar("copiar_mir", terminado and not (destino / "carpeta_sobra").exists()
                      and (destino / "__pycache__" / "cache.pyc").exists()
                      and re.search(r"│\s+1 │\s+1 │\s+10 B │", fila_borrado) is not None
                      and "CÓMO QUEDÓ EL DESTINO" in texto and "no se tocaron" not in texto
                      and "Se BORRÓ del destino" in texto,
                      archivos_copiados=sum(1 for _ in destino.rglob("*.txt")), fila_borrado=fila_borrado.strip())
        if ES_WINDOWS:
            probar("copiar_mir", copiar_mir)

        # 1c. Carpeta omitida con una ruta dentro del origen: antes /XD no omitía nada con ella
        def copiar_omitir_ruta():
            p = pag["Copiar"]
            fuente = tmp / "origen_rutas"
            for ruta in (r"z OLD\V2.1 FINAL\TOOLS", r"z OLD\V2.1 FINAL\otra", r"otro\TOOLS"):
                (fuente / ruta).mkdir(parents=True)
                (fuente / ruta / "x.txt").write_bytes(b"x")
            destino = tmp / "destino_rutas"
            antes = p.lista_carpetas.valores()
            p.sin_dialogos = True
            p.origen.establecer(str(fuente))
            p.destino.establecer(str(destino))
            p.chk_carpeta.setChecked(False)
            p.chk_simular.setChecked(False)
            p.lista_carpetas.establecer(antes + [[r"z OLD\V2.1 FINAL\TOOLS", True]])
            try:
                comando = p._comando_texto(p.argumentos())
                p.iniciar()
                terminado = esperar(p, 120)
            finally:
                p.lista_carpetas.establecer(antes)
            casos = {r"build*": r"build*", r"C:\x\y": r"C:\x\y", r"\\srv\c\d": r"\\srv\c\d",
                     r"\a\b": ntpath.join(str(fuente), r"a\b"), "a/b": ntpath.join(str(fuente), r"a\b")}
            mal = {c: completar_carpeta_omitida(c, str(fuente)) for c, esperado in casos.items()
                   if completar_carpeta_omitida(c, str(fuente)) != esperado}
            registrar("copiar_omitir_ruta", terminado and p.salio_bien and not mal
                      and not (destino / r"z OLD\V2.1 FINAL\TOOLS").exists()
                      and (destino / r"z OLD\V2.1 FINAL\otra\x.txt").exists() and (destino / r"otro\TOOLS\x.txt").exists(),
                      comando=comando.replace(str(tmp), "<tmp>"), completar_mal=mal)
        if ES_WINDOWS:
            probar("copiar_omitir_ruta", copiar_omitir_ruta)

        # 1d. El avance con /MT: robocopy nombra cada archivo al EMPEZARLO, así que el % sale de los bytes que
        # escribió de verdad (contador de E/S de Windows), no de sus líneas
        def avance_multihilo():
            fuente, destino = tmp / "origen_avance", tmp / "destino_avance"
            fuente.mkdir()
            (fuente / "grande.bin").write_bytes(os.urandom(24 << 20))
            proc = subprocess.Popen(["robocopy", str(fuente), str(destino), "/E", "/MT:4", "/BYTES", "/R:0", "/W:0"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=FLAGS_SIN_VENTANA)
            contador = ContadorEscrituras(proc.pid)
            salida = proc.communicate(timeout=120)[0]
            escritos = contador.escritos()
            contador.cerrar()
            datos = (escritos or 0) - len(salida)
            pr = ProgresoRobocopy(sin_cabecera=True)
            pr.alimentar("\t    Nuevo arch\t\t  100\tC:\\a\\uno.txt\n\t    Nuevo arch\t\t  300\tC:\\a\\dos.txt\n")
            registrar("copiar_avance_mt", datos == 24 << 20 and pr.hechos_escritos(150) == (150, 1)
                      and pr.hechos_escritos(400) == (400, 2) and pr.hechos() == (100, 1),
                      bytes_escritos=escritos, datos=datos, esperado=24 << 20)
        if ES_WINDOWS:
            probar("copiar_avance_mt", avance_multihilo)

        # 1e. Origen DENTRO del destino con /MIR: robocopy borraría el propio origen; la copia ni empieza
        def origen_dentro_del_destino():
            p = pag["Copiar"]
            destino = tmp / "fotos"
            fuente = destino / "2024"
            fuente.mkdir(parents=True)
            (fuente / "foto.txt").write_bytes(b"f")
            (destino / "otra.txt").write_bytes(b"o")
            errores = []
            original = p.error
            p.error = errores.append
            p.sin_dialogos = True
            p.origen.establecer(str(fuente))
            p.destino.establecer(str(destino))
            p.chk_carpeta.setChecked(False)
            p.chk_simular.setChecked(False)
            p.txt_extra.setText("/MIR")
            try:
                p.iniciar()
                arranco = p.ocupada()
                esperar(p, 60)
            finally:
                p.txt_extra.setText("")
                p.error = original
            registrar("copiar_origen_en_destino", not arranco and len(errores) == 1 and "DENTRO del destino" in errores[0]
                      and (fuente / "foto.txt").exists() and (destino / "otra.txt").exists(),
                      arranco=arranco, errores=len(errores))
        if ES_WINDOWS:
            probar("copiar_origen_en_destino", origen_dentro_del_destino)

        # 1f. Al copiar la raíz de una unidad, la carpeta de destino hereda «oculto + sistema»: se le quitan
        # solo los atributos que no tenía antes (con una carpeta propia a la que se le ponen a mano)
        def destino_oculto():
            import ctypes
            fallos = []
            for antes, esperado in ((None, 0), (0, 0), (ATRIBUTO_OCULTO, ATRIBUTO_OCULTO)):
                carpeta = tmp / f"destino_oculto_{antes}"
                carpeta.mkdir()
                ctypes.windll.kernel32.SetFileAttributesW(str(carpeta), ATRIBUTO_OCULTO | ATRIBUTO_SISTEMA)
                cambio = quitar_oculto_heredado(carpeta, antes)
                quedo = (atributos_windows(carpeta) or 0) & (ATRIBUTO_OCULTO | ATRIBUTO_SISTEMA)
                if not cambio or quedo != esperado:
                    fallos.append(f"antes={antes}: cambió={cambio}, quedó={quedo}")
            normal = tmp / "destino_normal"
            normal.mkdir()
            if quitar_oculto_heredado(normal, None) or quitar_oculto_heredado(tmp / "no_existe", None):
                fallos.append("tocó una carpeta que no hacía falta")
            unidad = os.path.splitdrive(str(tmp))[0] + "\\"
            if not es_raiz_de_unidad(unidad) or es_raiz_de_unidad(str(tmp)):
                fallos.append(f"raíz de unidad: {unidad}")
            registrar("copiar_destino_oculto", not fallos, fallos=fallos)
        if ES_WINDOWS:
            probar("copiar_destino_oculto", destino_oculto)

        # 2. Listar rutas
        def rutas():
            p = pag["Listar rutas"]
            p.carpeta.establecer(str(origen))
            p.carpeta_salida.establecer(str(tmp))
            p.rb_solo.setChecked(True)
            p.lista_ext.establecer([[".pdf", True], [".jpg", True]])
            p.generar()
            esperar(p, 60)
            lineas = Path(p._ultima_salida).read_text(encoding="utf-8").splitlines() if p._ultima_salida else []
            archivos = [x for x in lineas if Path(x).suffix]
            registrar("listar_rutas", len(archivos) == 2, rutas=len(lineas))
        probar("listar_rutas", rutas)

        # 3. Organizar (escanear y copiar los .pdf, sin la pregunta de confirmación)
        def organizar():
            p = pag["Organizar"]
            p.origen.establecer(str(origen))
            p.escanear()
            esperar(p, 60)
            destino = tmp / "Organizado"
            p.lanzar(tarea_organizar, (p._por_ext, [".pdf"], str(destino), False, True), p._organizado)
            esperar(p, 60)
            registrar("organizar", (destino / "pdf" / "documento.pdf").exists() and (origen / "documento.pdf").exists()
                      and p.rb_copiar.isChecked(), extensiones=sorted(p._por_ext or {}))
        probar("organizar", organizar)

        # 3b. Organizar: mover y deshacer, también si algo cambió entre medio
        def organizar_deshacer():
            p = pag["Organizar"]
            fuente, destino = tmp / "mover", tmp / "movidos" / "aqui"
            diario = tmp / "diario.jsonl"
            nombres = [r"a\uno.txt", r"a\b\dos.txt", r"c\uno.txt", r"c\tres.md", "cuatro.txt", "cinco.txt"]
            for n in nombres:
                (fuente / n).parent.mkdir(parents=True, exist_ok=True)
                (fuente / n).write_text(n, encoding="utf-8")
            por_ext = {".txt": [str(fuente / n) for n in nombres if n.endswith(".txt")], ".md": [str(fuente / nombres[3])]}
            p.lanzar(tarea_organizar, (por_ext, [".txt", ".md"], str(destino), True, True, diario), p._organizado)
            esperar(p, 60)
            movidos = sorted(x.name for x in destino.rglob("*.*"))
            vacia = not any(x.is_file() for x in fuente.rglob("*"))
            (destino / "txt" / "cinco.txt").unlink()                        # la borraste
            (fuente / "cuatro.txt").write_text("otro", encoding="utf-8")    # pusiste otro en su lugar
            with open(diario, "a", encoding="utf-8") as fh:
                fh.write('{"de": "a medias')                                # la app se cerró al escribir
            p.lanzar(tarea_deshacer, (diario,), p._deshecho)
            esperar(p, 60)
            bien = [n for n in nombres[:4] if (fuente / n).is_file() and (fuente / n).read_text(encoding="utf-8") == n]
            registrar("organizar_deshacer", movidos == ["cinco.txt", "cuatro.txt", "dos.txt", "tres.md", "uno.txt", "uno_1.txt"]
                      and vacia and len(bien) == 4 and (fuente / "cuatro.txt").read_text(encoding="utf-8") == "otro"
                      and (fuente / "cuatro_1.txt").read_text(encoding="utf-8") == "cuatro.txt"
                      and not (tmp / "movidos").exists() and not diario.exists(), movidos=movidos, devueltos=bien)
        probar("organizar_deshacer", organizar_deshacer)

        # 3c. Lo que evita perder archivos: carpetas delicadas, espacio, reemplazos y el buscador
        def protecciones():
            fallos = []
            base = tmp / "delicadas"
            limpia = [str(base / "fotos" / f"{i}.jpg") for i in range(3)]
            repo = [str(base / "repo" / ".git" / "config"), str(base / "repo" / "src" / "x.py")]
            venv = [str(base / "venv" / "pyvenv.cfg"), str(base / "venv" / "Lib" / "y.py")]
            programa = [str(base / "prog" / "a.dll"), str(base / "prog" / "datos" / "z.ini")]
            todos = limpia + repo + venv + programa
            guardado = {v: os.environ.get(v) for v in ("LOCALAPPDATA",)}
            os.environ["LOCALAPPDATA"] = str(tmp / "nadie" / "Local")       # %TEMP% está dentro de AppData
            try:
                casos = {"fotos": (limpia, ""), "repo": (repo[1:], "proyecto"), "venv": (venv[1:], "venv"),
                         "programa": (programa[1:], "programa")}
                for nombre, (mover, esperado) in casos.items():
                    m = motivo_carpeta_delicada(str(base), todos, mover)
                    if (esperado not in m) if esperado else m:
                        fallos.append(f"{nombre}: {m!r}")
                if ES_WINDOWS:
                    for ruta in (os.environ["SystemRoot"], os.path.join(os.environ["ProgramFiles"], "X"),
                                 os.path.splitdrive(os.environ["SystemRoot"])[0] + "\\"):
                        if not motivo_carpeta_delicada(ruta):
                            fallos.append(f"sin aviso: {ruta}")
            finally:
                for v, x in guardado.items():
                    os.environ.pop(v, None) if x is None else os.environ.__setitem__(v, x)
            if not espacio_libre(tmp / "no" / "existe"):
                fallos.append("espacio libre desconocido")
            p = pag["Copiar"]
            p.destino.establecer(str(tmp))
            p._borra = None
            libre = espacio_libre(tmp) or 0
            t = {"bytes": libre * 2, "bytes_extra": libre * 2}
            if p._hay_espacio(t) or not p._hay_espacio({"bytes": 10, "bytes_extra": 0}):
                fallos.append("espacio en Copiar")
            p._borra = "/MIR"
            if not p._hay_espacio(t):
                fallos.append("/MIR no cuenta lo que borra")
            p._borra = None
            # Reemplazar, otro nombre o cancelar (el clic se simula)
            viejo = tmp / "ya existe.txt"
            viejo.write_text("viejo\n", encoding="utf-8")
            original, clic = QMessageBox.exec, {"texto": ""}

            def pulsar(caja):
                next(b for b in caja.buttons() if b.text().startswith(clic["texto"])).click()
                return 0
            QMessageBox.exec = pulsar
            p.sin_dialogos = False
            try:
                for texto, esperado in (("Reemplazar", [viejo]), ("Guardar con otro", [viejo.with_name("ya existe_1.txt")]),
                                        ("Cancelar", None)):
                    clic["texto"] = texto
                    r = p.rutas_sin_pisar([viejo])
                    if r != esperado:
                        fallos.append(f"{texto}: {r}")
            finally:
                QMessageBox.exec = original
                p.sin_dialogos = True
            if not mismo_contenido(viejo, "viejo\r\n") or mismo_contenido(viejo, "nuevo"):
                fallos.append("mismo_contenido")
            registrar("protecciones", not fallos, fallos=fallos)
        probar("protecciones", protecciones)

        # 3d. Una sola copia abierta y la PC despierta mientras hay algo en curso
        def instancia_y_suspension():
            fallos = []
            una, otra = InstanciaUnica(tmp / "datos_x"), InstanciaUnica(tmp / "datos_x")
            avisos = []
            if not una.tomar() or otra.tomar():
                fallos.append("deja abrir dos")
            una.escuchar(lambda: avisos.append(1), ventana)
            respuesta = []
            hilo = threading.Thread(target=lambda: respuesta.append(otra.avisar_a_la_otra(8)), daemon=True)
            hilo.start()
            limite = time.monotonic() + 10
            while hilo.is_alive() and time.monotonic() < limite:
                app.processEvents()
                time.sleep(0.005)
            if respuesta != [True] or avisos != [1]:
                fallos.append(f"aviso a la otra copia: {respuesta} {avisos}")
            aparte = InstanciaUnica(tmp / "datos_y")
            if not aparte.tomar():
                fallos.append("otra carpeta de datos no deja abrir")
            aparte.soltar()
            una.soltar()
            if not otra.tomar():
                fallos.append("al cerrarse la primera, no deja abrir")
            otra.soltar()
            p = pag["Copiar"]
            fase = p._fase
            p._fase = "copia"
            ventana._cuidar_suspension()
            durante = mantener_despierta(True) & 1
            p._fase = fase
            ventana._cuidar_suspension()
            despues = mantener_despierta(False) & 1
            if not durante or despues:
                fallos.append(f"suspensión: durante {durante}, después {despues}")
            registrar("instancia_y_suspension", not fallos, fallos=fallos)
        if ES_WINDOWS:
            probar("instancia_y_suspension", instancia_y_suspension)

        # 4 y 5. Info entorno y Licencias con el Python global (si hay uno)
        try:
            python_global = buscar_python_global()
        except Exception:
            python_global = None
        if python_global is None:
            registrar("info_entorno", True, omitida="no hay un Python global en el PATH")
            registrar("licencias", True, omitida="no hay un Python global en el PATH")
        else:
            def info():
                p = pag["Info entorno"]
                p.selector.rb_global.setChecked(True)
                p.carpeta_salida.establecer(str(tmp))
                p.analizar()
                esperar(p, 180)
                # Del Python global: requirements_python3XX.txt, una fila por paquete y sin filas vacías entre medio
                guardado = next(iter(tmp.glob("requirements_python*.txt")), None)
                crudo = guardado.read_bytes() if guardado else b""
                p.carpeta_salida.establecer("")             # sin carpeta elegida: el global va al Escritorio
                por_defecto = p._ruta_salida()
                registrar("info_entorno", bool(p._datos and p._datos["paquetes"]) and guardado is not None
                          and b"\r\r\n" not in crudo and b"\r\n\r\n" not in crudo.strip()
                          and norm(por_defecto.parent) == norm(carpeta_escritorio()),
                          python=str(python_global), paquetes=len((p._datos or {}).get("paquetes", [])),
                          archivo=guardado.name if guardado else None, por_defecto=str(por_defecto))
            probar("info_entorno", info)

            def licencias():
                (tmp / "LICENCIA_COMPONENTE.txt").write_text("Texto de la licencia de prueba", encoding="utf-8")
                extra = tmp / "licencias_extra.json"
                extra.write_text(json.dumps({
                    "encabezado": "Encabezado propio de la autoprueba",
                    "componentes": [{"nombre": "ComponentePrueba", "version": "1.0", "tipo": "MIT",
                                     "url": "https://example.com", "archivo": "LICENCIA_COMPONENTE.txt"}],
                }, ensure_ascii=False), encoding="utf-8")
                p = pag["Licencias"]
                p.selector.rb_global.setChecked(True)
                p.carpeta_salida.establecer(str(tmp))
                p.extra.establecer(str(extra))
                p.generar(False)
                esperar(p, 300)
                doc = next(iter(tmp.glob("THIRD_PARTY_NOTICES*.txt")), tmp / "THIRD_PARTY_NOTICES.txt")
                texto = doc.read_text(encoding="utf-8") if doc.exists() else ""
                registrar("licencias", "Encabezado propio de la autoprueba" in texto
                          and "--- ComponentePrueba (1.0) ---" in texto and "Texto de la licencia de prueba" in texto,
                          kb=len(texto) // 1024)
            probar("licencias", licencias)

        # 6. Actualizaciones: lectura de la salida de winget (no depende de tener winget)
        def lectura_winget():
            muestra = ("Nombre        Id                   Versión  Disponible Origen\n"
                       "---------------------------------------------------------------\n"
                       "Programa Uno  Editor.ProgramaUno   1.2.0    2.0.1      winget\n"
                       "Programa Dos  Editor.ProgramaDos   Unknown  3.1        winget\n"
                       "2 actualizaciones disponibles.\n")
            filas = parsear_lista_winget(muestra, {"winget", "msstore"})
            show = ("Encontrado Programa Uno [Editor.ProgramaUno]\nVersión: 2.0.1\nEditor: Editor SA\n"
                    "Instalador:\n  Dirección URL del instalador: https://ejemplo.com/setup.exe\n"
                    "  Instalador SHA256: " + "ab" * 32 + "\n")
            info = parsear_show(show, "Editor.ProgramaUno")
            registrar("actualizaciones_lectura",
                      [f["id"] for f in filas] == ["Editor.ProgramaUno", "Editor.ProgramaDos"]
                      and filas[1]["desconocida"] and info["sha256"] == "ab" * 32 and info["editor"] == "Editor SA"
                      and salto_de_version("1.2.0", "2.0.1")[0] == "Mayor +1",
                      filas=len(filas))
        probar("actualizaciones_lectura", lectura_winget)

        def textos_cortos():
            mensajes = [x for _, x in CODIGOS_WINGET.values()] + [MOTIVO_CONDA, MOTIVO_EDGE] + [
                "Actualizado correctamente.", "En cola · verificado y descargado", "Preparando: descargando 45 %",
                f"Omitido: {MOTIVO_CONDA}", "Omitido: estaba en uso por code.exe.", describir_codigo_winget(0x123)[1],
                f"Omitido: {motivo_no_aplicable('msix', 'exe', 'x', True)}"]
            mensajes += [f"No pasó la verificación: {x}" for x in mensajes] + [f"No se pudo descargar: {x}" for x in mensajes]
            largos = sorted({texto_corto(m) for m in mensajes if len(texto_corto(m)) > LARGO_TEXTO_CORTO})
            sin_regla = [m for _, m in CODIGOS_WINGET.values() if not any(x.search(m) for x, _ in TEXTOS_CORTOS)]
            registrar("textos_cortos", not largos and not sin_regla, largos=largos, sin_regla=sin_regla)
        probar("textos_cortos", textos_cortos)

        # 6b. Diagnósticos de Actualizaciones, sin red: tipo de instalador, inspección HTTPS, firma de lo que
        # va dentro de un zip, reporte «a medias» y Windows Installer
        def ayudas_winget():
            import zipfile
            fallos = []
            if not motivo_no_aplicable("msix", "wix", "Microsoft.PowerShell", seguro=True):
                fallos.append("msix→msi no avisado")
            if motivo_no_aplicable("exe", "wix", "7zip.7zip", seguro=True):
                fallos.append("exe→msi avisado (7-Zip sí se actualiza así)")
            if interceptor_https("CN=Avast Web/Mail Shield Root, O=Avast Web/Mail Shield") != "Avast":
                fallos.append("Avast no detectado")
            if interceptor_https("CN=Microsoft Azure RSA TLS Issuing CA 07, O=Microsoft Corporation, C=US"):
                fallos.append("certificado de Microsoft tomado por interceptado")
            # Avast inspeccionando: con y sin BypassCertificatePinningForMicrosoftStore
            datos = {"Winget": "winget", "Usado": "winget",
                     "Tls": {HOSTS_TLS[0]: "CN=Avast Web/Mail Shield Root, O=Avast Web/Mail Shield"},
                     "Ajustes": json.dumps({"adminSettings": {"InstallerHashOverride": False, AJUSTE_PINNING_STORE: True}})}
            seg = evaluar_seguridad(datos)
            if not (seg["sin_pinning_store"] and seg.get("https_interceptado") == "Avast"
                    and any("funciona igual" in t for _, t in seg["comprobaciones"])):
                fallos.append("Store permitida con Avast")
            datos["Ajustes"] = json.dumps({"adminSettings": {"InstallerHashOverride": False}})
            seg = evaluar_seguridad(datos)
            if seg["sin_pinning_store"] or not any("Permitir la Store" in t for _, t in seg["comprobaciones"]):
                fallos.append("Store bloqueada por Avast")
            comprimido = tmp / "paquete.zip"
            with zipfile.ZipFile(comprimido, "w") as z:
                z.writestr("carpeta/setup.exe", b"MZ" + b"0" * 4096)
                z.writestr("leeme.txt", b"hola")
                z.writestr("../fuera.exe", b"MZ")
            carpeta = tmp / "revision"
            carpeta.mkdir()
            internos = preparar_revision_interna(comprimido, carpeta)["internos"]
            if [n for _, n in internos] != ["carpeta/setup.exe", "../fuera.exe"] or \
                    not all(esta_dentro(r, carpeta) for r, _ in internos):
                fallos.append(f"zip: {internos}")
            firma = {"Estado": "UnknownError", "Archivo": "paquete.zip", "Sha256": "AB" * 32,
                     "Internos": [{"Estado": "Valid", "Firmante": "CN=GIGABYTE, O=GIGABYTE", "Nombre": "setup.exe"}]}
            if evaluar_firma(firma, "ab" * 32, 0)[0] != "ok":
                fallos.append(f"firma interna: {evaluar_firma(firma, 'ab' * 32, 0)}")
            if evaluar_firma(dict(firma, Internos=[], Msix={"Estado": "Valid", "Firmante": "CN=Microsoft Corporation"}),
                             "ab" * 32, 0)[0] != "ok":
                fallos.append("msix")
            detalles = leer_detalles_instalado("Versión: 7.6.7.0\nIdentificador local: MSIX\\Microsoft.PowerShell_x\n"
                                               "Categoría del instalador: msix\n")
            if detalles["categoria"] != "msix" or not detalles["local"].startswith("MSIX"):
                fallos.append(f"detalles: {detalles}")
            if evaluar_github({"repo": "a/b", "archivo": "x", "existe": True, "digest": "ab" * 32}, "AB" * 32)[0] != "ok":
                fallos.append("github")
            v = {"manifiesto": ("ok", "SHA256 · github.com"), "firma": {"tipo": "sin_firma", "texto": "sin firma"}}
            componer_verificacion(v)
            if v["tipo"] != "aviso":
                fallos.append("componer")
            fila = {"tipo": "ok", "texto": "", "antes": "1.0", "objetivo": "1.2", "despues": ""}
            comprobar_fila_reporte(fila, {"instalada": "1.1", "disponible": "1.2", "desconocida": False})
            if fila["tipo"] != "aviso" or "a medias" not in fila["texto"]:
                fallos.append(f"caso a medias: {fila}")
            # Manifiesto como el de Miniforge: en «machine» desinstala antes; en «user» winget no lo actualiza
            manifiesto = leer_manifiesto_instalador(
                "PackageIdentifier: CondaForge.Miniforge3\nInstallerType: nullsoft\nCommands:\n- conda\n- mamba\n"
                "Installers:\n- Architecture: x64\n  Scope: user\n  InstallerSwitches:\n    Custom: /InstallationType=JustMe\n"
                "  UpgradeBehavior: deny\n- Architecture: x64\n  Scope: machine\n  UpgradeBehavior: uninstallPrevious\n"
                "  ElevationRequirement: elevationRequired\nManifestType: installer\n")
            maquina = instaladores_aplicables(manifiesto, "machine", "x64")
            if [i.get("UpgradeBehavior") for i in maquina] != ["uninstallPrevious"] or manifiesto["comandos"] != ["conda", "mamba"] \
                    or [i.get("UpgradeBehavior") for i in instaladores_aplicables(manifiesto, "user", "x64")] != ["deny"]:
                fallos.append(f"manifiesto: {manifiesto}")
            if codigo_salida_instalador("Instalador con errores con el código de salida: 2") != 2:
                fallos.append("código de salida del instalador")
            if not es_distribucion_conda("CondaForge.Miniforge3") or es_distribucion_conda("Anaconda.Navigator"):
                fallos.append("distribución de conda")
            ocupado = windows_installer_ocupado()       # solo que no truene
            # El winget que se ejecuta tiene que ser el de App Installer: uno de otra carpeta del PATH no pasa
            paquete = r"C:\Program Files\WindowsApps\Microsoft.DesktopAppInstaller_1.0_x64__8wekyb3d8bbwe"
            appx = {"Status": "Ok", "SignatureKind": "Store", "Publisher": "CN=Microsoft Corporation, O=Microsoft Corporation",
                    "Firma": "Valid", "Firmante": "CN=Microsoft Corporation, O=Microsoft Corporation",
                    "Exe": paquete + r"\winget.exe", "Version": "1.0"}
            for ruta, genuino in ((str(carpeta_alias_winget() / "winget.exe"), True), (paquete + r"\winget.exe", True),
                                  (r"C:\Strawberry\c\bin\winget.cmd", False)):
                if evaluar_seguridad({"Winget": ruta, "Usado": ruta, "Appx": appx})["genuino"] != genuino:
                    fallos.append(f"winget genuino: {ruta}")
            if not any("otro «winget»" in t for _, t in evaluar_seguridad(
                    {"Winget": "w", "Usado": "w", "Appx": appx, "OtroWinget": r"C:\x\winget.cmd"})["comprobaciones"]):
                fallos.append("aviso de otro winget en el PATH")
            # Las variables de prueba no valen en la app instalada (aquí se simula quitando --autoprueba)
            os.environ["UTILIDADES_PRUEBA_X"] = "1"
            argv, sys.argv = sys.argv, [a for a in sys.argv if a != "--autoprueba"]
            try:
                visto = variable_de_prueba("UTILIDADES_PRUEBA_X")
            finally:
                sys.argv = argv
                os.environ.pop("UTILIDADES_PRUEBA_X", None)
            if visto != ("1" if forma_de_ejecucion() == "Código fuente" else None):
                fallos.append(f"variable de prueba: {visto}")
            if not RE_NOMBRE_RESERVADO.fullmatch("NUL") or RE_NOMBRE_RESERVADO.fullmatch("nulo"):
                fallos.append("nombres reservados")
            registrar("actualizaciones_ayudas", not fallos, fallos=fallos, windows_installer_ocupado=ocupado)
        probar("actualizaciones_ayudas", ayudas_winget)

        # 6c. Finalizar sin preguntar lo que tiene abierto un programa: con una copia de ping.exe propia,
        # lanzada desde una carpeta temporal (nunca se toca otro proceso)
        def finalizar_abiertos():
            pa = pag["Actualizaciones"]
            carpeta = tmp / "programa abierto"
            carpeta.mkdir()
            exe = carpeta / "programa_prueba.exe"
            shutil.copy(Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "PING.EXE", exe)
            proc = subprocess.Popen([str(exe), "-n", "120", "127.0.0.1"], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=FLAGS_SIN_VENTANA)
            falso = {"nombre": "Programa de prueba", "instalado": {"carpeta": str(carpeta)}}
            resultado = {}

            def flujo():
                resultado["respuesta"] = yield from pa._revisar_abiertos("", falso, "[prueba]", auto=True)
            try:
                time.sleep(0.5)
                pa._iniciar_flujo(flujo(), "prueba", "Probando…")
                esperar(pa, 120)
                for _ in range(30):
                    if proc.poll() is not None:
                        break
                    time.sleep(0.1)
                vivo = proc.poll() is None
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            registrar("actualizaciones_finalizar",
                      resultado.get("respuesta") == "seguir" and not vivo and falso.get("finalizados") == [exe.stem],
                      respuesta=resultado.get("respuesta"), finalizados=falso.get("finalizados"), sigue_abierto=vivo)
        if ES_WINDOWS:
            probar("actualizaciones_finalizar", finalizar_abiertos)

        # 6c-bis. Servicios del programa (como los de Logitech G HUB): se ofrecen para detener y luego se
        # vuelven a iniciar. Sin tocar ningún servicio real: un ping.exe propio hace de «servicio» (sesión 0
        # falsa) y el que se intenta iniciar no existe.
        def servicios_programa():
            pa = pag["Actualizaciones"]
            fallos = []
            carpeta = r"C:\Program Files\Programa X"
            procesos = [
                {"Nombre": "x_ui", "Id": 11, "Sesion": 1, "Ruta": carpeta + r"\x_ui.exe"},
                {"Nombre": "x_servicio", "Id": 12, "Sesion": 0, "Ruta": carpeta + r"\bin\x_servicio.exe"},
                {"Nombre": "otro_servicio", "Id": 13, "Sesion": 0, "Ruta": r"C:\Program Files\Otro\s.exe"},
                {"Nombre": "spoolsv", "Id": 14, "Sesion": 0, "Ruta": r"C:\Windows\System32\spoolsv.exe"},
                {"Nombre": "sin_ruta", "Id": 15, "Sesion": 0},
                {"Nombre": "explorer", "Id": 16, "Sesion": 1, "Ruta": r"C:\Windows\explorer.exe"}]
            si, no = separar_finalizables(procesos, carpeta)
            if [x["Id"] for x in si] != [11, 12] or [motivo_intocable(x) for x in no] != [
                    "servicio de otro programa", "de Windows", "servicio del sistema", "de Windows"]:
                fallos.append(f"separar: {[x['Id'] for x in si]} / {[motivo_intocable(x) for x in no]}")
            if servicios_detenidos([{"Resultado": "detenido", "Servicio": "a, b"}, {"Resultado": "error", "Servicio": "c"},
                                    {"Resultado": "cerrado"}]) != ["a", "b"]:
                fallos.append("servicios_detenidos")
            # La ventana: con solo servicios del programa ya sale «Finalizarlos y seguir» y ningún botón se corta
            d = DialogoProgramaAbierto(pa, "Programa X", carpeta, si[1:], no, True)
            d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            d.show()
            QApplication.processEvents()
            botones = {b.text(): b.width() >= b.sizeHint().width() for b in d.findChildren(QPushButton)}
            d.close()
            if "Finalizarlos y seguir" not in botones or not all(botones.values()):
                fallos.append(f"ventana: {botones}")
            # Los scripts de PowerShell de verdad
            exe = tmp / "programa servicio" / "servicio_prueba.exe"
            exe.parent.mkdir()
            shutil.copy(Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "PING.EXE", exe)
            proc = subprocess.Popen([str(exe), "-n", "120", "127.0.0.1"], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=FLAGS_SIN_VENTANA)
            try:
                time.sleep(0.3)
                programa, args = comando_powershell(script_finalizar_procesos(
                    [{"Id": proc.pid, "Nombre": exe.stem, "Sesion": 0}], espera=2))
                r = subprocess.run([programa] + args, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=90, creationflags=FLAGS_SIN_VENTANA,
                                   env=entorno_powershell())
                fin = json.loads(next((l[len(MARCA_JSON):] for l in r.stdout.splitlines() if l.startswith(MARCA_JSON)),
                                      "null"))
                programa, args = comando_powershell(script_iniciar_servicios(["UtilidadesPrueba_NoExiste_7f3"]))
                r = subprocess.run([programa] + args, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=90, creationflags=FLAGS_SIN_VENTANA,
                                   env=entorno_powershell())
                inicio = json.loads(next((l[len(MARCA_JSON):] for l in r.stdout.splitlines()
                                          if l.startswith(MARCA_JSON)), "null"))
                for _ in range(30):
                    if proc.poll() is not None:
                        break
                    time.sleep(0.1)
                vivo = proc.poll() is None
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            fin = fin if isinstance(fin, list) else [fin]
            inicio = inicio if isinstance(inicio, list) else [inicio]
            if vivo or (fin[0] or {}).get("Resultado") != "finalizado":
                fallos.append(f"finalizar servicio: {fin}, sigue vivo: {vivo}")
            if (inicio[0] or {}).get("Resultado") != "no existe":
                fallos.append(f"iniciar servicios: {inicio}")
            registrar("actualizaciones_servicios", not fallos, fallos=fallos)
        if ES_WINDOWS:
            probar("actualizaciones_servicios", servicios_programa)

        # 6c-ter. Avisos (sonido) y los casos que winget no resuelve solo: Edge a mano, MSI «solo para mi usuario»,
        # portable con permisos de administrador y enlace fijo con otro SHA256. No instala nada.
        def avisos_y_fallos():
            pa = pag["Actualizaciones"]
            fallos = []
            for nombre in SONIDOS:
                datos = sonido_wav(nombre)
                duracion = (len(datos) - 44) / 2 / 22050
                if datos[:4] != b"RIFF" or datos[8:12] != b"WAVE" or not 0.3 < duracion < 1.5 or not any(datos[44:]):
                    fallos.append(f"sonido {nombre}: {len(datos)} bytes, {duracion:.2f} s")
            if ES_WINDOWS:
                import winsound             # que el .exe compilado lo lleve (aquí no suena nada)
                if not hasattr(winsound, "SND_MEMORY"):
                    fallos.append("winsound")
            if DEFAULT_ACTUALIZAR["avisar_sonido"] is not True or "avisar_sonido" not in pa.opciones():
                fallos.append("opción del sonido")
            # La tabla con un Edge que winget no puede actualizar: se ve, pero no se puede marcar
            antes = (pa._paquetes, pa._seleccion, pa._analizado)
            fila = {"origen": "winget", "instalada": "1.0", "disponible": "2.0", "desconocida": False,
                    "id_cortado": False, "explicito": False}
            oficial = {"origenes": {"winget": {"oficial": True}}}
            global motivo_a_mano
            original = motivo_a_mano
            try:
                motivo_a_mano = lambda id_: MOTIVO_EDGE if id_ == "Microsoft.Edge" else None
                pa._analizado = False
                pa._cargar_paquetes([dict(fila, nombre="Microsoft Edge", id="Microsoft.Edge"),
                                     dict(fila, nombre="Otro", id="Prueba.Otro")], "", oficial)
                pa._marcar("todas")
                marcados = [pa._paquetes[c]["id"] for c in pa._claves_marcadas()]
                r_edge, r_otro = pa._fila_de("microsoft.edge|1.0"), pa._fila_de("prueba.otro|1.0")
                con_boton = [r for r in range(pa.tabla.rowCount()) if pa.tabla.cellWidget(r, COL_ESTADO) is not None]
                if marcados != ["Prueba.Otro"] or r_edge < 0 or con_boton != [r_edge] or r_otro < 0:
                    fallos.append(f"Edge a mano: marcados {marcados}, botón en {con_boton}, fila {r_edge}")
                # Edge con su actualizador, simulado: (lo que responde, versión después, tipo, ¿vuelve el botón?)
                global script_edge, version_edge
                reales, clave = (script_edge, version_edge), "microsoft.edge|1.0"
                try:
                    for estado, codigo, despues, tipo, texto in (
                            (EDGE_INSTALADO, "0x00000000", "2.0", "ok", "Actualizado a 2.0"),
                            (EDGE_INSTALADO, "0x00000000", "1.0", "aviso", "no cambió"),
                            (EDGE_AL_DIA, "0x00000000", "1.0", "ok", "al día (1.0)"),
                            (-1, "0x80070005", "1.0", "error", "administrador"),
                            (EDGE_ERROR, "0x80072EE7", "1.0", "error", "0x80072EE7")):
                        script_edge = lambda e=estado, c=codigo: (
                            "'█ 512 KB / 1024 KB'; 'Iniciando la instalación de Edge…'; '" + MARCA_JSON
                            + f"{{\"Estado\":{e},\"Codigo\":\"{c}\",\"Mensaje\":\"\"}}'")
                        versiones = iter(("1.0", despues))
                        version_edge = lambda v=versiones: next(v)
                        pa._paquetes[clave]["resultado"] = None
                        pa._refrescar_fila(pa._paquetes[clave])
                        pa._actualizar_edge(clave)
                        esperar(pa, 40)
                        con_boton = pa.tabla.cellWidget(pa._fila_de(clave), COL_ESTADO) is not None
                        r_tipo, r_texto = pa._res_edge or ("nada", "")
                        if r_tipo != tipo or texto not in r_texto or con_boton != (tipo == "error"):
                            fallos.append(f"Edge {estado} {codigo}: {r_tipo} «{r_texto}», botón {con_boton}")
                finally:
                    script_edge, version_edge = reales
                global ruta_edge, abrir_edge, ventana_al_frente, pulsar_teclas, modificador_pulsado, \
                    ventanas_en_blanco, traer_al_frente
                reales = (ruta_edge, abrir_edge, ventana_al_frente, pulsar_teclas, modificador_pulsado,
                          ventanas_en_blanco, traer_al_frente)
                nuestra, otra, abierta = (2, "msedge.exe", "about:blank - Edge"), (3, "word.exe", "Carta"), \
                    (2, "msedge.exe", "Configuración - Edge")
                try:
                    ruta_edge, abrir_edge, modificador_pulsado = lambda: "msedge.exe", lambda *a: True, lambda: False
                    traer_al_frente = lambda v: None
                    for nombre, blancas, ventanas, esperado, teclas in (
                            ("bien", [{4}, {4, 2}], [nuestra] * 4 + [abierta], "ok", 3),
                            ("otro programa al frente", [set(), {2}], [otra], "sin_foco", 0),
                            ("solo tu ventana en blanco", [{4}], [(4, "msedge.exe", "about:blank - Edge")], "sin_foco", 0),
                            ("cambio de ventana a la mitad", [set(), {2}], [nuestra, nuestra, otra], "sin_foco", 1)):
                        cola, vistas, pulsadas = list(ventanas), list(blancas), []
                        ventana_al_frente = lambda q=cola: q.pop(0) if len(q) > 1 else q[0]
                        ventanas_en_blanco = lambda exe, q=vistas: set(q.pop(0) if len(q) > 1 else q[0])
                        pulsar_teclas = lambda *x, p=pulsadas: p.append(x) or True
                        r = abrir_pagina_en_edge(segundos=1)
                        if r != esperado or len(pulsadas) != teclas:
                            fallos.append(f"pegar en Edge, {nombre}: {r}, teclas {pulsadas}")
                finally:
                    (ruta_edge, abrir_edge, ventana_al_frente, pulsar_teclas, modificador_pulsado,
                     ventanas_en_blanco, traer_al_frente) = reales
            finally:
                motivo_a_mano = original
                pa._paquetes, pa._seleccion, pa._analizado = antes
                pa._llenar_tablas()
            # El MSI nuevo iba «solo para mi usuario» y el instalado está para todos
            registro = tmp / "msi por usuario.log"
            registro.write_text("Action ended: LaunchConditions. Return value 3.\r\nProperty(S): MSIINSTALLPERUSER = 1\r\n",
                                encoding="utf-16", newline="")
            salida = [f"El registro del instalador está disponible en: {registro}"]
            p = {"id": "Prueba.Msi", "disponible": "2.0", "instalado": {"ambito": "machine"}}
            casos = ((0x8A150049, "machine", "wix", True), (0x8A150049, "user", "wix", False),
                     (0x8A150049, "machine", "inno", False), (0, "machine", "wix", False))
            for codigo, ambito, tipo, esperado in casos:
                p["instalado"]["ambito"] = ambito
                if msi_se_nego_por_usuario(ResultadoProceso(codigo, salida, None, True, False, False), p,
                                           {"tipo_instalador": tipo}) != esperado:
                    fallos.append(f"MSI por usuario: {codigo_hex(codigo)} {ambito} {tipo}")
            orden = orden_sin_admin(r"C:\a b\winget.exe", ["upgrade", "--version", "1&calc"], Path(r"C:\t"))
            if '"1&calc"' not in orden or not orden.startswith("@echo off\r\n"):
                fallos.append(f"orden sin administrador: {orden}")
            try:
                orden_sin_admin("winget.exe", ['mal"o'], Path(r"C:\t"))
                fallos.append("comillas aceptadas")
            except ValueError:
                pass
            if ES_WINDOWS:                  # con la app como administrador, el Explorador tiene que poder leerla
                compartida = carpeta_para_explorador()
                r = subprocess.run([str(_SISTEMA / "icacls.exe"), str(compartida)], stdin=subprocess.DEVNULL,
                                   capture_output=True, creationflags=FLAGS_SIN_VENTANA, timeout=20)
                if b"(I)" not in r.stdout:
                    fallos.append(f"la carpeta para el Explorador no hereda permisos: {r.stdout!r}")
                compartida.rmdir()
            if "gusetup.exe" not in explicar_enlace_fijo("https://download.glarysoft.com/gusetup.exe", "6.50.0.54") \
                    or explicar_enlace_fijo("https://x.com/v9.1/ffmpeg-9.1.zip", "9.1") \
                    or explicar_enlace_fijo("https://x.com/app650.exe", "6.50.0.54"):
                fallos.append("enlace fijo")
            registrar("actualizaciones_avisos", not fallos, fallos=fallos, edge_por_exe=edge_instalado_por_exe())
        probar("actualizaciones_avisos", avisos_y_fallos)

        # 6d. Preparación en paralelo: el segundo carril (hilo, pausa y PowerShell) y dejar una descarga
        # donde winget la reutiliza (una carpeta propia en %TEMP%\WinGet, que se borra al final)
        def preparacion_paralela():
            import hashlib
            pa = pag["Actualizaciones"]
            fallos = []
            resultado = {}

            def flujo():
                resultado["hilo"] = yield EnHilo(lambda: 6 * 7)
                yield Pausa(0.1)
                r = yield pa._powershell(f"'{MARCA_JSON}' + (ConvertTo-Json -InputObject @(1, 2) -Compress)", 60)
                resultado["ps"] = r.datos
                yield Pausa(30)                 # aquí se corta: detener() no debe esperar
                resultado["no_debia"] = True
            pa._carril.iniciar(flujo())
            limite = time.monotonic() + 60
            while "ps" not in resultado and time.monotonic() < limite:
                app.processEvents()
                time.sleep(0.01)
            pa._carril.detener()
            if resultado.get("hilo") != 42 or resultado.get("ps") != [1, 2] or "no_debia" in resultado \
                    or pa._carril.activo():
                fallos.append(f"carril: {resultado}")
            archivo = tmp / "instalador_prueba.exe"
            archivo.write_bytes(b"MZ prueba" * 100)
            sha = hashlib.sha256(archivo.read_bytes()).hexdigest()
            guardado = guardar_para_winget(archivo, "UtilidadesArchivos.Autoprueba", f"0.0.{os.getpid()}")
            ruta = Path(guardado["ruta"]) if guardado else None
            if ruta is None or ruta.name != sha or ruta.parent.parent != carpeta_temporal_winget() or archivo.exists():
                fallos.append(f"guardar: {guardado}")
            borrar_guardado_winget(guardado)
            if ruta is not None and (ruta.exists() or ruta.parent.exists()):
                fallos.append("no se borró lo guardado")
            if guardar_para_winget(archivo, "Mal:Id", "1.0") is not None:
                fallos.append("Id con «:» aceptado")
            registrar("actualizaciones_paralelo", not fallos, fallos=fallos)
        probar("actualizaciones_paralelo", preparacion_paralela)

        # 6e. Actualizar la app desde GitHub, sin internet: una release y un instalador falsos (file://).
        # No se lanza el ayudante ni se instala nada
        def actualizar_app():
            import hashlib
            fallos = []
            falso = tmp / "UtilidadesArchivos_Setup_v99.0.0.exe"
            falso.write_bytes(b"MZ instalador de prueba" * 4000)
            sha = hashlib.sha256(falso.read_bytes()).hexdigest()
            datos = {"tag_name": "v99.0.0", "name": "Prueba", "body": "## Novedades\n- algo", "draft": False,
                     "prerelease": False, "published_at": "2026-11-01T10:00:00Z", "html_url": f"{APP_REPO}/releases",
                     "assets": [{"name": "otra_cosa.zip", "size": 1, "browser_download_url": f"{APP_REPO}/x.zip"},
                                {"name": falso.name, "size": falso.stat().st_size, "digest": f"sha256:{sha}",
                                 "browser_download_url": falso.as_uri()}]}
            (tmp / "release.json").write_text(json.dumps(datos), encoding="utf-8")
            antes = os.environ.get(VARIABLE_RELEASE_PRUEBA)
            os.environ[VARIABLE_RELEASE_PRUEBA] = (tmp / "release.json").as_uri()
            act = ventana.actualizador
            try:
                for a, b, esperado in (("1.10.0", "1.9.9", 1), ("1.3", "1.3.0", 0), ("v1.2.0", "1.3.0", -1)):
                    if comparar_versiones(a, b) != esperado:
                        fallos.append(f"comparar {a} {b}")
                if leer_release(dict(datos, prerelease=True)) is not None:
                    fallos.append("prerelease aceptada")
                # La consulta, como la de al abrir: aviso arriba y botón en «Acerca de»
                act.buscar()
                limite = time.monotonic() + 20
                while act.buscando and time.monotonic() < limite:
                    app.processEvents()
                    time.sleep(0.01)
                app.processEvents()
                nueva = act.nueva() or {}
                if nueva.get("version") != "99.0.0" or (nueva.get("instalador") or {}).get("sha256") != sha:
                    fallos.append(f"consulta: {act.error or nueva}")
                if ventana.aviso_app.tipo != "info" or ventana.pagina_acerca.btn_ver_version.isHidden():
                    fallos.append("sin aviso de la versión nueva")
                # Descarga comprobada; con otro SHA256 se rechaza y no queda nada
                for sha_pedido, debe_fallar in ((sha, False), ("0" * 64, True)):
                    resultado = {}
                    t = Tarea(descargar_instalador_app, dict(nueva["instalador"], sha256=sha_pedido), tmp / "descarga")
                    t.listo.connect(lambda r, d=resultado: d.update(r))
                    t.fallo.connect(lambda m, d=resultado: d.update(error=m))
                    t.start()
                    limite = time.monotonic() + 120
                    while "error" not in resultado and "ruta" not in resultado and time.monotonic() < limite:
                        app.processEvents()
                        time.sleep(0.01)
                    t.wait()
                    quedan = [x.name for x in (tmp / "descarga").iterdir()]
                    if debe_fallar and ("SHA256" not in resultado.get("error", "") or quedan):
                        fallos.append(f"SHA256 distinto: {resultado}, quedan {quedan}")
                    if not debe_fallar and (resultado.get("sha256") != sha or quedan != [falso.name]):
                        fallos.append(f"descarga: {resultado}")
                if host_permitido("https://example.com/x.exe") or not host_permitido(
                        "https://release-assets.githubusercontent.com/x"):
                    fallos.append("host_permitido")
                propia = {"Estado": "Valid", "Huella": "AA", "Firmante": "CN=Prueba"}
                if evaluar_firma_instalador([{"Estado": "NotSigned"}, propia])[0] != "error" \
                        or evaluar_firma_instalador([propia, propia])[0] != "ok" \
                        or evaluar_firma_instalador([{"Estado": "HashMismatch"}])[0] != "error":
                    fallos.append("evaluar_firma_instalador")
                args = argumentos_instalador(True, Path(r"C:\con espacios\x.log"))
                script = script_ayudante_actualizar(str(falso), sha, args, 1234, "app.exe", "99.0.0", True)
                if '/LOG="C:\\con espacios\\x.log"' not in args or "/SILENT" not in args or any(
                        x not in script for x in ("Wait-Process -Id 1234", "[IO.FileShare]::Read", "ComputeHash",
                                                  sha.upper(), "99.0.0:")):
                    fallos.append("argumentos o ayudante")
                if resultado_de_actualizacion(["x", f"{ARG_ACTUALIZACION}99.0.0:0"]) != ("99.0.0", "0"):
                    fallos.append("resultado_de_actualizacion")
                ventana.tras_actualizar("99.0.0", "1")
                if ventana.aviso_app.tipo != "aviso":
                    fallos.append("aviso de actualización fallida")
                ventana.tras_actualizar(APP_VERSION, "0")
                if ventana.aviso_app.tipo != "ok":
                    fallos.append("aviso de actualización correcta")
            finally:
                if antes is None:
                    os.environ.pop(VARIABLE_RELEASE_PRUEBA, None)
                else:
                    os.environ[VARIABLE_RELEASE_PRUEBA] = antes
                act.cfg.update(copy.deepcopy(DEFAULT_ACTUALIZAR_APP))
                ventana.aviso_app.ocultar()
            registrar("actualizar_app", not fallos, fallos=fallos)
        probar("actualizar_app", actualizar_app)

        def apagar_al_terminar():
            pa, fallos = pag["Actualizaciones"], []
            if apagar_equipo() is None:
                fallos.append("la autoprueba no debe apagar nada")
            for accion, esperado in ((lambda d: d.btn_no.click(), 0), (lambda d: d.reject(), 0),
                                     (lambda d: [d._pasar() for _ in range(3)], 1), (lambda d: d.btn_ya.click(), 1)):
                d = DialogoApagar(pa, "1 actualizados", segundos=3)
                if "3 s" not in d.titulo.text() or not d.btn_no.isDefault() or d.btn_ya.autoDefault():
                    fallos.append("cuenta o botón por defecto")
                accion(d)
                if d.result() != esperado or d.reloj.isActive():
                    fallos.append(f"resultado {d.result()} en vez de {esperado}")
                d.deleteLater()
            d = DialogoProgramaAbierto(pa, "X", "C:\\X", [], [], False)
            contestar_solo(d, d.btn_omitir, segundos=1)
            limite = time.monotonic() + 5
            while d.btn_omitir.text() != "Saltar este programa (0)" and time.monotonic() < limite:
                app.processEvents()
                time.sleep(0.02)
            if d.respuesta != "omitir" or d.result() != QDialog.DialogCode.Accepted:
                fallos.append("la pregunta no se contestó sola")
            d.deleteLater()
            if pa.chk_apagar.isChecked() or "apagar" in " ".join(DEFAULT_ACTUALIZAR):
                fallos.append("debe venir apagada y no guardarse")
            antes = pa._reporte
            pa._reporte = {"inicio": "a", "fin": "b", "orden": ["x"], "filas": {"x": {
                "nombre": "X", "id": "E.X", "origen": "winget", "antes": "1", "objetivo": "2", "despues": "2",
                "tipo": "ok", "texto": "Actualizado", "codigo": 0, "hash": True, "verificacion": ""}}}
            pa._dejar_reporte_pendiente()
            guardado, pa._reporte = pa._reporte, None
            pa._leer_reporte_pendiente()
            if pa._reporte != guardado or ARCHIVO_REPORTE_PENDIENTE.exists():
                fallos.append("reporte de antes de apagar")
            pa._reporte = antes
            registrar("apagar_al_terminar", not fallos, fallos=fallos)
        probar("apagar_al_terminar", apagar_al_terminar)

        # 7. Actualizaciones con el winget real: solo lectura (seguridad y lista), sin instalar nada
        def analisis_winget():
            p = pag["Actualizaciones"]
            p.analizar(False)
            esperar(p, 300)
            p.consola._vaciar()
            seg = p._seguridad or {}
            if seg and not seg.get("winget"):
                registrar("actualizaciones_winget", True, omitida="winget no está instalado")
                return
            registrar("actualizaciones_winget", bool(seg) and "Error interno" not in p.consola.toPlainText(),
                      winget_original=seg.get("genuino"), sha256_obligatorio=seg.get("hash_obligatorio"),
                      paquetes=len(p._paquetes))
        if ES_WINDOWS:
            probar("actualizaciones_winget", analisis_winget)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    maximo = max(bloqueos, default=0)
    registrar("interfaz_sin_congelarse", maximo < 500, max_bloqueo_ms=maximo, por_prueba=por_prueba)
    ok = all(p["ok"] for p in pruebas.values())
    informe = {
        "resultado": "OK" if ok else "FALLO",
        "version": APP_VERSION,
        "ejecucion": forma_de_ejecucion(),
        "python": sys.version.split()[0],
        "qt": qVersion(),
        "rutas": {"app": str(carpeta_app()), "recursos": str(carpeta_recursos()), "datos": str(CARPETA_DATOS)},
        "pruebas": pruebas,
    }
    ventana.close()
    app.processEvents()
    texto = json.dumps(informe, ensure_ascii=False, indent=2)
    for carpeta in (Path(os.environ.get("UTILIDADES_DATOS") or carpeta_app()), CARPETA_DATOS):
        try:
            (carpeta / "autoprueba.json").write_text(texto, encoding="utf-8")
            break
        except OSError:
            continue
    return 0 if ok else 1


# Archivo de fallo_grave.log y el manejador de mensajes de Qt: deben seguir vivos toda la sesión
_REGISTRO_FALLOS: dict = {"archivo": None, "manejador": None}


def escribir_fallo(texto: str):
    archivo = _REGISTRO_FALLOS["archivo"]
    if archivo is None:
        return
    try:
        archivo.write(texto.rstrip("\n") + "\n")
        archivo.flush()
    except (OSError, ValueError):
        pass


def activar_registro_de_fallos():
    """
    fallo_grave.log (en la carpeta de datos) guarda la pila de Python si la app se cierra de
    golpe, los mensajes graves de Qt y los errores de Python no controlados: compilada sin
    consola no habría otra pista. Empieza de cero en cada arranque; si el de la vez anterior traía
    algo (la app falló y la volviste a abrir), queda en fallo_grave_anterior.log.
    """
    import faulthandler
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    try:
        CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
        ruta = CARPETA_DATOS / "fallo_grave.log"
        try:
            if ruta.is_file() and len(ruta.read_text(encoding="utf-8", errors="replace").strip().splitlines()) > 2:
                os.replace(ruta, ruta.with_name("fallo_grave_anterior.log"))
        except OSError:
            pass                        # lo tiene abierto otra copia de la app: se deja como está
        archivo = open(ruta, "w", encoding="utf-8")
        archivo.write(f"{APP_NOMBRE} {APP_VERSION} ({forma_de_ejecucion()}) · {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                      "Si la app falló o se cerró sola, aquí abajo queda el motivo:\n")
        archivo.flush()
        faulthandler.enable(archivo, all_threads=True)
    except OSError:
        return
    _REGISTRO_FALLOS["archivo"] = archivo

    graves = (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg)

    def mensaje_qt(tipo, contexto, texto):
        if tipo in graves:
            escribir_fallo(f"[Qt {tipo.name}] {texto}")
        if sys.stderr is not None:          # sin consola (compilada) es None
            try:
                print(texto, file=sys.stderr)
            except (OSError, ValueError):
                pass

    _REGISTRO_FALLOS["manejador"] = mensaje_qt
    qInstallMessageHandler(mensaje_qt)


def instalar_manejador_de_errores(ventana=None, mostrar: bool = True):
    """
    Si un botón o una señal lanza una excepción no controlada, compilada sin consola no se vería nada.
    Así se registra en fallo_grave.log, se avisa con un mensaje y la app sigue abierta.
    """
    import traceback

    def al_error(tipo, valor, rastro):
        texto = "".join(traceback.format_exception(tipo, valor, rastro))
        escribir_fallo(f"[Error de Python] {time.strftime('%H:%M:%S')}\n{texto}")
        if sys.stderr is not None:
            try:
                sys.stderr.write(texto)
            except (OSError, ValueError):
                pass
        if mostrar:
            try:
                QMessageBox.critical(ventana, APP_NOMBRE,
                                     f"Ocurrió un error inesperado:\n\n{valor}\n\n"
                                     f"Los detalles quedaron en:\n{CARPETA_DATOS / 'fallo_grave.log'}")
            except Exception:
                pass

    sys.excepthook = al_error


def ruta_corta(ruta: str) -> str:
    """Ruta 8.3 de Windows (C:\\Users\\USUARI~1\\...); si no se puede, la original."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(str(ruta), buf, 1024):
            return buf.value
    except Exception:
        pass
    return str(ruta)


def acortar_rutas_de_plugins():
    """
    Windows no carga DLLs con rutas de más de 260 caracteres. Si la app está en una carpeta
    muy profunda, ...\\plugins\\platforms\\qwindows.dll se pasa del límite y Qt se cierra con
    "no Qt platform plugin could be initialized". Se le da a Qt la ruta corta (8.3) de sus
    plugins, que apunta a la misma carpeta. Va antes de crear QApplication.
    """
    if not ES_WINDOWS:
        return
    from PySide6.QtCore import QCoreApplication, QLibraryInfo
    plugins = QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)
    if len(plugins) + len("\\imageformats\\qwebp.dll") < 250:
        return
    corta = ruta_corta(plugins)
    if corta != plugins and os.path.isdir(corta):
        QCoreApplication.setLibraryPaths([corta] + QCoreApplication.libraryPaths())


def avisar_app_trabada():
    """Ya hay una copia abierta pero no contesta. Sin Qt: esta copia todavía no crea nada."""
    import ctypes
    ctypes.WinDLL("user32").MessageBoxW(
        None, f"{APP_NOMBRE} ya está abierta, pero no responde.\n\nEspera un momento o ciérrala desde el "
              "Administrador de tareas (Ctrl+Mayús+Esc) y vuelve a abrirla.", APP_NOMBRE, 0x30)


def main():
    instancia = InstanciaUnica(CARPETA_DATOS)
    if "--autoprueba" not in sys.argv:
        # Al reabrirse como administrador o tras actualizarse, la copia anterior todavía se está cerrando
        se_reabre = ARG_REABIERTO in sys.argv or any(a.startswith(ARG_ACTUALIZACION) for a in sys.argv)
        if not instancia.tomar(20 if se_reabre else 0):
            if not instancia.avisar_a_la_otra():
                avisar_app_trabada()
            return
    # Antes de abrir fallo_grave.log y la configuración: si no, quedarían abiertos en la carpeta vieja
    mudanza = mover_datos_a_carpeta_nueva()
    migrar_datos_viejos()
    activar_registro_de_fallos()
    acortar_rutas_de_plugins()
    if ES_WINDOWS:
        try:  # icono propio en la barra de tareas en vez del de python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass
    if "--autoprueba" in sys.argv and not os.environ.get("UTILIDADES_DATOS"):
        try:        # empezar con la configuración predeterminada
            CONFIG_PATH.unlink()
        except OSError:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NOMBRE)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_AUTOR)
    app.setStyle("Fusion")
    app.setProperty("traduccion_es", cargar_traduccion_qt(app))
    icono = recurso("app.ico") if recurso("app.ico").exists() else recurso("logo_app.png")
    app.setWindowIcon(QIcon(str(icono)))
    ventana = VentanaPrincipal(app, Config(CONFIG_PATH))
    if mudanza:
        ventana.paginas[0][1].consola.agregar(mudanza[1], mudanza[0])
    autoprueba_activa = "--autoprueba" in sys.argv
    # En la autoprueba no se muestran mensajes (esperarían un clic): solo se registran
    instalar_manejador_de_errores(ventana, mostrar=not autoprueba_activa)
    if autoprueba_activa:
        sys.exit(autoprueba(app, ventana))
    ventana.show()
    instancia.escuchar(ventana.mostrarse, ventana)
    if ARG_REABIERTO in sys.argv:
        ventana.tras_reabrir()
    actualizacion = resultado_de_actualizacion(sys.argv)
    if actualizacion:
        ventana.tras_actualizar(*actualizacion)
    ventana.actualizador.al_abrir()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
