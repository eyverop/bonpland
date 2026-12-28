# Debian 13 con el escritorio Mac de Bonpland

El script [debian-gnome.py](debian-gnome.py) prepara el sistema y ejecuta el [instalador original](install.sh) de esta misma copia de Bonpland. El aspecto Golden Gate (MacTahoe, SF Pro, SF Mono, el fondo, los botones de ventana, los menús, el dock, Alt+Tab, el inicio de sesión, el bloqueo, Notes y Fotos) lo pone Bonpland. Como en Ubuntu, en amd64 también instala Google Chrome y lo deja como navegador predeterminado; para conservar el tuyo, antepón `BONPLAND_SKIP_CHROME=1` a la orden.

En *Configuración > Apariencia* puedes elegir el fondo doble MacTahoe y activar el cristal transparente o tintado para las ventanas GTK 4, el dock y los menús. El desenfoque también se ajusta ahí. Calculadora arranca en tamaño compacto si no has guardado otro tamaño.

## Después de instalar la ISO

1. Instala Debian 13 para PC de 64 bits (amd64) con GNOME y una réplica de red. Deja la contraseña de root vacía durante la instalación para que Debian configure `sudo` para tu usuario. Si ya tienes una cuenta con `sudo`, úsala.
2. Entra en GNOME 48, cierra Firefox y abre una terminal como usuario normal. Necesitas conexión a Internet. Si ya tienes la versión del repositorio con `debian-gnome.py`, entra en su carpeta y salta al paso 3. Para descargar el proyecto, ejecuta

   ```sh
   sudo apt update && sudo apt install -y git
   git clone https://github.com/eyverop/bonpland.git
   cd bonpland
   ```

3. Puedes consultar los cambios con `/usr/bin/python3 debian-gnome.py --plan`. Para instalar, ejecuta

   ```sh
   /usr/bin/python3 debian-gnome.py
   ```

4. Atiende los avisos de APT, incluidas las licencias que aparezcan. Al terminar, reinicia para cargar las extensiones y las aplicaciones Flatpak. El script no reinicia por su cuenta.

El escritorio de Bonpland ya incluye el historial del portapapeles, en Super+V. Guarda los últimos 25 textos e imágenes que copias, y solo escribe en el disco los que fijas.

