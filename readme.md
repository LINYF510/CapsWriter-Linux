# CapsWriter Linux

基于 [CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline) 精简改造的 Linux/Wayland 本地语音输入工具。

**快捷键说话（按两次或长按均可），本地离线识别，将文字复制到剪贴板并注入当前光标位置。**

快捷键不需要 root，也不需要把用户加入 `input` 组：默认由桌面环境负责。自动上屏优先使用 **uinput 内核虚拟键盘**（兼容 Chromium/Electron 应用），AUR 包通过 uaccess 规则仅向当前本地图形会话开放 `/dev/uinput`；没有该权限时自动回退到 `wtype`。只有可选的 evdev 长按模式需要额外读取物理键盘的授权。

## 保留的功能

- SenseVoice Small 本地离线识别，支持中文、英语、日语、韩语和粤语
- 常驻守护进程 + `toggle`/`start`/`stop` 命令，快捷键交给桌面环境绑定
- 三种触发方式：toggle 按两次（通用零权限）、release 绑定长按（umbriel/新版 niri/Hyprland 零权限）、evdev 长按（任意系统，uaccess 最小授权）
- 模型首次使用自动下载，按需加载，默认闲置 5 分钟后自动卸载（可配置）
- 识别结果保留在剪贴板，优先通过 uinput 模拟 Ctrl+V 粘贴上屏，`wtype` 作为回退；粘贴不经过输入法预编辑。自动上屏不可用时退化为剪贴板 + 桌面通知
- 单进程守护，无图形界面、无云端请求

已移除 AI 对话、LLM 润色、文件转录、热词、托盘、日记、WebSocket 和其他识别引擎。

## 环境要求

- Linux + Wayland。uinput 上屏不依赖合成器的虚拟键盘协议；`wtype` 回退需要合成器支持该协议（KDE Plasma、Sway、Hyprland 等），GNOME 上可能只能使用剪贴板
- Python 3.10 或更高版本
- `wl-copy`（软件包 `wl-clipboard`）
- 可选：`wtype`（Wayland 回退上屏/逐字键入）、`notify-send`（软件包 `libnotify`，桌面通知）
- 可选但推荐：`uinput` 内核模块及当前会话的 `/dev/uinput` 写权限（AUR 包自动配置）
- Python 依赖：`numpy`、`evdev`、`sounddevice`、`sherpa-onnx`；Python 3.10 还需要 `tomli`

## 安装

### 从 AUR 安装（推荐）

```bash
paru -S capswriter-linux
```

除官方仓库依赖外，还需要两个 AUR 依赖：`python-sounddevice` 和 `python-sherpa-onnx`（位于 `sherpa-onnx` 分包中）。推荐使用 paru/yay 等 AUR 助手自动处理；如果直接使用 `makepkg`，需要先手动构建安装这两个依赖。`python-sherpa-onnx` 首次构建会编译 C++，耗时较长。

AUR 包会自动安装并加载 `uinput` 所需的 uaccess 规则。通常重新登录一次后权限生效；如果守护进程日志提示 `uinput 不可用`，注销并重新登录即可。快捷键仍需按下面的说明在桌面环境中绑定，服务也需要手动启用。

### 从源码安装

```bash
sudo pacman -S --needed python wl-clipboard wtype libnotify portaudio gcc
python3 -m venv .venv
.venv/bin/python -m pip install -e .
```

其他发行版请安装对应的 Python 开发包、PortAudio、`wl-clipboard` 和 `sherpa-onnx`。Python 依赖记录在 `pyproject.toml` 中，虚拟环境安装不会污染系统 Python。

源码安装若想使用兼容性最好的 uinput 上屏，再执行一次：

```bash
sudo tee /etc/udev/rules.d/72-capswriter-linux-uinput.rules >/dev/null <<'EOF'
KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"
EOF
sudo modprobe uinput
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=uinput
```

然后重新登录桌面会话，用 `test -w /dev/uinput && echo 可写` 验证。不配置也能运行：程序会回退到 `wtype`，但部分 Chromium/Electron 应用（如 Trae）可能收不到粘贴按键。

这条规则只允许当前本地活动会话创建虚拟键盘，**不授予读取物理键盘的权限**；删掉该文件并重新登录即可撤销。注意，获得 `/dev/uinput` 权限后，该用户会话下的进程都可以注入按键，请只在自己信任的系统上使用。

## 启动守护进程

手动启动（调试用）：

```bash
capswriter-linux daemon        # 源码安装则用 .venv/bin/python start.py
```

或注册为 systemd 用户服务，开机自启（AUR 安装已附带服务文件）：

```bash
systemctl --user enable --now capswriter-linux
```

## 快捷键配置（三种方式）

程序提供三个供绑定的命令：`toggle`（按一次开始录音，再按一次停止并识别）、`start`（开始录音）、`stop`（停止并识别）。据此有三种配置方式：

