<p align="center"><img src="./.github/desktop.png" alt="Escritorio de Ubuntu después de ejecutar bonpland: fondo MacTahoe, barra superior transparente y dock animado" width="100%"></p>

# bonpland

El aspecto de macOS Tahoe en Ubuntu, con una línea.

<sub>[English](README.md) · Español · [中文](README-ZH.md)</sub>

## Instalar

Abre una terminal en tu escritorio de Ubuntu y ejecuta:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

Pide tu contraseña una vez. Cuando todo está instalado, el equipo se reinicia a los 20 segundos: guarda antes tu trabajo o pulsa <kbd>Ctrl</kbd>+<kbd>C</kbd> para reiniciar más tarde. Si algo falla, lo dice y no reinicia.

La primera vez empieza por copiar todo el sistema con Timeshift, y eso puede tardar varios minutos. Si en el disco no cabe la copia, lo dice y sigue sin ella.

¿Acabas de instalar Debian 13 con GNOME? La [posinstalación de Debian](DEBIAN-ES.md) prepara APT, códecs, Flathub y aplicaciones, y ejecuta este mismo instalador para aplicar el aspecto Mac.

## Qué hace

Parte de la configuración de [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg), de Datastream, con los valores leídos de la pantalla, y después se acerca a macOS más que el video:

