"""
ears.py - Marcus hears you: the microphone, and Google Cloud Speech-to-Text

    e = Ears(config.load())
    e.start(heard)          heard(kind, value) is called on the ears' thread:
                                ('status', 'listening')     the microphone is on
                                ('status', 'transcribing')  Google is writing it down
                                ('text', words)             what was said; '' for nothing
                                ('error', message)          something for the user to read
    e.stop()                stop listening; what was said so far is still sent
    e.cancel()              stop, and nothing more is heard from it

Each Ears listens once: until you pause after speaking, stop() is called, or
LONGEST seconds. The microphone is read with Windows' winmm (waveIn) through
ctypes, so it needs nothing installed. The words come from Speech-to-Text's
speech:recognize (v1), called with requests and an API key, like brain.py
calls Gemini. The key is google_stt_api_key in config.json, else
gemini_api_key: its Google Cloud project needs the Cloud Speech-to-Text API
enabled (with billing) and the key must be allowed to use it. Nothing here
needs Unreal.

    python -m marcus_ai.ears        lists the microphones, then hears you once
"""

import base64
import threading
import time

import numpy as np

URL = 'https://speech.googleapis.com/v1/speech:recognize'
RATE = 16000                # samples a second, what Speech-to-Text likes best
CHUNK = 0.1                 # seconds a buffer of the microphone holds
BUFFERS = 8
PAUSE = 1.2                 # seconds of quiet after speech that end it
WAIT = 8.0                  # seconds to wait for someone to start speaking
LONGEST = 55.0              # seconds at most: speech:recognize takes a minute
SHORTEST = 0.3              # seconds worth sending when the user stops it
SPEECH = 0.2                # seconds of loud sound that are someone speaking
LOUD = 0.008                # level (RMS of -1..1) that speech has at least
ABOVE = 3.0                 # times the level of the room that is speech
ROOM = 5                    # percent of what was heard, the quietest, that is the room
STALL = 3.0                 # seconds without sound from the microphone: it stopped
PHRASES = ('Marcus', 'Starcel', 'Unreal')      # words Google should expect


class HearingError(Exception):
    pass


# THE MICROPHONE (winmm)

_winmm = None


def _api():
    """winmm with the types of what is used of it; our own instance, so that
    others' argtypes are left alone."""
    global _winmm
    if _winmm is not None:
        return _winmm
    import ctypes
    from ctypes import wintypes
    try:
        w = ctypes.WinDLL('winmm')
    except (AttributeError, OSError):
        raise HearingError('Marcus can only hear on Windows.')

    class WAVEFORMATEX(ctypes.Structure):
        _fields_ = [('wFormatTag', wintypes.WORD), ('nChannels', wintypes.WORD),
                    ('nSamplesPerSec', wintypes.DWORD), ('nAvgBytesPerSec', wintypes.DWORD),
                    ('nBlockAlign', wintypes.WORD), ('wBitsPerSample', wintypes.WORD),
                    ('cbSize', wintypes.WORD)]

    class WAVEHDR(ctypes.Structure):
        pass
    WAVEHDR._fields_ = [('lpData', ctypes.c_void_p), ('dwBufferLength', wintypes.DWORD),
                        ('dwBytesRecorded', wintypes.DWORD), ('dwUser', ctypes.c_size_t),
                        ('dwFlags', wintypes.DWORD), ('dwLoops', wintypes.DWORD),
                        ('lpNext', ctypes.POINTER(WAVEHDR)), ('reserved', ctypes.c_size_t)]

    class WAVEINCAPSW(ctypes.Structure):
        _fields_ = [('wMid', wintypes.WORD), ('wPid', wintypes.WORD),
                    ('vDriverVersion', wintypes.UINT), ('szPname', wintypes.WCHAR * 32),
                    ('dwFormats', wintypes.DWORD), ('wChannels', wintypes.WORD),
                    ('wReserved1', wintypes.WORD)]

    H, UINT = wintypes.HANDLE, wintypes.UINT
    header = (H, ctypes.POINTER(WAVEHDR), UINT)
    for name, args in (('waveInGetNumDevs', ()),
                       ('waveInGetDevCapsW', (ctypes.c_size_t, ctypes.POINTER(WAVEINCAPSW), UINT)),
                       ('waveInOpen', (ctypes.POINTER(H), UINT, ctypes.POINTER(WAVEFORMATEX),
                                       ctypes.c_size_t, ctypes.c_size_t, wintypes.DWORD)),
                       ('waveInPrepareHeader', header), ('waveInUnprepareHeader', header),
                       ('waveInAddBuffer', header), ('waveInStart', (H,)), ('waveInReset', (H,)),
                       ('waveInClose', (H,)),
                       ('waveInGetErrorTextW', (UINT, wintypes.LPWSTR, UINT))):
        fn = getattr(w, name)
        fn.argtypes, fn.restype = list(args), UINT
    w.WAVEFORMATEX, w.WAVEHDR, w.WAVEINCAPSW = WAVEFORMATEX, WAVEHDR, WAVEINCAPSW
    _winmm = w
    return w


