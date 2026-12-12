import sys

if __name__ == "__main__" and '--worker' in sys.argv:
    from engine import run
    sys.exit(run())

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from PySide6.QtCore import Qt,QUrl,QTimer,QProcess,QSize
from PySide6.QtGui import QColor,QIcon,QShortcut,QKeySequence,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QLabel,QPushButton,QHBoxLayout,
    QVBoxLayout,QFrame,QStackedWidget,QComboBox,QCheckBox,QSlider,QMessageBox,QFileDialog,
    QScrollArea,QProgressBar,QInputDialog,QSizePolicy)
from PySide6.QtMultimedia import QMediaPlayer,QAudioSink,QAudioFormat,QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from widgets import font,logo,Welcome,Lane,stamp
from audio import Mix

STYLE = """
QWidget { color:#e9f0f6; font:14px "Microsoft YaHei UI"; }
QMainWindow,QMessageBox,QInputDialog {background:#0e141c;}
QLabel {background:transparent;}
QLabel#dim {color:#97a9ba; font-size:13px;}
QLabel#small {color:#8fa2b6; font-size:12px;}
QLabel#heading {font-weight:700;font-size:17px;}
QLabel#brand {font-weight:700;font-size:21px;}
QLabel#green {color:#70e4c3; font-weight:600; font-size:13px;}
QFrame#panel {background:#161f29; border:1px solid #263441; border-radius:14px;}
QPushButton,QComboBox {background:#253341; border:1px solid #344657; padding:7px 15px; border-radius:8px;}
QPushButton:hover,QComboBox:hover {background:#324457; border-color:#577289;}
QPushButton:pressed,QPushButton:checked {background:#284c48; color:#82ebd0;}
QPushButton#primary {background:#6ce5c2; color:#072c26; border:none; font-weight:700; padding:10px 20px;}
QPushButton#primary:hover {background:#95f6d7;}
QPushButton:disabled,QPushButton#primary:disabled,QComboBox:disabled {background:#1b2732; color:#657687; border:1px solid #263441;}
QPushButton#plain {color:#abc1d7; background:transparent; border:none; padding:6px;}
QPushButton#plain:hover {color:#76e9c8;}
QPushButton#plain:disabled {color:#516276;}
QComboBox QAbstractItemView {background:#22303c; selection-background-color:#29675c;}
QCheckBox {spacing:9px;}
QCheckBox:disabled {color:#758494;}
QCheckBox::indicator {width:16px; height:16px;border-radius:5px; border:1px solid #567086; background:#101821;}
QCheckBox::indicator:checked {background:#67dfbd; border:3px solid #24554d; width:12px;height:12px;}
QSlider::groove:horizontal {height:4px;background:#3b4a59;border-radius:2px;}
QSlider::sub-page:horizontal {background:#6ce5c2;}
QSlider::handle:horizontal {width:12px;margin:-4px 0;background:#a1f4de;border-radius:6px;}
QScrollArea {background:transparent;border:none;}
QScrollBar:vertical {width:9px;background:#141e27;}
QScrollBar::handle:vertical {background:#455769;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QProgressBar {background:#273543;border:none;border-radius:3px;}
QProgressBar::chunk {background:#62ddba;border-radius:3px;}
QToolTip {background:#223443; color:#f3fafc; border:none;padding:6px;}
"""


def label(text, style=''):
    obj = QLabel(text)
    obj.setTextFormat(Qt.PlainText)
    obj.setObjectName(style)
    return obj


def button(text, slot, style=''):
    obj = QPushButton(text)
    obj.setObjectName(style)
    obj.clicked.connect(slot)
    obj.setCursor(Qt.PointingHandCursor)
    obj.setFocusPolicy(Qt.NoFocus)
    return obj


