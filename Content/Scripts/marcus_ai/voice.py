"""
voice.py - Marcus's voice: TikTok text to speech, and lip movements from it

The same request as marcus-airi's tiktok-tts.ts. Needs the sessionid cookie of
tiktok.com (config.json) and ffmpeg. Nothing here needs Unreal; call it from a
background thread.
"""

import base64
import re
import subprocess

import numpy as np

URL = 'https://api16-normal-useast5.us.tiktokv.com/media/api/text/speech/invoke/'
USER_AGENT = ('com.zhiliaoapp.musically/2022600030 (Linux; U; Android 7.1.2; es_ES; '
              'SM-G988N; Build/NRD90M;tt-ok/3.12.13.1)')
MAX_CHARS = 280         # per request
MAX_SPOKEN = 900        # the rest of a long reply is only shown
RATE = 44100
LIP_FPS = 30

# Mouth shapes of the model that lip movements use
SHAPES = ('vrc_v_aa', 'vrc_v_oh', 'vrc_v_e', 'vrc_v_ss')


class VoiceError(Exception):
    pass


def speakable(text):
    """*text* without what shouldn't be read out."""
    text = re.sub(r'```.*?```', ' ', text, flags=re.S)
    text = re.sub(r'https?://\S+', ' a link ', text)
    text = re.sub(r'[*_`#<>|{}\[\]\\]', ' ', text)
    text = ''.join(c for c in text if ord(c) < 0x2500)       # no emoji
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > MAX_SPOKEN:
        text = text[:MAX_SPOKEN].rsplit(' ', 1)[0]
    return text if re.search(r'[A-Za-z0-9]', text) else ''


def split(text, size=MAX_CHARS):
    """Pieces of at most *size*, broken after sentences, else between words."""
    out = []
    while len(text) > size:
        head = text[:size + 1]
        cut = max(head.rfind(c) for c in ('. ', '! ', '? ')) + 1
        if cut < size // 3:
            cut = head.rfind(' ')
        if cut <= 0:
            cut = size
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    return out + ([text] if text else [])


def fetch_mp3(text, session_id, voice):
    import requests
    if not session_id:
        raise VoiceError('no TikTok session id')
    data = b''
    for piece in split(text):
        try:
            res = requests.post(
                URL, timeout=20, allow_redirects=False,
                headers={'User-Agent': USER_AGENT, 'Cookie': f'sessionid={session_id}'},
                data={'req_text': piece, 'speaker_map_type': '0', 'aid': '1233',
                      'text_speaker': voice})
            res.raise_for_status()
            reply = res.json()
        except (requests.RequestException, ValueError, UnicodeError) as e:
            raise VoiceError(f'TikTok request failed: {type(e).__name__}')
        if not isinstance(reply, dict) or reply.get('status_code') != 0:
            raise VoiceError(f'TikTok: {(reply or {}).get("status_msg") or "failed"}')
        data += base64.b64decode(reply['data']['v_str'])
    return data


def decode(mp3):
    """Mono 16 bit samples at RATE."""
    try:
        out = subprocess.run(
            ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', 'pipe:0', '-f', 's16le',
             '-ar', str(RATE), '-ac', '1', 'pipe:1'],
            input=mp3, capture_output=True, timeout=60,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except FileNotFoundError:
        raise VoiceError('ffmpeg is not on PATH')
    except subprocess.TimeoutExpired:
        raise VoiceError('ffmpeg took too long')
    if out.returncode or not out.stdout:
        raise VoiceError('ffmpeg could not decode the voice')
    return out.stdout


def lips(pcm, rate=RATE, fps=LIP_FPS):
    """(frames, len(SHAPES)) weights 0..1. How open the mouth is follows the
    loudness, its shape how bright the sound is."""
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    hop = rate // fps
    n = max(1, len(x) // hop)
    x = np.pad(x, (0, max(0, n * hop - len(x))))[:n * hop].reshape(n, hop)
    loud = np.sqrt((x ** 2).mean(axis=1))
    peak = np.percentile(loud, 95)
    if peak < 1e-4:
        return np.zeros((n, len(SHAPES)), np.float32)
    level = np.clip((loud / peak - 0.08) / 0.8, 0, 1) ** 0.7
    power = np.abs(np.fft.rfft(x * np.hanning(hop), axis=1)) ** 2
    freq = np.fft.rfftfreq(hop, 1 / rate)
    bright = (power * freq).sum(axis=1) / (power.sum(axis=1) + 1e-9)
    # Of SHAPES, as multiples of what is usual for this voice
    usual = np.median(bright[level > 0.2]) if (level > 0.2).any() else 900.0
    centers = usual * np.array([1.0, 0.6, 1.7, 5.0])
    d = np.abs(np.log(np.maximum(bright, 80))[:, None] - np.log(centers)[None])
    w = np.exp(-(d / 0.45) ** 2)
    w /= w.sum(axis=1, keepdims=True) + 1e-9
    out = w * level[:, None]
    out[1:] = 0.65 * out[1:] + 0.35 * out[:-1]
    return out.astype(np.float32)


class Clip:
    """A spoken piece. pcm is None when there is no sound, only lips."""

    def __init__(self, text, pcm=None):
        self.text, self.pcm = text, pcm
        if pcm:
            self.seconds = len(pcm) / 2 / RATE
            self.lips = lips(pcm)
        else:
            self.seconds = min(1.0 + len(text) / 16.0, 20.0)
            t = np.arange(max(1, int(self.seconds * LIP_FPS))) / LIP_FPS
            self.lips = np.zeros((len(t), len(SHAPES)), np.float32)
            if text:
                self.lips[:, 0] = np.clip(np.sin(t * 17) * 0.4 + np.sin(t * 7.3) * 0.3, 0, 1)


def speak(text, cfg):
    """(Clip, error or None). Without a voice the Clip is silent."""
    words = speakable(text)
    if not words or not cfg.get('speak', True):
        return Clip(text), None
    try:
        return Clip(text, decode(fetch_mp3(words, cfg['tiktok_session_id'], cfg['voice']))), None
    except VoiceError as e:
        return Clip(text), str(e)