Si solo quieres el aspecto Mac, sigue la [instalación habitual](README-ES.md#instalar).

## Así se ve

![Escritorio de Debian 13 con la barra, los widgets y el dock](.github/shots/debian-desktop.jpg)

### Inicio de sesión y bloqueo

El inicio de sesión muestra el fondo oscuro de Bonpland y es el mismo para todas las cuentas del equipo. **Super+L** bloquea tu sesión sobre tu propio fondo, claro u oscuro, con la fecha y la hora arriba. Pulsa una tecla y escribe la contraseña abajo, en el cuadro de GNOME. Tu contraseña no cambia. Con el contraste alto se queda la pantalla de bloqueo normal.

![Pantalla de bloqueo de Debian con la fecha y la hora arriba y la contraseña abajo](.github/shots/debian-lock.jpg)

Este script oculta las notificaciones en la pantalla de bloqueo. El tiempo antes de bloquearse sigue siendo el tuyo, salvo que uses `--sin-bloqueo`.

### Fotos

En Archivos, haz clic derecho sobre una imagen y elige **Editar** para recortarla, mejorarla, ponerle un filtro o quitar un objeto. Para quitar un objeto, rodéalo en **Reparar**: la primera vez pide permiso para descargar el modelo, que funciona en tu equipo. Con **Volver al original** recuperas la imagen aunque ya la hayas guardado. El doble clic sigue abriendo tu visor de siempre.

![Fotos en Debian con una imagen abierta](.github/shots/debian-photos.jpg)

La foto es de la NASA, de dominio público, y viene de [scikit-image](https://github.com/scikit-image/scikit-image/blob/v0.22.0/skimage/data/astronaut.png).

## Qué toma del video

En [Debian 13.5 – GNOME, de Aprendamos Linux Juntos](https://www.youtube.com/watch?v=9CRyrLXXymA), el autor instala Debian en VirtualBox, prepara el sistema, selecciona aplicaciones y personaliza el escritorio.

| Momento | En el tutorial | En Bonpland |
|---|---|---|
| [00:00](https://youtu.be/9CRyrLXXymA) | Instalación, particiones, usuario y GNOME | El script empieza en el escritorio instalado. Conserva los discos, las cuentas, el idioma y el teclado |
| [08:45](https://youtu.be/9CRyrLXXymA?t=525) | Terminal y permisos de administración | Ctrl+Alt+T abre Terminal si el atajo está libre. Se utiliza el acceso a sudo existente |
| [12:15](https://youtu.be/9CRyrLXXymA?t=735) | Arranque y repositorios | GRUB opcional. Actualiza índices de APT y completa main, contrib, non-free y non-free-firmware de Trixie, actualizaciones y seguridad |
| [17:00](https://youtu.be/9CRyrLXXymA?t=1020) | Compilación y Guest Additions | Cabeceras del kernel y herramientas de compilación. Integración de VirtualBox opcional |
| [21:50](https://youtu.be/9CRyrLXXymA?t=1310) | Herramientas, fuentes, códecs y Flatpak | exFAT, HFS+, NTFS, GDebi, Synaptic, 7-Zip, RAR, FFmpeg, GStreamer, fuentes adicionales, btop, htop, Fastfetch, Flathub y complemento para Software |
| [24:58](https://youtu.be/9CRyrLXXymA?t=1498) | Sustitución de aplicaciones | VLC y Thunderbird desde Debian, Easyflatpak para el sistema, Brave y ONLYOFFICE para el usuario desde Flathub. Bonpland ya instala el Gestor de extensiones desde Debian |
| [32:20](https://youtu.be/9CRyrLXXymA?t=1940) | Favoritos, tipografías, ventanas y preferencias | Bonpland elige el aspecto Mac. Se activa **No molestar**, se ocultan las notificaciones en la pantalla de bloqueo y se desactiva la ubicación |
| [37:50](https://youtu.be/9CRyrLXXymA?t=2270) | Extensiones y solución para Desktop Icons NG | Utilidades opcionales compatibles con el perfil de Bonpland. Se omiten Yaru, la barra transparente del tutorial y Dash to Dock. El carrusel de Coverflow para Alt+Tab ya lo pone Bonpland |
| [51:20](https://youtu.be/9CRyrLXXymA?t=3080) | Comprobación del sistema y prueba de Brave | Tras reiniciar, ejecuta `fastfetch` y abre Brave desde Aplicaciones |

El script usa `git` para las herramientas de Git y `hfsplus` como en la terminal del video. El índice amd64 de Trixie no incluye el paquete adicional `hfsutils` que figura en la descripción. Si las cabeceras exactas del kernel de la ISO ya no están disponibles, usa `linux-headers-amd64`, salvo al compilar Guest Additions.

## Opciones

Puedes combinar las opciones en la misma ejecución. Para ver primero el efecto de una combinación, añade `--plan`.

| Opción | Efecto |
|---|---|
| `--extras` | Ajusta Vitals a dos segundos y añade Extension List, AppIndicator, Removable Drive Menu y Desktop Icons NG con sus dependencias. Aparecerán indicadores y archivos en el escritorio. |
| `--limpiar` | Instala Showtime para conservar el acceso a Videos en el dock. Pide confirmación a través de APT para retirar Evolution, Música, Tour, Grabadora de sonido y Totem. **Revisa las dependencias**, ya que puede retirar el metapaquete `gnome`. No hace limpieza automática de dependencias |
| `--sin-bloqueo` | Desactiva el apagado por inactividad y el bloqueo automático. Cualquiera con acceso físico podrá usar la sesión si la dejas abierta |
| `--grub` | Reduce la espera del menú a un segundo, añade `quiet splash` sin borrar otros parámetros y pide 1920×1080 con modo automático de respaldo |
| `--virtualbox /ruta/al/CD` | Dentro de VirtualBox, monta primero el CD oficial de Guest Additions desde Dispositivos. Indica su punto de montaje, por ejemplo `--virtualbox "/media/$USER/VBox_GAs_7.2.10"`. Ejecuta el instalador de ese CD con sudo |
| `--solo-paquetes` | Omite el instalador Mac y las preferencias de GNOME. Incompatible con `--extras` y `--sin-bloqueo` |

## Recuperar ajustes

Cierra Firefox y ejecuta `bash install.sh --restore` desde el repositorio. Bonpland restaura su copia más antigua del escritorio, incluidos los ajustes de GNOME que cambiaron desde entonces. Se conservan los paquetes, los archivos de extensiones, los remotos de Flatpak y los demás cambios del sistema. La pantalla de inicio de sesión vuelve a ser la de Debian.

El tema original de esa pantalla se guarda aparte con `dpkg-divert`, así que las actualizaciones de Debian no borran el de Bonpland. Cuando se actualice GNOME, ejecuta la [línea de actualizar](README-ES.md#actualizar) para rehacerlo con los archivos nuevos.

Si activaste `--grub`, puedes retirar solo ese cambio con `sudo rm /etc/default/grub.d/99-bonpland.cfg && sudo update-grub`. El complemento de APT, cuando hizo falta, está en `/etc/apt/sources.list.d/bonpland-trixie.sources`. Si decides retirarlo, comprueba que los paquetes instalados sigan teniendo una fuente de actualizaciones y ejecuta `sudo apt update`.
