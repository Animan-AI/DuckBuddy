# -*- coding: utf-8 -*-
"""voiced, part 1: Xiaobai's ears, offline (P2 of docs/project/duck-life-roadmap-20261014-CN.md).

Always listening, no wake word: silero VAD cuts each utterance out of the mic stream, SenseVoice-Small
(int8, sherpa-onnx, on the OPi's CPU) transcribes it, and the text goes to lifed as an event. Its name
in the sentence ("小白", and what ASR hears for it) is a call — the duck turns and answers — and opens
a conversation in lifed, inside which what is said is for the duck without the name (`named` on each
`say`; voiced's own 8 s `addressed` window is kept for older lifeds).

Adapted from WaliRobot's `brain/wali/hearing.py` (same models, same lessons: copy a VAD segment before
popping it, transcribe on its own thread so the mic loop never stalls, restart arecord when it dies,
drop segments too quiet to be speech).

    ~/voiced/.venv/bin/python hearing.py [--mic plughw:CARD=aic3104,DEV=0] [--models ~/models/asr-sensevoice]
    ~/voiced/.venv/bin/python hearing.py --wav test.wav     # transcribe one 16 kHz wav and exit
"""
import argparse
import json
import inspect
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
from uuid import uuid4

import numpy as np
try:
    import sherpa_onnx
except ImportError:
    sherpa_onnx = None  # pure routing/metrics tests do not require the ASR runtime

import doa
from stereo import FACTOR, FS_IN, Decimator, HighPass, Ring
from transcript import Corrector
from asr_metrics import audio_metrics, save_sample
from correction_backend import PyCorrectorBackend

# who the duck is (its name, its character) comes from its persona: tools/persona, ~/persona on the robot
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "persona"))
from persona import load as load_persona  # noqa: E402

PERSONA = load_persona()
NAME = PERSONA.name
# what SenseVoice writes for the name when it mishears it (the persona's list: for 小白, 小拜 / 晓白 / ...)
NAME_ALIASES = PERSONA.name_aliases
with open(PERSONA.source, encoding="utf-8") as _profile:
    ISOLATED_ALIASES = json.load(_profile).get("_isolated_wake_aliases", {}).get(NAME, ())
ADDRESSED_S = 8.0          # after a call, speech is for the duck this long
# 0.5 cut "小白" short to 0.7 s, heard as "喂" (2026-10-14: servo and fan noise at RMS 0.026, a voice
# at 1 m only ~0.08); 0.35 keeps the whole word
VAD_THRESHOLD = 0.35
PGA_CAPTURE = 80           # codec capture gain, 0.5 dB steps (+40.0 dB: calibrated for high-sensitivity stereo mics with >6 dB headroom)
VAD_MIN_SILENCE = 0.35
VAD_MIN_SPEECH = 0.25
VAD_MAX_SPEECH = 12.0
MIN_RMS = 0.006
# VAD opens late on a soft onset: alone, "小白" was cut to 0.7 s and heard as "这班" / "喂". Each
# segment is re-cut from the raw stream with this much before and after it.
PRE_ROLL_S, POST_ROLL_S = 0.25, 0.1
# The VAD listens through a neural denoiser (GTCRN, sherpa-onnx, 0.5 MB). Pure 100% GTCRN can over-suppress
# soft unvoiced initial consonants ("小白" -> "拜白", "开饭" -> "派饭"), whereas a sample-aligned 78% GTCRN +
# 22% 85Hz-highpassed dry blend cuts room/servo noise by ~16 dB while preserving clean initial consonants,
# and speech-active utterance AGC normalizes quiet/far speech to SenseVoice's -20.4 dBFS sweet spot.
DENOISER = "gtcrn_simple.onnx"
DENOISE_ASR_WET = 0.78
ASR_TARGET_RMS = 0.095
ASR_MAX_GAIN = 6.0
HISTORY_S = 30.0             # quieter segments are noise, not fed to ASR (raise if it hallucinates)
MIN_CHARS = 1
# Gate on denoised VAD segment energy (steady quiet room denoised floor ~0.0007; far 2-3 m voice >=0.012).
DN_MIN_RMS = 0.0065
# What ASR makes of noise and murmurs: an utterance that is only these (and punctuation) is dropped.
FILLERS = {"嗯", "嗯嗯", "啊", "啊啊", "哦", "噢", "喔", "呃", "额", "唉", "哎", "诶", "欸", "哈", "嘿", "我", "没",
           "oh", "ok", "okay", "yeah", "yes", "no", "hmm", "mm", "uh", "um", "ah", "the", "i", "so"}
