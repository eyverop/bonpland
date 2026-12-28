<p align="center">
  <img src="./.github/banner-es.png" alt="bonpland: el aspecto de macOS 27 Golden Gate para Ubuntu y Debian" width="100%">
</p>

<p align="center">
  <b>Tu Ubuntu, después de una línea.</b><br>
  <i>El aspecto de macOS 27 Golden Gate para Ubuntu y Debian con GNOME: escritorio, Notes, Chrome y los atajos de cada día.</i><br>
  <sub><a href="https://eyver.top/p/bonpland/">Web</a></sub>
</p>

<p align="center">
  <a href="#instalar">Instalar</a> ·
  <a href="#qué-hace">Qué hace</a> ·
  <a href="#actualizar">Actualizar</a> ·
  <a href="#compatibilidad">Compatibilidad</a> ·
  <a href="#volver-atrás">Volver atrás</a> ·
  <a href="#límites">Límites</a> ·
  <a href="#créditos-y-licencias">Créditos</a>
</p>

<p align="center"><sub><a href="README.md">English</a> · Español · <a href="README-ZH.md">中文</a></sub></p>

<p align="center">
  <img src="./.github/shots/desktop.jpg" alt="El escritorio de Ubuntu 26.04 después de bonpland: fondo Golden Gate, widgets, barra superior transparente y dock" width="900">
</p>

## Instalar

Abre una terminal en tu escritorio y ejecuta:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

<p align="center">
  <img src="./.github/shots/install.gif" alt="La línea de instalación escrita en la terminal de Ubuntu y el banner de bonpland" width="760">
</p>

Pide tu contraseña una vez, muestra su banner y trabaja solo. Al final el equipo se reinicia a los 20 segundos: guarda antes tu trabajo o pulsa <kbd>Ctrl</kbd>+<kbd>C</kbd> para reiniciar más tarde. Si algo falla, dice qué y no reinicia.

La primera vez copia todo el sistema con Timeshift, y eso puede tardar varios minutos. Si en el disco no cabe, lo dice y sigue sin la copia.

