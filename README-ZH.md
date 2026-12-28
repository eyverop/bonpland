<p align="center">
  <img src="./.github/banner-zh.png" alt="bonpland：让 Ubuntu 和 Debian 拥有 macOS 27 Golden Gate 外观" width="100%">
</p>

<p align="center">
  <b>一行命令，换一个 Ubuntu。</b><br>
  <i>为 Ubuntu 和 Debian GNOME 带来 macOS 27 Golden Gate 外观：桌面、Notes、Chrome 和日常快捷键。</i><br>
  <sub><a href="https://eyver.top/p/bonpland/">网站</a></sub>
</p>

<p align="center">
  <a href="#安装">安装</a> ·
  <a href="#功能">功能</a> ·
  <a href="#更新">更新</a> ·
  <a href="#兼容性">兼容性</a> ·
  <a href="#还原">还原</a> ·
  <a href="#局限">局限</a> ·
  <a href="#致谢与许可">致谢</a>
</p>

<p align="center"><sub><a href="README.md">English</a> · <a href="README-ES.md">Español</a> · 中文</sub></p>

<p align="center">
  <img src="./.github/shots/desktop.jpg" alt="运行 bonpland 之后的 Ubuntu 26.04 桌面：Golden Gate 壁纸、小组件、透明顶栏和程序坞" width="900">
</p>

## 安装

在桌面中打开终端并运行：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
```

<p align="center">
  <img src="./.github/shots/install.gif" alt="在 Ubuntu 终端中输入安装命令，随后显示 bonpland 横幅" width="760">
</p>

只需输入一次密码，脚本显示横幅后自行完成。结束时电脑会在 20 秒后重启：请先保存工作，或按 <kbd>Ctrl</kbd>+<kbd>C</kbd> 稍后再重启。如果出现错误，它会说明原因并且不会重启。

首次运行时会先用 Timeshift 备份整个系统，可能需要几分钟。如果磁盘空间不足，它会提示并在没有备份的情况下继续。

脚本还会安装 Google Chrome 并设为默认浏览器。如要保留原来的浏览器：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | BONPLAND_SKIP_CHROME=1 bash
```

刚装好 Debian 13 和 GNOME？[Debian 安装后配置指南（西班牙语）](DEBIAN-ES.md) 还会配置 APT、编解码器、Flathub 和应用程序，然后运行同一个安装脚本。

## 功能

<p align="center">
  <img src="./.github/shots/desktop.gif" alt="系统菜单、控制中心，以及从浅色切换到深色" width="900">
</p>

| 部分 | 结果 |
|---|---|
| 外观 | 用于 Shell、GTK 和 Firefox 的 MacTahoe 主题及其图标和光标、SF Pro 与 SF Mono 字体、蓝色强调色。浅色与深色随“深色样式”开关切换，整个屏幕平滑过渡 |
| 壁纸 | 自制的 Golden Gate 壁纸，浅色与深色 |
| 顶栏 | 左侧是系统菜单和应用菜单，右侧是时钟和通知，菜单为玻璃质感 |
| 控制中心 | 快速设置按 macOS 控制中心的方式排列。每个开关都是一整个胶囊按钮：点击箭头打开菜单，点击其余部分开启或关闭 |
| 程序坞 | 动画效果，包含文件、Notes、Chrome、终端、下载、回收站和应用网格 |
| 小组件 | 桌面上的日历、时钟、电池和天气；在窗口中工作时变为玻璃效果。在 GNOME 天气中设置城市后才显示天气。右键点击即可移除 |
| 应用 | “文件”、“设置”、系统监视器和其他 GTK 4 窗口采用 macOS 27 的形状与配色以及半透明侧边栏，浅色与深色。同时安装 VLC |
| 窗口 | 按钮在左侧，所有应用均为圆角窗口，最小化时的神灯效果、调度中心、<kbd>Alt</kbd>+<kbd>Tab</kbd> 窗口轮播，以及 <kbd>Ctrl</kbd>+<kbd>Super</kbd>+<kbd>空格</kbd> 搜索 |
| 锁屏 | 从 GNOME 46 开始，按 <kbd>Super</kbd>+<kbd>L</kbd> 后，日期和时间显示在上方，头像和密码框显示在下方，背景为你的壁纸。密码仍由 GNOME 验证：密码和自动锁屏时间都不会改变 |
| 其他 | 剪贴板历史、窗口布局、与手机互联、按下滚轮滚动、在“文件”中新建文档 |
| 其他主题化部分 | 登录界面、Flatpak 应用、终端和右上角的音量提示；按空格键预览文件。主题的全部变体都在“优化”中 |