PUNCT_RE = re.compile(r"[\s，,。.！!？?、~～…:：;；\"'“”‘’()（）-]+")
CJK_RE = re.compile(r"[一-鿿]")
# short non-Chinese utterances that are real words to the duck (SenseVoice writes 拜拜 as "88")
KEEP = {"88", "886", "bye", "byebye", "hello", "hi"}
STATS_S = 600.0              # how often the drop counts go to the log
TAG_RE = re.compile(r"<\|[^|]*\|>")
LIFED = "/tmp/lifed.sock"
DUCKLIFE = os.environ.get("DUCKLIFE_SOCKET", "/tmp/ducklife.sock")
# The direction of what is heard (docs/project/attention-gaze-design-20261018-CN.md §1.1): the two head
# mics come in as 48 kHz stereo; the last STEREO_S of it stays, so each VAD segment's span - and the
# NOISE_S of noise before it, for the fan's bins - can be cut out for doa.py. A direction this unsure
# is sent as unknown (yaw 0, dir_ok false).
STEREO_S = 14.0
NOISE_S = 0.5
DIR_MIN_CONF = 0.35
CHUNK_FRAMES = 1536            # 32 ms of 48 kHz stereo per read


def log(msg):
    t = time.time()
    print(time.strftime("%H:%M:%S", time.localtime(t)) + f".{int(t % 1 * 1000):03d}", msg, flush=True)


def make_recognizer(d, language='zh', hr_lexicon=None, hr_rule_fsts=None):
    if sherpa_onnx is None:
        raise RuntimeError('sherpa_onnx is required to transcribe audio')
    options = dict(model=f"{d}/model.int8.onnx", tokens=f"{d}/tokens.txt", num_threads=2, use_itn=True, language=language)
    if hr_lexicon or hr_rule_fsts:
        if not hr_lexicon or not hr_rule_fsts:
            raise ValueError('native homophone replacement needs both lexicon and rule FSTs')
        for path in [hr_lexicon, *hr_rule_fsts.split(',')]:
            if not os.path.isfile(os.path.expanduser(path)):
                raise ValueError(f'native homophone resource missing: {path}')
        factory = sherpa_onnx.OfflineRecognizer.from_sense_voice
        parameters = inspect.signature(factory).parameters
        if 'hr_lexicon' not in parameters and not any(p.kind == p.VAR_KEYWORD for p in parameters.values()):
            raise ValueError('installed sherpa_onnx does not support SenseVoice homophone replacement')
        options.update(hr_lexicon=os.path.expanduser(hr_lexicon),
                       hr_rule_fsts=','.join(os.path.expanduser(p) for p in hr_rule_fsts.split(',')))
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(**options)


def load_asr(args):
    if getattr(args, 'asr', 'sensevoice') == 'qwen3-asr':
        folder = os.path.expanduser(args.asr_model_dir)
        return sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
            conv_frontend=os.path.join(folder, 'conv_frontend.onnx'),
            encoder=os.path.join(folder, 'encoder.int8.onnx'),
            decoder=os.path.join(folder, 'decoder.int8.onnx'),
            tokenizer=os.path.join(folder, 'tokenizer'), num_threads=2, provider='cpu')
    return make_recognizer(args.models, getattr(args, 'language', 'zh'),
                           getattr(args, 'hr_lexicon', None), getattr(args, 'hr_rule_fsts', None))