| 方式 | 交互 | 快捷键所需权限 | 适用环境 |
|---|---|---|---|
| 一、toggle 绑定 | 按两次 | 无 | 所有桌面（默认推荐） |
| 二、release 绑定 | 长按说话、松开识别 | 无 | umbriel、新版 niri、Hyprland |
| 三、evdev 监听 | 长按说话、松开识别 | 需键盘读取权限（uaccess 最小授权） | 任意 Linux 系统（通用兜底） |

表中的“无”仅指监听快捷键不需要输入设备权限；自动上屏所需的 `/dev/uinput` 权限见上文安装说明，它与物理键盘读取权限是两回事。

以下示例统一写作 `capswriter-linux`（AUR 安装）。**源码安装请替换为绝对路径**，例如 `/home/你的用户名/Projects/CapsWriter-Offline/.venv/bin/capswriter-linux`。

### 方式一：toggle 绑定（通用，零权限）

#### KDE Plasma

1. 打开 **系统设置 → 键盘 → 快捷键 → 自定义快捷键**。
2. **编辑 → 新建 → 全局快捷键 → 命令/URL**。
3. 名称随意（如"语音输入"），**触发器**设为想要的按键（如 `F8`）。
4. **操作**中填入命令 `capswriter-linux toggle`（源码安装填绝对路径）。

#### umbriel

在 `~/.config/umbriel/config/keybinds.toml` 的 `[keybinds]` 下添加（必须有 `spawn` 前缀），保存后自动重载：

```toml
"F8" = { action = "spawn capswriter-linux toggle", repeat = false }
```

#### niri

在 `~/.config/niri/config.kdl` 的 `binds {}` 中添加：

```kdl
F8 { spawn "capswriter-linux" "toggle"; }
```

#### 其他桌面

把 `capswriter-linux toggle` 绑定到任意全局快捷键即可。例如 GNOME 在"设置 → 键盘 → 自定义快捷键"中添加；Sway 在配置中写 `bindsym F8 exec capswriter-linux toggle`。

### 方式二：release 绑定长按（零权限，限支持的合成器）

按下开始录音、松开停止识别，无需任何输入设备权限。短于 350 毫秒的录音会自动丢弃（`recording.min_seconds`），快速点按不会误触发。

#### umbriel

```toml
"F8" = { action = "spawn capswriter-linux start", release = "spawn capswriter-linux stop", repeat = false }
```

#### niri（需要支持 press/release 的版本）

```kdl
F8 {
    press { spawn "capswriter-linux" "start"; }
    release { spawn "capswriter-linux" "stop"; }
}
```

注意：press/release 绑定在旧版 niri（如 26.04）上不可用，旧版请改用方式三。press + release 组合自动禁用按键重复，且松开动作保证触发，不会卡在录音状态。

#### Hyprland

```ini
bind = , F8, exec, capswriter-linux start
bindr = , F8, exec, capswriter-linux stop
```

#### KDE Plasma

KDE 自定义快捷键只有"按下"事件，无法直接实现长按。需要长按请用方式三，否则建议使用方式一。

### 方式三：evdev 通用长按（uaccess 最小授权）

如果合成器不支持 release 绑定（如 KDE、旧版 niri），又想要"按住说话、松开识别"，可以启用 evdev 模式。这是唯一不依赖合成器特性的通用长按方案，代价是需要键盘设备的读取权限。

**推荐用 uaccess 授权，不要加 input 组**。两者的安全差异：

| | input 组 | uaccess（推荐） |
|---|---|---|
| 授权范围 | 全部输入设备（含鼠标、触摸板） | 仅键盘类设备 |
| 生效场景 | 所有会话（含 SSH 远程登录） | 仅本地物理登录的活动会话 |
| 时效 | 永久，直到手动移除 | 随会话动态授予/收回 |
| 撤销 | 需把用户移出组并重新登录 | 删除规则文件即可 |

配置（需要 systemd-logind，Arch/CachyOS 默认具备）：

```bash
sudo tee /etc/udev/rules.d/99-capswriter-linux.rules >/dev/null <<'EOF'
SUBSYSTEM=="input", KERNEL=="event*", ENV{ID_INPUT_KEYBOARD}=="1", TAG+="uaccess"
EOF
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=input
```

一般立即生效，无需注销；若未生效可重新登录一次。撤销方式：`sudo rm /etc/udev/rules.d/99-capswriter-linux.rules` 后重新登录。evdev 热键本身只读取键盘事件、只匹配热键码，不存储其他按键；上屏所需的 uinput 权限是另一条独立规则，见上文「从源码安装」中的 uinput 配置。

备选（不推荐）：`sudo usermod -a -G input $USER` 后注销重登，授权范围如上表所述更大。

以 `--evdev-hotkey` 启动：

```bash
capswriter-linux daemon --evdev-hotkey
```

