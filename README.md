<p align="center"><img src="./.github/desktop.png" alt="Ubuntu desktop after running bonpland: MacTahoe wallpaper, a clear top bar and an animated dock" width="100%"></p>

# bonpland

The macOS Tahoe look for Ubuntu, in one line.

<sub>English · [Español](README-ES.md) · [中文](README-ZH.md)</sub>

## Install

Open a terminal in your Ubuntu desktop and run:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

It asks for your password once. When everything is installed, the computer restarts after 20 seconds: save your work first, or press <kbd>Ctrl</kbd>+<kbd>C</kbd> to restart later. If something fails, it tells you and does not restart.

The first time, it starts by copying the whole system with Timeshift, which can take several minutes. If the disk has no room for the copy, it says so and goes on without it.

On a fresh Debian 13 GNOME desktop, the optional [Debian setup guide (Spanish)](DEBIAN-ES.md) covers APT, codecs, Flathub and applications. It runs the same Bonpland installer for the Mac desktop.

## What it does

It starts from the setup in [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg) by Datastream, with the values read from the screen, and then goes closer to macOS than the video does:

| Part | Result |
|---|---|
| Extensions | User Themes, Blur my Shell, Search Light, Dash2Dock Animated, Compiz alike magic lamp effect, Clipboard Indicator, Tiling Shell, GSConnect, and a small one of its own on GNOME 46 and later. Ubuntu Dock is turned off |
| Top bar | System menu and menus of the application on the left, clock on the right, notifications in the top right corner. Made by Kiwi, Kiwi Menu and Global Menu |
| Menus | Glass, right under their title, with the accent under the pointer and shortcuts as symbols: <kbd>⌃</kbd> Ctrl, <kbd>⌥</kbd> Alt, <kbd>⇧</kbd> Shift, <kbd>⌘</kbd> Super |
| Windows | Close, minimize and maximize on the left. They open with a quick fade and minimize into their icon in the dock. <kbd>Alt</kbd>+<kbd>Tab</kbd> shows a row of applications |
| Mission Control | The windows spread over the whole wallpaper, not over a smaller copy of it |
| Volume and brightness | In the top right corner, not over the dock |
| Theme | Shell `MacTahoe-Light`, applications `MacTahoe-Dark-solid`, and the GTK 4 and Firefox versions, with a blue accent |
| Light and dark | Theme and icons follow the Dark Style switch of the desktop |
| Snipping bar | <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> opens a glass bar: snip a rectangle, a freeform, a window or the screen, draw on it, record, pick a colour, or copy the text of an image. Snips are copied and saved at once |
| Notes | Opens where you left it: same tabs, same text, even after a crash, and it never asks to save. It has folders, tags, checklists, tables, pictures and search, and edits `.txt` files. Everything stays on your computer |
| Clipboard | <kbd>Super</kbd>+<kbd>V</kbd> shows the last 25 texts and pictures you copied, next to the pointer. Choose one to paste it, and pin the ones you need. Only what you pin is written to the disk, as plain text, and what a password manager marks as secret is not kept |
| Window layouts | <kbd>Super</kbd>+<kbd>Z</kbd> opens the menu of the window with halves, thirds, quarters and more. You can also drag a window to a side, a corner or the top |
| Phone | Files, notifications and the clipboard are shared with your phone, see [below](#your-phone) |
| Wheel | Click the wheel and move the mouse to scroll, as in Windows, in every window. Click again or press <kbd>Escape</kbd> to stop. Browsers use their own |
| New document | Right click in Files: text, Word and Excel |
| Terminal | The colours of the theme and a slightly clear background, instead of Ubuntu's purple |
| Desktop | Without the Home folder, new icons from the right. The space bar previews a file in Files |
| Rest of the theme | All its variants, to choose in Tweaks: light and dark, solid, 9 accents, 2 styles of window buttons and the Nord scheme. The login screen, LibreWolf, Floorp, Flatpak applications and Dash to Dock are themed too, if you have them |
| Icons and cursor | `MacTahoe-dark` and `MacTahoe` |
| Wallpaper | MacTahoe, which changes between day and night with the light and dark styles |
| Font | SF Pro Display 11 in its four weights, SF Mono in the terminal |
| Dock | Files, Image Viewer, Videos, Calendar, Firefox, Shotwell, Terminal and System Monitor, if you have them, plus Downloads and Trash. Apps opens the grid of applications, the icons bounce when they open, a dot marks the open ones and Calendar shows today's date |

Open the search, the Spotlight equivalent, with <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Space</kbd>.

### Shortcuts

The ones of Windows 11. If you already use one of these keys for a shortcut of your own, yours stays.

| Keys | Action |
|---|---|
| <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> | Snip, record, copy text or pick a colour |
| <kbd>Super</kbd>+<kbd>V</kbd> · <kbd>Super</kbd>+<kbd>Z</kbd> | Clipboard history · window layouts |
| <kbd>Super</kbd>+<kbd>arrows</kbd> | Move the window to a side, maximize it or put it back |
| <kbd>Super</kbd>+<kbd>Tab</kbd> · <kbd>Alt</kbd>+<kbd>Tab</kbd> | All the windows · applications |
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

### Your phone

1. Install KDE Connect on the phone, connect it to the same network as the computer and open it.
2. Choose this computer and tap *Request pairing*.
3. Accept on the computer, after checking that both show the same key.

Everything you copy is shared, passwords included. To avoid it, turn the clipboard off in *Mobile Settings*, in the quick settings of the top bar. If you had KDE Connect on the computer, it stays and this is not installed.

### Other options of the theme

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

## Update

This line brings the latest theme, icons and extensions, and what is new in bonpland:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --update
```

It keeps what you changed: settings, colours, the dock, the extensions, shortcuts and templates you turned off or removed, and your Firefox preferences. The options of the theme that you chose are used again. The install line does the opposite: it sets everything as on the first day.

## Compatibility

Every change is installed on these versions in a clean container, where a real GNOME Shell starts and the extensions are checked. The links download the official image (64-bit PC) directly:

| System | GNOME | Result | Download |
|---|---|---|---|
| 22.04 LTS | 42 | No clock on the right, system menu, application menus, Mission Control or volume in the corner. The snipping bar is the one of GNOME, the clipboard only keeps text, which you paste with <kbd>Ctrl</kbd>+<kbd>V</kbd>, and the wheel scrolls only in browsers | [ISO, 4.8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Everything but the application menus. In Files, a click of the wheel also opens the file under it, and *Send to phone* is not in the menu | [ISO, 6.3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Everything. Canonical no longer updates this version | [ISO, 5.7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Everything | [ISO, 6.5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | No Dash2Dock or Search Light, which do not support GNOME 51 yet: Ubuntu Dock stays, at the bottom | [ISO, 6.6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | Everything but the login screen. In Files, a click of the wheel also opens the file under it. Checked by hand, not on every change | [ISO, 0.8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian is the lightest one, and its image is in the [releases of this repository](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0), unchanged and checked against the signature of Debian: its image downloads the rest while it installs. Leave the root password empty in the installer, so that your user can use `sudo`, choose GNOME, and before the line above run `sudo apt install curl`.

It needs the GNOME desktop, the standard one in Ubuntu. On Kubuntu, Xubuntu or Ubuntu Server it stops without changing anything.

The menus of an application come from its keyboard shortcuts, and on 22.04 and 24.04 an application that is already open changes between light and dark when you close it and open it again.

## Go back

Before it changes a setting, it saves all of them in `~/.local/share/bonpland/backup-<date>`, along with your GTK 4 folder, your Flatpak permissions and the `user.js` and `chrome` of each Firefox profile. To restore the oldest copy, the one from before the first install, close Firefox and run:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

It also puts back Ubuntu's login screen and removes Notes, but not what you wrote in it, the templates that are still empty and the ports that it opened in the firewall for the phone. Then log out and back in. The extensions, themes, icons and packages stay on the disk, unused.

The login screen is one for the whole computer, so the other users see it too. On Ubuntu 22.04 and 24.04 it shares its style with the desktop, so their top bar and menus change as well. When Ubuntu updates its own theme, that screen goes back to normal: run the update line to theme it.

### The whole system

If the desktop does not start, or you want the packages back as they were too, go back to the copy made before the first install. Your files in `/home` stay as they are now. In a terminal, or in the text console that <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>F3</kbd> opens, run:

```sh
sudo timeshift --restore
```

Choose the copy called "Before bonpland" and accept the options it proposes. To delete the copies and free their space: `sudo timeshift --delete-all`.

## Credits

The look is the work of others, downloaded from their own pages when you run the script: [MacTahoe theme](https://github.com/vinceliuice/MacTahoe-gtk-theme) and [icons](https://github.com/vinceliuice/MacTahoe-icon-theme) by vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) and [Search Light](https://github.com/icedman/search-light) by icedman, [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) and [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/) by Arnis K, [Global Menu](https://github.com/Unmade760/orbit-global-menu) by Unmade, [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator) by Tudmotu, [Tiling Shell](https://github.com/domferr/tilingshell) by domferr, [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect) by Andy Holmes, [Timeshift](https://github.com/linuxmint/timeshift) by Linux Mint, the interface of Notes, from [NotesCTL](https://github.com/viticci/notesctl), and the authors of each extension. San Francisco is Apple's font and has its own licence; this repository does not include it. Not affiliated with Apple or Canonical.

The name: Lake Tahoe first appeared on a map as Lake Bonpland, after the botanist Aimé Bonpland.

[MIT](LICENSE)