<p align="center">
  <img src="./.github/shots/settings.gif" alt="在设置中把桌面从浅色切换到深色" width="900">
</p>

### Notes

自带的笔记应用，按 macOS 备忘录的样式重新设计。打开时回到上次的状态，即使意外关闭也一样，从不询问是否保存。支持文件夹、标签、清单、表格、图片、用钢笔、铅笔、马克笔和橡皮绘图、搜索以及 `.txt` 文件，文本文件默认用它打开，不再使用系统自带的编辑器。所有内容都保存在你的电脑上。

<p align="center">
  <img src="./.github/shots/notes.gif" alt="写两条笔记，每条各占一个标签页" width="900">
</p>

### Photos

在“文件”中右键点击图片，选择“编辑”，即可裁剪、拉直和旋转，调整光线和颜色，添加滤镜，在上面绘图，移除物体，模糊或更换背景，以及添加光源。移除物体、背景和光源使用在你电脑上运行的 AI 模型：首次使用时，会先告知大小并询问是否下载，图片不会离开你的电脑。保存之后，仍可用“复原”恢复原图。

<p align="center">
  <img src="./.github/shots/photos.gif" alt="圈选照片中的勺子将其移除，然后套用滤镜" width="900">
</p>

### Chrome

在 64 位 PC（amd64）上，bonpland 从 Google 的签名软件源安装 Google Chrome，设为默认浏览器，并通过 GTK 主题赋予类似 Safari 的浅色与深色配色。它不会改动你的 Chrome 配置文件。Chrome 仍保留自己的形状和按钮，因此并不是 Safari 的复制品。ARM 上保留原有浏览器。

<p align="center">
  <img src="./.github/shots/chrome.gif" alt="Chrome 的起始页、新标签页和 bonpland 页面" width="900">
</p>

### 截图工具栏

<kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> 打开玻璃质感的工具栏：截取矩形、任意形状、窗口或整个屏幕，在截图上绘画，录屏，取色，或复制图片中的文字。截图会立即复制并保存。

<p align="center">
  <img src="./.github/shots/snip.gif" alt="截取屏幕上的一个矩形，下方是绘画工具" width="900">
</p>

### 液态玻璃与图标

从 GNOME 46 起，你可以在“设置 > 外观”中为窗口、程序坞、菜单和小组件开启或关闭液态玻璃。选择“透明”或“色调”，再调整模糊程度（默认为 30）。在“图标与小组件”中选择“色调”，就能指定颜色或跟随系统强调色。Ubuntu 22.04 保留原有外观。

在“外观”中选择 **MacTahoe**，即可随浅色或深色模式切换日间和夜间壁纸。默认壁纸是 Golden Gate。日历、计算器和其他 GTK 4 窗口会立即响应玻璃效果设置。“文件”的侧边栏使用玻璃效果，文件列表仍然不透明。自行绘制背景的应用可能保持不透明。如果你没有保存过窗口大小或自定义启动器，计算器会以紧凑的基本模式打开。

