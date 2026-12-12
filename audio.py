"""Sample-accurate edit list shared by the preview and lossless render."""
import bisect
import json
import sys
from pathlib import Path
import numpy as np

HOME = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def spans(segments, frames, rate):
    events = {}
    for t0, t1, who in segments:
        a, b = max(0, round(t0 * rate)), min(frames, round(t1 * rate))
        if a >= b:
            continue
        events.setdefault(a, []).append((who, 1))
        events.setdefault(b, []).append((who, -1))
    counts, result, prev = {}, [], 0
    for pos in sorted(events):
        active = sorted(k for k, n in counts.items() if n > 0)
        if active:
            result.append([prev, pos, active, -1])
        for who, delta in events[pos]:
            counts[who] = counts.get(who, 0) + delta
        prev = pos
    # Extend speech into silence only. Never pad across another person's speech.
    for i, seg in enumerate(result):
        lower = result[i-1][1] if i else 0
        upper = result[i+1][0] if i+1 < len(result) else frames
        if len(seg[2]) == 1:
            seg[0] = max(lower, seg[0] - int(rate * .09))
            seg[1] = min(upper, seg[1] + int(rate * .12))
    return result


class Mix:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.info = json.loads((self.folder/'info.json').read_text('utf8'))
        self.rate, self.channels = self.info['rate'], self.info['channels']
        self.regions = self.info['regions']
        self.ends = [r[1] for r in self.regions]
        self.raw, self.voice, self.pair = [self.load(n) for n in ('raw', 'voice', 'pair')]
        self.length = len(self.raw)

    def load(self, name):
        path = self.folder / name
        if path.is_file() and path.stat().st_size:
            return np.memmap(path, 'float32', 'r').reshape(-1, self.channels)

    def close(self):
        self.raw = self.voice = self.pair = None

    def read(self, start, stop, muted, background=True, separate=True, solo=None):
        out = self.raw[start:stop].copy() if solo is None else np.zeros_like(self.raw[start:stop])
        if not muted and solo is None:
            return out
        fade = max(1, round(.009 * self.rate))
        for i in range(bisect.bisect_right(self.ends, start), len(self.regions)):
            a, b, ids, offset = self.regions[i]
            if a >= stop:
                break
            selected = [k for k in ids if k in muted] if solo is None else [solo] if solo in ids else []
            if not selected:
                continue
            l, h = max(start, a), min(stop, b)
            signal = self.voice[l:h]
            if len(selected) != len(ids):
                if offset < 0 or not separate:
                    if solo is None:
                        continue  # Unresolved overlap stays intact.
                else:
                    first = self.pair[offset+l-a:offset+h-a]
                    signal = first if selected[0] == ids[0] else signal - first
            elif not background and solo is None:
                signal = self.raw[l:h]
            # Use absolute sample bounds so seeks and render chunk sizes are interchangeable.
            gain = np.ones(h-l, 'f')
            if l < a+fade:
                n = min(h, a+fade)-l
                gain[:n] = np.arange(l-a, l-a+n) / fade
            if h > b-fade:
                n = h-max(l, b-fade)
                gain[-n:] = np.minimum(gain[-n:], np.arange(b-h+n, b-h, -1) / fade)
            dest = out[l-start:h-start]
            if solo is None:
                dest -= signal * gain[:, None]
            else:
                dest[:] = signal * gain[:, None]
        return out