También instala Google Chrome y lo deja como navegador predeterminado. Para conservar el tuyo:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | BONPLAND_SKIP_CHROME=1 bash
```

Con un Debian 13 y GNOME recién instalado, la [posinstalación de Debian](DEBIAN-ES.md) prepara además APT, códecs, Flathub y aplicaciones, y después ejecuta este mismo instalador.

## Qué hace

<p align="center">
  <img src="./.github/shots/desktop.gif" alt="El menú del sistema, el Centro de control y el cambio de claro a oscuro" width="900">
</p>

| Parte | Lo que queda |
|---|---|
| Aspecto | Tema MacTahoe para la shell, GTK y Firefox, sus iconos y cursor, SF Pro y SF Mono, y acento azul. Claro y oscuro siguen el interruptor Estilo oscuro y se funden en toda la pantalla |
| Fondo | Un fondo Golden Gate propio, claro y oscuro |
| Barra superior | Menú del sistema y menús de la aplicación a la izquierda, reloj y avisos a la derecha, menús de vidrio |
| Centro de control | Los ajustes rápidos ordenados como el Centro de control de macOS. Cada interruptor es una sola pastilla: su flecha abre el menú y el resto lo activa o desactiva |
| Dock | Animado, con Archivos, Notes, Chrome, Terminal, Descargas, Papelera y la cuadrícula de aplicaciones |
| Widgets | Calendario, reloj, batería y tiempo en el escritorio, que se vuelven de vidrio mientras trabajas en una ventana. El tiempo aparece cuando GNOME Meteo tiene una ciudad. Con el clic derecho se quitan |
| Aplicaciones | Archivos, Configuración, Monitor del sistema y las demás ventanas GTK 4 con las formas y los colores de macOS 27 y la barra lateral translúcida, en claro y oscuro. También se instala VLC |
| Ventanas | Botones a la izquierda, esquinas redondeadas en todas las aplicaciones, efecto lámpara al minimizar, Mission Control, carrusel de ventanas con <kbd>Alt</kbd>+<kbd>Tab</kbd> y buscador con <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Espacio</kbd> |
| Pantalla de bloqueo | Desde GNOME 46, <kbd>Super</kbd>+<kbd>L</kbd> muestra la fecha y la hora arriba, y tu foto y la contraseña abajo, sobre tu fondo. La contraseña la sigue pidiendo GNOME: no cambian ni ella ni el tiempo de espera |
| Además | Historial del portapapeles, diseños de ventanas, conexión con el teléfono, desplazamiento con la rueda y documentos nuevos desde Archivos |
| También | Pantalla de inicio de sesión, aplicaciones Flatpak, la terminal y el volumen en la esquina superior derecha; la barra espaciadora previsualiza un archivo. Todas las variantes del tema están en Retoques |

<p align="center">
  <img src="./.github/shots/settings.gif" alt="Configuración cambia el escritorio de claro a oscuro" width="900">
</p>

### Notes

Una aplicación de notas propia, rediseñada al estilo de Notas de macOS. Se abre donde la dejaste, incluso tras un cierre inesperado, y nunca pregunta si quieres guardar. Carpetas, etiquetas, listas de tareas, tablas, imágenes, dibujo con pluma, lápiz, marcador y borrador, búsqueda y archivos `.txt`, que se abren en ella y no en el editor de texto del sistema. Todo se queda en tu equipo.

<p align="center">
  <img src="./.github/shots/notes.gif" alt="Dos notas escritas, cada una en su pestaña" width="900">
</p>

### Photos

En Archivos, haz clic derecho en una imagen y elige *Editar* para recortarla, enderezarla y girarla, ajustar su luz y su color, ponerle un filtro, dibujar encima, quitar objetos, desenfocar o cambiar el fondo o añadir una luz. Quitar objetos, el fondo y las luces usan modelos de IA que funcionan en tu equipo: la primera vez pregunta antes de descargarlos y dice cuánto ocupan, y tus imágenes nunca salen de él. *Volver al original* recupera la imagen de antes, incluso después de guardar.

<p align="center">
  <img src="./.github/shots/photos.gif" alt="Rodear la cucharilla de una foto para quitarla, y después un filtro" width="900">
</p>

### Chrome

En PC de 64 bits (amd64), bonpland instala Google Chrome desde el repositorio firmado de Google, lo deja como navegador predeterminado y le da colores al estilo de Safari a través del tema GTK, en claro y oscuro. No toca tus perfiles de Chrome. Chrome conserva sus formas y botones, así que no es una copia de Safari. En ARM se queda tu navegador.

<p align="center">
  <img src="./.github/shots/chrome.gif" alt="Chrome con la página de inicio, una pestaña nueva y la página de bonpland" width="900">
</p>

### Barra de recorte

<kbd>Super</kbd>+<kbd>Mayús</kbd>+<kbd>S</kbd> abre una barra de vidrio: recorta un rectángulo, una forma libre, una ventana o la pantalla, dibuja encima, graba, toma un color o copia el texto de una imagen. Cada recorte se copia y se guarda al momento.

<p align="center">
  <img src="./.github/shots/snip.gif" alt="Recorte de un rectángulo de la pantalla, con las herramientas de dibujo debajo" width="900">
</p>

### Liquid Glass e iconos

Desde GNOME 46, en *Configuración > Apariencia* puedes activar o desactivar Liquid Glass para las ventanas, el dock, los menús y los widgets. Elige *Transparente* o *Tintado* y ajusta el desenfoque (30 por defecto). En *Iconos y widgets*, elige *Tintado* para escoger un color o usar el de acento del sistema. Ubuntu 22.04 conserva su aspecto actual.

En *Apariencia*, elige **MacTahoe** para usar sus fondos de día y de noche. El predeterminado es Golden Gate. Calendario, Calculadora y las demás ventanas GTK 4 reflejan los cambios al instante. Archivos usa cristal en la barra lateral y mantiene opaca la lista de archivos. Las aplicaciones que dibujan su propio fondo pueden seguir opacas. Calculadora se abre en tamaño compacto en modo básico si aún no guardaste otro tamaño o un lanzador propio.

El instalador también activa [GNOME 4x UI Improvements](https://extensions.gnome.org/extension/4158/gnome-40-ui-improvements/), [Space Bar](https://extensions.gnome.org/extension/5090/space-bar/), [Vitals](https://extensions.gnome.org/extension/1460/vitals/) y [Compiz windows effect](https://extensions.gnome.org/extension/3210/compiz-windows-effect/) en las versiones compatibles. Gira la rueda sobre los números de los espacios de trabajo para cambiar de escritorio.

<p align="center">
  <img src="./.github/shots/glass.gif" alt="Liquid Glass apagado y encendido en Configuración, y los iconos del dock cambiando de color" width="900">
</p>

También puedes probar el vidrio transparente y los iconos azules desde una terminal. El esquema viene con la extensión, así que hay que indicarle su carpeta a `gsettings`.

```sh
dir=~/.local/share/gnome-shell/extensions/bonpland@eyverop/schemas
schema=org.gnome.shell.extensions.bonpland
gsettings --schemadir "$dir" set "$schema" liquid-glass true  # true, false
gsettings --schemadir "$dir" set "$schema" glass-style clear  # clear, tinted
gsettings --schemadir "$dir" set "$schema" glass-blur 30      # 0–100
gsettings --schemadir "$dir" set "$schema" icon-style tinted  # default, dark, clear, tinted
gsettings --schemadir "$dir" set "$schema" icon-tint blue     # accent, blue, teal, green, yellow, orange, red, pink, purple, slate
```

### Ventanas y diseños

<kbd>Super</kbd>+<kbd>Z</kbd> ofrece mitades, tercios, cuartos y más; también puedes arrastrar una ventana a un lado o a una esquina. <kbd>Super</kbd>+<kbd>Tab</kbd> reparte todas las ventanas sobre el fondo, y al minimizar entran en su icono del dock.

<p align="center">
  <img src="./.github/shots/windows.gif" alt="Mission Control: todas las ventanas repartidas sobre el fondo" width="900">
</p>

<p align="center">
  <img src="./.github/shots/minimize.gif" alt="Una ventana que se pliega hasta su icono del dock y vuelve" width="900">
</p>

<details>
<summary><b>Atajos</b></summary>

Los de Windows 11. Si ya usas una tecla en un atajo tuyo, se queda el tuyo.

| Teclas | Acción |
|---|---|
| <kbd>Super</kbd>+<kbd>Mayús</kbd>+<kbd>S</kbd> | Recortar, grabar, copiar texto o tomar un color |
| <kbd>Super</kbd>+<kbd>V</kbd> · <kbd>Super</kbd>+<kbd>Z</kbd> | Historial del portapapeles · diseños de ventanas |
| <kbd>Super</kbd>+<kbd>flechas</kbd> | Llevar la ventana a un lado, maximizarla o devolverla |
| <kbd>Super</kbd>+<kbd>Tab</kbd> · <kbd>Alt</kbd>+<kbd>Tab</kbd> | Todas las ventanas · carrusel de ventanas |
| <kbd>Super</kbd>+<kbd>L</kbd> | Bloquear la pantalla |
| <kbd>Super</kbd>+<kbd>D</kbd> o <kbd>Super</kbd>+<kbd>M</kbd> | Mostrar el escritorio |
| <kbd>Super</kbd>+<kbd>E</kbd> · <kbd>Super</kbd>+<kbd>I</kbd> · <kbd>Super</kbd>+<kbd>U</kbd> | Archivos · Configuración · Accesibilidad |
| <kbd>Super</kbd>+<kbd>R</kbd> · <kbd>Super</kbd>+<kbd>S</kbd> | Ejecutar una orden · buscar |
| <kbd>Super</kbd>+<kbd>N</kbd> · <kbd>Super</kbd>+<kbd>A</kbd> | Notificaciones · ajustes rápidos |
| <kbd>Super</kbd>+<kbd>X</kbd> · <kbd>Super</kbd>+<kbd>.</kbd> | Menú del sistema · emojis, que se copian |
| <kbd>Super</kbd>+<kbd>1</kbd> a <kbd>9</kbd> | Aplicación del dock. Con <kbd>Mayús</kbd>, una ventana nueva |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>D</kbd> · <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>F4</kbd> | Escritorio nuevo · cerrarlo |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>←</kbd> y <kbd>→</kbd> | Cambiar de escritorio |
| <kbd>Ctrl</kbd>+<kbd>Mayús</kbd>+<kbd>Esc</kbd> · <kbd>Alt</kbd>+<kbd>F4</kbd> | Monitor del sistema · cerrar la ventana |
| <kbd>Super</kbd>+<kbd>Impr Pant</kbd> | La pantalla entera en un archivo |

En 22.04, <kbd>Super</kbd>+<kbd>A</kbd>, <kbd>Super</kbd>+<kbd>X</kbd>, <kbd>Mayús</kbd> con un número y <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>F4</kbd> no hacen esto.

</details>

### Tu teléfono

1. Instala KDE Connect en el teléfono, conéctalo a la misma red que el equipo y ábrelo.
2. Elige este equipo y pide el emparejamiento.
3. Acéptalo en el equipo, después de comprobar que los dos muestran la misma clave.

Se comparte todo lo que copias, también las contraseñas. Para evitarlo, apaga el portapapeles en los ajustes de GSConnect, dentro de los ajustes rápidos de la barra superior. Si ya tenías KDE Connect en el equipo, se queda y esto no se instala.

<details>
<summary><b>Opciones del tema</b></summary>

Algunas opciones del [tema MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme) se excluyen entre sí, y ahí manda el video. Para elegir otra, añádela después de `-s --`:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --shell -i ubuntu -h bigger
```

