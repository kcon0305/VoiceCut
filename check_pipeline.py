import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from VoiceCut import *
app=QApplication([])
app.setStyle('Fusion')
app.setStyleSheet(STYLE)
u=Studio()
u.show()
exe=str(Path('dist/VoiceCut/VoiceCut.exe').resolve())
sys.executable=exe
sys.frozen=True
def failure(*args):
    print('ERROR', args[2])
    app.exit(1)
QMessageBox.warning=failure
def check():
    if u.process:
        QTimer.singleShot(500,check)
        return
    assert len(u.lanes)==3
    u.hear(1)
    QTimer.singleShot(1300,finish)
def finish():
    print('preview',u.position,u.cursor,u.sink.error(),u.video.videoSink().videoFrame().size())
    assert u.video.videoSink().videoFrame().isValid()
    assert u.position>9 and u.cursor>400000
    u.close()
    app.exit(0)
QTimer.singleShot(90000,lambda:app.exit(2))
u.load('testdata/双人.mp4')
QTimer.singleShot(1000,check)
sys.exit(app.exec())