def layout(parent=None, horizontal=False, pad=0, space=10):
    lay = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    lay.setContentsMargins(pad,pad,pad,pad)
    lay.setSpacing(space)
    return lay


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1130,806)
        self.setMinimumSize(940,680)
        self.setWindowTitle('声线  ·  VoiceCut')
        self.setWindowIcon(QIcon(logo()))
        self.setAcceptDrops(True)
        self.mix = self.session = self.process = self.sink = self.solo = None
        self.muted = set()
        self.position = 0
        self.lanes = []
        root = QWidget()
        self.setCentralWidget(root)
        main = layout(root,pad=22,space=14)
        header = layout(horizontal=True,space=12)
        main.addLayout(header)
        mark = QLabel()
        mark.setPixmap(logo(38))
        header.addWidget(mark)
        header.addWidget(label('声线','brand'))
        header.addWidget(label('VoiceCut','dim'))
        header.addSpacing(12)
        self.filename = label('本地处理  ·  视频不会上传','dim')
        self.filename.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        header.addWidget(self.filename,1)
        self.open_btn = button('＋  导入视频',self.choose)
        self.save = button('导出视频  ↗',self.save_as,'primary')
        header.addWidget(self.open_btn)
        header.addWidget(self.save)
        top = layout(horizontal=True,space=16)
        main.addLayout(top,3)
        left = layout()
        top.addLayout(left,1)
        self.stack = QStackedWidget()
        self.welcome = Welcome()
        self.welcome.clicked.connect(self.choose)
        self.stack.addWidget(self.welcome)
        self.video = QVideoWidget()
        self.video.setMinimumSize(380,180)
        self.video.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.stack.addWidget(self.video)
        left.addWidget(self.stack,1)
        self.player = QMediaPlayer(self)
        self.player.setVideoOutput(self.video)
        self.silent = QAudioOutput(self)
        self.silent.setMuted(True)
        self.player.setAudioOutput(self.silent)
        self.player.positionChanged.connect(self.moved)
        self.player.playbackStateChanged.connect(self.state_changed)
        self.player.errorOccurred.connect(self.video_error)
        self.timer = QTimer(self,interval=15)
        self.timer.timeout.connect(self.feed)
        controls = layout(horizontal=True)
        left.addLayout(controls)
        self.play = button('播放',self.toggle_play)
        self.time = label('00:00  /  00:00','dim')
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0,100000)
        self.slider.sliderMoved.connect(lambda v:self.seek(v/100000*self.mix.info['duration']))
        self.slider.valueChanged.connect(self.slider_jump)
        self.original = button('听原声',self.listen_original)
        self.original.setCheckable(True)
        controls.addWidget(self.play)
        controls.addWidget(self.time)
        controls.addWidget(self.slider,1)
        controls.addWidget(self.original)
        panel = QFrame(objectName='panel')
        panel.setFixedWidth(307)
        top.addWidget(panel)
        options = layout(panel,pad=18,space=10)
        options.addWidget(label('人声处理','heading'))
        self.meta = label('导入后自动分析人声','dim')
        options.addWidget(self.meta)
        line = layout(horizontal=True)
        options.addLayout(line)
        line.addWidget(label('说话人数','dim'))
        self.count = QComboBox()
        self.count.addItems(['自动判断']+[f'{i} 人' for i in range(1,17)])
        line.addWidget(self.count,1)
        self.again = button('重新识别', self.rescan,'plain')
        line.addWidget(self.again)
        self.background = QCheckBox('保留背景声')
        self.background.setChecked(True)
        self.background.toggled.connect(self.refresh)
        options.addWidget(self.background)
        self.bg_hint = label('','small')
        options.addWidget(self.bg_hint)
        self.separate = QCheckBox('尝试分离双人重叠语音')
        self.separate.setChecked(True)
        self.separate.toggled.connect(self.refresh)
        options.addWidget(self.separate)
        self.overlap = label('无法区分的重叠段会保留原声','small')
        self.overlap.setWordWrap(True)
        options.addWidget(self.overlap)
        options.addStretch()
        self.codec = label('画面直拷  ·  音频无损编码','green')
        options.addWidget(self.codec)
        self.detail = label('未去除声线时，原样复制整个文件。','small')
        self.detail.setWordWrap(True)
        options.addWidget(self.detail)
        bottom = QFrame(objectName='panel')
        main.addWidget(bottom,2)
        tracks = layout(bottom,pad=12,space=4)
        row = layout(horizontal=True)
        tracks.addLayout(row)
        row.addWidget(label(' 人声轨道','heading'))
        self.stats = label('等待导入','dim')
        row.addWidget(self.stats,1)
        self.restore = button('全部恢复', self.restore_all,'plain')
        row.addWidget(self.restore)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(110)
        self.empty = label('导入视频后，每位说话人会显示为一条声线。','dim')
        self.empty.setAlignment(Qt.AlignCenter)
        tracks.addWidget(self.empty,1)
        tracks.addWidget(self.scroll,1)
        self.scroll.hide()
        status = layout(horizontal=True)
        main.addLayout(status)
        self.status = label('支持拖放文件    ·    空格播放或暂停    ·    点击波形跳转','dim')
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        status.addWidget(self.status,1)
        self.bar = QProgressBar()
        self.bar.setFixedSize(206,6)
        self.bar.setTextVisible(False)
        status.addWidget(self.bar)
        self.cancel = button('取消', self.stop_job,'plain')
        status.addWidget(self.cancel)
        self.keys = QShortcut(QKeySequence('Space'),self)
        self.keys.activated.connect(self.toggle_play)
        self.refresh()

    def refresh(self):
        busy = self.process is not None
        ready = self.mix is not None and not busy
        self.open_btn.setEnabled(not busy)
        self.count.setEnabled(not busy)
        self.cancel.setVisible(busy)
        self.bar.setVisible(busy)
        self.welcome.setEnabled(not busy)
        for w in [self.play,self.slider,self.original,self.again,self.scroll,self.save]:
            w.setEnabled(ready)
        self.background.setEnabled(not busy)
        self.separate.setEnabled(not busy)
        self.restore.setEnabled(ready and bool(self.muted))
        self.bg_hint.setText('尽量保留音乐与环境声，可能残留人声。' if self.background.isChecked() else '所选声线独讲时，背景声也将静音。')
        self.detail.setText('仅导出主画面和编辑音轨，不含字幕或其他音轨。' if self.muted else '未去除声线时，原样复制整个文件。')
        if self.mix:
            self.stats.setText(f'{len(self.lanes)-1} 位说话人    ·    已去除 {len(self.muted)} 条')
            pairs = [r for r in self.mix.regions if len(r[2])>1]
            n = sum(r[3]>=0 for r in pairs) if self.separate.isChecked() else 0
            self.overlap.setText(f'金色标记为重叠段，已分离 {n}/{len(pairs)} 段。未分离段在有保留声线时维持原声。' if pairs else '本次未检测到重叠说话。')
        for w in self.lanes:
            w.update()

    def choose(self):
        path,_ = QFileDialog.getOpenFileName(self,'导入视频','','视频 (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.ts *.mts *.flv *.wmv);;所有文件 (*)')
        if path:
            self.load(path)

    def dragEnterEvent(self,e):
        if not self.process and e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self,e):
        self.load(e.mimeData().urls()[0].toLocalFile())

    def load(self,path):
        if not self.process:
            self.start_job(action='probe',src=str(Path(path).resolve()))

    def rescan(self):
        self.load(self.mix.info['source'])

    def start_job(self,**job):
        self.player.pause()
        self.work = TemporaryDirectory(prefix='VoiceCut-',ignore_cleanup_errors=True)
        self.path = Path(self.work.name)
        self.job = job
        (self.path/'job.json').write_text(json.dumps(job),'utf8')
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(self.path))
        self.process.setStandardErrorFile(str(self.path/'worker.log'))
        self.process.readyReadStandardOutput.connect(self.report)
        self.process.finished.connect(self.done)
        self.process.errorOccurred.connect(self.process_error)
        self.bar.setValue(0)
        self.status.setText('正在准备本地处理…')
        self.cancel.setEnabled(True)
        self.refresh()
        args = [] if getattr(sys,'frozen',False) else [str(Path(__file__).resolve())]
        self.process.start(sys.executable,args+['--worker'])

    def process_error(self,error):
        if error==QProcess.FailedToStart:
            self.done(1)

    def report(self):
        while self.process and self.process.canReadLine():
            try:
                n,text = json.loads(bytes(self.process.readLine()))
                self.status.setText(f'{text}   {n}%')
                self.bar.setValue(n)
            except ValueError:
                pass

    def stop_job(self):
        (self.path/'cancel').touch()
        self.cancel.setEnabled(False)
        self.status.setText('正在取消…')

    def done(self,code):
        self.process.deleteLater()
        self.process = None
        action = self.job['action']
        self.refresh()
        if code:
            if (self.path/'cancel').exists():
                self.status.setText('已取消')
            else:
                msg = self.path/'error.txt'
                error = msg.read_text('utf8') if msg.exists() else f'处理进程异常退出（{code}）。'
                if action=='export':
                    error += '\n请确认磁盘空间充足，或改用 MKV 导出。'
                QMessageBox.warning(self,'处理失败',error)
                self.status.setText('处理失败，原视频未改动')
            self.work.cleanup()
        elif action=='probe':
            data = json.loads((self.path/'probe.json').read_text('utf8'))
            self.work.cleanup()
            items = [a['name'] for a in data['tracks']]
            idx = 0
            if len(items)>1:
                item,ok = QInputDialog.getItem(self,'选择音轨','编辑后只导出所选音轨和主画面',items,0,False)
                if not ok:
                    self.status.setText('已取消')
                    return
                idx = items.index(item)
            self.start_job(action='analyze',src=self.job['src'],track=idx,count=self.count.currentIndex())
        elif action=='analyze':
            self.install(self.work)
        else:
            self.work.cleanup()
            output = Path(self.job['dest'])
            self.status.setText('已导出  ·  '+str(output))
            box = QMessageBox(QMessageBox.Information,'导出完成','文件已保存到\n'+str(output),QMessageBox.Ok,self)
            folder = box.addButton('打开文件夹', QMessageBox.ActionRole)
            box.exec()
            if box.clickedButton()==folder:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(output.parent)))

    def install(self,folder):
        self.stop_sound()
        if self.mix:
            self.mix.close()
            self.session.cleanup()
        self.session = folder
        self.mix = Mix(folder.name)
        self.solo = None
        self.original.setChecked(False)
        self.muted.clear()
        info = self.mix.info
        self.position = 0
        self.filename.setText(Path(info['source']).name)
        self.filename.setToolTip(info['source'])
        self.meta.setText(f"{info['size']}  ·  {info['codec']}  ·  {info['rate']/1000:g} kHz")
        self.stack.setCurrentIndex(1)
        self.player.setSource(QUrl())
        self.player.setSource(QUrl.fromLocalFile(info['source']))
        page = QWidget()
        page.setStyleSheet('background:#131b24;')
        rows = layout(page,space=0)
        self.lanes = []
        count = max(k for a,b,k in info['segments'])+1
        for who in range(-1,count):
            line = Lane(who,self.mix,self)
            line.mute.connect(self.toggle_mute)
            line.hear.connect(self.hear)
            line.seek.connect(self.seek)
            self.lanes.append(line)
            rows.addWidget(line)
        rows.addStretch()
        self.scroll.setWidget(page)
        self.scroll.show()
        self.empty.hide()
        self.status.setText('点击三角试听单条声线，点击「去除」后播放可检查效果。识别有误时可指定人数重新识别。')
        self.moved(0)
        self.refresh()

    def toggle_mute(self,who):
        self.original.setChecked(False)
        self.solo = None
        self.muted.symmetric_difference_update({who})
        self.refresh()

    def restore_all(self):
        self.muted.clear()
        self.solo = None
        self.original.setChecked(False)
        self.refresh()

    def listen_original(self):
        self.solo = None
        self.refresh()
        if not self.playing():
            self.toggle_play()

    def hear(self,who):
        same = who==self.solo
        self.player.pause()
        if not same:
            self.original.setChecked(False)
            self.solo = who
            at = next(a for a,b,ids,_ in self.mix.regions if who in ids)
            self.seek(at/self.mix.rate)
            self.player.play()
        self.refresh()

    def playing(self):
        return self.player.playbackState()==QMediaPlayer.PlayingState

    def toggle_play(self):
        if self.process or not self.mix:
            return
        if self.playing():
            self.player.pause()
        else:
            if self.position>=self.mix.info['duration']-.05:
                self.seek(0)
            self.player.play()

    def state_changed(self,*_):
        self.play.setText('暂停' if self.playing() else '播放')
        if self.playing() and self.mix:
            self.start_sound()
        else:
            self.stop_sound()
            self.solo = None
            self.refresh()

    def start_sound(self):
        self.stop_sound()
        fmt = QAudioFormat()
        fmt.setSampleRate(self.mix.rate)
        fmt.setChannelCount(self.mix.channels)
        fmt.setSampleFormat(QAudioFormat.Float)
        self.sink = QAudioSink(fmt,self)
        self.sink.setBufferSize(fmt.bytesForDuration(120000))
        self.device = self.sink.start()
        if not self.device:
            self.status.setText('音频设备不可用，无法试听。仍可导出。')
            return
        self.cursor = round(self.position*self.mix.rate)
        self.timer.start()
        self.feed()

    def stop_sound(self):
        self.timer.stop()
        if self.sink:
            self.sink.reset()
            self.sink.deleteLater()
            self.sink = None

    def feed(self):
        m = self.mix
        stride = 4*m.channels
        capacity = self.sink.bytesFree()//stride
        target = round(self.player.position()*m.rate/1000)
        buffered = self.sink.bufferSize()//stride-capacity
        if abs(self.cursor-target-buffered) > .16*m.rate:
            self.cursor = target
        if capacity<=0 or self.cursor>=m.length:
            return
        data = m.read(self.cursor,min(m.length,self.cursor+capacity),
                      [] if self.original.isChecked() else self.muted,
                      self.background.isChecked(),self.separate.isChecked(),self.solo)
        sent = self.device.write(np.clip(data,-1,1).tobytes())
        self.cursor += max(0,sent//stride)

    def moved(self,ms):
        if not self.mix:
            return
        self.position = ms/1000
        total = self.mix.info['duration']
        self.time.setText(f'{stamp(self.position)}  /  {stamp(total)}')
        if not self.slider.isSliderDown():
            self.slider.blockSignals(True)
            self.slider.setValue(int(self.position/total*100000))
            self.slider.blockSignals(False)
        for w in self.lanes:
            w.update()

    def slider_jump(self,v):
        if not self.slider.isSliderDown() and self.mix:
            self.seek(v/100000*self.mix.info['duration'])

    def seek(self,t):
        self.position = t
        self.player.setPosition(round(t*1000))
        if self.playing():
            self.start_sound()

    def video_error(self,*_):
        self.status.setText('无法预览画面  ·  '+self.player.errorString())

    def save_as(self):
        self.player.pause()
        src = Path(self.mix.info['source'])
        formats = ['MKV · FLAC (*.mkv)','MP4 · ALAC (*.mp4)','MOV · ALAC (*.mov)'] if self.muted else [f'原格式 (*{src.suffix})']
        filename,selected = QFileDialog.getSaveFileName(self,'导出为新文件',str(src.with_name(src.stem+'_声线')),';;'.join(formats),options=QFileDialog.DontConfirmOverwrite)
        if not filename:
            return
        path = Path(filename)
        ext = selected.split('*')[-1].rstrip(')')
        if not path.name.lower().endswith(ext.lower()):
            path = Path(str(path)+ext)
        if path.exists():
            QMessageBox.warning(self,'请选择其他文件名','文件已存在。为保护原片，请使用新文件名。')
            return
        self.start_job(action='export',folder=self.session.name,dest=str(path),muted=sorted(self.muted),
                       background=self.background.isChecked(),separate=self.separate.isChecked())

    def closeEvent(self,event):
        if self.process:
            self.stop_job()
            self.status.setText('正在取消，请稍候再关闭窗口。')
            event.ignore()
            return
        self.player.stop()
        self.stop_sound()
        self.player.setSource(QUrl())
        if self.mix:
            self.mix.close()
            self.session.cleanup()
        super().closeEvent(event)


if __name__=='__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    ui = Studio()
    ui.show()
    if len(sys.argv)>1 and Path(sys.argv[1]).is_file():
        ui.load(sys.argv[1])
    sys.exit(app.exec())
