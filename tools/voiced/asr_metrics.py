"""Offline quality measurements and optional opt-in utterance capture; no device access."""
import json
from pathlib import Path
import re
import wave

import numpy as np


def audio_metrics(samples):
    samples = np.asarray(samples, dtype=np.float32)
    return dict(duration_s=len(samples)/16000, rms=float(np.sqrt(np.mean(samples*samples))) if len(samples) else 0.,
                peak=float(np.max(np.abs(samples))) if len(samples) else 0.,
                clipped_fraction=float(np.mean(np.abs(samples) >= .999)) if len(samples) else 0.)


def save_sample(directory, utterance_id, samples, metadata):
    if not re.fullmatch(r'[a-f0-9]{32}', utterance_id):
        raise ValueError('invalid utterance id')
    root = Path(directory).expanduser(); root.mkdir(parents=True, exist_ok=True)
    path = root/(utterance_id + '.wav')
    pcm = (np.clip(samples, -1., 32767/32768)*32768).astype('<i2')
    with path.open('xb') as handle:
        with wave.open(handle, 'wb') as wav:
            wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
            wav.writeframes(pcm.tobytes())
    with (root/(utterance_id + '.json')).open('x', encoding='utf-8') as file:
        json.dump({**metadata, 'utterance_id': utterance_id, 'audio': path.name,
                   'audio_metrics': audio_metrics(samples)}, file, ensure_ascii=False, indent=2, allow_nan=False)


def edit_distance(reference, hypothesis):
    row = list(range(len(hypothesis)+1))
    for i, left in enumerate(reference, 1):
        new = [i]
        for j, right in enumerate(hypothesis, 1):
            new.append(min(new[-1]+1, row[j]+1, row[j-1]+(left != right)))
        row = new
    return row[-1]
