from audio import Mix, HOME
import subprocess, numpy as np, sys
from pathlib import Path
def ff(src,*args):
    return subprocess.check_output([HOME/'bin/ffmpeg.exe','-v','error','-i',src,*args,'-'])
def digest(src):
    return ff(src,'-map','0:V:0','-c:v','copy','-f','hash')
def verify(workspace, *exports):
    m = Mix(workspace)
    src=m.info["source"]
    print(m.regions)
    expected=m.read(0,m.length,[0])
    for path in exports:
        print(path,digest(path))
        assert digest(src)==digest(path)
        samples=np.frombuffer(ff(path,'-map','0:a:0','-f','f32le'),np.float32).reshape(-1,m.channels)
        assert samples.shape==m.raw.shape,(m.raw.shape,samples.shape)
        print('max error',np.max(abs(samples-np.clip(expected,-1,1))))
        assert np.max(abs(samples-np.clip(expected,-1,1)))<1e-6
        for a,b,ids,_ in m.regions:
            if len(ids)!=1: continue
            db=20*np.log10((1e-9+samples[a:b].std())/(1e-9+m.raw[a:b].std()))
            print(ids,round(db,2))
            if 0 not in ids:assert abs(db)<.005
if __name__=='__main__':
    verify(*sys.argv[1:])
