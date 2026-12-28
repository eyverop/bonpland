<p align="center">
  <img src="./.github/banner-en.png" alt="bonpland: the macOS 27 Golden Gate look for Ubuntu and Debian" width="100%">
</p>

<p align="center">
  <b>Your Ubuntu, after a single line.</b><br>
  <i>The look of macOS 27 Golden Gate for Ubuntu and Debian GNOME: desktop, Notes, Chrome and the everyday shortcuts.</i><br>
  <sub><a href="https://eyver.top/p/bonpland/">Website</a></sub>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#what-it-does">What it does</a> ·
  <a href="#update">Update</a> ·
  <a href="#compatibility">Compatibility</a> ·
  <a href="#go-back">Go back</a> ·
  <a href="#limits">Limits</a> ·
  <a href="#credits-and-licences">Credits</a>
</p>

<p align="center"><sub>English · <a href="README-ES.md">Español</a> · <a href="README-ZH.md">中文</a></sub></p>

<p align="center">
  <img src="./.github/shots/desktop.jpg" alt="The desktop of Ubuntu 26.04 after bonpland: Golden Gate wallpaper, widgets, clear top bar and dock" width="900">
</p>

## Install

Open a terminal in your desktop and run:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

<p align="center">
  <img src="./.github/shots/install.gif" alt="The install line typed in the terminal of Ubuntu, and the banner of bonpland" width="760">
</p>

It asks for your password once, shows its banner and works on its own. At the end the computer restarts after 20 seconds: save your work first, or press <kbd>Ctrl</kbd>+<kbd>C</kbd> to restart later. If something fails, it says what and does not restart.

The first time, it copies the whole system with Timeshift, which can take several minutes. If the disk has no room, it says so and goes on without the copy.

