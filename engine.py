"""Offline worker. One job per process isolates native codecs and inference runtimes."""
import json
import os
import shutil
import subprocess
import traceback
import uuid
from pathlib import Path
import numpy as np
from audio import HOME, Mix, spans

MODELS = HOME / 'models'
BIN = HOME / 'bin'


def progress(percent, title):
    print(json.dumps([int(percent), title]), flush=True)
    if Path('cancel').exists():
        raise InterruptedError()


def command(name, *args):
    with open('stderr.log', 'wb') as log, open('stdout.log', 'wb') as output:
        proc = subprocess.Popen([BIN/(name+'.exe'), '-v', 'error', *args],
                                stdin=subprocess.DEVNULL, stdout=output, stderr=log,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        while proc.poll() is None:
            if Path('cancel').exists():
                proc.kill()
                proc.wait()
                raise InterruptedError()
            try:
                proc.wait(timeout=.2)
            except subprocess.TimeoutExpired:
                pass
    if proc.returncode:
        raise RuntimeError(Path('stderr.log').read_text('utf8', errors='replace')[-900:] or '媒体读取失败，请检查文件。')
    return Path('stdout.log').read_text('utf8', errors='replace')


def probe(src):
    result = json.loads(command('ffprobe', '-show_streams', '-show_format', '-of', 'json', src))
    videos = [v for v in result['streams'] if v['codec_type']=='video' and not v.get('disposition',{}).get('attached_pic')]
    audios = [v for v in result['streams'] if v['codec_type']=='audio']
    if not videos or not audios:
        raise ValueError('请导入包含画面和声音的视频文件。')
    video = videos[0]
    return dict(video=video['index'], codec=video.get('codec_name','?').upper(),
                size=f"{video['width']} × {video['height']}", duration=float(result['format'].get('duration',0)),
                tracks=[dict(index=a['index'], rate=int(a['sample_rate']), channels=int(a['channels']),
                             name=f"{i+1}  ·  {a.get('tags',{}).get('language','')}  {a.get('codec_name','').upper()}  {a['channels']} 声道")
                        for i,a in enumerate(audios)])


def identify(s, samples, count):
    cfg = s.OfflineSpeakerDiarizationConfig(
        s.OfflineSpeakerSegmentationModelConfig(
            s.OfflineSpeakerSegmentationPyannoteModelConfig(str(MODELS/'model.onnx'), .1), 3),
        s.SpeakerEmbeddingExtractorConfig(str(MODELS/'speaker.onnx'), 4),
        s.FastClusteringConfig(count or -1, .60), .16, .22)
    if not cfg.validate():
        raise RuntimeError('无法加载说话人识别模型，请检查程序目录。')
    detector = s.OfflineSpeakerDiarization(cfg)
    last = -1
    def update(done, total):
        nonlocal last
        value = int(6+30*done/max(1,total))
        if value != last:
            last = value
            print(json.dumps([value,'正在识别说话人']), flush=True)
        return int(Path('cancel').exists())
    result = detector.process(samples, update)
    progress(36, '正在整理发言片段')
    names, segments = {}, []
    for seg in result.sort_by_start_time():
        who = names.setdefault(seg.speaker, len(names))
        segments.append((seg.start, seg.end, who))
    return segments


def vocals(s, raw, rate):
    import soxr
    sep = s.OfflineSourceSeparation(s.OfflineSourceSeparationConfig(
        s.OfflineSourceSeparationModelConfig(
            uvr=s.OfflineSourceSeparationUvrModelConfig(str(MODELS/'UVR-MDX-NET-Inst_HQ_3.onnx')), num_threads=4)))
    voice = np.memmap('voice', 'float32', 'w+', shape=raw.shape)
    for a in range(0, len(raw), rate*21):
        progress(37+53*a/len(raw), '正在分离人声与背景声')
        b = min(a+rate*21, len(raw))
        l, h = max(0,a-rate), min(len(raw),b+rate)
        x = soxr.resample(raw[l:h],rate,44100)
        if x.shape[1] == 1:
            x = np.repeat(x,2,axis=1)
        x = np.pad(x, ((0,max(0,44100-len(x))),(0,0)))
        out = sep.process(44100, np.ascontiguousarray(x.T))
        # UVR Inst_HQ_3 returns the instrumental first, then the vocal residual.
        v = np.asarray(out.stems[1].data, 'f').T[:, :raw.shape[1]]
        y = soxr.resample(v, out.sample_rate, rate)
        if len(y) < h-l:
            y = np.pad(y, ((0,h-l-len(y)),(0,0)))
        voice[a:b] = y[a-l:b-l]
    voice.flush()
    return voice


def split_pairs(s, voice, rate, regions):
    pairs = [r for r in regions if len(r[2]) == 2 and r[1]-r[0] >= rate*.12]
    if not pairs:
        return
    import soxr
    import onnxruntime as ort
    cfg = ort.SessionOptions()
    cfg.intra_op_num_threads = 3
    net = ort.InferenceSession(str(MODELS/'overlap.onnx'), cfg, providers=['CPUExecutionProvider'])
    encoder = s.SpeakerEmbeddingExtractor(s.SpeakerEmbeddingExtractorConfig(str(MODELS/'speaker.onnx'), 3))
    def mono(a,b):
        return soxr.resample(voice[a:b].mean(axis=1),rate,16000)
    def embedding(x):
        if len(x)<8000 or x.std()<.0001:
            return None
        stream = encoder.create_stream()
        stream.accept_waveform(16000, x)
        stream.input_finished()
        if not encoder.is_ready(stream):
            return None
        vec = np.array(encoder.compute(stream))
        return vec / max(np.linalg.norm(vec),1e-8)
    refs = {}
    for who in set(k for r in pairs for k in r[2]):
        solo = sorted(((a,b) for a,b,ids,_ in regions if ids==[who]),key=lambda t:t[0]-t[1])
        if solo:
            refs[who] = embedding(np.concatenate([mono(a,min(b,a+rate*4)) for a,b in solo[:3]]))
    with open('pair','wb') as f:
        for i, r in enumerate(pairs):
            progress(90+8*i/len(pairs),'正在区分重叠人声')
            a,b,(u,v),_ = r
            if refs.get(u) is None or refs.get(v) is None:
                continue
            mark = f.tell()
            for start in range(a,b,rate*5):
                stop = min(start+rate*5,b)
                left, right = max(0,start-rate), min(len(voice),stop+rate)
                x = mono(left,right)
                sources = net.run(None, {net.get_inputs()[0].name:x[None]})[0][0]
                e1,e2 = map(embedding, sources)
                if e1 is None or e2 is None:
                    break
                score = float((e1-e2) @ (refs[u]-refs[v]))
                if not np.isfinite(score) or abs(score)<.08:
                    break
                first, second = sources if score>0 else sources[::-1]
                # Complementary time-frequency masks retain the stereo mix and sample rate.
                part = masked_voice(voice[left:right], first, second, rate)
                part[start-left:stop-left].tofile(f)
            else:
                r[3] = mark//(4*voice.shape[1])
                continue
            f.seek(mark)
            f.truncate()


def masked_voice(x, first, second, rate):
    import soxr
    window = 4*max(16,round(rate*.008))
    hop = window//4
    win = np.hanning(window).astype('f')
    def spectrum(signal):
        data = np.pad(signal[:len(x)], (window,window+max(0,len(x)-len(signal))))
        return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(data,window)[::hop]*win)
    a,b = [np.abs(spectrum(soxr.resample(w,16000,rate))) for w in (first,second)]
    mask = a/(a+b+1e-10)
    high = int(window*7600/rate)
    if high < mask.shape[1]:
        mask[:,high:] = (a.sum(1)/(a+b+1e-10).sum(1))[:,None]
    out = np.empty_like(x)
    for ch in range(x.shape[1]):
        blocks = np.fft.irfft(spectrum(x[:,ch])*mask)*win
        y = np.zeros(len(x)+2*window)
        for i,block in enumerate(blocks):
            y[i*hop:i*hop+window] += block
        out[:,ch] = y[window:window+len(x)] / 1.5
    return out