def make_vad(d):
    c = sherpa_onnx.VadModelConfig()
    c.silero_vad.model = f"{d}/silero_vad.onnx"
    c.silero_vad.threshold = VAD_THRESHOLD
    c.silero_vad.min_silence_duration = VAD_MIN_SILENCE
    c.silero_vad.min_speech_duration = VAD_MIN_SPEECH
    c.silero_vad.max_speech_duration = VAD_MAX_SPEECH
    c.sample_rate = 16000
    return sherpa_onnx.VoiceActivityDetector(c, buffer_size_in_seconds=30)


def make_denoiser(d):
    path = f"{d}/{DENOISER}"
    if not os.path.exists(path):
        return None
    return sherpa_onnx.OnlineSpeechDenoiser(sherpa_onnx.OnlineSpeechDenoiserConfig(
        model=sherpa_onnx.OfflineSpeechDenoiserModelConfig(
            gtcrn=sherpa_onnx.OfflineSpeechDenoiserGtcrnModelConfig(model=path))))


def make_offline_denoiser(d):
    path = f"{d}/{DENOISER}"
    if sherpa_onnx is None or not os.path.exists(path) or not hasattr(sherpa_onnx, "OfflineSpeechDenoiser"):
        return None
    return sherpa_onnx.OfflineSpeechDenoiser(sherpa_onnx.OfflineSpeechDenoiserConfig(
        model=sherpa_onnx.OfflineSpeechDenoiserModelConfig(
            gtcrn=sherpa_onnx.OfflineSpeechDenoiserGtcrnModelConfig(model=path))))


def enhance_for_asr(raw_samples, dn_samples=None, *, wet=DENOISE_ASR_WET,
                    target_rms=ASR_TARGET_RMS, max_gain=ASR_MAX_GAIN):
    """Blend sample-aligned neural-denoised speech with 85 Hz high-passed dry audio to preserve soft
    initial consonants, then normalize active voiced frames to SenseVoice's optimal operating RMS."""
    raw = np.asarray(raw_samples, dtype=np.float32)
    if len(raw) == 0:
        return raw, 1.0
    use_dn = (
        dn_samples is not None
        and wet > 0.0
        and len(dn_samples) > 0
    )
    if use_dn:
        dn = np.asarray(dn_samples, dtype=np.float32)
        m = min(len(raw), len(dn))
        w = float(np.clip(wet, 0.0, 1.0))
        mixed = raw.copy()
        mixed[:m] = w * dn[:m] + (1.0 - w) * raw[:m]
        env_src = dn[:m]
    else:
        mixed = raw.copy()
        env_src = mixed

    if target_rms <= 0.0:
        return mixed, 1.0

    # Estimate active speech RMS from 20 ms (320-sample) voiced frames rather than pre/post-roll silence.
    n_fr = len(env_src) // 320
    if n_fr >= 2:
        env_frames = env_src[:n_fr * 320].reshape(n_fr, 320)
        mix_frames = mixed[:n_fr * 320].reshape(n_fr, 320)
        env_rms = np.sqrt(np.mean(env_frames ** 2, axis=1))
        mix_rms = np.sqrt(np.mean(mix_frames ** 2, axis=1))
        thr = max(float(np.percentile(env_rms, 60)), float(np.max(env_rms)) * 0.30, 1e-4)
        sel = env_rms >= thr
        voiced_rms = float(np.sqrt(np.mean(mix_rms[sel] ** 2))) if np.any(sel) else float(np.sqrt(np.mean(mixed ** 2)))
    else:
        voiced_rms = float(np.sqrt(np.mean(mixed ** 2)))

    if voiced_rms < 1e-5:
        return mixed, 1.0
    gain = float(np.clip(target_rms / voiced_rms, 0.5, max(1.0, float(max_gain))))
    y = mixed * gain
    # Smooth tanh soft-knee limiter above 0.75 prevents hard digital clipping on sudden plosives.
    over = np.abs(y) > 0.75
    if np.any(over):
        y[over] = np.sign(y[over]) * (0.75 + 0.22 * np.tanh((np.abs(y[over]) - 0.75) / 0.22))
    return y.astype(np.float32), gain


QWEN_LANGUAGE_NAMES = {'zh':'Chinese', 'en':'English', 'ja':'Japanese', 'ko':'Korean', 'yue':'Cantonese'}


