<p align="center"><img src="./.github/desktop.png" alt="Escritorio de Ubuntu después de ejecutar bonpland: fondo MacTahoe, barra superior transparente y dock animado" width="100%"></p>

# bonpland

El aspecto de macOS Tahoe en Ubuntu, con una línea.

<sub>[English](README.md) · Español · [中文](README-ZH.md)</sub>

## Instalar

Abre una terminal en tu escritorio de Ubuntu y ejecuta:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

Pide tu contraseña una vez. Al terminar, cierra la sesión y vuelve a entrar.

## Qué hace

Repite paso a paso la configuración de [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg), de Datastream, con los valores leídos de la pantalla:

| Parte | Resultado |
|---|---|
| Extensiones | User Themes, Blur my Shell, Search Light, Dash2Dock Animated, Coverflow Alt-Tab, Compiz alike magic lamp effect. Ubuntu Dock queda apagado |
| Tema | Shell `MacTahoe-Light-green`, aplicaciones `MacTahoe-Dark-solid-pink`, y las versiones de GTK 4 y Firefox |
| Iconos y cursor | `MacTahoe-dark` y `MacTahoe` |
| Fondo | MacTahoe, que cambia entre día y noche con los estilos claro y oscuro |
| Fuente | SF Pro Display 11 |
| Dock | Archivos, Visor de imágenes, Videos, Calendario, Firefox, Shotwell, Terminal y Monitor del sistema, si los tienes, más Descargas y Papelera |

El buscador, equivalente a Spotlight, se abre con <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Espacio</kbd>.

## Compatibilidad

Cada cambio se instala en estas versiones en un contenedor limpio, donde arranca un GNOME Shell real y se comprueban las extensiones. Los enlaces descargan directamente la imagen oficial (PC de 64 bits):

| Ubuntu | GNOME | Resultado | Descarga |
|---|---|---|---|
| 22.04 LTS | 42 | Todo | [ISO, 4,8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Todo | [ISO, 6,3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Todo. Canonical ya no actualiza esta versión | [ISO, 5,7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Todo | [ISO, 6,5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | Sin Dash2Dock ni Search Light, que aún no admiten GNOME 51: se queda Ubuntu Dock | [ISO, 6,6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |

Necesita el escritorio GNOME, el normal de Ubuntu. En Kubuntu, Xubuntu o Ubuntu Server se detiene sin cambiar nada.

## Volver atrás

Antes de cambiar un ajuste los guarda todos en `~/.local/share/bonpland/backup-<fecha>`, junto con tu carpeta de GTK 4 y el `user.js` y `chrome` de cada perfil de Firefox. Para recuperar la copia más antigua, la de antes de la primera instalación, cierra Firefox y ejecuta:

```sh
backup=$(ls -d ~/.local/share/bonpland/backup-* | head -1)
if [ -s "$backup/dconf.ini" ]; then
  dconf reset -f / && dconf load / < "$backup/dconf.ini"
  rm -rf ~/.config/gtk-4.0
  [ ! -d "$backup/gtk-4.0" ] || cp -a "$backup/gtk-4.0" ~/.config/
  if [ -d "$backup/firefox" ]; then
    (cd "$backup/firefox" && find . -type d -name '*default*' -prune) | while read -r profile; do
      rm -rf ~/"$profile/user.js" ~/"$profile/chrome"
    done
    cp -r "$backup/firefox/." ~/
  fi
fi
```

Después cierra la sesión y vuelve a entrar.

## Créditos

El aspecto es obra de otras personas y se descarga de sus propias páginas al ejecutar el script: [tema MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme) e [iconos](https://github.com/vinceliuice/MacTahoe-icon-theme) de vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) y [Search Light](https://github.com/icedman/search-light) de icedman, y los autores de cada extensión. San Francisco es la fuente de Apple y tiene su propia licencia; este repositorio no la incluye. Sin relación con Apple ni Canonical.

El nombre: el lago Tahoe apareció por primera vez en un mapa como lago Bonpland, por el botánico Aimé Bonpland.

[MIT](LICENSE)
