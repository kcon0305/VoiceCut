# 声线 VoiceCut

Windows 本地视频人声编辑器。拖入一段访谈或多人对话，试听每位说话人的声线，选择要去除的人，再导出保留原始画面的视频。

**Windows x64** · **中文界面** · **CPU 推理** · **MIT 开源**

![两人对话中已去除第一条声线的界面](loaded.png)

## 快速开始

1. 准备 Windows 10 2004 或更新版本的 x64 系统。安装 [Python 3.11 x64](https://www.python.org/downloads/windows/) 并保留 py 启动器，或安装 [uv](https://docs.astral.sh/uv/)。
2. [下载源代码 ZIP](https://github.com/kcon0305/VoiceCut/archive/refs/heads/main.zip)，完整解压到有写入权限的目录。
3. 双击 **Start-VoiceCut.cmd**。首次启动会创建独立环境，联网下载运行库、4 个 ONNX 模型及 FFmpeg 工具，并校验模型和工具的 SHA-256。下载失败可重试。依赖准备完毕后可离线使用。

应用在本机分析视频，无需登录。仓库不含预编译安装包、模型权重及测试视频。构建便携版或离线安装包请参阅下文。

## 使用方法

1. 如果拿到的是 ZIP，先完整解压，再双击 VoiceCut.exe。请保留旁边的 _internal 文件夹。
2. 拖入含有对话的视频，或点击「导入视频」。如有多条音轨，选择要处理的一条。当前支持单声道和立体声。识别和分离由 CPU 完成，长视频需要等待，分析时可取消。
3. 每一行代表一位推测的说话人。点击三角从其首次发言开始单独试听，点击波形跳转。波形展示发言时段内的人声音量，重叠段以金色标出，重叠时波形展示混合人声。
4. 点击姓名或「去除」，再按空格播放处理结果。可以去除多人。「听原声」可切换回原音对比，只影响试听。「恢复」和「全部恢复」可撤销去除。
5. 如果人数识别有误，选择预计人数后点「重新识别」。成功后会清空当前选择。重新识别无法保证把每句话归给正确的人。
6. 点击「导出视频」，选择新文件名。建议用 MKV。MP4 和 MOV 适用于支持 ALAC 的播放器，若容器与原视频编码不兼容请改用 MKV。程序不会覆盖已有文件。
7. 关闭前请导出想保存的结果。临时分析数据会在正常关闭时清理。每小时 48 kHz 立体声视频分析、导出约需系统盘 4–6 GB 临时空间，另需目标文件空间。

## 两种去除方式

- 保留背景声（默认）会从选中时段扣除模型估计的人声。对白、歌声、混响和音乐可能互相干扰。请重点试听快速插话和音色接近的说话人。
- 关闭保留背景声会静音选中者的独讲段，包括该段的音乐和环境声。片段边界有短淡入淡出，避免爆音。
- 勾选「尝试分离双人重叠语音」后，软件利用独讲声纹给分离出的两路声音分配身份。短促重叠、三人以上重叠、没有可靠独讲样本等情况可能无法区分。如果只去除部分说话人，无法分离的重叠段会维持原声。误识别、漏检和残留仍然可能发生。

## 画面与声音

导入只读，不改源文件。未去除声线时，导出逐字节复制原文件。去除声线后，主画面直接复制视频流，无视频重编码。音频按原采样率和声道数混合，以 24 位 FLAC（MKV）或 ALAC（MOV、MP4）无损编码处理结果。编辑后只包含主画面与编辑的音轨，不包含其他音轨、字幕或附件。封装格式及时间戳可能变化。

音频分离会改变采样值，不能保证完全消除某人且其他声音毫无变化。若只想保留原片，请保留输入文件。对隐私敏感的内容需逐段复听。

## 开发与打包

以下命令在项目根目录的 PowerShell 中执行。通过启动脚本配置过环境时，可以跳过创建环境、安装依赖与准备资源的步骤。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe VoiceCut.py
```

- 运行 `prepare.py --check` 可以离线核对已下载的六个资源。手动下载时请按 [prepare.py](prepare.py) 中指定的文件名和路径放置，ffmpeg.exe 需要先从 gzip 文件解压。
- 运行 `.\build.ps1` 在 `dist\VoiceCut` 生成便携版。重建前请先退出该目录下的程序。
- 安装 [Inno Setup 6](https://jrsoftware.org/isinfo.php) 后，运行 `.\build.ps1 -Installer` 可同时生成离线安装包。生成的文件未签名。
- 构建后执行以下测试。测试素材来自 sherpa-onnx 的公开双人音频样本，测试视频在本地生成。

```powershell
.\.venv\Scripts\python.exe prepare.py --fixtures
.\.venv\Scripts\python.exe test_package.py
.\.venv\Scripts\python.exe check_pipeline.py
```

[验证记录](VALIDATION.md) 包含样本上的视频流哈希比对和音量变化。识别质量会因语言、音色、录音环境与重叠情况而变化。

## 模型与许可

| 功能 | 模型 |
| --- | --- |
| 发言与重叠时段检测 | pyannote Segmentation 3.0 |
| 说话人声纹与聚类 | 3D-Speaker ERes2Net |
| 人声与背景声分离 | UVR-MDX-NET Inst HQ 3 |
| 双人重叠语音分离 | Conv-TasNet Libri2Mix |

项目原创代码使用 [MIT 许可证](LICENSE)。模型、FFmpeg、Qt、安装器翻译及其他第三方组件由各自的许可覆盖。请参阅[第三方说明](third-party/NOTICE.txt)，如需再分发本地生成的二进制包，请另行核对相应许可及源码提供要求。
