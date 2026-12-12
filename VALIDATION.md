# 本机验证记录

在 Windows x64 上使用 Python 3.11.14、PySide6 6.12.1 和 PyInstaller 6.22.3 构建。发布文件在 dist 中。重新构建可在本项目目录使用 uv venv --python 3.11，然后运行 uv pip install -r requirements.txt 和 .\build.ps1。构建前请退出已运行的本程序。

## 验证范围

- 中英文对话来自 https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-segmentation-models 的 0-four-speakers-zh.wav 和 1-two-speakers-en.wav。用 FFmpeg 生成 H.264 测试画面，分别制成 16 kHz 单声道 MKV 与 48 kHz 立体声 MP4。自动模式识别为 4、2 人。测试素材不在发行包内。
- 分别导出后，以 ffmpeg -map 0:V:0 -c:v copy -f hash - 比对，测试视频流 SHA-256 一致。双人片段中，第一人的两段独讲 RMS 分别下降 28.41 和 36.02 dB，第二人两段在 0.01 dB 精度下保持一致。中文样本首人独讲下降 22.76–28.03 dB。数据为选定时段内总声压变化，只代表这些样本。
- test_package.py 启动发行版程序，使用含有中文的临时目录。测试 MOV 含先后独讲和将两个原始片段等权叠加的 5.2 秒语音。两处重叠被识别并成功分离。去除第一人导出 MKV、MP4、MOV，三者视频流哈希和输入一致。解码音频与浮点混音最大样本差小于 0.000001。未去除声线时的复制文件逐字节相同。
- check_ui.py 测试播放、单人试听、静音、拖动与恢复。check_pipeline.py 验证窗口调用发行版后台任务、收到有效的 640×360 帧并能启动音频设备。发行版主窗口也已在本机单独启动。
- 压缩包 312 个条目通过 ZIP CRC 检查。未针对所有编码、长片、其他 Windows 设备或实际用户素材做验证。
