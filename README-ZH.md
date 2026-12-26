<p align="center"><img src="./.github/desktop.png" alt="运行 bonpland 之后的 Ubuntu 桌面：MacTahoe 壁纸、透明顶栏和动画程序坞" width="100%"></p>

# bonpland

一行命令，让 Ubuntu 拥有 macOS Tahoe 的外观。

<sub>[English](README.md) · [Español](README-ES.md) · 中文</sub>

## 安装

在 Ubuntu 桌面中打开终端并运行：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

只需输入一次密码。完成后请注销并重新登录。

## 功能

按照 Datastream 的视频 [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg) 逐步还原设置，数值均读自画面：

| 部分 | 结果 |
|---|---|
| 扩展 | User Themes、Blur my Shell、Search Light、Dash2Dock Animated、Coverflow Alt-Tab、Compiz alike magic lamp effect，并关闭 Ubuntu Dock |
| 主题 | Shell 使用 `MacTahoe-Light-green`，应用使用 `MacTahoe-Dark-solid-pink`，并包含 GTK 4 和 Firefox 版本 |
| 图标与光标 | `MacTahoe-dark` 和 `MacTahoe` |
| 壁纸 | MacTahoe，随浅色与深色样式在白天和夜晚之间切换 |
| 字体 | SF Pro Display 11 |
| 程序坞 | 文件、图像查看器、视频、日历、Firefox、Shotwell、终端和系统监视器（仅限已安装的应用），以及下载和回收站 |

按 <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>空格</kbd> 打开类似 Spotlight 的搜索。

## 兼容性

每次更改都会在以下版本的干净容器中安装，启动真实的 GNOME Shell 并检查扩展。点击链接即可直接下载官方镜像（64 位 PC）：

| Ubuntu | GNOME | 结果 | 下载 |
|---|---|---|---|
| 22.04 LTS | 42 | 全部功能 | [ISO，4.8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | 全部功能 | [ISO，6.3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | 全部功能。Canonical 已停止更新此版本 | [ISO，5.7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | 全部功能 | [ISO，6.5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | 没有 Dash2Dock 和 Search Light（尚不支持 GNOME 51），保留 Ubuntu Dock | [ISO，6.6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |

需要 GNOME 桌面，即 Ubuntu 的标准桌面。在 Kubuntu、Xubuntu 或 Ubuntu Server 上，脚本会直接停止，不做任何更改。

## 还原

更改设置之前，脚本会把全部设置保存到 `~/.local/share/bonpland/backup-<日期>`，同时保存 GTK 4 文件夹以及每个 Firefox 配置的 `user.js` 和 `chrome`。要还原最早的备份（首次安装之前的设置），请关闭 Firefox 并运行：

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

然后注销并重新登录。

## 致谢

外观由其他作者完成，脚本运行时从他们各自的页面下载：vinceliuice 的 [MacTahoe 主题](https://github.com/vinceliuice/MacTahoe-gtk-theme)和[图标](https://github.com/vinceliuice/MacTahoe-icon-theme)，icedman 的 [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) 和 [Search Light](https://github.com/icedman/search-light)，以及各扩展的作者。San Francisco 是 Apple 的字体，有其自身的许可；本仓库不包含该字体。本项目与 Apple 和 Canonical 无关。

名称由来：太浩湖最早在地图上标为 Bonpland 湖，以植物学家 Aimé Bonpland 命名。

[MIT](LICENSE)
