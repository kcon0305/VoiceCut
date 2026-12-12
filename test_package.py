import tempfile,json,subprocess,os
from pathlib import Path
from verify import verify
from audio import Mix
root=Path(__file__).resolve().parent
exe = root/'dist/VoiceCut/VoiceCut.exe'
def work(folder,/,**task):
    (folder/'job.json').write_text(json.dumps(task))
    result=subprocess.run([str(exe),'--worker'],cwd=folder,capture_output=True,timeout=160)
    print(result.returncode,result.stdout[-160:],result.stderr[-500:])
    if (folder/'trace.log').exists():print((folder/'trace.log').read_text(encoding='utf8'))
    assert result.returncode==0
with tempfile.TemporaryDirectory(prefix='声线_') as d:
    dest=Path(d)
    source=str(root/'testdata/overlap.mov')
    work(dest,action='probe',src=source)
    work(dest,action='analyze',src=source,track=0,count=2)
    m=Mix(dest)
    print(m.regions)
    m.close()
    for ext in ['mkv','mp4','mov']:
        out=dest/('视频.'+ext)
        work(dest,action='export',folder=d,dest=str(out),muted=[0],background=True,separate=True)
        verify(d,out)
    copy=dest/'原片.mov'
    work(dest,action='export',folder=d,dest=str(copy),muted=[],background=True,separate=True)
    assert copy.read_bytes()==Path(source).read_bytes()
    print('PASS')