It also installs Google Chrome and makes it your default browser. To keep yours:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | BONPLAND_SKIP_CHROME=1 bash
```

On a fresh Debian 13 with GNOME, the [Debian setup guide (Spanish)](DEBIAN-ES.md) also prepares APT, codecs, Flathub and applications, and then runs this same installer.

## What it does

<p align="center">
  <img src="./.github/shots/desktop.gif" alt="The system menu, the Control Center and the change from light to dark" width="900">
</p>

| Part | What you get |
|---|---|
| Look | MacTahoe theme for the shell, GTK and Firefox, its icons and cursor, SF Pro and SF Mono, and a blue accent. Light and dark follow the Dark Style switch and blend over the whole screen |
| Wallpaper | An original Golden Gate wallpaper, light and dark |
| Top bar | System menu and the menus of the application on the left, clock and notifications on the right, glass menus |
| Control Center | Quick settings arranged like the Control Center of macOS. Each switch is one pill: its arrow opens the menu, and the rest turns it on or off |
| Dock | Animated, with Files, Notes, Chrome, Terminal, Downloads, Trash and the grid of applications |
| Widgets | Calendar, clock, battery and weather on the desktop, which turn into glass while you work in a window. The weather appears when GNOME Weather has a city. A right click removes one |
| Applications | Files, Settings, System Monitor and the other GTK 4 windows with the shapes and colours of macOS 27 and a translucent sidebar, light and dark. VLC is installed too |
| Windows | Buttons on the left, rounded corners in every application, lamp effect when minimizing, Mission Control, a carousel of windows with <kbd>Alt</kbd>+<kbd>Tab</kbd>, search with <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Space</kbd> |
| Lock screen | From GNOME 46, <kbd>Super</kbd>+<kbd>L</kbd> shows the date and time at the top, and your picture and the password at the bottom, over your wallpaper. GNOME still asks for the password: neither it nor the time before locking changes |
| Extras | Clipboard history, window layouts, a link with your phone, scrolling with the wheel button, new documents from Files |
| Also themed | Login screen, Flatpak applications, the terminal, volume in the top right corner; the space bar previews a file. Every variant of the theme is in Tweaks |

<p align="center">
  <img src="./.github/shots/settings.gif" alt="Settings changing the desktop from light to dark" width="900">
</p>

### Notes

A notes app of its own, restyled after the Notes of macOS. It opens where you left it, even after a crash, and never asks to save. Folders, tags, checklists, tables, pictures, drawing with pen, pencil, marker and eraser, search, and `.txt` files, which open in it instead of the text editor of the system. Everything stays on your computer.

<p align="center">
  <img src="./.github/shots/notes.gif" alt="Writing two notes, each one in its tab" width="900">
</p>

### Photos

Right-click a picture in Files and choose *Edit* to crop, straighten and rotate it, adjust its light and colour, add a filter, draw on it, remove objects, blur or change the background, or add a light. Removing objects, the background and the lights use AI models that run on your computer: the first time, it asks before downloading them and says how big they are. Your pictures never leave it. *Revert* brings back the original after saving.

<p align="center">
  <img src="./.github/shots/photos.gif" alt="Circling the spoon in a picture to remove it, then a filter" width="900">
</p>

### Chrome

On 64-bit PCs (amd64), bonpland installs Google Chrome from Google's signed repository, makes it the default browser and gives it Safari-like colours through the GTK theme, light and dark. It does not touch your Chrome profiles. Chrome keeps its own shapes and buttons, so it will not be a copy of Safari. On ARM it keeps your browser.

<p align="center">
  <img src="./.github/shots/chrome.gif" alt="Chrome with the start page, a new tab and the page of bonpland" width="900">
</p>

### Snipping bar

<kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> opens a glass bar: snip a rectangle, a freeform, a window or the screen, draw on it, record, pick a colour or copy the text of an image. Each snip is copied and saved at once.

<p align="center">
  <img src="./.github/shots/snip.gif" alt="Snipping a rectangle of the screen, with the drawing tools under it" width="900">
</p>

### Liquid Glass and icons

On GNOME 46 and later, open *Settings > Appearance* to turn Liquid Glass on or off for windows, the dock, menus and widgets. Choose *Clear* or *Tinted* and adjust the blur (30 by default). Under *Icons and Widgets*, choose *Tinted* to pick a colour or follow the system accent. Ubuntu 22.04 keeps its current look.

In *Appearance*, choose **MacTahoe** for the paired day and night wallpapers. The default is Golden Gate. Calendar, Calculator and other GTK 4 windows follow the glass settings while open. Files keeps the file list opaque and uses glass in the sidebar. Applications that draw their own backgrounds may stay opaque. The Calculator launcher uses a compact basic window unless you already saved a size or a custom launcher.

The installer also enables [GNOME 4x UI Improvements](https://extensions.gnome.org/extension/4158/gnome-40-ui-improvements/), [Space Bar](https://extensions.gnome.org/extension/5090/space-bar/), [Vitals](https://extensions.gnome.org/extension/1460/vitals/) and [Compiz windows effect](https://extensions.gnome.org/extension/3210/compiz-windows-effect/) on supported versions. Scroll over the workspace numbers to switch desktops.

<p align="center">
  <img src="./.github/shots/glass.gif" alt="Liquid Glass off and on in Settings, and the icons of the dock changing colour" width="900">
</p>

You can also try clear glass and blue icons from a terminal. The schema comes with the extension, so `gsettings` needs its folder.

```sh
dir=~/.local/share/gnome-shell/extensions/bonpland@eyverop/schemas
schema=org.gnome.shell.extensions.bonpland
gsettings --schemadir "$dir" set "$schema" liquid-glass true  # true, false
gsettings --schemadir "$dir" set "$schema" glass-style clear  # clear, tinted
gsettings --schemadir "$dir" set "$schema" glass-blur 30      # 0–100
gsettings --schemadir "$dir" set "$schema" icon-style tinted  # default, dark, clear, tinted
gsettings --schemadir "$dir" set "$schema" icon-tint blue     # accent, blue, teal, green, yellow, orange, red, pink, purple, slate
```

### Windows and layouts

<kbd>Super</kbd>+<kbd>Z</kbd> offers halves, thirds, quarters and more; you can also drag a window to a side or a corner. <kbd>Super</kbd>+<kbd>Tab</kbd> spreads all the windows over the wallpaper, and they minimize into their icon in the dock.

<p align="center">
  <img src="./.github/shots/windows.gif" alt="Mission Control: all the windows spread over the wallpaper" width="900">
</p>

<p align="center">
  <img src="./.github/shots/minimize.gif" alt="A window folding into its icon in the dock, and coming back" width="900">
</p>

<details>
<summary><b>Shortcuts</b></summary>

The ones of Windows 11. A key you already use for a shortcut of your own stays yours.

| Keys | Action |
|---|---|
| <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> | Snip, record, copy text or pick a colour |
| <kbd>Super</kbd>+<kbd>V</kbd> · <kbd>Super</kbd>+<kbd>Z</kbd> | Clipboard history · window layouts |
| <kbd>Super</kbd>+<kbd>arrows</kbd> | Move the window to a side, maximize it or put it back |
| <kbd>Super</kbd>+<kbd>Tab</kbd> · <kbd>Alt</kbd>+<kbd>Tab</kbd> | All the windows · carousel of windows |
| <kbd>Super</kbd>+<kbd>L</kbd> | Lock the screen |
| <kbd>Super</kbd>+<kbd>D</kbd> or <kbd>Super</kbd>+<kbd>M</kbd> | Show the desktop |
| <kbd>Super</kbd>+<kbd>E</kbd> · <kbd>Super</kbd>+<kbd>I</kbd> · <kbd>Super</kbd>+<kbd>U</kbd> | Files · Settings · Accessibility |
| <kbd>Super</kbd>+<kbd>R</kbd> · <kbd>Super</kbd>+<kbd>S</kbd> | Run a command · search |
| <kbd>Super</kbd>+<kbd>N</kbd> · <kbd>Super</kbd>+<kbd>A</kbd> | Notifications · quick settings |
| <kbd>Super</kbd>+<kbd>X</kbd> · <kbd>Super</kbd>+<kbd>.</kbd> | System menu · emoji, which are copied |
| <kbd>Super</kbd>+<kbd>1</kbd> to <kbd>9</kbd> | Application of the dock. With <kbd>Shift</kbd>, a new window of it |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>D</kbd> · <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>F4</kbd> | New desktop · close it |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>←</kbd> and <kbd>→</kbd> | Change desktop |
| <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Esc</kbd> · <kbd>Alt</kbd>+<kbd>F4</kbd> | System Monitor · close the window |
| <kbd>Super</kbd>+<kbd>Print</kbd> | The whole screen in a file |

On 22.04, <kbd>Super</kbd>+<kbd>A</kbd>, <kbd>Super</kbd>+<kbd>X</kbd>, <kbd>Shift</kbd> with a number and <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>F4</kbd> do not have these actions.

</details>

### Your phone

1. Install KDE Connect on the phone, connect it to the same network as the computer and open it.
2. Choose this computer and tap *Request pairing*.
3. Accept on the computer, after checking that both show the same key.

Everything you copy is shared, passwords included. To avoid it, turn the clipboard off in *Mobile Settings*, in the quick settings of the top bar. If you had KDE Connect on the computer, it stays and this is not installed.

<details>
<summary><b>Theme options</b></summary>

Some options of the [MacTahoe theme](https://github.com/vinceliuice/MacTahoe-gtk-theme) exclude each other, so the video decides. To choose another, add it after `-s --`:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --shell -i ubuntu -h bigger
```