def transcribe(rec, samples, qwen_language=None):
    st = rec.create_stream()
    if qwen_language and qwen_language != 'auto':
        st.set_option('language', QWEN_LANGUAGE_NAMES[qwen_language])
    st.accept_waveform(16000, samples)
    rec.decode_stream(st)
    return TAG_RE.sub("", st.result.text).strip()


def noise_text(text, *, filter_short_non_cjk=True):
    """Whether a transcript is what noise sounds like: nothing but punctuation, filler syllables, or
    a short fragment with no Chinese in it (SenseVoice's language=auto turns hiss into "Okay." / "う")."""
    core = PUNCT_RE.sub("", text).lower()
    if not core or core in FILLERS:
        return True
    if core in KEEP:
        return False
    return filter_short_non_cjk and not CJK_RE.search(core) and len(core) <= 8


def _life_targets():
    targets = []
    if isinstance(DUCKLIFE, tuple):
        targets.append(DUCKLIFE)
    elif isinstance(DUCKLIFE, str) and DUCKLIFE and os.path.exists(DUCKLIFE):
        targets.append(DUCKLIFE)
    if LIFED and LIFED not in targets:
        targets.append(LIFED)
    return targets


def to_lifed(event):
    payload = (json.dumps({"jsonrpc": "2.0", "method": "life.event", "params": event},
                          ensure_ascii=False) + "\n").encode()
    last_err = None
    for target in _life_targets():
        try:
            if isinstance(target, tuple):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            else:
                s = socket.socket(socket.AF_UNIX)
            with s:
                s.settimeout(1.0)
                s.connect(target)
                s.sendall(payload)
                return
        except OSError as e:
            last_err = (target, e)
            continue
    if last_err is not None:
        log(f"life service unreachable ({last_err[0]}): {last_err[1]}")


def hearing_profile(path=None):
    """Read the small lifecycle signal, falling through to lifed if a stale ducklife socket refuses connect."""
    targets = _life_targets() if (path is None or path == LIFED) else [path]
    last_err = None
    for target in targets:
        try:
            if isinstance(target, tuple):
                conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            else:
                conn = socket.socket(socket.AF_UNIX)
            with conn:
                conn.settimeout(1.)
                conn.connect(target)
                conn.sendall(b'{"jsonrpc":"2.0","id":1,"method":"life.hearing_profile","params":{}}\n')
                with conn.makefile("rb") as stream:
                    reply = json.loads(stream.readline())
            return (reply.get("result") or {}).get("standby") is True
        except OSError as e:
            last_err = e
            continue
    if last_err is not None:
        raise last_err
    return False


class Recent(Ring):
    """The last `cap` samples of the stream, addressable by absolute sample index (VAD's `start`)."""

    def __init__(self, cap):
        super().__init__(cap,1)

    def add(self, x):
        super().add(np.asarray(x,dtype=np.float32).reshape(-1,1))

    def cut(self, a, b):
        return super().cut(a,b).ravel()