def _check(result, doing):
    if result:
        import ctypes
        w = _api()
        text = ctypes.create_unicode_buffer(256)
        w.waveInGetErrorTextW(result, text, 256)
        raise HearingError(f'The microphone could not {doing}: '
                           f'{text.value.strip() or f"error {result}"}')


def microphones():
    """The names of the microphones, in Windows' order (31 characters at most)."""
    import ctypes
    w = _api()
    out = []
    for i in range(w.waveInGetNumDevs()):
        caps = w.WAVEINCAPSW()
        if not w.waveInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)):
            out.append(caps.szPname)
    return out


class Microphone:
    """16 bit mono sound at *rate*, a buffer at a time:

        with Microphone() as mic:
            pcm = mic.read()        # b'' when nothing came in *timeout*

    *name*: part of a microphone's name; '' for the one Windows uses."""

    WAVE_MAPPER = 0xFFFFFFFF
    WHDR_DONE = 1

    def __init__(self, name='', rate=RATE, chunk=CHUNK, buffers=BUFFERS):
        self.name, self.rate = name, rate
        self._size = 2 * max(1, int(rate * chunk))
        self._count = buffers
        self._handle = None
        self._queued = []           # [(header, buffer)] in the order they fill

    def _device(self):
        if not self.name:
            return self.WAVE_MAPPER
        names = microphones()
        for i, n in enumerate(names):
            if self.name.lower() in n.lower():
                return i
        raise HearingError(f'No microphone called {self.name!r}. There are: '
                           f'{", ".join(names) or "none"}')

    def __enter__(self):
        import ctypes
        from ctypes import wintypes
        w = _api()
        if not w.waveInGetNumDevs():
            raise HearingError('There is no microphone.')
        fmt = w.WAVEFORMATEX(1, 1, self.rate, 2 * self.rate, 2, 16, 0)     # PCM
        handle = wintypes.HANDLE()
        _check(w.waveInOpen(ctypes.byref(handle), self._device(), ctypes.byref(fmt), 0, 0, 0),
               'be opened')
        self._handle = handle
        try:
            for _ in range(self._count):
                buf = ctypes.create_string_buffer(self._size)
                hdr = w.WAVEHDR()
                hdr.lpData = ctypes.cast(buf, ctypes.c_void_p)
                hdr.dwBufferLength = self._size
                self._queue(hdr, buf)
            _check(w.waveInStart(handle), 'start')
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def _queue(self, hdr, buf):
        import ctypes
        w = _api()
        hdr.dwFlags = hdr.dwBytesRecorded = 0
        _check(w.waveInPrepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr)),
               'take a buffer')
        self._queued.append((hdr, buf))
        _check(w.waveInAddBuffer(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr)),
               'take a buffer')

    def read(self, timeout=0.25):
        import ctypes
        if not self._queued:
            return b''
        hdr, buf = self._queued[0]
        end = time.monotonic() + timeout
        while not hdr.dwFlags & self.WHDR_DONE:
            if time.monotonic() > end:
                return b''
            time.sleep(0.01)
        self._queued.pop(0)
        data = ctypes.string_at(buf, hdr.dwBytesRecorded)
        _api().waveInUnprepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
        self._queue(hdr, buf)
        return data

    def __exit__(self, *exc):
        import ctypes
        if self._handle is None:
            return
        w = _api()
        w.waveInReset(self._handle)         # hands back every buffer
        for hdr, _ in self._queued:
            w.waveInUnprepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
        self._queued = []
        w.waveInClose(self._handle)
        self._handle = None


