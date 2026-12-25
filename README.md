# Utilidades de archivos

<img src="recursos/logo_app.png" width="96" align="right" alt="Logo">

App de escritorio para Windows (PySide6) con utilidades para copiar, ordenar y documentar archivos y entornos de Python, más un actualizador de programas con winget que revisa cada instalador antes de ejecutarlo.

**Versión 1.4.0** · Creada por **DoMiNaTh0R** (Kevin González) · © 2026 · Licencia [GNU GPL v3](LICENSE)

Para instalarla o compilarla, mira **[INSTALL.md](INSTALL.md)**.

![Sección Actualizaciones: la lista de programas con su versión, verificación y estado mientras se actualizan (datos de ejemplo)](capturas/actualizaciones.png)

## Qué hace

Todo está en el menú de la izquierda, por grupos: *Archivos*, *Python*, *Programas de tu PC* y, aparte, *Esta app*.

| Sección | Qué hace |
|---|---|
| **Copiar** | Robocopy con carpetas y archivos a omitir (por nombre o por su ruta dentro del origen), simulación y salida en vivo, con %, velocidad y tiempo restante (medidos con lo que robocopy escribe de verdad, también con `/MT`). Elige los hilos según el disco (USB, HDD o SSD). Con `/MIR` o `/PURGE` te enseña antes qué se borraría del destino y pregunta, y no deja copiar si el origen está dentro del destino (se borraría a sí mismo). Al calcular el total también avisa si no cabe en el destino. Si copias una unidad completa (`E:\`), omite su papelera y sus carpetas del sistema, y la carpeta de destino no queda oculta. Al terminar, una tabla con lo que hay en el origen, lo que se copia, lo que se omite, lo que solo está en el destino y cómo queda el destino, más otra con los tiempos. |
| **Organizar** | Cuenta los archivos de una carpeta por extensión y copia o mueve los que elijas a `<destino>\<extensión>\`, sin sobrescribir nada. Avisa si moverlos puede romper algo (carpetas de Windows, programas, proyectos) y «Deshacer» devuelve lo último que moviste, aunque la app se haya cerrado a la mitad. |
| **Listar rutas** | Un `.txt` con las rutas de archivos y carpetas, con filtros por extensión y carpetas a ignorar. |
| **Info entorno** | Python y paquetes de un venv, un entorno de conda o el Python global, y su `requirements.txt` (en conda, también `environment.yml`). Lo de conda y el global se guarda en el Escritorio. |
| **Licencias** | `THIRD_PARTY_NOTICES.txt` con la licencia completa de cada paquete, con un JSON opcional para agregar componentes externos. |
| **Actualizaciones** | Actualiza los programas de tu PC con winget, uno por uno, con verificación y reporte (abajo). El número del menú dice cuántas faltan. |
| **Acerca de** | Versión, licencia, dónde se guardan los datos y botones para abrirlos. Busca versiones nuevas de la app (abajo). |

Todo corre en segundo plano: la ventana no se congela, y la PC no se suspende sola mientras hay algo en curso. Si un archivo que se va a guardar ya existe, pregunta antes de reemplazarlo. Solo se abre una copia a la vez: si la vuelves a abrir, pasa al frente la que ya estaba. Tema claro y oscuro, y sesiones con nombre en Copiar, Listar rutas y Licencias.

## Actualizaciones con winget

**Antes de actualizar nada** comprueba que winget sea el original de Microsoft (y ejecuta ese, por su ruta completa, no el primero que aparezca en el PATH), que su origen sea el oficial y que la comprobación de SHA256 no esté desactivada. Si no, no actualiza.

**Cada paquete** se verifica antes de instalarlo:
- SHA256 y sitio de descarga del manifiesto, y el mismo SHA256 comparado con el que publica GitHub cuando el instalador viene de ahí.
- Firma digital opcional (con PowerShell), también la de los instaladores que vienen dentro de un `.zip` o `.nupkg` y la de los paquetes MSIX. Para autores que no firman (como 7-Zip) hay una lista de «sin firma, pero confío».
- Si el programa está abierto (te dice quién lo usa y puede finalizarlos por ti; sus propios servicios los detiene y al terminar los vuelve a iniciar), si Windows Installer está ocupado (espera y reintenta) y si winget lo desinstalaría antes de instalar la versión nueva (pregunta antes). En «Opciones» puedes hacer que los finalice sin preguntar (desactivado de fábrica; al pulsar «Actualizar» te avisa). Nunca toca los procesos de Windows.

**Durante la actualización** instala de uno en uno, pero mientras instala uno ya va verificando y descargando los siguientes; winget reutiliza esa descarga (vuelve a comprobar su SHA256). Muestra el % real de cada descarga y en qué fase va. Al terminar vuelve a buscar y abre un reporte con la versión antes y después de cada programa, el motivo de cada fallo y un botón para reintentar. Suena un aviso al terminar; si se queda esperando una respuesta tuya, suena otro y su icono parpadea en naranja en la barra de tareas (se quita en «Opciones»).

Con «Apagar al terminar» el equipo se apaga al acabar, tras una cuenta regresiva de 60 segundos que puedes cancelar. No cierra a la fuerza lo que tengas sin guardar, y el reporte te espera al volver a abrir la app. Si un programa está abierto y nadie contesta en 60 segundos, se salta. Hay que marcarla cada vez.

**Lo que winget no resuelve solo:** Microsoft Edge sale en la lista sin casilla (winget solo ofrece su versión para empresas) y con un botón que lo actualiza con su propio actualizador, sin cerrarlo; si no se puede, abre Edge y pega por ti la dirección de su página de actualización, o te la copia para que la pegues tú. Si un MSI nuevo viene «solo para tu usuario» y lo tienes instalado para todos, se reintenta para todos. Los portables de tu usuario (como FFmpeg) se actualizan sin permisos de administrador aunque la app los tenga.

**Revisión manual:** lo de la Microsoft Store, de orígenes de terceros y las distribuciones de conda (Miniforge, Miniconda, Anaconda) nunca se actualizan en lote. Conda se actualiza con `conda update -n base --all`.

También avisa si un antivirus inspecciona tus conexiones HTTPS (la Microsoft Store de winget exige el certificado de Microsoft) y te deja permitirlo en winget con un botón, indica si la app corre como administrador y puede reabrirla así sin perder lo que tenías marcado. Clic derecho en un paquete: copiar su enlace de descarga, el comando o el Id, o ignorarlo.

## Versiones nuevas de la app

Al abrirla consulta la última release de este repositorio (como mucho una vez al día, en segundo plano; se desactiva en **Acerca de**). Si hay una versión nueva, una franja arriba te deja verla, dejarla para más tarde u omitirla.

**Actualizar** descarga el instalador de GitHub y comprueba su tamaño, el SHA256 que publica GitHub y su firma digital antes de abrirlo (si la versión que tienes está firmada, tiene que venir firmado con ese mismo certificado), y lo mantiene bloqueado hasta que termina de instalarse para que nadie lo cambie por el camino. Si la app está instalada con su instalador, se actualiza sola: se cierra, Windows pide permiso de administrador una vez, se instala sin preguntas y se vuelve a abrir diciendo cómo terminó. También puedes usar el asistente normal del instalador. Desde el código fuente o un `.exe` suelto te lleva a la página de la release.

## Datos de la app

La configuración, las sesiones, los registros, los reportes y `fallo_grave.log` se guardan en `%LOCALAPPDATA%\DEUS MACHINA\UtilidadesArchivos`, igual con el `.exe` que con el código fuente. Desinstalar la app no borra esa carpeta.

## JSON extra de Licencias

Opcional (sección Licencias → *Mostrar opciones avanzadas*). Las rutas de `archivo` son relativas a la carpeta del JSON.

```json
{
  "encabezado": "Texto propio que va debajo del título.",
  "componentes": [
    { "nombre": "FFmpeg", "version": "7.0", "tipo": "GNU GPL v3",
      "url": "https://ffmpeg.org", "nota": "Proceso externo.", "archivo": "tools/ffmpeg/LICENSE" }
  ],
  "faltantes": { "paquete-sin-licencia": { "tipo": "MIT", "texto": "…" } }
}
```

## Licencia

Copyright © 2026 Kevin González (DoMiNaTh0R). Software libre bajo la **GNU GPL v3** o (a tu elección) cualquier versión posterior, sin ninguna garantía. Texto completo en [LICENSE](LICENSE).

**Excepción:** el logo y el avatar (`recursos\logo_app.png`, `app.ico` y `avatar_DoMiN.jpg`) **no están bajo la GPL**. Se pueden redistribuir sin modificar como parte de copias de este programa y mostrar en capturas, reseñas y tutoriales; si publicas una versión modificada, cámbialos por los tuyos. El avatar parte de un dibujo de Nathan Brown (Room122), publicado como arte gratuito. Detalles en [LICENCIA_LOGO_Y_AVATAR.txt](recursos/LICENCIA_LOGO_Y_AVATAR.txt).

Usa [PySide6](https://doc.qt.io/qtforpython-6/) y [Qt](https://www.qt.io/), de The Qt Company, bajo la [GNU LGPL v3](recursos/LICENCIA_LGPL-3.0.txt). Robocopy, PowerShell y winget son programas de Windows que la app solo ejecuta.