| Parte | Resultado |
|---|---|
| Extensiones | User Themes, Blur my Shell, Search Light, Dash2Dock Animated, Compiz alike magic lamp effect, Clipboard Indicator, Tiling Shell, GSConnect y una pequeña propia en GNOME 46 y posteriores. Ubuntu Dock queda apagado |
| Barra superior | Menú del sistema y menús de la aplicación a la izquierda, reloj a la derecha y avisos en la esquina superior derecha. Lo hacen Kiwi, Kiwi Menu y Global Menu |
| Menús | De vidrio, justo debajo de su título, con el acento bajo el cursor y los atajos en símbolos: <kbd>⌃</kbd> Ctrl, <kbd>⌥</kbd> Alt, <kbd>⇧</kbd> Mayús, <kbd>⌘</kbd> Super |
| Ventanas | Cerrar, minimizar y maximizar a la izquierda. Se abren con un fundido rápido y se minimizan hacia su icono del dock. <kbd>Alt</kbd>+<kbd>Tab</kbd> muestra una fila de aplicaciones |
| Mission Control | Las ventanas se reparten sobre todo el fondo, no sobre una copia más pequeña |
| Volumen y brillo | En la esquina superior derecha, no sobre el dock |
| Tema | Shell `MacTahoe-Light`, aplicaciones `MacTahoe-Dark-solid`, y las versiones de GTK 4 y Firefox, con acento azul |
| Claro y oscuro | El tema y los iconos siguen el interruptor Estilo oscuro del escritorio |
| Barra de recorte | <kbd>Super</kbd>+<kbd>Mayús</kbd>+<kbd>S</kbd> abre una barra de vidrio: recorta un rectángulo, una forma libre, una ventana o la pantalla, dibuja encima, graba, toma un color o copia el texto de una imagen. Los recortes se copian y se guardan al momento |
| Notes | Se abre donde la dejaste: las mismas pestañas y el mismo texto, incluso tras un cierre inesperado, y nunca pregunta si quieres guardar. Tiene carpetas, etiquetas, listas de tareas, tablas, imágenes y búsqueda, y edita archivos `.txt`. Todo se queda en tu equipo |
| Portapapeles | <kbd>Super</kbd>+<kbd>V</kbd> muestra, junto al puntero, los últimos 25 textos e imágenes que copiaste. Elige uno para pegarlo y fija los que necesites. Solo lo que fijas se escribe en el disco, como texto sin cifrar, y no se guarda lo que un gestor de contraseñas marca como secreto |
| Diseños de ventanas | <kbd>Super</kbd>+<kbd>Z</kbd> abre el menú de la ventana con mitades, tercios, cuartos y más. También puedes arrastrar una ventana a un lado, a una esquina o arriba |
| Teléfono | Archivos, notificaciones y portapapeles compartidos con tu teléfono, explicado [abajo](#tu-teléfono) |
| Rueda | Haz clic con la rueda y mueve el ratón para desplazarte, como en Windows, en cualquier ventana. Otro clic o <kbd>Escape</kbd> lo detiene. Los navegadores usan el suyo |
| Nuevo documento | Clic derecho en Archivos: texto, Word y Excel |
| Terminal | Los colores del tema y un fondo algo transparente, en vez del morado de Ubuntu |
| Escritorio | Sin la carpeta personal, con los iconos nuevos desde la derecha. La barra espaciadora previsualiza un archivo en Archivos |
| Resto del tema | Todas sus variantes, para elegir en Retoques: clara y oscura, sólida, 9 acentos, 2 estilos de botones de ventana y el esquema Nord. También la pantalla de inicio de sesión, LibreWolf, Floorp, las aplicaciones Flatpak y Dash to Dock, si los tienes |
| Iconos y cursor | `MacTahoe-dark` y `MacTahoe` |
| Fondo | MacTahoe, que cambia entre día y noche con los estilos claro y oscuro |
| Fuente | SF Pro Display 11 en sus cuatro grosores, y SF Mono en la terminal |
| Dock | Archivos, Visor de imágenes, Videos, Calendario, Firefox, Shotwell, Terminal y Monitor del sistema, si los tienes, más Descargas y Papelera. Apps abre la cuadrícula de aplicaciones, los iconos rebotan al abrirse, un punto marca las abiertas y Calendario muestra la fecha de hoy |

El buscador, equivalente a Spotlight, se abre con <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Espacio</kbd>.

### Atajos

Los de Windows 11. Si ya usas alguna de estas teclas en un atajo tuyo, se queda el tuyo.

| Teclas | Acción |
|---|---|
| <kbd>Super</kbd>+<kbd>Mayús</kbd>+<kbd>S</kbd> | Recortar, grabar, copiar texto o tomar un color |
| <kbd>Super</kbd>+<kbd>V</kbd> · <kbd>Super</kbd>+<kbd>Z</kbd> | Historial del portapapeles · diseños de ventanas |
| <kbd>Super</kbd>+<kbd>flechas</kbd> | Llevar la ventana a un lado, maximizarla o devolverla |
| <kbd>Super</kbd>+<kbd>Tab</kbd> · <kbd>Alt</kbd>+<kbd>Tab</kbd> | Todas las ventanas · aplicaciones |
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

### Tu teléfono

1. Instala KDE Connect en el teléfono, conéctalo a la misma red que el equipo y ábrelo.
2. Elige este equipo y pide el emparejamiento.
3. Acéptalo en el equipo, después de comprobar que los dos muestran la misma clave.

Se comparte todo lo que copias, también las contraseñas. Para evitarlo, apaga el portapapeles en los ajustes de GSConnect, dentro de los ajustes rápidos de la barra superior. Si ya tenías KDE Connect en el equipo, se queda y esto no se instala.

### Otras opciones del tema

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

## Actualizar

Esta línea trae la última versión del tema, los iconos y las extensiones, y lo nuevo de bonpland:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --update
```

Conserva lo que hayas cambiado: ajustes, colores, el dock, las extensiones, atajos y plantillas que apagaste o quitaste y tus preferencias de Firefox. Vuelve a usar las opciones del tema que elegiste. La línea de instalación hace lo contrario: lo deja todo como el primer día.

## Compatibilidad

Cada cambio se instala en estas versiones en un contenedor limpio, donde arranca un GNOME Shell real y se comprueban las extensiones. Los enlaces descargan directamente la imagen oficial (PC de 64 bits):

| Sistema | GNOME | Resultado | Descarga |
|---|---|---|---|
| 22.04 LTS | 42 | Sin reloj a la derecha, menú del sistema, menús de la aplicación, Mission Control ni volumen en la esquina. La barra de recorte es la de GNOME, el portapapeles solo guarda texto, que se pega con <kbd>Ctrl</kbd>+<kbd>V</kbd>, y la rueda solo desplaza en los navegadores | [ISO, 4,8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Todo menos los menús de la aplicación. En Archivos, el clic de la rueda también abre el archivo que tenga debajo, y el menú no permite enviar al teléfono | [ISO, 6,3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Todo. Canonical ya no actualiza esta versión | [ISO, 5,7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Todo | [ISO, 6,5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | Sin Dash2Dock ni Search Light, que aún no admiten GNOME 51: se queda Ubuntu Dock, abajo | [ISO, 6,6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | Todo menos la pantalla de inicio de sesión. En Archivos, el clic de la rueda también abre el archivo que tenga debajo. Comprobado a mano, no en cada cambio | [ISO, 0,8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian es la más ligera, y su imagen está en las [descargas de este repositorio](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0), sin cambios y comprobada con la firma de Debian: su imagen descarga el resto mientras se instala. En el instalador deja vacía la contraseña de root, para que tu usuario pueda usar `sudo`, elige GNOME y, antes de la línea de arriba, ejecuta `sudo apt install curl`.

Necesita el escritorio GNOME, el normal de Ubuntu. En Kubuntu, Xubuntu o Ubuntu Server se detiene sin cambiar nada.

Los menús de una aplicación salen de sus atajos de teclado. En 22.04 y 24.04, una aplicación que ya estaba abierta cambia entre claro y oscuro al cerrarla y volver a abrirla.

## Volver atrás

Antes de cambiar un ajuste los guarda todos en `~/.local/share/bonpland/backup-<fecha>`, junto con tu carpeta de GTK 4, tus permisos de Flatpak y el `user.js` y `chrome` de cada perfil de Firefox. Para recuperar la copia más antigua, la de antes de la primera instalación, cierra Firefox y ejecuta:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

También devuelve la pantalla de inicio de sesión de Ubuntu y quita Notes, pero no lo que escribiste en ella, las plantillas que sigan vacías y los puertos que abrió en el cortafuegos para el teléfono. Después cierra la sesión y vuelve a entrar. Las extensiones, los temas, los iconos y los paquetes se quedan en el disco, sin usarse.

La pantalla de inicio de sesión es una para todo el equipo, así que los demás usuarios también la ven. En Ubuntu 22.04 y 24.04 comparte el estilo con el escritorio, así que también cambian su barra superior y sus menús. Cuando Ubuntu actualiza su propio tema, esa pantalla vuelve a la normal: ejecuta la línea de actualizar para cambiarla.

### El sistema entero

Si el escritorio no arranca, o quieres que también los paquetes vuelvan a estar como antes, recupera la copia hecha antes de la primera instalación. Tus archivos de `/home` se quedan como están ahora. En una terminal, o en la consola de texto que abre <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>F3</kbd>, ejecuta:

```sh
sudo timeshift --restore
```

Elige la copia llamada «Before bonpland» y acepta las opciones que propone. Para borrar las copias y recuperar su espacio: `sudo timeshift --delete-all`.

## Créditos

El aspecto es obra de otras personas y se descarga de sus propias páginas al ejecutar el script: [tema MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme) e [iconos](https://github.com/vinceliuice/MacTahoe-icon-theme) de vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) y [Search Light](https://github.com/icedman/search-light) de icedman, [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) y [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/) de Arnis K, [Global Menu](https://github.com/Unmade760/orbit-global-menu) de Unmade, [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator) de Tudmotu, [Tiling Shell](https://github.com/domferr/tilingshell) de domferr, [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect) de Andy Holmes, [Timeshift](https://github.com/linuxmint/timeshift) de Linux Mint, la interfaz de Notes, de [NotesCTL](https://github.com/viticci/notesctl), y los autores de cada extensión. San Francisco es la fuente de Apple y tiene su propia licencia; este repositorio no la incluye. Sin relación con Apple ni Canonical.

El nombre: el lago Tahoe apareció por primera vez en un mapa como lago Bonpland, por el botánico Aimé Bonpland.

[MIT](LICENSE)
