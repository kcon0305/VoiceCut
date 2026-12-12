"""Prepare a local checkout. The desktop application itself does not use the network."""
import argparse
import gzip
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
ASSET = "https://api.github.com/repos/k2-fsa/sherpa-onnx/releases/assets/"
HF = "https://huggingface.co/"
FILES = {
    "models/model.onnx": (
        "220ad67ca923bef2fa91f2390c786097bf305bceb5e261d4af67b38e938e1079",
        [HF + "csukuangfj/sherpa-onnx-pyannote-segmentation-3-0/resolve/9403a6902bb58e3d5ae8c7e77c3422de279db2e0/model.onnx"]),
    "models/speaker.onnx": (
        "f1ee61be04000b50392a63442e5dd9feaea7e81dddd494d3647cf1c3d88a1498",
        [RELEASE + "speaker-recongition-models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx",
         ASSET + "766772087"]),
    "models/UVR-MDX-NET-Inst_HQ_3.onnx": (
        "c207b845d51dc1303c543503f6f5a8b596da5d7de97bead77b3e16ec38e8d5b3",
        [RELEASE + "source-separation-models/UVR-MDX-NET-Inst_HQ_3.onnx", ASSET + "259663166"]),
    "models/overlap.onnx": (
        "22185d8e13bf5251c0eeab09e52099ac76c063cd9a5e5df1f5c242f535f6f151",
        [HF + "welcomyou/convtasnet-libri2mix-16k-onnx/resolve/da50e0fa7789356790994bc898290134fef5d42d/convtasnet_16k.onnx"]),
    "bin/ffmpeg.exe": (
        "04e1307997530f9cf2fe35cba2ca7e8875ca91da02f89d6c7243df819c94ad00",
        ["https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/ffmpeg-win32-x64.gz",
         "https://api.github.com/repos/eugeneware/ffmpeg-static/releases/assets/316528798"]),
    "bin/ffprobe.exe": (
        "4303ec85855340689b1f8aa5d9c1dc06ef3e3090682de3034edc3fca2b0798d5",
        ["https://raw.githubusercontent.com/joshwnj/ffprobe-static/73b68af853c51b29037dccb9a4267d4342a6aa6a/bin/win32/x64/ffprobe.exe",
         "https://unpkg.com/ffprobe-static@3.1.0/bin/win32/x64/ffprobe.exe"]),
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(name, sha, urls, offline=False):
    dest = ROOT / name
    if dest.exists():
        if digest(dest) != sha:
            raise SystemExit(f"SHA-256 mismatch: {dest}. Move it aside and retry.")
        print("OK", name)
        return dest
    if offline:
        raise SystemExit(f"Missing: {name}")
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        part = Path(folder) / "download"
        for url in urls:
            print("Downloading", url, flush=True)
            try:
                request = Request(url, headers={"Accept": "application/octet-stream", "User-Agent": "VoiceCut/1.0"})
                with urlopen(request, timeout=60) as response, part.open("wb") as output:
                    source = gzip.GzipFile(fileobj=response) if name=="bin/ffmpeg.exe" else response
                    shutil.copyfileobj(source, output)
                if digest(part) != sha:
                    raise ValueError("SHA-256 mismatch")
                part.rename(dest)
                return dest
            except (OSError, EOFError, ValueError) as error:
                print(error)
    raise SystemExit(f"Failed: {name}. Check network access and retry.")


def fixtures(offline):
    import numpy as np
    sample = prepare("testdata/1-two-speakers-en.wav",
                     "f1c877dc01595e28be7147bf2fe38e5268147a868bf3fdb5c37b97f5940e21f3",
                     [RELEASE + "speaker-segmentation-models/1-two-speakers-en.wav", ASSET + "197191632"], offline)
    ff = [ROOT/"bin/ffmpeg.exe", "-v", "error", "-n", "-f", "lavfi", "-i"]
    folder = sample.parent
    if not (folder/"overlap.mov").exists():
        y = np.fromfile(sample, dtype="<i2", offset=44) / 32768
        mix = np.concatenate([y, .5*(y[24000:107200]+y[147200:230400])]).astype("<f4")
        subprocess.run(ff+["color=c=0x17283e:size=640x360:rate=24:duration=21.2",
                           "-f","f32le","-ar","16000","-ac","1","-i","pipe:0","-c:v","libx264",
                           "-preset","veryfast","-ar","44100","-c:a","alac",folder/"overlap.mov"],
                       input=mix.tobytes(), check=True)
    if not (folder/"双人.mp4").exists():
        subprocess.run(ff+["testsrc2=size=640x360:rate=25:duration=16","-i",sample,"-c:v","libx264",
                           "-preset","veryfast","-ar","48000","-ac","2","-c:a","aac",folder/"双人.mp4"],check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify offline without downloading")
    parser.add_argument("--fixtures", action="store_true", help="also prepare test videos")
    args = parser.parse_args()
    for name, (sha, urls) in FILES.items():
        prepare(name, sha, urls, args.check)
    if args.fixtures:
        fixtures(args.check)