| Opción | Resultado |
|---|---|
| `--shell -i apple` | Icono del botón Actividades: `apple`, `ubuntu`, `tux`, `gnome`, `debian`... |
| `--shell -h bigger` | Altura de la barra superior: `smaller` o `bigger` |
| `--shell -sf` | Texto más pequeño en la barra y los menús |
| `--shell -ns` | Menús sin sombra |
| `--round` | Las ventanas maximizadas conservan las esquinas redondas |
| `--darker` | Variantes oscuras más oscuras |
| `-f` | Color de acento fijo |
| `-HD` | Tamaños para pantallas de alta definición |

</details>

## Actualizar

Esta línea trae la última versión del tema, los iconos y las extensiones, y lo nuevo de bonpland:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --update
```

Conserva lo que hayas cambiado: ajustes, colores, el dock, los atajos, plantillas y extensiones que apagaste o quitaste, las opciones del tema y tus preferencias de Firefox. No reinstala un Chrome que quitaste ni cambia tu navegador predeterminado. Si instalaste bonpland antes de que trajera Chrome, actualizar no lo añade: ejecuta la línea de instalación, que lo deja todo como el primer día.

## Compatibilidad

Cada cambio se instala en estas versiones en un contenedor limpio, donde arranca un GNOME Shell real y se comprueban las extensiones. El inicio de sesión, el bloqueo y el escritorio de Debian se prueban en [máquinas virtuales](.github/workflows/iso-vm.yml). Los enlaces descargan directamente la imagen oficial (PC de 64 bits):

| Sistema | GNOME | Resultado | Descarga |
|---|---|---|---|
| 22.04 LTS | 42 | Sin widgets de escritorio, esquinas redondeadas en todas las aplicaciones, reloj a la derecha, menú del sistema, menús de la aplicación, Mission Control, volumen en la esquina ni pantalla de bloqueo propia. La barra de recorte es la de GNOME, el portapapeles solo guarda texto, que se pega con <kbd>Ctrl</kbd>+<kbd>V</kbd>, y la rueda solo desplaza en los navegadores | [ISO, 4,8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Todo menos los menús de la aplicación y, en Archivos, enviar al teléfono desde el menú | [ISO, 6,3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Todo. Canonical ya no actualiza esta versión | [ISO, 5,7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Todo | [ISO, 6,5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | Sin Dash2Dock ni Search Light, que aún no admiten GNOME 51: se queda Ubuntu Dock, abajo | [ISO, 6,6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | Todo | [ISO, 0,8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian es la más ligera, y su imagen está en las [descargas de este repositorio](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0), sin cambios y comprobada con la firma de Debian: su imagen descarga el resto mientras se instala. En el instalador deja vacía la contraseña de root, para que tu usuario pueda usar `sudo`, elige GNOME y, antes de la línea de arriba, ejecuta `sudo apt install curl`.

Necesita el escritorio GNOME, el normal de Ubuntu. En Kubuntu, Xubuntu o Ubuntu Server se detiene sin cambiar nada.

Los menús de una aplicación salen de sus atajos de teclado. En Ubuntu 22.04 y 24.04 y en Debian 13, una aplicación que ya estaba abierta cambia entre claro y oscuro al cerrarla y volver a abrirla.

## Volver atrás

Antes de cambiar un ajuste los guarda todos en `~/.local/share/bonpland/backup-<fecha>`, junto con tu carpeta de GTK 4, tus permisos de Flatpak y el `user.js` y `chrome` de cada perfil de Firefox. Para recuperar la copia más antigua, la de antes de la primera instalación, cierra Firefox y ejecuta:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

Vuelven tu navegador y tu editor de texto predeterminados de antes; Chrome, con sus datos, y VLC se quedan instalados.

También devuelve la pantalla de inicio de sesión de Ubuntu o de Debian y quita Notes, pero no lo que escribiste en ella, las plantillas que sigan vacías y los puertos que abrió en el cortafuegos para el teléfono. Después cierra la sesión y vuelve a entrar. Las extensiones, los temas, los iconos y los paquetes se quedan en el disco, sin usarse.

La pantalla de inicio de sesión es una para todo el equipo, así que los demás usuarios también la ven. En Ubuntu 22.04 y 24.04 comparte el estilo con el escritorio, así que también cambian su barra superior y sus menús. Cuando Ubuntu actualiza su propio tema, esa pantalla vuelve a la normal: ejecuta la línea de actualizar para cambiarla.

En Debian 13 se conserva después de una actualización. Cuando se actualice GNOME, ejecuta la línea de actualizar para rehacer esa pantalla con sus archivos nuevos.

### El sistema entero

Si el escritorio no arranca, o quieres que también los paquetes vuelvan a estar como antes, recupera la copia hecha antes de la primera instalación. Tus archivos de `/home` se quedan como están ahora. En una terminal, o en la consola de texto que abre <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>F3</kbd>, ejecuta:

```sh
sudo timeshift --restore
```

Elige la copia llamada «Before bonpland» y acepta las opciones que propone. Para borrar las copias y recuperar su espacio: `sudo timeshift --delete-all`.

## Límites

- Es un parecido, no macOS. Los menús, las ventanas y las aplicaciones siguen siendo de GNOME.
- Google Chrome necesita amd64. Cada cambio se prueba también con él en las cinco versiones de Ubuntu y en Debian 13.
- Las imágenes salen de las pruebas automáticas. No se ha probado en un equipo físico.

## Créditos y licencias

El aspecto es obra de otras personas y se descarga de sus propias páginas al ejecutar el script: [tema MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme) e [iconos](https://github.com/vinceliuice/MacTahoe-icon-theme) de vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) y [Search Light](https://github.com/icedman/search-light) de icedman, [Coverflow Alt-Tab](https://github.com/dsheeler/CoverflowAltTab) de dsheeler, [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) y [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/) de Arnis K, [Global Menu](https://github.com/Unmade760/orbit-global-menu) de Unmade, [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator) de Tudmotu, [Tiling Shell](https://github.com/domferr/tilingshell) de domferr, [Rounded Window Corners Reborn](https://github.com/flexagoon/rounded-window-corners) de flexagoon, [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect) de Andy Holmes, [Timeshift](https://github.com/linuxmint/timeshift) de Linux Mint, la interfaz de Notes, de [NotesCTL](https://github.com/viticci/notesctl), y los autores de cada extensión. San Francisco es la fuente de Apple y tiene su propia licencia; este repositorio no la incluye. Sin relación con Apple ni Canonical.

Google Chrome es software de Google, con sus propios términos.

El nombre: el lago Tahoe apareció por primera vez en un mapa como lago Bonpland, por el botánico Aimé Bonpland.

[MIT](LICENSE)