class Ears:
    def __init__(self, a):
        self.a = a
        backend = getattr(a, 'correction_backend', 'none')
        self.corrector = Corrector(NAME, NAME_ALIASES, getattr(a, 'corrections', None),
            isolated_aliases=ISOLATED_ALIASES,
            backend=None if backend == 'none' else PyCorrectorBackend(backend, getattr(a, 'correction_model', None)))
        self.addressed_until = 0.0
        self.stats = {"quiet": 0, "noise_text": 0, "heard": 0, 'decode_error': 0, 'queue_full': 0, 'capture_error': 0}
        self.stats_lock = threading.Lock()
        self.last_onset = 0.0
        self.stats_at = time.time()
        self.listen_only = getattr(a, 'listen_only', False)
        self.qwen = getattr(a, 'asr', 'sensevoice') == 'qwen3-asr'
        self.model_name = 'Qwen3-ASR-0.6B-int8' if self.qwen else 'SenseVoice-Small-int8'

    def emit(self, event):
        if not self.listen_only:
            to_lifed(event)

    def count(self, what):
        with self.stats_lock:
            self.stats[what] += 1
            if time.time() - self.stats_at >= STATS_S:
                log("last %.0f min: %s" % ((time.time() - self.stats_at) / 60, " ".join(f"{k} {v}" for k, v in self.stats.items())))
                self.stats = dict.fromkeys(self.stats, 0)
                self.stats_at = time.time()

    def heard(self, text, d=None, t_end=None, *, utterance_id=None, asr=None, transcript=None):
        """One utterance: a call if it names the duck, then (addressed or not) what was said. `d`: its
        direction (doa.Direction), or None; `t_end`: when the speech ended (wall seconds) - the tests time
        the duck's turn from it (duck-mind-tests T0)."""
        now = time.time()
        ok = d is not None and d.conf >= DIR_MIN_CONF
        where = {"yaw": round(d.yaw, 3) if ok else 0.0, "yaw_back": round(d.yaw_back, 3) if ok else None,
                 "dir_sigma": round(d.sigma, 3) if d else None, "dir_conf": round(d.conf, 2) if d else 0.0,
                 "dir_ok": ok, **({"t_end": round(t_end, 3)} if t_end else {})}
        transcript = self.corrector.process(text) if transcript is None else transcript
        named, rest = transcript['named'], transcript['text']
        provenance = {'utterance_id': utterance_id or uuid4().hex, 'raw_text': text,
                      'command_raw': transcript['command_raw'], 'corrections': transcript['corrections'], 'asr': asr or {}}
        provenance['correction_proposal'] = transcript['correction_proposal']
        if t_end is not None:
            provenance['asr'] = {**provenance['asr'], 'delivery_since_speech_end_s': now-t_end}
        if named:
            self.addressed_until = now + ADDRESSED_S
            self.emit({"type": "call", "text": text, **where, **provenance})
        addressed = now < self.addressed_until
        if rest:
            self.emit({"type": "say", "text": rest, "addressed": addressed, "named": named, **where, **provenance})
            if addressed:
                self.addressed_until = now + ADDRESSED_S     # a conversation keeps the window open
        side = (f"  from {np.degrees(d.yaw):+.0f} deg (or {np.degrees(d.yaw_back):+.0f}), conf {d.conf:.2f}"
                + ("" if ok else " - unsure") if d else "")
        ago = f"  (ended {now - t_end:.2f} s ago)" if t_end else ""
        log(f"heard: {text!r}{'  [to me]' if named or addressed else ''}{side}{ago}")

    def worker(self, q):
        rec = None
        while rec is None:
            try:
                rec = load_asr(self.a)
            except Exception as e:  # noqa: BLE001 - retry rather than die
                log(f"{self.model_name} failed to load, retrying in 5 s: {e!r}"[:160])
                time.sleep(5)
        log(f"{self.model_name} ready (listen_only={self.listen_only})")
        sample_seconds = getattr(self.a, 'sample_seconds', None)
        capture_until = None if sample_seconds is None else time.monotonic() + sample_seconds
        while True:
            segment = q.get()
            if segment is None:
                return
            samples, dn_rms, st, noise, t_end = segment[:5]
            dn_samples = segment[7] if len(segment) > 7 else None
            utterance_id = uuid4().hex
            rms = float(np.sqrt((samples ** 2).mean()))
            if rms < MIN_RMS or dn_rms < DN_MIN_RMS:
                log(f"segment {len(samples) / 16000:.1f} s too quiet (rms {rms:.3f}, denoised {dn_rms:.4f})")
                self.count("quiet")
                continue
            wet = float(getattr(self.a, 'denoise_wet', DENOISE_ASR_WET))
            asr_samples, agc_gain = enhance_for_asr(samples, dn_samples, wet=wet)
            asr_rms = float(np.sqrt((asr_samples ** 2).mean())) if len(asr_samples) else 0.0
            t0 = time.time()
            try:
                text = transcribe(rec, asr_samples, getattr(self.a, 'language', 'auto') if self.qwen else None)
            except Exception as e:
                self.count('decode_error')
                log(f'ASR segment failed; worker continues: {type(e).__name__}: {e}'[:180])
                continue
            metadata = {**audio_metrics(samples), 'language': getattr(self.a, 'language', 'zh'),
                        'model': self.model_name, 'backend_version': getattr(sherpa_onnx, '__version__', 'unknown'),
                        'channel': getattr(self.a, 'asr_channel', 'mix'), 'denoised_vad_rms': dn_rms,
                        'asr_input_rms': round(asr_rms, 4), 'agc_gain': round(agc_gain, 3), 'denoise_wet': wet,
                        'decode_s': time.time()-t0, 'since_speech_end_s': time.time()-t_end,
                        'transcript_stage': 'native_hr_output' if getattr(self.a, 'hr_lexicon', None) else 'asr_decoder'}
            if len(segment)>5:
                metadata.update(vad_start_wall=round(segment[5],3),vad_input=segment[6])
            t_correct = time.monotonic()
            transcript = self.corrector.process(text)
            metadata['correction_s'] = time.monotonic()-t_correct
            if getattr(self.a, 'samples_dir', None) and (capture_until is None or time.monotonic() < capture_until):
                try:
                    save_sample(self.a.samples_dir, utterance_id, samples,
                                {'asr': metadata, **transcript, 'reference': None})
                except (OSError, ValueError) as e:
                    self.count('capture_error')
                    log(f'ASR sample capture failed; recognition continues: {e}'[:180])
            if self.listen_only:
                log("dictation " + json.dumps({"raw_text":text, "id":utterance_id, **metadata}, ensure_ascii=False))
                continue
            if len(text) < MIN_CHARS:
                continue
            took = f"{len(samples) / 16000:.1f} s in {time.time() - t0:.2f} s (rms {rms:.3f}, denoised {dn_rms:.4f})"
            if noise_text(text, filter_short_non_cjk=not self.qwen and metadata['language']=='zh') and NAME not in text:
                log(f"noise {text!r}: {took}")
                self.count("noise_text")
                continue
            log(f"asr {took}")
            self.count("heard")
            d = None
            if len(st) >= int(0.1 * FS_IN):
                try:
                    d = doa.direction(st[:, 0], st[:, 1], FS_IN,
                                      noise=(noise[:, 0], noise[:, 1]) if len(noise) >= int(0.1 * FS_IN) else None)
                except Exception as e:  # noqa: BLE001 - a direction is a bonus; the words still count
                    log(f"direction failed: {e!r}")
            self.heard(text, d, t_end, utterance_id=utterance_id, asr=metadata, transcript=transcript)

    def keep_clock(self):
        """Hold the shared 48 kHz stream open with silence: the codec's playback and capture share
        one I2S clock, and when the last player closed it the mic read zeros (2026-10-14).
        Needs ~/.asoundrc's duck_out / duck_in (deploy/opi-dev/asoundrc)."""
        if not self.a.keep_alive:
            return
        cmd = ["aplay", "-q", "-D", self.a.keep_alive, "-f", "S16_LE", "-r", "48000", "-c", "2", "-t", "raw", "/dev/zero"]
        while True:
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            p.wait()
            log(f"clock keep-alive exited ({p.returncode}); restarting")
            time.sleep(2.0)

    def follow_listening_profile(self):
        while True:
            try:self.requested_standby=hearing_profile(LIFED)
            except (OSError,ValueError):pass
            time.sleep(2.)

    def run(self):
        self.requested_standby=False
        if not getattr(self.a,"listen_only",False):
            threading.Thread(target=self.follow_listening_profile,daemon=True).start()
        threading.Thread(target=self.keep_clock, daemon=True).start()
        time.sleep(0.5)
        vad = make_vad(self.a.models)
        if self.a.pga is not None:
            subprocess.run(["amixer", "-q", "-c", "aic3104", "cset", "name=PGA Capture Volume",
                            f"{self.a.pga},{self.a.pga}"], check=False)
        q = queue.Queue(maxsize=8)
        threading.Thread(target=self.worker, args=(q,), daemon=True).start()
        # 48 kHz stereo straight from the dsnoop: both mics for the direction, mixed and decimated here
        # (stereo.Decimator) for VAD and ASR - no ALSA plug resampling in between
        cmd = ["arecord", "-D", self.a.mic, "-f", "S16_LE", "-r", str(FS_IN), "-c", "2", "-t", "raw", "-B", "800000", "-q"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        denoiser = make_denoiser(self.a.models)
        log(f"listening on {self.a.mic} (VAD{' on denoised audio' if denoiser else ''} + {self.model_name}, pga {self.a.pga}, wet {getattr(self.a, 'denoise_wet', DENOISE_ASR_WET):.2f}, name {NAME})")
        buf = np.zeros(0, dtype=np.float32)
        hist = Recent(int(HISTORY_S * 16000))
        hist_dn = Recent(int(HISTORY_S * 16000))
        ring, dec, hpf = Ring(int(STEREO_S * FS_IN)), Decimator(), HighPass()
        pending = b""                 # a pipe read may end mid-frame: the rest waits for the next one
        was_speaking = False
        standby=False
        while True:
            data = proc.stdout.read(CHUNK_FRAMES * 4)
            if not data:
                log("arecord stopped; restarting the mic")
                proc.terminate()
                time.sleep(1.0)
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                vad.reset()
                denoiser = make_denoiser(self.a.models)
                was_speaking = False
                buf = np.zeros(0, dtype=np.float32)
                hist = Recent(int(HISTORY_S * 16000))
                hist_dn = Recent(int(HISTORY_S * 16000))
                ring, dec, hpf = Ring(int(STEREO_S * FS_IN)), Decimator(), HighPass()
                pending = b""
                continue
            if self.requested_standby!=standby and not was_speaking and vad.empty():
                standby=self.requested_standby
                # VAD sample offsets start again at zero; keep the raw histories in that epoch.
                vad.reset()
                if denoiser is not None:denoiser.reset()
                hpf.reset()
                hist=Recent(int(HISTORY_S*16000))
                hist_dn=Recent(int(HISTORY_S*16000))
                ring=Ring(int(STEREO_S*FS_IN))
                buf=np.zeros(0,dtype=np.float32)
                log("listening profile: "+("standby, raw VAD" if standby else "active"))
            data = pending + data
            whole = len(data) - len(data) % 4
            data, pending = data[:whole], data[whole:]
            if not data:
                continue
            st = np.frombuffer(data, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0
            ring.add(st)
            channel = getattr(self.a, 'asr_channel', 'mix')
            raw = hpf.process(dec.process(st.mean(axis=1) if channel == 'mix' else st[:, 0 if channel == 'left' else 1]))
            hist.add(raw)                         # 85 Hz high-passed 16 kHz audio; indices line up with GTCRN/VAD (0-sample lag)
            heard = raw if standby or denoiser is None else np.asarray(denoiser.run(raw, 16000).samples, dtype=np.float32)
            hist_dn.add(heard)
            buf = np.concatenate([buf, heard])
            while len(buf) >= 512:
                vad.accept_waveform(buf[:512])
                buf = buf[512:]
            # someone starts talking: tell lifed now, so in a conversation it looks at them while
            # they talk rather than after (lifed knows whether it is in one)
            speaking = vad.is_speech_detected()
            if speaking and not was_speaking and time.time() - self.last_onset > 1.5:
                self.last_onset = time.time()
                threading.Thread(target=self.emit, args=({"type": "hearing", "t": round(self.last_onset, 3)},),
                                 daemon=True).start()
            was_speaking = speaking
            while not vad.empty():
                start, seg = vad.front.start, np.asarray(vad.front.samples, dtype=np.float32).copy()
                vad.pop()
                n = len(seg)
                dn_rms = float(np.sqrt((seg ** 2).mean())) if n else 0.0
                a16, b16 = start - int(PRE_ROLL_S * 16000), start + n + int(POST_ROLL_S * 16000)
                samples = hist.cut(a16, b16)
                if len(samples) / 16000 < 0.3:
                    continue
                dn_cut = None if (standby or denoiser is None) else hist_dn.cut(a16, b16)
                st_seg = ring.cut(a16 * FACTOR, b16 * FACTOR)
                # when the speech ended, in wall time: the samples heard since its end, back from now
                t_end = time.time() - (hist_dn.total - (start + n)) / 16000.0
                noise = ring.cut((a16 - int(NOISE_S * 16000)) * FACTOR, (a16 - int(0.05 * 16000)) * FACTOR)
                try:
                    q.put_nowait((samples, dn_rms, st_seg, noise, t_end, t_end-n/16000.,
                                  "raw" if standby or denoiser is None else "denoised", dn_cut))
                except queue.Full:
                    self.count('queue_full')
                    log('ASR queue full: dropped a new segment; check decode latency')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mic", default="duck_in", help="capture device (~/.asoundrc's dsnoop)")
    ap.add_argument("--keep-alive", default="duck_out",
                    help="playback device held open with silence to keep the codec clock running ('' = off)")
    ap.add_argument("--models", default=os.path.expanduser("~/models/asr-sensevoice"))
    ap.add_argument('--asr', choices=('sensevoice','qwen3-asr'), default='sensevoice')
    ap.add_argument('--asr-model-dir', help='Qwen3-ASR bundle; --models still supplies the microphone VAD and denoiser')
    ap.add_argument('--listen-only', action='store_true', help='log raw dictation; suppress all events to lifed')
    ap.add_argument("--pga", type=int, default=PGA_CAPTURE, help="codec capture gain (0-119); -1 leaves it")
    ap.add_argument("--denoise-wet", type=float, default=DENOISE_ASR_WET,
                    help="neural GTCRN wet blend ratio for ASR (0.0=raw, 0.78=default consonant-safe blend, 1.0=full)")
    ap.add_argument("--wav")
    ap.add_argument('--language', choices=('zh', 'auto', 'en', 'ja', 'ko', 'yue'))
    ap.add_argument('--asr-channel', choices=('mix', 'left', 'right'), default='mix')
    ap.add_argument('--corrections', help='schema=1 exact utterance corrections JSON')
    ap.add_argument('--samples-dir', help='opt-in local WAV + transcript capture for labelled evaluation')
    ap.add_argument('--sample-seconds', type=float, help='limit WAV capture to this time after recognizer startup')
    ap.add_argument('--correction-backend', choices=('none', 'macbert', 'kenlm'), default='none')
    ap.add_argument('--correction-model', help='explicit local PyCorrector model directory/file')
    ap.add_argument('--hr-lexicon', help='native sherpa-onnx homophone lexicon; paired with --hr-rule-fsts')
    ap.add_argument('--hr-rule-fsts', help='comma-separated native homophone replacement FST files')
    a = ap.parse_args()
    if a.sample_seconds is not None and (not a.samples_dir or not a.sample_seconds > 0):
        ap.error('--sample-seconds requires --samples-dir and a positive duration')
    a.language = a.language or ('auto' if a.asr == 'qwen3-asr' else 'zh')
    if a.asr == 'qwen3-asr' and (not a.asr_model_dir or a.hr_lexicon or a.hr_rule_fsts):
        ap.error('Qwen3-ASR requires --asr-model-dir and does not use SenseVoice HR rules')
    if a.pga is not None and a.pga < 0:
        a.pga = None
    if a.wav:
        import wave
        with wave.open(a.wav) as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
                raise ValueError('--wav requires 16 kHz mono 16-bit PCM; convert explicitly before evaluation')
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        t0 = time.time()
        hp_pcm = np.convolve(pcm, HighPass().h, mode="same").astype(np.float32)
        off_dn = make_offline_denoiser(a.models) if a.denoise_wet > 0.0 else None
        dn_pcm = np.asarray(off_dn(hp_pcm, 16000).samples, dtype=np.float32) if off_dn is not None else None
        asr_pcm, _ = enhance_for_asr(hp_pcm, dn_pcm, wet=a.denoise_wet)
        text = transcribe(load_asr(a), asr_pcm, a.language if a.asr == 'qwen3-asr' else None)
        print(json.dumps(Ears(a).corrector.process(text), ensure_ascii=False), f"({time.time() - t0:.2f} s)")
        return
    Ears(a).run()


if __name__ == "__main__":
    main()
