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

## Qué hace

Parte de la configuración de [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg), de Datastream, con los valores leídos de la pantalla, y después se acerca a macOS más que el video:

| Parte | Resultado |
|---|---|
| Extensiones | User Themes, Blur my Shell, Search Light, Dash2Dock Animated, Compiz alike magic lamp effect y una pequeña propia en GNOME 46 y posteriores. Ubuntu Dock queda apagado |
| Barra superior | Menú del sistema y menús de la aplicación a la izquierda, reloj a la derecha y avisos en la esquina superior derecha. Lo hacen Kiwi, Kiwi Menu y Global Menu |
| Menús | De vidrio, justo debajo de su título, con el acento bajo el cursor y los atajos en símbolos: <kbd>⌃</kbd> Ctrl, <kbd>⌥</kbd> Alt, <kbd>⇧</kbd> Mayús, <kbd>⌘</kbd> Super |
| Ventanas | Cerrar, minimizar y maximizar a la izquierda. Se abren con un fundido rápido y se minimizan hacia su icono del dock. <kbd>Alt</kbd>+<kbd>Tab</kbd> muestra una fila de aplicaciones |
| Mission Control | Las ventanas se reparten sobre todo el fondo, no sobre una copia más pequeña |
| Volumen y brillo | En la esquina superior derecha, no sobre el dock |
| Tema | Shell `MacTahoe-Light`, aplicaciones `MacTahoe-Dark-solid`, y las versiones de GTK 4 y Firefox, con acento azul |
| Claro y oscuro | El tema y los iconos siguen el interruptor Estilo oscuro del escritorio |
| Terminal | Los colores del tema y un fondo algo transparente, en vez del morado de Ubuntu |
| Escritorio | Sin la carpeta personal, con los iconos nuevos desde la derecha. La barra espaciadora previsualiza un archivo en Archivos |
| Resto del tema | Todas sus variantes, para elegir en Retoques: clara y oscura, sólida, 9 acentos, 2 estilos de botones de ventana y el esquema Nord. También la pantalla de inicio de sesión, LibreWolf, Floorp, las aplicaciones Flatpak y Dash to Dock, si los tienes |
| Iconos y cursor | `MacTahoe-dark` y `MacTahoe` |
| Fondo | MacTahoe, que cambia entre día y noche con los estilos claro y oscuro |
| Fuente | SF Pro Display 11 en sus cuatro grosores, y SF Mono en la terminal |
| Dock | Archivos, Visor de imágenes, Videos, Calendario, Firefox, Shotwell, Terminal y Monitor del sistema, si los tienes, más Descargas y Papelera. Apps abre la cuadrícula de aplicaciones, los iconos rebotan al abrirse, un punto marca las abiertas y Calendario muestra la fecha de hoy |

El buscador, equivalente a Spotlight, se abre con <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Espacio</kbd>.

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

## Compatibilidad

Cada cambio se instala en estas versiones en un contenedor limpio, donde arranca un GNOME Shell real y se comprueban las extensiones. Los enlaces descargan directamente la imagen oficial (PC de 64 bits):

| Sistema | GNOME | Resultado | Descarga |
|---|---|---|---|
| 22.04 LTS | 42 | Sin reloj a la derecha, menú del sistema, menús de la aplicación, Mission Control ni volumen en la esquina | [ISO, 4,8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Todo menos los menús de la aplicación | [ISO, 6,3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Todo. Canonical ya no actualiza esta versión | [ISO, 5,7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Todo | [ISO, 6,5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | Sin Dash2Dock ni Search Light, que aún no admiten GNOME 51: se queda Ubuntu Dock, abajo | [ISO, 6,6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | Todo menos la pantalla de inicio de sesión. Comprobado a mano, no en cada cambio | [ISO, 0,8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian es la más ligera, y su imagen está en las [descargas de este repositorio](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0), sin cambios y comprobada con la firma de Debian: su imagen descarga el resto mientras se instala. En el instalador deja vacía la contraseña de root, para que tu usuario pueda usar `sudo`, elige GNOME y, antes de la línea de arriba, ejecuta `sudo apt install curl`.

Necesita el escritorio GNOME, el normal de Ubuntu. En Kubuntu, Xubuntu o Ubuntu Server se detiene sin cambiar nada.

Los menús de una aplicación salen de sus atajos de teclado. En 22.04 y 24.04, una aplicación que ya estaba abierta cambia entre claro y oscuro al cerrarla y volver a abrirla.

## Volver atrás

Antes de cambiar un ajuste los guarda todos en `~/.local/share/bonpland/backup-<fecha>`, junto con tu carpeta de GTK 4, tus permisos de Flatpak y el `user.js` y `chrome` de cada perfil de Firefox. Para recuperar la copia más antigua, la de antes de la primera instalación, cierra Firefox y ejecuta:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

También devuelve la pantalla de inicio de sesión de Ubuntu. Después cierra la sesión y vuelve a entrar. Las extensiones, los temas, los iconos y los paquetes se quedan en el disco, sin usarse.

La pantalla de inicio de sesión es una para todo el equipo, así que los demás usuarios también la ven. En Ubuntu 22.04 y 24.04 comparte el estilo con el escritorio, así que también cambian su barra superior y sus menús. Cuando Ubuntu actualiza su propio tema, esa pantalla vuelve a la normal: ejecuta otra vez la línea de instalación para cambiarla.

## Créditos

El aspecto es obra de otras personas y se descarga de sus propias páginas al ejecutar el script: [tema MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme) e [iconos](https://github.com/vinceliuice/MacTahoe-icon-theme) de vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) y [Search Light](https://github.com/icedman/search-light) de icedman, [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) y [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/) de Arnis K, [Global Menu](https://github.com/Unmade760/orbit-global-menu) de Unmade, y los autores de cada extensión. San Francisco es la fuente de Apple y tiene su propia licencia; este repositorio no la incluye. Sin relación con Apple ni Canonical.

El nombre: el lago Tahoe apareció por primera vez en un mapa como lago Bonpland, por el botánico Aimé Bonpland.

[MIT](LICENSE)
