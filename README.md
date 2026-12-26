<p align="center"><img src="./.github/desktop.png" alt="Ubuntu desktop after running bonpland: MacTahoe wallpaper, a clear top bar and an animated dock" width="100%"></p>

# bonpland

The macOS Tahoe look for Ubuntu, in one line.

<sub>English · [Español](README-ES.md) · [中文](README-ZH.md)</sub>

## Install

Open a terminal in your Ubuntu desktop and run:

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

It asks for your password once. When it finishes, log out and back in.

## What it does

It repeats, step by step, the setup in [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg) by Datastream, with the values read from the screen:

| Part | Result |
|---|---|
| Extensions | User Themes, Blur my Shell, Search Light, Dash2Dock Animated, Coverflow Alt-Tab, Compiz alike magic lamp effect. Ubuntu Dock is turned off |
| Theme | Shell `MacTahoe-Light-green`, applications `MacTahoe-Dark-solid-pink`, and the GTK 4 and Firefox versions |
| Icons and cursor | `MacTahoe-dark` and `MacTahoe` |
| Wallpaper | MacTahoe, which changes between day and night with the light and dark styles |
| Font | SF Pro Display 11 |
| Dock | Files, Image Viewer, Videos, Calendar, Firefox, Shotwell, Terminal and System Monitor, if you have them, plus Downloads and Trash |

Open the search, the Spotlight equivalent, with <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>Space</kbd>.

## Compatibility

Every change is installed on these versions in a clean container, where a real GNOME Shell starts and the extensions are checked. The links download the official image (64-bit PC) directly:

| Ubuntu | GNOME | Result | Download |
|---|---|---|---|
| 22.04 LTS | 42 | Everything | [ISO, 4.8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | Everything | [ISO, 6.3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | Everything. Canonical no longer updates this version | [ISO, 5.7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | Everything | [ISO, 6.5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | No Dash2Dock or Search Light, which do not support GNOME 51 yet: Ubuntu Dock stays | [ISO, 6.6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |

It needs the GNOME desktop, the standard one in Ubuntu. On Kubuntu, Xubuntu or Ubuntu Server it stops without changing anything.

## Go back

Before it changes a setting, it saves all of them in `~/.local/share/bonpland/backup-<date>`, along with your GTK 4 folder and the `user.js` and `chrome` of each Firefox profile. To restore the oldest copy, the one from before the first install, close Firefox and run:

```sh
backup=$(ls -d ~/.local/share/bonpland/backup-* | head -1)
if [ -f "$backup/dconf.ini" ]; then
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

Then log out and back in.

## Credits

The look is the work of others, downloaded from their own pages when you run the script: [MacTahoe theme](https://github.com/vinceliuice/MacTahoe-gtk-theme) and [icons](https://github.com/vinceliuice/MacTahoe-icon-theme) by vinceliuice, [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) and [Search Light](https://github.com/icedman/search-light) by icedman, and the authors of each extension. San Francisco is Apple's font and has its own licence; this repository does not include it. Not affiliated with Apple or Canonical.

The name: Lake Tahoe first appeared on a map as Lake Bonpland, after the botanist Aimé Bonpland.

[MIT](LICENSE)