安装程序还会在兼容的版本上启用 [GNOME 4x UI Improvements](https://extensions.gnome.org/extension/4158/gnome-40-ui-improvements/)、[Space Bar](https://extensions.gnome.org/extension/5090/space-bar/)、[Vitals](https://extensions.gnome.org/extension/1460/vitals/) 和 [Compiz windows effect](https://extensions.gnome.org/extension/3210/compiz-windows-effect/)。在工作区编号上滚动鼠标滚轮即可切换桌面。

<p align="center">
  <img src="./.github/shots/glass.gif" alt="在“设置”中关闭和开启液态玻璃，程序坞图标随之变色" width="900">
</p>

也可以在终端里试试透明玻璃和蓝色图标。扩展的设置定义保存在扩展目录里，运行 `gsettings` 时要用 `--schemadir` 指定位置。

```sh
dir=~/.local/share/gnome-shell/extensions/bonpland@eyverop/schemas
schema=org.gnome.shell.extensions.bonpland
gsettings --schemadir "$dir" set "$schema" liquid-glass true  # true, false
gsettings --schemadir "$dir" set "$schema" glass-style clear  # clear, tinted
gsettings --schemadir "$dir" set "$schema" glass-blur 30      # 0–100
gsettings --schemadir "$dir" set "$schema" icon-style tinted  # default, dark, clear, tinted
gsettings --schemadir "$dir" set "$schema" icon-tint blue     # accent, blue, teal, green, yellow, orange, red, pink, purple, slate
```

### 窗口与布局

<kbd>Super</kbd>+<kbd>Z</kbd> 提供二分、三分、四分等布局，也可以把窗口拖到两侧或角落。<kbd>Super</kbd>+<kbd>Tab</kbd> 把所有窗口铺开在壁纸上，最小化时窗口收进程序坞中的图标。

<p align="center">
  <img src="./.github/shots/windows.gif" alt="Mission Control：所有窗口铺开在壁纸上" width="900">
</p>

<p align="center">
  <img src="./.github/shots/minimize.gif" alt="窗口收进程序坞图标，然后恢复" width="900">
</p>

<details>
<summary><b>快捷键</b></summary>

与 Windows 11 相同。如果某个按键已用于你自己的快捷键，则保留你的设置。

| 按键 | 操作 |
|---|---|
| <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>S</kbd> | 截图、录屏、复制文字或取色 |
| <kbd>Super</kbd>+<kbd>V</kbd> · <kbd>Super</kbd>+<kbd>Z</kbd> | 剪贴板历史 · 窗口布局 |
| <kbd>Super</kbd>+<kbd>方向键</kbd> | 将窗口移到一侧、最大化或还原 |
| <kbd>Super</kbd>+<kbd>Tab</kbd> · <kbd>Alt</kbd>+<kbd>Tab</kbd> | 所有窗口 · 窗口轮播 |
| <kbd>Super</kbd>+<kbd>L</kbd> | 锁定屏幕 |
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

</details>

### 你的手机

1. 在手机上安装 KDE Connect，连接到与电脑相同的网络并打开它。
2. 选择这台电脑并请求配对。
3. 确认两边显示的密钥相同后，在电脑上接受。

你复制的所有内容都会共享，包括密码。如不需要，请在顶栏快速设置中的 GSConnect 设置里关闭剪贴板。如果电脑上已安装 KDE Connect，则会保留它，不安装此功能。

<details>
<summary><b>主题的其他选项</b></summary>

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

</details>

## 更新

以下命令会获取最新的主题、图标和扩展，以及 bonpland 的新功能：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --update
```

它会保留你的更改：设置、颜色、程序坞、你关闭或移除的快捷键、模板和扩展、主题选项以及 Firefox 首选项。它不会重新安装你已卸载的 Chrome，也不会更改默认浏览器。如果你安装 bonpland 时它还不带 Chrome，更新不会补装：请运行安装命令，它会把一切恢复到初次安装时的状态。

## 兼容性

每次更改都会在以下版本的干净容器中安装，启动真实的 GNOME Shell 并检查扩展。登录界面、锁屏和 Debian 桌面在[虚拟机](.github/workflows/iso-vm.yml)中测试。点击链接即可直接下载官方镜像（64 位 PC）：

| 系统 | GNOME | 结果 | 下载 |
|---|---|---|---|
| 22.04 LTS | 42 | 没有桌面小组件、所有应用的圆角窗口、右侧时钟、系统菜单、应用菜单、调度中心效果、右上角音量和自带样式的锁屏。截图工具栏使用 GNOME 自带的，剪贴板只保存文字并需按 <kbd>Ctrl</kbd>+<kbd>V</kbd> 粘贴，滚轮滚动仅限浏览器 | [ISO，4.8 GB](https://releases.ubuntu.com/22.04/ubuntu-22.04.5-desktop-amd64.iso) |
| 24.04 LTS | 46 | 除应用菜单以及“文件”菜单中发送到手机的选项外的全部功能 | [ISO，6.3 GB](https://releases.ubuntu.com/24.04/ubuntu-24.04.5.1-desktop-amd64.iso) |
| 25.10 | 49 | 全部功能。Canonical 已停止更新此版本 | [ISO，5.7 GB](https://releases.ubuntu.com/25.10/ubuntu-25.10-desktop-amd64.iso) |
| 26.04 LTS | 50 | 全部功能 | [ISO，6.5 GB](https://releases.ubuntu.com/26.04/ubuntu-26.04.1-desktop-amd64.iso) |
| 26.10 | 51 | 没有 Dash2Dock 和 Search Light（尚不支持 GNOME 51），保留 Ubuntu Dock，位于底部 | [ISO，6.6 GB](https://releases.ubuntu.com/26.10/ubuntu-26.10-desktop-amd64.iso) |
| Debian 13 | 48 | 全部功能 | [ISO，0.8 GB](https://github.com/eyverop/bonpland/releases/download/debian-13.8.0/debian-13.8.0-amd64-netinst.iso) |

Debian 最轻巧，其镜像可在[本仓库的发布页](https://github.com/eyverop/bonpland/releases/tag/debian-13.8.0)下载，未经修改，并已用 Debian 的签名验证：镜像在安装过程中下载其余部分。安装时请将 root 密码留空，这样你的用户才能使用 `sudo`，选择 GNOME，并在运行上面的命令之前执行 `sudo apt install curl`。

需要 GNOME 桌面，即 Ubuntu 的标准桌面。在 Kubuntu、Xubuntu 或 Ubuntu Server 上，脚本会直接停止，不做任何更改。

应用菜单由应用的键盘快捷键生成。在 Ubuntu 22.04 和 24.04 以及 Debian 13 上，已打开的应用需要关闭后重新打开才会在浅色与深色之间切换。

## 还原

更改设置之前，脚本会把全部设置保存到 `~/.local/share/bonpland/backup-<日期>`，同时保存 GTK 4 文件夹、Flatpak 权限以及每个 Firefox 配置的 `user.js` 和 `chrome`。要还原最早的备份（首次安装之前的设置），请关闭 Firefox 并运行：

```sh
curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash -s -- --restore
```

之前的默认浏览器和文本编辑器会恢复；Chrome 及其数据和 VLC 仍保留。

它也会恢复 Ubuntu 或 Debian 的登录界面，并移除 Notes（但保留你写下的内容）、仍为空白的模板，以及为手机在防火墙中打开的端口。然后注销并重新登录。扩展、主题、图标和软件包仍留在磁盘上，但不再使用。

登录界面由整台电脑共用，因此其他用户也会看到。在 Ubuntu 22.04 和 24.04 上，它与桌面共用样式，因此其他用户的顶栏和菜单也会改变。Ubuntu 更新自带主题后，登录界面会恢复原样：运行更新命令即可重新应用。

在 Debian 13 上，系统更新后仍会保留该样式。GNOME 更新后，请运行更新命令，用新文件重建登录界面。

### 整个系统

如果桌面无法启动，或者你希望软件包也恢复原状，可以还原首次安装之前的备份。`/home` 中的文件会保持现状。在终端中，或按 <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>F3</kbd> 打开文本控制台，运行：

```sh
sudo timeshift --restore
```

选择名为“Before bonpland”的备份，并接受默认选项。要删除备份并释放空间：`sudo timeshift --delete-all`。

## 局限

- 这只是相似，并非 macOS。菜单、窗口和应用仍是 GNOME 的。
- Google Chrome 需要 amd64。每次更改也会在五个 Ubuntu 版本和 Debian 13 上对它进行测试。
- 图片来自自动测试，未在实体硬件上测试。

## 致谢与许可

外观由其他作者完成，脚本运行时从他们各自的页面下载：vinceliuice 的 [MacTahoe 主题](https://github.com/vinceliuice/MacTahoe-gtk-theme)和[图标](https://github.com/vinceliuice/MacTahoe-icon-theme)，icedman 的 [Dash2Dock Animated](https://github.com/icedman/dash2dock-lite) 和 [Search Light](https://github.com/icedman/search-light)，dsheeler 的 [Coverflow Alt-Tab](https://github.com/dsheeler/CoverflowAltTab)，Arnis K 的 [Kiwi](https://extensions.gnome.org/extension/8276/kiwi-is-not-apple/) 和 [Kiwi Menu](https://extensions.gnome.org/extension/8697/kiwi-menu/)，Unmade 的 [Global Menu](https://github.com/Unmade760/orbit-global-menu)，Tudmotu 的 [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator)，domferr 的 [Tiling Shell](https://github.com/domferr/tilingshell)，flexagoon 的 [Rounded Window Corners Reborn](https://github.com/flexagoon/rounded-window-corners)，Andy Holmes 的 [GSConnect](https://github.com/GSConnect/gnome-shell-extension-gsconnect)，Linux Mint 的 [Timeshift](https://github.com/linuxmint/timeshift)，Notes 的界面来自 [NotesCTL](https://github.com/viticci/notesctl)，以及各扩展的作者。San Francisco 是 Apple 的字体，有其自身的许可；本仓库不包含该字体。本项目与 Apple 和 Canonical 无关。

Google Chrome 是 Google 的软件，适用其自身条款。

名称由来：太浩湖最早在地图上标为 Bonpland 湖，以植物学家 Aimé Bonpland 命名。

[MIT](LICENSE)
