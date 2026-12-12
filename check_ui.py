from VoiceCut import *
import subprocess
app=QApplication([])
app.setStyle('Fusion')
app.setStyleSheet(STYLE)
u=Studio()
def test():
    global folder
    folder = TemporaryDirectory()
    job = dict(action='analyze', src=str(Path('testdata/双人.mp4').resolve()), track=0, count=0)
    (Path(folder.name)/'job.json').write_text(json.dumps(job), encoding='utf8')
    subprocess.run([str(Path('dist/VoiceCut/VoiceCut.exe').resolve()), '--worker'],
                   cwd=folder.name, check=True, timeout=160)
    u.install(folder)
    QTimer.singleShot(700,lambda: u.hear(0))
    QTimer.singleShot(1800,check)

def check():
    print('preview',u.position,u.solo,u.sink.error() if u.sink else None,getattr(u,'cursor',0),u.status.text())
    assert u.solo==0 and u.position>1.6 and u.cursor>100000
    u.toggle_mute(0)
    u.grab().scaledToWidth(1050).save('testdata/loaded.png')
    u.toggle_play()
    u.seek(11)
    u.toggle_play()
    QTimer.singleShot(800,finish)

def finish():
    print('seek',u.position,u.cursor)
    assert u.position>11.2 and u.muted=={0}
    u.restore_all()
    assert not u.muted
    u.close()
    app.exit(0)
QTimer.singleShot(200,test)
QTimer.singleShot(175000,lambda:app.exit(2))
sys.exit(app.exec())