def analyze(src, track, count):
    import sherpa_onnx as s
    progress(1,'正在读取视频信息')
    info = probe(src)
    audio = info['tracks'][track]
    rate, channels = audio['rate'], audio['channels']
    if channels not in (1,2):
        raise ValueError('这条音轨是多声道。当前支持单声道和立体声，请选择其他音轨。')
    if shutil.disk_usage('.').free < info['duration']*rate*channels*9 + 200_000_000:
        raise ValueError('临时磁盘空间不足，请清理系统盘空间后重试。')
    progress(3,'正在读取原始音轨')
    command('ffmpeg','-y','-copyts','-start_at_zero','-i',src,'-map',f"0:{audio['index']}",
            '-af','aresample=async=1:first_pts=0','-f','f32le','raw',
            '-map',f"0:{audio['index']}",'-af','aresample=16000:async=1:first_pts=0','-ac','1','-f','f32le','mono')
    raw = np.memmap('raw','float32','r').reshape(-1,channels)
    signal = np.fromfile('mono','float32')
    Path('mono').unlink()
    if len(signal) < 8000:
        raise ValueError('音轨过短，无法可靠识别人声。')
    progress(6,'正在识别说话人')
    segments = identify(s, signal, count)
    del signal
    regions = spans(segments,len(raw),rate)
    if not regions:
        raise ValueError('未检测到清晰的说话声。请检查所选音轨。')
    voice = vocals(s,raw,rate)
    split_pairs(s,voice,rate,regions)
    progress(99,'正在绘制声线')
    info.update(rate=rate, channels=channels, regions=regions, track=track, segments=segments,
                duration=max(info['duration'], len(raw)/rate), source=src, stamp=stamp(src))
    # Small peak index keeps timeline painting independent of program duration.
    step = max(1,(len(raw)+11999)//12000)
    peaks = np.array([np.abs(voice[i:i+step]).max() for i in range(0,len(raw),step)])
    info.update(peaks=(peaks/max(.0001,float(peaks.max()))).tolist(),step=step)
    Path('info.json').write_text(json.dumps(info), 'utf8')


def stamp(path):
    stat = Path(path).stat()
    return [stat.st_size,stat.st_mtime_ns]


def export(folder, dest, muted, background, separate):
    mix = Mix(folder)
    info = mix.info
    src, path = Path(info['source']), Path(dest)
    if stamp(src) != info['stamp']:
        raise ValueError('源视频已更改，请重新导入。')
    if path.exists():
        raise ValueError('目标文件已存在，请选择新文件名。')
    tmp = path.with_name('.'+uuid.uuid4().hex+path.suffix)
    try:
        if not muted:
            with open(src,'rb') as input_file, open(tmp,'xb') as output:
                while data := input_file.read(4*1024*1024):
                    progress(98*input_file.tell()/info['stamp'][0], '正在原样复制视频')
                    output.write(data)
        else:
            if path.suffix.lower() not in ('.mp4','.mkv','.mov'):
                raise ValueError('请选择 MP4、MOV 或 MKV。')
            with open('render.f32','wb') as output:
                for a in range(0,mix.length,mix.rate*4):
                    progress(4+56*a/mix.length,'正在合成音轨')
                    x = mix.read(a,min(mix.length,a+mix.rate*4),muted,background,separate)
                    np.clip(x,-1,1,out=x).tofile(output)
            codec = 'flac' if path.suffix.lower()=='.mkv' else 'alac'
            progress(62,'正在复制原画面并封装无损音频')
            command('ffmpeg','-n','-copyts','-start_at_zero','-i',src,'-f','f32le','-ar',str(mix.rate),
                    '-ac',str(mix.channels),'-i','render.f32','-map',f"0:{info['video']}",'-map','1:a:0',
                    '-map_metadata','0','-map_chapters','0','-c:v','copy','-c:a',codec,
                    '-sample_fmt','s32' if codec=='flac' else 's32p',tmp)
            progress(97,'正在检查导出文件')
            check = probe(tmp)
            if (check['size'],check['codec']) != (info['size'],info['codec']) or check['tracks'][0]['rate'] != mix.rate:
                raise RuntimeError('导出文件校验失败，请尝试其他封装格式。')
        progress(99,'正在保存')
        tmp.rename(path)  # On Windows rename refuses to replace existing files.
    finally:
        tmp.unlink(missing_ok=True)
        Path('render.f32').unlink(missing_ok=True)


def run():
    try:
        job = json.loads(Path('job.json').read_text('utf8'))
        action = job.pop('action')
        if action=='probe':
            Path('probe.json').write_text(json.dumps(probe(job['src'])),'utf8')
        elif action=='analyze':
            analyze(**job)
        elif action=='export':
            export(**job)
        else:
            raise ValueError(action)
    except InterruptedError:
        return 2
    except Exception as err:
        Path('error.txt').write_text(str(err) or type(err).__name__, 'utf8')
        Path('trace.log').write_text(traceback.format_exc(),'utf8')
        return 1
    return 0