# WHEN SOMEONE HAS FINISHED SPEAKING

class Pause:
    """Fed the sound a piece at a time, says when to stop listening.

    Speech is ABOVE times louder than the room, and the room is the quietest
    ROOM percent of all that was heard. So a steady noise (a fan) is never
    speech, and speaking at once counts as soon as some quiet follows."""

    def __init__(self, pause=PAUSE, wait=WAIT, longest=LONGEST, rate=RATE):
        self.pause, self.wait, self.longest, self.rate = pause, wait, longest, rate
        self.seconds = 0.0          # heard so far
        self.spoke = 0.0            # of it loud enough to be speech
        self.quiet = 0.0            # since the last speech
        self.peak = 0               # the loudest sample: 0 means the microphone gives nothing
        self._levels, self._lengths = [], []    # of each piece

    def feed(self, pcm):
        """None to go on listening, 'pause' (someone spoke, then stopped),
        'nothing' (nobody spoke) or 'full' (LONGEST is up)."""
        x = np.frombuffer(pcm, np.int16)
        if not len(x):
            return None
        self.peak = max(self.peak, int(np.abs(x.astype(np.int32)).max()))
        self._levels.append(float(np.sqrt(np.mean((x.astype(np.float32) / 32768) ** 2))))
        self._lengths.append(len(x) / self.rate)
        levels, lengths = np.array(self._levels), np.array(self._lengths)
        heard = levels[levels > 0]          # a first buffer may be empty
        room = float(np.percentile(heard, ROOM)) if len(heard) else 0.0
        loud = levels > max(LOUD, ABOVE * room)
        self.seconds = float(lengths.sum())
        self.spoke = float(lengths[loud].sum())
        last = np.flatnonzero(loud)
        self.quiet = float(lengths[last[-1] + 1:].sum()) if len(last) else self.seconds
        e = 1e-6                    # sums of tenths aren't exact
        if self.spoke >= SPEECH - e and self.quiet >= self.pause - e:
            return 'pause'
        if self.seconds >= self.longest - e:
            return 'full'
        if self.spoke < SPEECH - e and self.seconds >= self.wait - e:
            return 'nothing'
        return None


def record(mic, stop, cfg):
    """(16 bit samples at RATE, the Pause that ended it). Reads *mic* until
    *stop* is set or the Pause says so."""
    pause = Pause(float(cfg.get('stt_pause', PAUSE)), float(cfg.get('stt_wait', WAIT)),
                  rate=getattr(mic, 'rate', RATE))
    chunks, last = [], time.monotonic()
    with mic:
        while not stop.is_set():
            data = mic.read()
            if not data:
                if time.monotonic() - last > STALL:
                    raise HearingError('The microphone stopped sending sound.')
                continue
            last = time.monotonic()
            chunks.append(data)
            if pause.feed(data):
                break
    return b''.join(chunks), pause


# SPEECH TO TEXT