evdev 热键和长按触发阈值可在用户配置文件的 `[hotkey]` 段调整。`key` 默认为 `"F8"`，也可改为 `"CapsLock"` 等 evdev 按键名；`hold_seconds` 默认为 `0.35`，不足阈值松开不会触发。注意：键盘读取权限允许该用户会话下的进程读取输入事件，请只在自己信任的设备上使用。

## 使用

1. 将光标放到需要输入的位置。
2. 按一下快捷键，看到"开始录音"通知后说话。
3. 再按一下快捷键，等待识别结果自动上屏。
4. 首次使用会自动下载模型（约 153 MiB），下载期间请稍候。

识别结果也会保留在剪贴板中，可再次手动粘贴。识别失败时不会改写剪贴板。模型保存在 `~/.local/share/capswriter-linux/models/`，也可提前运行 `capswriter-linux download-model` 预下载。

### 用户配置

首次运行任意 `capswriter-linux` 命令时，会自动生成：

```text
~/.config/capswriter-linux/config.toml
```

也可以通过 `XDG_CONFIG_HOME` 修改配置根目录。修改后重启守护进程生效：

```bash
systemctl --user restart capswriter-linux.service
# 或手动运行的 daemon：停止后重新执行 capswriter-linux daemon
```

完整示例：

```toml
[hotkey]
key = "F8"             # 仅 evdev --evdev-hotkey 模式使用
hold_seconds = 0.35

[recording]
min_seconds = 0.35     # 更短的录音直接丢弃

[output]
method = "paste"       # paste/auto/uinput/wtype/type

[model]
# dir = "~/models/SenseVoiceSmall"  # 可选，默认使用 XDG_DATA_HOME
idle_seconds = 300
num_threads = 8
language = "auto"
```

配置项也可分别调整：

- `output.method = "paste"` 或 `"auto"`（默认）：优先 uinput，失败后回退 `wtype`，模拟 Ctrl+V。不经过输入法预编辑，也不会与你的按键逐字交错，是 fcitx5 等输入法环境下的推荐方式。
- `"uinput"`：只用内核虚拟键盘。Trae、VS Code 等 Electron/Chromium 应用收不到 `wtype` 事件时使用；需要 `/dev/uinput` 权限。
- `"wtype"`：只用 Wayland 虚拟键盘协议，不需要 uinput 权限，但部分 Electron/Chromium 应用不响应。
- `"type"`：`wtype` 逐字键入，终端中也可输入；但字符会触发输入法预编辑，注入期间可能与物理按键交错，且 `wtype` 修改 keymap 在个别合成器上可能引发键盘映射异常，非必要不使用。

终端、nvim 等 Ctrl+V 语义不同的应用请手动 Ctrl+Shift+V 粘贴（结果已在剪贴板）。如果日志显示“已发送粘贴指令”但某个应用没有反应，可先在该应用中确认物理 Ctrl+V 能粘贴，再把 `output.method` 固定为 `"uinput"` 并重启守护进程。

模型默认保存在 `~/.local/share/capswriter-linux/models/`。如需迁移到其他磁盘，可设置 `model.dir` 为 SenseVoiceSmall 目录（包含 `model.int8.onnx` 或 `model.onnx` 与 `tokens.txt`），支持 `~` 和相对于配置文件所在目录的路径。配置文件存在未知字段、类型错误或非法值时，命令会指出具体字段并以状态码 2 退出。

## 维护者：发布 AUR

打包文件在 [packaging/aur/](packaging/aur/)，包含 `PKGBUILD`、systemd 用户服务、uinput uaccess 规则、模块加载配置和安装脚本。发布流程：

```bash
# 1. 在 GitHub 仓库打与 PKGBUILD 中 pkgver 一致的 tag（如 v1.2.0）
# 2. 生成源码校验值与 .SRCINFO
cd packaging/aur
updpkgsums
makepkg --printsrcinfo > .SRCINFO
# 3. 本地验证（需先安装 AUR 依赖 python-sounddevice、python-sherpa-onnx）
makepkg -si
namcap capswriter-linux-*.pkg.tar.zst
# 4. 将 PKGBUILD、.SRCINFO、.install、service、rules、modules-load 全部提交到 AUR 仓库
```

应用通过 `python -m build --wheel --no-isolation` 构建，再由 `python-installer` 装入包内标准 Python site-packages；Python 公共依赖由 pacman 管理，不在构建时联网下载。模型不随包分发，首次使用自动下载到用户数据目录。

首次注册 AUR 账号、配置 SSH、首次上传以及后续更新版本的完整操作记录见 [packaging/aur/PUBLISHING.md](packaging/aur/PUBLISHING.md)。

## 模型与致谢

- 原始项目：[HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline)，MIT License
- 推理框架：[k2-fsa/sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)
- 模型：[SenseVoiceSmall](https://modelscope.cn/models/iic/SenseVoiceSmall)
- 模型格式说明：[sherpa-onnx SenseVoice](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html)
- 当前下载包：[SenseVoice INT8](https://blob.handy.computer/sense-voice-int8.tar.gz)
