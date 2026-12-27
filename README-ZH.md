<p align="center"><img src="./.github/desktop.png" alt="运行 bonpland 之后的 Ubuntu 桌面：MacTahoe 壁纸、透明顶栏和动画程序坞" width="100%"></p>

# bonpland

一行命令，让 Ubuntu 拥有 macOS Tahoe 的外观。

<sub>[English](README.md) · [Español](README-ES.md) · 中文</sub>

## 安装

在 Ubuntu 桌面中打开终端并运行：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

只需输入一次密码。全部安装完成后，电脑会在 20 秒后重启：请先保存工作，或按 <kbd>Ctrl</kbd>+<kbd>C</kbd> 稍后再重启。如果出现错误，脚本会提示并且不会重启。

首次运行时，脚本会先用 Timeshift 备份整个系统，可能需要几分钟。如果磁盘空间不足，它会提示并在没有备份的情况下继续。

刚装好 Debian 13 和 GNOME？可选的 [Debian 安装后配置指南（西班牙语）](DEBIAN-ES.md) 介绍了如何配置 APT、编解码器、Flathub 和应用程序。脚本会调用原有的 Bonpland 安装程序来设置 Mac 风格的桌面。

## 功能

以 Datastream 的视频 [I Turned my Linux into MacOS](https://www.youtube.com/watch?v=ANgz45AOsDg) 中的设置为基础，数值均读自画面，并在此之上更接近 macOS：

| 部分 | 结果 |
|---|---|
| 扩展 | User Themes、Blur my Shell、Search Light、Dash2Dock Animated、Compiz alike magic lamp effect、Clipboard Indicator、Tiling Shell、GSConnect，以及 GNOME 46 及更高版本上的一个自带小扩展，并关闭 Ubuntu Dock |
| 顶栏 | 左侧是系统菜单和应用菜单，右侧是时钟，通知显示在右上角。由 Kiwi、Kiwi Menu 和 Global Menu 实现 |
| 菜单 | 玻璃质感，紧贴标题下方，指针所在项使用强调色，快捷键以符号显示：<kbd>⌃</kbd> Ctrl、<kbd>⌥</kbd> Alt、<kbd>⇧</kbd> Shift、<kbd>⌘</kbd> Super |
| 窗口 | 关闭、最小化和最大化按钮位于左侧，窗口以快速淡入方式打开，并最小化到程序坞中的对应图标。<kbd>Alt</kbd>+<kbd>Tab</kbd> 显示一排应用图标 |
| 调度中心 | 窗口在整张壁纸上展开，而不是在缩小的壁纸上 |
| 音量与亮度 | 显示在右上角，不遮挡程序坞 |
| 主题 | Shell 使用 `MacTahoe-Light`，应用使用 `MacTahoe-Dark-solid`，并包含 GTK 4 和 Firefox 版本，强调色为蓝色 |
| 浅色与深色 | 主题和图标随桌面的“深色样式”开关切换 |
| 截图工具栏 | <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> 打开玻璃质感的工具栏：截取矩形、任意形状、窗口或整个屏幕，在截图上绘画，录屏，取色，或复制图片中的文字。截图会立即复制并保存 |
| Notes | 打开时回到上次的状态：相同的标签页和文字，即使意外关闭也不会丢失，也从不询问是否保存。支持文件夹、标签、清单、表格、图片和搜索，并可编辑 `.txt` 文件。所有内容都保存在你的电脑上 |
| 剪贴板 | <kbd>Super</kbd>+<kbd>V</kbd> 在指针旁显示最近复制的 25 条文字和图片。选择一条即可粘贴，常用的可以固定。只有固定的内容会以明文写入磁盘，密码管理器标记为机密的内容不会保存 |
| 窗口布局 | <kbd>Super</kbd>+<kbd>Z</kbd> 打开窗口菜单，可选择二分、三分、四分等布局。也可以把窗口拖到两侧、角落或顶部 |
| 手机 | 与手机共享文件、通知和剪贴板，见[下文](#你的手机) |
| 滚轮 | 与 Windows 一样，按下滚轮并移动鼠标即可在任何窗口中滚动。再按一次或按 <kbd>Escape</kbd> 停止。浏览器使用自带的功能 |
| 新建文档 | 在“文件”中点击右键：文本、Word 和 Excel |
| 终端 | 使用主题颜色和略微透明的背景，取代 Ubuntu 的紫色 |
| 桌面 | 不显示主文件夹，新图标从右侧排列。在“文件”中按空格键可预览文件 |
| 主题的其余部分 | 全部变体，可在“优化”中选择：浅色与深色、不透明、9 种强调色、2 种窗口按钮样式以及 Nord 配色。如已安装，登录界面、LibreWolf、Floorp、Flatpak 应用和 Dash to Dock 也会应用主题 |
| 图标与光标 | `MacTahoe-dark` 和 `MacTahoe` |
| 壁纸 | MacTahoe，随浅色与深色样式在白天和夜晚之间切换 |
| 字体 | SF Pro Display 11（四种字重），终端使用 SF Mono |
| 程序坞 | 文件、图像查看器、视频、日历、Firefox、Shotwell、终端和系统监视器（仅限已安装的应用），以及下载和回收站。“应用”图标打开应用网格，应用启动时图标会弹跳，已打开的应用下方有圆点，日历图标显示当天日期 |

按 <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>空格</kbd> 打开类似 Spotlight 的搜索。

### 快捷键

与 Windows 11 相同。如果你已将其中某个按键用于自己的快捷键，则保留你的设置。

| 按键 | 操作 |
|---|---|
| <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> | 截图、录屏、复制文字或取色 |
| <kbd>Super</kbd>+<kbd>V</kbd> · <kbd>Super</kbd>+<kbd>Z</kbd> | 剪贴板历史 · 窗口布局 |
| <kbd>Super</kbd>+<kbd>方向键</kbd> | 将窗口移到一侧、最大化或还原 |
| <kbd>Super</kbd>+<kbd>Tab</kbd> · <kbd>Alt</kbd>+<kbd>Tab</kbd> | 所有窗口 · 应用 |
| <kbd>Super</kbd>+<kbd>D</kbd> 或 <kbd>Super</kbd>+<kbd>M</kbd> | 显示桌面 |
| <kbd>Super</kbd>+<kbd>E</kbd> · <kbd>Super</kbd>+<kbd>I</kbd> · <kbd>Super</kbd>+<kbd>U</kbd> | 文件 · 设置 · 辅助功能 |
| <kbd>Super</kbd>+<kbd>R</kbd> · <kbd>Super</kbd>+<kbd>S</kbd> | 运行命令 · 搜索 |
| <kbd>Super</kbd>+<kbd>N</kbd> · <kbd>Super</kbd>+<kbd>A</kbd> | 通知 · 快速设置 |
| <kbd>Super</kbd>+<kbd>X</kbd> · <kbd>Super</kbd>+<kbd>.</kbd> | 系统菜单 · 表情符号（复制到剪贴板） |
| <kbd>Super</kbd>+<kbd>1</kbd> 至 <kbd>9</kbd> | 程序坞中的应用。加 <kbd>Shift</kbd> 打开新窗口 |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>D</kbd> · <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>F4</kbd> | 新建桌面 · 关闭桌面 |
| <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>←</kbd> 和 <kbd>→</kbd> | 切换桌面 |
| <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Esc</kbd> · <kbd>Alt</kbd>+<kbd>F4</kbd> | 系统监视器 · 关闭窗口 |
| <kbd>Super</kbd>+<kbd>Print</kbd> | 将整个屏幕保存为文件 |

在 22.04 上，<kbd>Super</kbd>+<kbd>A</kbd>、<kbd>Super</kbd>+<kbd>X</kbd>、<kbd>Shift</kbd> 加数字以及 <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>F4</kbd> 没有上述功能。

### 你的手机

1. 在手机上安装 KDE Connect，连接到与电脑相同的网络并打开它。
2. 选择这台电脑并请求配对。
3. 确认两边显示的密钥相同后，在电脑上接受。

你复制的所有内容都会共享，包括密码。如不需要，请在顶栏快速设置中的 GSConnect 设置里关闭剪贴板。如果电脑上已安装 KDE Connect，则会保留它，不安装此功能。

### 主题的其他选项

[MacTahoe 主题](https://github.com/vinceliuice/MacTahoe-gtk-theme)的部分选项互相排斥，默认以视频为准。要选择其他选项，请加在 `-s --` 之后：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --shell -i ubuntu -h bigger
```

| 选项 | 结果 |
|---|---|
| `--shell -i apple` | “活动”按钮的图标：`apple`、`ubuntu`、`tux`、`gnome`、`debian` 等 |
| `--shell -h bigger` | 顶栏高度：`smaller` 或 `bigger` |
| `--shell -sf` | 顶栏和菜单使用更小的文字 |
| `--shell -ns` | 菜单不带阴影 |
| `--round` | 最大化的窗口保留圆角 |
| `--darker` | 更深的深色变体 |
| `-f` | 固定的强调色 |
| `-HD` | 适合高清屏幕的尺寸 |

## 更新

以下命令会获取最新的主题、图标和扩展，以及 bonpland 的新功能：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --update
```

它会保留你的更改：设置、颜色、程序坞、你关闭或移除的扩展、快捷键和模板，以及 Firefox 首选项，并沿用你选择的主题选项。安装命令则相反：它会把一切恢复到初次安装时的状态。

## 兼容性

每次更改都会在以下版本的干净容器中安装，启动真实的 GNOME Shell 并检查扩展。点击链接即可直接下载官方镜像（64 位 PC）：

| 系统 | GNOME | 结果 | 下载 |
|---|---|---|---|
| 22.04 LTS | 42 | 没有右侧时钟、系统菜单、应用菜单、调度中心效果和右上角音量。截图工具栏使用 GNOME 自带的，剪贴板只保存文字并需按 <kbd>Ctrl</kbd>+<kbd>V</kbd> 粘贴，滚轮滚动仅限浏览器 | [ISO，4.8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | 除应用菜单外的全部功能。在“文件”中，按下滚轮也会打开指针下的文件，菜单中也没有发送到手机的选项 | [ISO，6.3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | 全部功能。Canonical 已停止更新此版本 | [ISO，5.7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | 全部功能 | [ISO，6.5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | 没有 Dash2Dock 和 Search Light（尚不支持 GNOME 51），保留 Ubuntu Dock，位于底部 | [ISO，6.6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | 除登录界面外的全部功能。在“文件”中，按下滚轮也会打开指针下的文件。手动检查，并非每次更改都测试 | [ISO，0.8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian 最轻巧，其镜像可在[本仓库的发布页](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0)下载，未经修改，并已用 Debian 的签名验证：镜像在安装过程中下载其余部分。安装时请将 root 密码留空，这样你的用户才能使用 `sudo`，选择 GNOME，并在运行上面的命令之前执行 `sudo apt install curl`。

需要 GNOME 桌面，即 Ubuntu 的标准桌面。在 Kubuntu、Xubuntu 或 Ubuntu Server 上，脚本会直接停止，不做任何更改。

应用菜单由应用的键盘快捷键生成。在 22.04 和 24.04 上，已打开的应用需要关闭后重新打开才会在浅色与深色之间切换。

## 还原

更改设置之前，脚本会把全部设置保存到 `~/.local/share/bonpland/backup-<日期>`，同时保存 GTK 4 文件夹、Flatpak 权限以及每个 Firefox 配置的 `user.js` 和 `chrome`。要还原最早的备份（首次安装之前的设置），请关闭 Firefox 并运行：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

它也会恢复 Ubuntu 的登录界面，并移除 Notes（但保留你写下的内容）、仍为空白的模板，以及为手机在防火墙中打开的端口。然后注销并重新登录。扩展、主题、图标和软件包仍留在磁盘上，但不再使用。

登录界面由整台电脑共用，因此其他用户也会看到。在 Ubuntu 22.04 和 24.04 上，它与桌面共用样式，因此其他用户的顶栏和菜单也会改变。Ubuntu 更新自带主题后，登录界面会恢复原样：运行更新命令即可重新应用。

### 整个系统

如果桌面无法启动，或者你希望软件包也恢复原状，可以还原首次安装之前的备份。`/home` 中的文件会保持现状。在终端中，或按 <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>F3</kbd> 打开文本控制台，运行：

```sh
sudo timeshift --restore
```

选择名为“Before bonpland”的备份，并接受默认选项。要删除备份并释放空间：`sudo timeshift --delete-all`。

## 致谢

外观由其他作者完成，脚本运行时从他们各自的页面下载：vinceliuice 的 [MacTahoe 主题](https://github.com/vinceliuice/MacTahoe-gtk-theme)和[图标](https://github.com/vinceliuice/MacTahoe-icon-theme)，icedman 的 [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) 和 [Search Light](https://github.com/icedman/search-light)，Arnis K 的 [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) 和 [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/)，Unmade 的 [Global Menu](https://github.com/Unmade760/orbit-global-menu)，Tudmotu 的 [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator)，domferr 的 [Tiling Shell](https://github.com/domferr/tilingshell)，Andy Holmes 的 [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect)，Linux Mint 的 [Timeshift](https://github.com/linuxmint/timeshift)，Notes 的界面来自 [NotesCTL](https://github.com/viticci/notesctl)，以及各扩展的作者。San Francisco 是 Apple 的字体，有其自身的许可；本仓库不包含该字体。本项目与 Apple 和 Canonical 无关。

名称由来：太浩湖最早在地图上标为 Bonpland 湖，以植物学家 Aimé Bonpland 命名。

[MIT](LICENSE)