def transcribe(pcm, cfg, rate=RATE):
    """What was said in *pcm* (16 bit mono), '' for nothing. Raises HearingError."""
    import requests
    key = (cfg.get('google_stt_api_key') or '').strip()
    which = 'google_stt_api_key'
    if not key:
        key, which = (cfg.get('gemini_api_key') or '').strip(), 'gemini_api_key'
    if not key:
        from marcus_ai import config
        raise HearingError('Marcus needs a Google Cloud API key that may use Speech-to-Text, '
                           f'as google_stt_api_key in {config.path("config.json")}')
    body = {'config': {'encoding': 'LINEAR16', 'sampleRateHertz': rate, 'audioChannelCount': 1,
                       'languageCode': cfg.get('stt_language') or 'en-US',
                       'model': cfg.get('stt_model') or 'latest_long',
                       'enableAutomaticPunctuation': True,
                       'speechContexts': [{'phrases': list(PHRASES)}]},
            'audio': {'content': base64.b64encode(pcm).decode('ascii')}}
    try:
        res = requests.post(URL, json=body, timeout=(10, 30), allow_redirects=False,
                            headers={'x-goog-api-key': key})
        reply = res.json()
    except requests.Timeout:
        raise HearingError('Speech-to-Text took too long.')
    except requests.ConnectionError:
        raise HearingError('No connection to Speech-to-Text.')
    except (requests.RequestException, ValueError) as e:
        raise HearingError(f'Speech-to-Text gave no answer ({type(e).__name__}).')
    if res.status_code != 200:
        raise _explain(res.status_code, reply, which)
    words = [(r.get('alternatives') or [{}])[0].get('transcript', '').strip()
             for r in reply.get('results') or []]
    return ' '.join(w for w in words if w)


def _explain(status, reply, which):
    error = reply.get('error') if isinstance(reply, dict) else None
    message = (error or {}).get('message') or f'error {status}'
    first_line = message.strip().split('\n')[0][:300]
    if status in (401, 403) or 'API key' in message:
        return HearingError(
            f'Speech-to-Text did not accept {which}: {first_line} (its Google Cloud project '
            'needs the Cloud Speech-to-Text API enabled, with billing, and the key must be '
            'allowed to use it)')
    if status == 429:
        return HearingError(f'The limit of Speech-to-Text is used up for now: {first_line}')
    return HearingError(f'Speech-to-Text: {first_line}')


# ONE TIME OF LISTENING

def listen(cfg, stop, heard, microphone=Microphone, recognize=transcribe):
    """Hear what is said and tell *heard* (see the top). Ends with exactly one
    'text' or 'error'."""
    try:
        heard('status', 'listening')
        mic = microphone(cfg.get('stt_microphone') or '')
        pcm, pause = record(mic, stop, cfg)
        if pause.peak == 0 and pause.seconds >= 0.5:
            raise HearingError('The microphone gives only silence. Is it muted, or are '
                               'desktop apps kept from it (Windows Settings, Privacy, '
                               'Microphone)?')
        # Stopped by the user, quiet speech still counts
        enough = (pause.seconds >= SHORTEST - 1e-6 if stop.is_set() else
                  pause.spoke >= SPEECH - 1e-6)
        if not enough:
            heard('text', '')
            return
        heard('status', 'transcribing')
        heard('text', recognize(pcm, cfg, pause.rate))
    except HearingError as e:
        heard('error', str(e))
    except Exception as e:
        heard('error', f'{type(e).__name__}: {e}')


class Ears:
    """Listens once, on a thread of its own."""

    def __init__(self, cfg, microphone=Microphone, recognize=transcribe):
        self.cfg, self._microphone, self._recognize = cfg, microphone, recognize
        self._stop = threading.Event()
        self.cancelled = False
        self._thread = None

    def start(self, heard):
        def tell(kind, value):
            if not self.cancelled:
                heard(kind, value)
        self._thread = threading.Thread(
            target=listen, args=(self.cfg, self._stop, tell, self._microphone, self._recognize),
            daemon=True, name='marcus-ears')
        self._thread.start()

    def stop(self):
        self._stop.set()

    def cancel(self):
        self.cancelled = True
        self._stop.set()

    @property
    def alive(self):
        return self._thread is not None and self._thread.is_alive()


if __name__ == '__main__':
    from marcus_ai import config
    print('Microphones:', ', '.join(microphones()) or 'none')
    print('Say something...')
    done = threading.Event()

    def show(kind, value):
        print(f'{kind}: {value}')
        if kind in ('text', 'error'):
            done.set()
    Ears(config.load()).start(show)
    done.wait()
