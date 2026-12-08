"""
config.py - settings, keys and saved state of Marcus

Both files are in Saved/Marcus, which git ignores:

    config.json   yours to edit; made with empty keys on first use
    history.json  the conversation, written by brain.py

The environment variables GEMINI_API_KEY, TIKTOK_SESSION_ID and
GOOGLE_STT_API_KEY win over config.json.
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
DIR = os.path.join(PROJECT, 'Saved', 'Marcus')

DEFAULTS = {
    'gemini_api_key': '',
    'tiktok_session_id': '',
    'gemini_model': 'gemini-flash-latest',
    'gemini_fallback': 'gemini-flash-lite-latest',  # when the first is too slow, '' for none
    'patience': 5.0,                # seconds until then
    'thinking': 'low',              # low replies fastest
    'voice': 'en_male_narration',
    'volume': 1.0,
    'speak': True,
    # Hearing (ears.py): Google Cloud Speech-to-Text
    'google_stt_api_key': '',       # '' uses gemini_api_key, if its project allows it
    'stt_language': 'en-US',
    'stt_model': 'latest_long',
    'stt_pause': 1.2,               # seconds of quiet after you speak that end it
    'stt_microphone': '',           # part of a microphone's name; '' for Windows' own
}


def path(name):
    return os.path.join(DIR, name)


def _read(name):
    try:
        with open(path(name), encoding='utf-8-sig') as fh:
            data = json.load(fh)
        return data
    except FileNotFoundError:
        return {}


def _write(name, data):
    os.makedirs(DIR, exist_ok=True)
    tmp = path(name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, path(name))


def load():
    """Settings. Raises ValueError when config.json is not valid JSON."""
    if not os.path.exists(path('config.json')):
        _write('config.json', DEFAULTS)
    try:
        cfg = dict(DEFAULTS, **_read('config.json'))
    except (TypeError, ValueError) as e:
        raise ValueError(f'{path("config.json")} is not valid JSON: {e}')
    for key, var in (('gemini_api_key', 'GEMINI_API_KEY'),
                     ('tiktok_session_id', 'TIKTOK_SESSION_ID'),
                     ('google_stt_api_key', 'GOOGLE_STT_API_KEY')):
        cfg[key] = (os.environ.get(var) or cfg.get(key) or '').strip()
    return cfg


def load_history():
    try:
        data = _read('history.json')
    except ValueError:
        data = None
    return data if isinstance(data, list) else []


def save_history(history):
    _write('history.json', history)
