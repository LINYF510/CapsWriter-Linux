# CapsWriter Linux

基于 [CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline) 精简改造的 Linux/Wayland 本地语音输入工具。

**长按右 Ctrl 说话，松开后自动识别，将文字复制到剪贴板并注入当前光标位置。**

## 保留的功能

- SenseVoice Small 本地离线识别，支持中文、英语、日语、韩语和粤语
- 右 Ctrl 长按录音、松开识别，短按忽略
- 识别结果保留在剪贴板，并模拟 Ctrl+V 上屏
- 单进程运行，无服务端、无图形界面、无云端请求

已移除 AI 对话、LLM 润色、文件转录、热词、托盘、日记、WebSocket 和其他识别引擎。

## 环境要求

- Linux + Wayland
- Python 3.10 或更高版本
- `wl-copy`（Arch/CachyOS 对应软件包为 `wl-clipboard`）
- 可读取键盘事件设备，并可写入 `/dev/uinput`

## 安装

以 Arch/CachyOS 为例：

```bash
sudo pacman -S --needed python wl-clipboard gcc
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python download_model.py
```

模型压缩包约 153 MiB，解压后模型约 228 MiB。下载脚本支持断点续传和 SHA-256 校验。模型保存在 `models/SenseVoiceSmall/`，不会提交到 Git。

### 输入设备权限

程序无需 root 运行。为当前用户添加输入设备读取权限，并允许该用户组创建虚拟按键：

```bash
sudo usermod -a -G input $USER
sudo tee /etc/udev/rules.d/99-capswriter-linux.rules >/dev/null <<'EOF'
KERNEL=="uinput", GROUP="input", MODE="0660"
EOF
sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=uinput
```

**注销并重新登录**，使 `input` 用户组生效。注意：`input` 组允许读取系统输入事件，请只在自己信任的设备上使用此配置。

## 使用

```bash
.venv/bin/python start.py
```

终端显示“就绪”后：

1. 将光标放到需要输入的位置。
2. 长按右 Ctrl 并说话。
3. 松开右 Ctrl，等待识别结果自动上屏。
4. 按 Ctrl+C 退出程序。

识别结果也会保留在剪贴板中，可再次手动粘贴。识别失败时不会改写剪贴板。

识别语言、最短录音时间和推理线程数可在 [capswriter_linux/config.py](capswriter_linux/config.py) 中调整。

## 模型与致谢

- 原始项目：[HaujetZhao/CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline)，MIT License
- 推理框架：[k2-fsa/sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)
- 模型：[SenseVoiceSmall](https://modelscope.cn/models/iic/SenseVoiceSmall)
- 模型格式说明：[sherpa-onnx SenseVoice](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html)
- 当前下载包：[SenseVoice INT8](https://blob.handy.computer/sense-voice-int8.tar.gz)