| Option | Result |
|---|---|
| `--shell -i apple` | Icon in the Activities button: `apple`, `ubuntu`, `tux`, `gnome`, `debian`... |
| `--shell -h bigger` | Height of the top bar: `smaller` or `bigger` |
| `--shell -sf` | Smaller text in the top bar and menus |
| `--shell -ns` | Menus without shadow |
| `--round` | Maximized windows keep their round corners |
| `--darker` | Darker dark variants |
| `-f` | Fixed accent colour |
| `-HD` | Sizes for high definition screens |

</details>

## Update

This line brings the latest theme, icons and extensions, and what is new in bonpland:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --update
```

It keeps what you changed: settings, colours, the dock, shortcuts, templates and extensions you turned off or removed, your theme options and your Firefox preferences. It does not reinstall a Chrome you removed or change your default browser. If you installed bonpland before it brought Chrome, the update does not add it: run the install line, which sets everything as on the first day.

## Compatibility

Every change is installed on these versions in a clean container, where a real GNOME Shell starts and the extensions are checked. The login and lock screens and the desktop of Debian run in [virtual machines](.github/workflows/iso-vm.yml). The links download the official image (64-bit PC) directly:

| System | GNOME | Result | Download |
|---|---|---|---|
| 22.04 LTS | 42 | No desktop widgets, rounded corners in every application, clock on the right, system menu, application menus, Mission Control, volume in the corner or lock screen of its own. The snipping bar is the one of GNOME, the clipboard only keeps text, which you paste with <kbd>Ctrl</kbd>+<kbd>V</kbd>, and the wheel scrolls only in browsers | [ISO, 4.8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Everything but the application menus and, in Files, *Send to phone* | [ISO, 6.3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Everything. Canonical no longer updates this version | [ISO, 5.7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Everything | [ISO, 6.5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | No Dash2Dock or Search Light, which do not support GNOME 51 yet: Ubuntu Dock stays, at the bottom | [ISO, 6.6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | Everything | [ISO, 0.8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian is the lightest one, and its image is in the [releases of this repository](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0), unchanged and checked against the signature of Debian: its image downloads the rest while it installs. Leave the root password empty in the installer, so that your user can use `sudo`, choose GNOME, and before the line above run `sudo apt install curl`.

It needs the GNOME desktop, the standard one in Ubuntu. On Kubuntu, Xubuntu or Ubuntu Server it stops without changing anything.

The menus of an application come from its keyboard shortcuts, and on Ubuntu 22.04 and 24.04 and on Debian 13 an application that is already open changes between light and dark when you close it and open it again.

## Go back

Before it changes a setting, it saves all of them in `~/.local/share/bonpland/backup-<date>`, along with your GTK 4 folder, your Flatpak permissions and the `user.js` and `chrome` of each Firefox profile. To restore the oldest copy, the one from before the first install, close Firefox and run:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

Your previous default browser and text editor come back; Chrome with its data and VLC stay installed.

It also puts back the login screen of Ubuntu or Debian and removes Notes, but not what you wrote in it, the templates that are still empty and the ports that it opened in the firewall for the phone. Then log out and back in. The extensions, themes, icons and packages stay on the disk, unused.

The login screen is one for the whole computer, so the other users see it too. On Ubuntu 22.04 and 24.04 it shares its style with the desktop, so their top bar and menus change as well. When Ubuntu updates its own theme, that screen goes back to normal: run the update line to theme it.

On Debian 13 it stays themed after an update. When GNOME itself is updated, run the update line to rebuild that screen with its new files.

### The whole system

If the desktop does not start, or you want the packages back as they were too, go back to the copy made before the first install. Your files in `/home` stay as they are now. In a terminal, or in the text console that <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>F3</kbd> opens, run:

```sh
sudo timeshift --restore
```

Choose the copy called "Before bonpland" and accept the options it proposes. To delete the copies and free their space: `sudo timeshift --delete-all`.

## Limits

- It is a likeness, not macOS. Menus, windows and applications are still those of GNOME.
- Google Chrome needs amd64. Every change is also tested with it on the five versions of Ubuntu and on Debian 13.
- The pictures come from the automatic tests. Physical hardware has not been tested.

## Credits and licences

The look is the work of others, downloaded from their own pages when you run the script: [MacTahoe theme](https://github.com/vinceliuice/MacTahoe-gtk-theme) and [icons](https://github.com/vinceliuice/MacTahoe-icon-theme) by vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) and [Search Light](https://github.com/icedman/search-light) by icedman, [Coverflow Alt-Tab](https://github.com/dsheeler/CoverflowAltTab) by dsheeler, [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) and [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/) by Arnis K, [Global Menu](https://github.com/Unmade760/orbit-global-menu) by Unmade, [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator) by Tudmotu, [Tiling Shell](https://github.com/domferr/tilingshell) by domferr, [Rounded Window Corners Reborn](https://github.com/flexagoon/rounded-window-corners) by flexagoon, [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect) by Andy Holmes, [Timeshift](https://github.com/linuxmint/timeshift) by Linux Mint, the interface of Notes, from [NotesCTL](https://github.com/viticci/notesctl), and the authors of each extension. San Francisco is Apple's font and has its own licence; this repository does not include it. Not affiliated with Apple or Canonical.

Google Chrome is Google's software, under its own terms.

The name: Lake Tahoe first appeared on a map as Lake Bonpland, after the botanist Aimé Bonpland.

[MIT](LICENSE)
