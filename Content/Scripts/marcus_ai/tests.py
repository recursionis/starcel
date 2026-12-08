"""
tests.py - checks of marcus_ai without Unreal, Gemini, TikTok or Speech-to-Text

    python -m marcus_ai.tests       (in Content/Scripts)

The microphone itself is only tried with MARCUS_MIC=1 (it records a second).
"""

import base64
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.modules.setdefault('unreal_engine', None)      # the stub doesn't import

import numpy as np                                  # noqa: E402

from marcus_ai import animations as A               # noqa: E402
from marcus_ai import body, brain, chat, chatbox, config, ears, tools, voice   # noqa: E402

CLIPS = os.path.join(config.PROJECT, 'Content', 'Models', 'marcus', 'animations')


class Animations(unittest.TestCase):

    def test_every_clip_is_there(self):
        files = {f[len('neon_mo_'):-len('.uasset')] for f in os.listdir(CLIPS)
                 if f.endswith('.uasset')}
        self.assertEqual(files, set(A.ALL))

    def test_names_exist(self):
        names = (set(A.TALK) | set(A.FIDGETS) | set(A.NEEDS) | set(A.TOOL_CLIPS.values())
                 | {c for _, c in A._REACTIONS})
        self.assertLessEqual(names, set(A.ALL))
        self.assertLessEqual(set(A.TOOL_CLIPS), set(tools.NAMES))

    def test_parse(self):
        self.assertEqual(A.parse_reply('[Greeting] Hi, Robert. [worry] Uh oh [sic].'),
                         [('Greeting', 'Hi, Robert.'), ('Worry', 'Uh oh [sic].')])
        self.assertEqual(A.parse_reply('plain'), [(None, 'plain')])
        self.assertEqual(A.parse_reply('so [Fly Dive_L] wow [Squat]'),
                         [(None, 'so'), ('FlyDive_L', 'wow'), ('Squat', '')])
        self.assertEqual(A.parse_reply(' '), [])

    def test_find(self):
        for given, want in (('neon_mo_Idle', 'Idle'), ('speaking1', 'Speaking1'),
                            ('squat', 'Squat'), ('Surrprise', 'Surprise'),
                            ('nope', None), ('sic', None), ('Yes or no', None)):
            self.assertEqual(A.find(given), want)

    def test_reaction(self):
        self.assertEqual(A.reaction('Hello'), 'Greeting')
        self.assertEqual(A.reaction('this is a shiny thing'), None)
        self.assertEqual(A.reaction('what time is it?'), 'Question')


class Minds(unittest.TestCase):

    def setUp(self):
        self.m = body.Mind({n: 1.0 for n in A.ALL}, random.Random(1))

    def run_for(self, seconds):
        out = []
        for _ in range(int(seconds * 30)):
            s = self.m.tick(1 / 30)
            if s:
                out.append(s[0])
        return out

    def test_idle_loops_once(self):
        self.assertEqual(self.run_for(5), ['Idle'])

    def test_gesture_then_back(self):
        self.run_for(1)
        self.m.do('Greeting')
        self.assertEqual(self.run_for(3), ['Greeting', 'Idle'])

    def test_talking_varies(self):
        self.m.mode = 'talk'
        got = self.run_for(6)
        self.assertLessEqual(set(got), set(A.TALK))
        self.assertTrue(all(a != b for a, b in zip(got, got[1:])))

    def test_postures(self):
        self.run_for(1)
        self.m.do('Squat')
        self.assertEqual(self.run_for(3), ['StartSquat', 'Squat'])
        self.m.do('Speaking1')                      # stays down for small talk
        self.assertEqual(self.run_for(1), [])
        self.m.do('Glad')
        self.assertEqual(self.run_for(4), ['EndSquat', 'Glad', 'Idle'])
        self.m.do('Drink')
        self.assertEqual(self.run_for(4), ['SofaSit', 'Drink', 'SofaIdle'])
        self.m.do('Sleep')
        self.assertEqual(self.run_for(4), ['SofaSleep'])
        self.m.do('Chair')
        self.assertEqual(self.run_for(4), ['SofaStand', 'ChairSit', 'ChairCharge'])
        self.m.do('Hover')
        self.assertEqual(self.run_for(4), ['ChairStand', 'StandFlying'])
        self.m.do('Stand')
        self.assertEqual(self.run_for(2), ['Idle'])

    def test_transitions_are_not_cut(self):
        self.run_for(1)
        self.m.do('Squat')
        self.run_for(0.1)
        self.m.do('Glad')
        self.assertEqual(self.run_for(4), ['EndSquat', 'Glad', 'Idle'])

    def test_perch_lands(self):
        self.m.do('Perch')
        self.assertEqual(self.run_for(3), ['ResultStartIn', 'ResultStartIdle'])
        self.m.do('Stand')
        self.assertEqual(self.run_for(3), ['ResultStartOut', 'Idle'])

    def test_walk(self):
        self.run_for(1)
        self.m.walking = True
        self.assertEqual(self.run_for(1), ['WalkFwdLoop'])

    def test_every_clip_plays(self):
        for name in A.ALL + list(A.POSTURES):
            self.m = body.Mind({n: 1.0 for n in A.ALL})
            self.assertTrue(self.m.do(name))
            got = self.run_for(8)
            if name not in A.POSTURES:
                self.assertIn(name, got)

    def test_turn(self):
        self.assertEqual(body.turn(170, -170, 5), (175, 20))
        self.assertEqual(body.turn(0, 3, 5), (3, 3))


class Voice(unittest.TestCase):

    def test_split(self):
        text = ('One two three. ' * 60).strip()
        parts = voice.split(text)
        self.assertTrue(all(len(p) <= 280 for p in parts))
        self.assertEqual(' '.join(parts), text)
        self.assertEqual([len(p) for p in voice.split('x' * 600)], [280, 280, 40])

    def test_speakable(self):
        self.assertEqual(voice.speakable('see *this* https://a.b/c \U0001F600'), 'see this a link')
        self.assertEqual(voice.speakable('!?'), '')

    def test_lips(self):
        t = np.arange(voice.RATE) / voice.RATE
        tone = (np.sin(2 * np.pi * 900 * t) * 12000 * (t > 0.5)).astype(np.int16).tobytes()
        w = voice.lips(tone)
        self.assertEqual(w.shape, (30, 4))
        self.assertLess(w[:13].max(), 0.05)
        self.assertEqual(w[20:].mean(axis=0).argmax(), 0)
        self.assertTrue(((w >= 0) & (w <= 1)).all())

    def test_request(self):
        sent = {}

        def post(url, **kw):
            sent.update(kw, url=url)
            return types.SimpleNamespace(raise_for_status=lambda: None, json=lambda: {
                'status_code': 0, 'data': {'v_str': base64.b64encode(b'mp3').decode()}})
        with mock.patch('requests.post', post):
            self.assertEqual(voice.fetch_mp3('hi', 'SID', 'en_male_narration'), b'mp3')
        self.assertEqual(sent['headers']['Cookie'], 'sessionid=SID')
        self.assertEqual(sent['data'], {'req_text': 'hi', 'speaker_map_type': '0', 'aid': '1233',
                                        'text_speaker': 'en_male_narration'})

    def test_no_session_is_silent(self):
        clip, error = voice.speak('hello there', dict(config.DEFAULTS))
        self.assertIsNone(clip.pcm)
        self.assertGreater(clip.seconds, 1)
        self.assertIn('session', error)

    def test_decode(self):
        if not shutil.which('ffmpeg'):
            self.skipTest('no ffmpeg')
        mp3 = subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i',
                              'sine=frequency=440:duration=1', '-f', 'mp3', '-'],
                             capture_output=True).stdout
        self.assertAlmostEqual(len(voice.decode(mp3)) / 2 / voice.RATE, 1.0, delta=0.1)
        with self.assertRaises(voice.VoiceError):
            voice.decode(b'not sound')


def tone(seconds, loud=6000, rate=ears.RATE):
    t = np.arange(int(seconds * rate)) / rate
    return (np.sin(2 * np.pi * 220 * t) * loud).astype(np.int16).tobytes()


def hiss(seconds, loud=40, rate=ears.RATE):
    return np.random.default_rng(1).normal(0, loud, int(seconds * rate)).astype(np.int16).tobytes()


class FakeMic:
    """Gives *pcm* a buffer at a time, then the room's hiss (*after*) for ever.
    *stop*: an Event set after that many reads."""

    def __init__(self, pcm, after=hiss(0.1), stop=None):
        self.rate, self.pcm, self.after = ears.RATE, pcm, after
        self.size = 2 * int(ears.RATE * ears.CHUNK)
        self.reads, self.stop, self.open = 0, stop, None

    def __enter__(self):
        self.open = True
        return self

    def __exit__(self, *exc):
        self.open = False

    def read(self, timeout=0.25):
        self.reads += 1
        if self.stop and self.reads >= self.stop[1]:
            self.stop[0].set()
        if self.pcm:
            data, self.pcm = self.pcm[:self.size], self.pcm[self.size:]
            return data
        return self.after


class Hearing(unittest.TestCase):

    def ends(self, pcm, after=hiss(0.1), **kw):
        """(what Pause said, after how many seconds) for *pcm*, then *after*."""
        p, mic = ears.Pause(**kw), FakeMic(pcm, after)
        for _ in range(2000):
            said = p.feed(mic.read())
            if said:
                return said, round(p.seconds, 2)

    def test_pause(self):
        self.assertEqual(self.ends(hiss(0.5) + tone(1.0)), ('pause', 2.7))
        self.assertEqual(self.ends(tone(1.0), pause=0.5), ('pause', 1.5))
        # A pause for breath within the speech doesn't end it
        self.assertEqual(self.ends(tone(1.0) + hiss(0.6) + tone(1.0)), ('pause', 3.8))
        self.assertEqual(self.ends(tone(0.3, loud=900) + hiss(0.5) + tone(1.0, loud=900)),
                         ('pause', 3.0))
        # Speaking at once: counted when the quiet after it shows the room
        self.assertEqual(self.ends(tone(0.5)), ('pause', 1.7))

    def test_noisy_room(self):
        # A fan is not speech; speech over it is heard, and ends when the speech does
        fan = hiss(0.1, loud=600)
        self.assertEqual(self.ends(b'', after=fan), ('nothing', ears.WAIT))
        p, mic = ears.Pause(), FakeMic(fan * 60 + tone(1.5, loud=8000), after=fan)
        said = None
        while not said:
            said = p.feed(mic.read())
        self.assertEqual((said, round(p.seconds, 2)), ('pause', 6.0 + 1.5 + 1.2))

    def test_nobody_speaks(self):
        self.assertEqual(self.ends(b''), ('nothing', ears.WAIT))
        self.assertEqual(self.ends(tone(0.1)), ('nothing', ears.WAIT))     # a click

    def test_full(self):
        p, n, said = ears.Pause(), 0, None
        while not said:             # talking on and on, with breaths
            said = p.feed(tone(0.1) if n % 8 < 6 else hiss(0.1))
            n += 1
        self.assertEqual((said, round(p.seconds, 2)), ('full', ears.LONGEST))

    def hear(self, mic, cfg=None, answer='hello Marcus', stop=None):
        events, sent = [], []

        def recognize(pcm, cfg, rate):
            sent.append((pcm, rate))
            return answer
        ears.listen(dict(cfg or {}), stop or threading.Event(),
                    lambda kind, value: events.append((kind, value)), lambda name: mic, recognize)
        self.assertFalse(mic.open)
        return events, sent

    def test_listen(self):
        events, sent = self.hear(FakeMic(hiss(0.5) + tone(1.0)))
        self.assertEqual(events, [('status', 'listening'), ('status', 'transcribing'),
                                  ('text', 'hello Marcus')])
        self.assertEqual(len(sent[0][0]), 2 * int(2.7 * ears.RATE))
        self.assertEqual(sent[0][1], ears.RATE)

    def test_nothing_said(self):
        events, sent = self.hear(FakeMic(b''))
        self.assertEqual(events[-1], ('text', ''))
        self.assertEqual(sent, [])

    def test_stopped(self):
        # Stopped by the user: quiet speech is sent all the same
        stop = threading.Event()
        events, sent = self.hear(FakeMic(tone(2.0, loud=100), stop=(stop, 10)), stop=stop)
        self.assertEqual(events[-1], ('text', 'hello Marcus'))
        self.assertEqual(len(sent[0][0]), 2 * int(1.0 * ears.RATE))
        stop = threading.Event()
        events, sent = self.hear(FakeMic(b'', stop=(stop, 2)), stop=stop)
        self.assertEqual((events[-1], sent), (('text', ''), []))      # too short

    def test_silent_microphone(self):
        events, _ = self.hear(FakeMic(b'', after=b'\0' * 3200))
        self.assertEqual(events[-1][0], 'error')
        self.assertIn('Privacy', events[-1][1])

    def test_broken_microphone(self):
        def broken(name):
            raise ears.HearingError('There is no microphone.')
        events = []
        ears.listen({}, threading.Event(), lambda *e: events.append(e), broken)
        self.assertEqual(events[-1], ('error', 'There is no microphone.'))

    def test_request(self):
        sent = {}

        def post(url, **kw):
            sent.update(kw, url=url)
            return NS(status_code=200, json=lambda: {'results': [
                {'alternatives': [{'transcript': 'Hello Marcus.', 'confidence': 0.9}]},
                {'alternatives': [{'transcript': ' How are you?'}]}]})
        cfg = dict(config.DEFAULTS, gemini_api_key='GEM', google_stt_api_key='STT')
        with mock.patch('requests.post', post):
            self.assertEqual(ears.transcribe(b'\1\0' * 10, cfg), 'Hello Marcus. How are you?')
        self.assertEqual(sent['url'], ears.URL)
        self.assertEqual(sent['headers'], {'x-goog-api-key': 'STT'})
        c = sent['json']['config']
        self.assertEqual((c['encoding'], c['sampleRateHertz'], c['languageCode'], c['model']),
                         ('LINEAR16', 16000, 'en-US', 'latest_long'))
        self.assertEqual(base64.b64decode(sent['json']['audio']['content']), b'\1\0' * 10)
        # Without a key of its own, Gemini's
        with mock.patch('requests.post', post):
            ears.transcribe(b'', dict(cfg, google_stt_api_key=''))
        self.assertEqual(sent['headers'], {'x-goog-api-key': 'GEM'})

    def test_nothing_heard(self):
        with mock.patch('requests.post', lambda url, **kw: NS(status_code=200, json=lambda: {})):
            self.assertEqual(ears.transcribe(b'', {'google_stt_api_key': 'k'}), '')

    def test_request_errors(self):
        with self.assertRaisesRegex(ears.HearingError, 'google_stt_api_key'):
            ears.transcribe(b'', {})
        refused = NS(status_code=403, json=lambda: {'error': {
            'message': 'Cloud Speech-to-Text API has not been used in project 1.\nMore'}})
        with mock.patch('requests.post', lambda url, **kw: refused):
            with self.assertRaisesRegex(ears.HearingError, 'gemini_api_key.*not been used.*'
                                                           'enabled'):
                ears.transcribe(b'', {'gemini_api_key': 'k'})
        import requests

        def timeout(url, **kw):
            raise requests.Timeout()
        with mock.patch('requests.post', timeout):
            with self.assertRaisesRegex(ears.HearingError, 'too long'):
                ears.transcribe(b'', {'gemini_api_key': 'k'})

    def test_cancel(self):
        events, go = [], threading.Event()

        def recognize(pcm, cfg, rate):
            go.wait(5)
            return 'late'
        e = ears.Ears({}, lambda name: FakeMic(tone(0.5)), recognize)
        e.start(lambda *a: events.append(a))
        end = time.monotonic() + 5
        while ('status', 'transcribing') not in events and time.monotonic() < end:
            time.sleep(0.01)
        e.cancel()
        go.set()
        e._thread.join(5)
        self.assertFalse(e.alive)
        self.assertEqual(events, [('status', 'listening'), ('status', 'transcribing')])

    def test_microphone(self):
        if os.environ.get('MARCUS_MIC') != '1' or os.name != 'nt':
            self.skipTest('MARCUS_MIC=1 records a second')
        self.assertTrue(ears.microphones())
        got = b''
        with ears.Microphone() as mic:
            end = time.monotonic() + 1.0
            while time.monotonic() < end:
                got += mic.read()
        self.assertAlmostEqual(len(got) / 2 / ears.RATE, 1.0, delta=0.25)


class Folder(unittest.TestCase):
    """A folder for files, with Saved/Marcus in it."""

    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(config, 'DIR', os.path.join(self.dir, 'saved'))
        p.start()
        self.addCleanup(p.stop)

    def file(self, name, data=b'hello\nworld\n'):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(data)
        return path


class Tools(Folder):

    def setUp(self):
        super().setUp()
        self.asked, self.yes, self.played = [], True, []
        self.mine = False

        def ask(text):
            self.asked.append(text)
            return self.yes

        def game(name, given):
            self.played.append(name)
            return self.mine if name == 'spawned_by_marcus' else f'did {name}'
        self.box = tools.Toolbox(game, ask)

    def run_tool(self, name, **given):
        blocks, error = self.box.run(name, given)
        return blocks[0].get('text', blocks[0]), error

    def test_read(self):
        p = self.file('a.txt')
        self.assertEqual(self.run_tool('read_file', path=p), ('hello\nworld\n', False))
        self.assertEqual(self.run_tool('read_file', path=p, start_line=2), ('world\n', False))
        text, _ = self.run_tool('read_file', path=self.file('big.txt', b'line\n' * 20000))
        self.assertIn('continue with start_line 8001', text)
        self.assertTrue(self.run_tool('read_file', path=self.file('b.bin', b'a\0b'))[1])
        self.assertTrue(self.run_tool('read_file', path=os.path.join(self.dir, 'none'))[1])
        self.assertEqual(self.run_tool('read_file', path=self.file('c.png'))[0]['type'], 'image')
        p = self.file('u.txt', 'h\u00e9'.encode('utf-16'))
        self.assertEqual(self.run_tool('read_file', path=p)[0], 'h\u00e9')
        self.assertEqual(self.asked, [])

    def test_list(self):
        self.file('sub/x.txt')
        text, _ = self.run_tool('list_directory', path=self.dir)
        self.assertIn('sub\\', text)

    def test_search(self):
        p = self.file('sub\\quarkline report.txt')
        self.file('sub\\.ssh\\quarkline report2.txt')
        with mock.patch.dict(sys.modules, {'system_search.everything_search': None}):
            found = self.run_tool('search_files', query='quarkline *report', folder=self.dir)
        self.assertEqual(found, (p, False))

    def test_off_limits(self):
        home = os.path.expanduser('~')
        for path in ('~/.ssh/id_rsa', '~/.ssh', r'C:\x\.env', r'C:\x\.env.local', 'key.pem',
                     r'\\server\share\a.txt', '//server/a', r'\\?\C:\x.txt', r'C:\x.txt:stream',
                     '~/.aws/credentials', '~/.claude/.credentials.json', 'id_ed25519.pub',
                     home + r'\AppData\Local\Google\Chrome\User Data\Default\History',
                     '~/.git-credentials', os.path.join(config.DIR, 'config.json'),
                     os.path.join(config.DIR.upper(), 'CONFIG.JSON'), r'C:\x\.env.',
                     os.path.join(self.dir, 'x', '..', 'saved', 'config.json')):
            text, error = self.run_tool('read_file', path=path)
            self.assertTrue(error, path)
            self.assertRegex(text.lower(), 'off limits|not a file path', path)
        for path in ('~/Documents/environment.txt', r'C:\x\keyboard.md', r'C:\x\monkey.py'):
            tools.resolve(path)

    def test_write_asks(self):
        p = os.path.join(self.dir, 'new', 'n.txt')
        self.yes = False
        self.assertTrue(self.run_tool('write_file', path=p, content='hi')[1])
        self.assertFalse(os.path.exists(p))
        self.assertIn('hi', self.asked[0])
        self.yes = True
        self.assertFalse(self.run_tool('write_file', path=p, content='hi')[1])
        self.run_tool('write_file', path=p, content=' ho', append=True)
        with open(p) as fh:
            self.assertEqual(fh.read(), 'hi ho')
        self.assertIn('backed up', self.run_tool('write_file', path=p, content='x')[0])
        self.assertEqual(len(os.listdir(config.path('backups'))), 1)
        self.assertTrue(self.run_tool('write_file', path='~/.ssh/authorized_keys', content='x')[1])
        self.assertEqual(len(self.asked), 4)

    def test_game_tools_that_ask(self):
        self.yes = False
        for name, given in (('run_python', {'code': 'x'}), ('console_command', {'command': 'x'}),
                            ('destroy_actor', {'name': 'x'}),
                            ('set_text', {'name': 'x', 'text': 'y'})):
            self.assertTrue(self.box.run(name, given)[1], name)
            self.assertNotIn(name, self.played)
        self.mine = True
        self.assertFalse(self.box.run("destroy_actor", {"name": "x"})[1])
        self.assertEqual(len(self.asked), 4)
        self.run_tool('spawn_text', text='x')
        self.assertEqual(len(self.asked), 4)

    def test_spawn_file(self):
        self.assertTrue(self.run_tool('spawn_file', path=self.file('x.exe'))[1])
        self.assertFalse(self.run_tool('spawn_file', path=self.file('x.png'))[1])

    def test_bad_arguments(self):
        for name, given in (('read_file', {}), ('read_file', {'path': 3}), ('nope', {}),
                            ('read_file', {'path': 'a\0b'}),
                            ('read_file', {'path': 'x', 'start_line': 'y'}), ('read_file', None)):
            self.assertTrue(self.box.run(name, given)[1])
        with self.assertRaises(tools.ToolError):
            tools.arg({'v': [1, 2]}, 'v', 'vector')


NS = types.SimpleNamespace


def answer(*parts, **kw):
    """A reply of Gemini."""
    return 200, {'candidates': [{'content': {'parts': list(parts)}, 'finishReason': 'STOP', **kw}]}


def text(words, **kw):
    return dict(text=words, **kw)


def call(name, id=None, **args):
    return {'functionCall': dict(name=name, args=args, **({'id': id} if id else {})),
            'thoughtSignature': 'sig'}


BUSY = 503, {'error': {'message': 'high demand'}}


class FakeGemini:
    """Answers requests.post with a script, one entry per request."""

    def __init__(self, *script):
        self.script, self.asked = list(script), []

    def __call__(self, url, json, headers, **kw):
        import copy
        self.asked.append(NS(model=url.split('/')[-1].split(':')[0], body=copy.deepcopy(json),
                             headers=headers, **kw))
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return NS(status_code=step[0], json=lambda: step[1])


class Brains(Folder):

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'KEY'})
        p.start()
        self.addCleanup(p.stop)

    def talk(self, fake, *messages, box=None, b=None):
        out = []
        box = box or NS(run=lambda n, g: ([{'type': 'text', 'text': f'{n} {g}'}], False))
        b = self.b = brain.Brain(lambda k, t: out.append((k, t)), box)
        for m in messages:
            b.send(m)
        b._inbox.put(None)
        with mock.patch('requests.post', fake), mock.patch.object(brain.time, 'sleep'):
            b.start()
            b._thread.join(10)
        self.assertFalse(b._thread.is_alive())
        return out

    def test_reply(self):
        fake = FakeGemini(answer(text('hmm', thought=True), text('[Greeting] Hi, Robert')))
        out = self.talk(fake, 'Hello')
        self.assertEqual(out, [('status', 'thinking'), ('say', '[Greeting] Hi, Robert'),
                               ('done', None)])
        ask = fake.asked[0]
        self.assertEqual((ask.model, ask.headers), ('gemini-flash-latest', {'x-goog-api-key': 'KEY'}))
        self.assertNotIn('KEY', str(ask.body))
        self.assertEqual(ask.body['generationConfig'], {'thinkingConfig': {'thinkingLevel': 'low'}})
        # Another run carries on the same conversation
        fake = FakeGemini(answer(text('Again')))
        self.talk(fake, 'Hello again')
        self.assertEqual([c['role'] for c in fake.asked[0].body['contents']],
                         ['user', 'model', 'user'])
        # until he is told to forget it
        self.b.forget()
        fake = FakeGemini(answer(text('Who')))
        self.talk(fake, 'Hello')
        self.assertEqual(len(fake.asked[0].body['contents']), 1)

    def test_tools(self):
        picture = {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': 'x'}}
        box = NS(run=lambda n, g: ([picture], False) if n == 'look' else
                 ([{'type': 'text', 'text': 'no'}], True))
        fake = FakeGemini(answer(text('Looking.'), call('look', 'c1'), call('read_file', path='a')),
                          answer(text('Done')))
        out = self.talk(fake, 'go', box=box)
        self.assertEqual([x for x in out if x[0] != 'status'],
                         [('say', 'Looking.'), ('say', 'Done'), ('done', None)])
        self.assertIn(('status', 'look'), out)
        model, results = fake.asked[1].body['contents'][-2:]
        self.assertEqual(model['parts'][1]['thoughtSignature'], 'sig')      # sent back as it came
        a, b = (p['functionResponse'] for p in results['parts'])
        self.assertEqual((a['id'], a['parts'][0]['inlineData']['mimeType']), ('c1', 'image/png'))
        self.assertEqual(b, {'name': 'read_file', 'response': {'error': 'no'}})

    def test_slow_model(self):
        import requests
        fake = FakeGemini(requests.ReadTimeout(), answer(text('one')), answer(text('two')))
        out = self.talk(fake, 'a', 'b')
        self.assertEqual([t for k, t in out if k == 'say'], ['one', 'two'])
        self.assertEqual([x.model for x in fake.asked], ['gemini-flash-latest',
                         'gemini-flash-lite-latest', 'gemini-flash-lite-latest'])
        self.assertEqual(fake.asked[0].timeout[1], 5.0)

    def test_busy(self):
        out = self.talk(FakeGemini(BUSY, BUSY, BUSY, answer(text('ok'))), 'a')
        self.assertIn(('say', 'ok'), out)
        out = self.talk(FakeGemini(BUSY, BUSY, BUSY, BUSY), 'a')
        self.assertEqual(out[1:], [('error', 'Gemini: high demand'), ('done', None)])

    def test_a_failed_turn_is_forgotten(self):
        bad = 400, {'error': {'message': 'bad request'}}
        out = self.talk(FakeGemini(answer(call('look')), bad, answer(text('fine'))), 'a', 'b')
        self.assertIn(('error', 'Gemini: bad request'), out)
        self.assertEqual([c['parts'][0] for c in config.load_history()], [text('b'), text('fine')])

    def test_errors(self):
        for step, want in (((403, {'error': {'message': 'no'}}), 'did not accept the key'),
                           ((400, {'error': {'message': 'API key not valid'}}), 'did not accept'),
                           ((200, {'promptFeedback': {'blockReason': 'SAFETY'}}), 'SAFETY'),
                           (answer(finishReason='SAFETY'), 'SAFETY')):
            out = self.talk(FakeGemini(step), 'x')
            self.assertEqual(out[1][0], 'error')
            self.assertIn(want, out[1][1])
        quota = 429, {'error': {'message': 'quota\nmore'}}
        self.assertIn('free limit', self.talk(FakeGemini(*[quota] * 4), 'x')[1][1])

    def test_endless_tools(self):
        out = self.talk(FakeGemini(*[answer(call('look'))] * brain.MAX_STEPS), 'x')
        self.assertIn('lost', out[-2][1])

    def test_no_key(self):
        with mock.patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            out = self.talk(FakeGemini(), 'x')
        self.assertIn('config.json', out[1][1])

    def test_broken_config(self):
        config.load()
        with open(config.path('config.json'), 'w') as fh:
            fh.write('{oops')
        out = self.talk(FakeGemini(), 'x')
        self.assertIn('not valid JSON', out[1][1])

    def test_broken_history(self):
        config.save_history([])
        with open(config.path('history.json'), 'w') as fh:
            fh.write('{oops')
        self.assertIn(('say', 'ok'), self.talk(FakeGemini(answer(text('ok'))), 'x'))

    def test_trim(self):
        def turn(i):
            return [{'role': 'user', 'parts': [text(f'{i} ' + 'x' * 1000)]},
                    {'role': 'model', 'parts': [call('look')]},
                    {'role': 'user', 'parts': [{'functionResponse': {
                        'name': 'look', 'response': {'result': 'See'},
                        'parts': [{'inlineData': {'data': 'y' * 500000}}]}}]},
                    {'role': 'model', 'parts': [text('ok')]}]
        history = sum((turn(i) for i in range(500)), [])
        short = brain.trim(history)
        self.assertTrue(short[0]['parts'][0]['text'].startswith(f'{500 - len(short) // 4} '))
        self.assertGreater(len(short), 200)
        self.assertLess(len(str(brain._words(short))), brain.MAX_CHARS * 1.3)
        self.assertEqual(str(short).count('inlineData'), brain.KEEP_MEDIA)
        self.assertEqual(str(history).count('inlineData'), 500)         # not changed
        self.assertEqual(brain.trim(history[1:4]), [])
        big = [{'role': 'user', 'parts': [text('x' * 200000)]}]
        self.assertEqual(brain.trim(big), big)

    def test_instructions(self):
        self.assertIn('[Greeting]', brain.instructions())
        self.assertIn('Start by saying only:\nHi, Robert', brain.instructions())


class FakeBrain:
    def __init__(self, emit, box):
        self.emit, self.box, self.got = emit, box, []

    def send(self, text):
        self.got.append(text)

    def start(self):
        pass

    def close(self):
        pass

    def forget(self):
        pass


class FakeEars:
    def __init__(self, cfg):
        self.cfg, self.stopped, self.cancelled = cfg, False, False

    def start(self, heard):
        self.heard = heard

    def stop(self):
        self.stopped = True

    def cancel(self):
        self.cancelled = True


class Chat(Folder):

    def setUp(self):
        super().setUp()
        self.m = chat.Marcus(FakeBrain)
        mind = body.Mind({n: 1.0 for n in A.ALL})
        mouth = body.Mouth()

        def tick(dt):
            mind.tick(dt)
            return mouth.tick(dt)[1]
        self.body = NS(mind=mind, mouth=mouth, target=None, face_player=False, tick=tick)
        self.shown = []
        self.m._show = lambda text, keep=False, box=True: self.shown.append(text)
        self.m.chat = lambda: None
        self.m._follow = lambda: None
        p = mock.patch.object(chat, '_log')
        p.start()
        self.addCleanup(p.stop)
        self.m.attach(NS(), self.body)

    def run_until(self, done, seconds=10):
        end = time.monotonic() + seconds
        while not done() and time.monotonic() < end:
            self.m.tick(1 / 30)
            time.sleep(0.002)
        self.assertTrue(done())

    def test_conversation(self):
        self.m('Hello')
        self.assertEqual(self.m.brain.got, ['Hello'])
        self.assertIn('Greeting', [q[0] for q in self.body.mind._queue])
        self.m('Hello')                             # the cell was clicked again
        self.assertEqual(self.m.brain.got, ['Hello'])
        self.m.tick(0.03)
        self.assertEqual(self.body.mind.mode, 'think')
        self.m.brain.emit('say', '[Laugh] Ha. [Worry] Oh no.')
        self.m.brain.emit('done', None)
        played = []
        self.run_until(lambda: (played.append(self.body.mind.clip), 'Oh no.' in self.shown)[1])
        self.assertIn('Laugh', played)
        self.assertEqual(self.body.mind.mode, 'talk')
        self.run_until(lambda: self.body.mind.mode == 'idle')
        self.m('Hello')
        self.assertEqual(self.m.brain.got, ['Hello', 'Hello'])

    def test_interrupted(self):
        self.m('a')
        self.m.brain.emit('say', 'one [Glad] two [Happy] three')
        self.run_until(lambda: 'one' in self.shown)
        self.m('b')
        for _ in range(200):
            self.m.tick(0.05)
        self.assertNotIn('three', self.shown)
        self.assertEqual(self.m._waiting, 0)

    def ask(self, *answers):
        got = []
        self.m('do it')
        t = threading.Thread(target=lambda: got.append(self.m.brain.box.ask('Wipe the disk?')))
        t.start()
        self.run_until(lambda: any('Yes or no?' in s for s in self.shown))
        for a in answers:
            self.m(a)
        t.join(5)
        self.run_until(lambda: not self.m._questions)
        return got

    def test_yes(self):
        self.assertEqual(self.ask('Yes.'), [True])
        self.assertEqual(self.m.brain.got, ['do it'])

    def test_no(self):
        self.assertEqual(self.ask('no'), [False])
        self.assertEqual(self.m.brain.got, ['do it'])

    def test_other_words_are_no(self):
        self.assertEqual(self.ask('yes but first explain'), [False])
        self.assertEqual(self.m.brain.got, ['do it', 'yes but first explain'])

    def test_game_ends(self):
        got = []
        self.m('x')
        box = self.m.brain.box
        t = threading.Thread(target=lambda: got.append(box.run('run_python', {'code': '1'})))
        t.start()
        self.run_until(lambda: self.m._questions)
        self.m.detach(self.m.actor)
        t.join(5)
        self.assertTrue(got[0][1])
        self.assertTrue(box.run('look', {})[1])     # a brain of the last world

    def listen(self):
        made = []
        self.m._make_ears = lambda cfg: made.append(FakeEars(cfg)) or made[-1]
        self.m.listen()
        return made[-1]

    def test_listen(self):
        e = self.listen()
        self.assertEqual(e.cfg['stt_model'], 'latest_long')
        self.assertEqual(self.m.hearing, 'listening')
        e.heard('status', 'listening')
        self.m.tick(0.03)
        self.assertEqual(self.body.mind.mode, 'listen')
        self.assertEqual(self.shown[-1], '(listening)')
        self.m.listen()                             # again: that's all
        self.assertTrue(e.stopped)
        e.heard('status', 'transcribing')
        self.m.tick(0.03)
        self.assertEqual(self.body.mind.mode, 'think')
        self.m.listen()                             # too late to stop
        e.heard('text', 'Hello there.')
        self.m.tick(0.03)
        self.assertEqual(self.m.brain.got, ['Hello there.'])
        self.assertIsNone(self.m.hearing)
        self.assertIsNot(self.listen(), e)          # and again

    def test_listening_stops_him(self):
        self.m('a')
        self.m.brain.emit('say', 'one [Glad] two [Happy] three')
        self.run_until(lambda: 'one' in self.shown)
        self.listen()
        for _ in range(100):
            self.m.tick(0.05)
        self.assertNotIn('three', self.shown)

    def test_stopped_while_listening(self):
        e = self.listen()
        self.m('typed instead')
        self.assertTrue(e.cancelled)
        self.assertIsNone(self.m.hearing)
        e.heard('text', 'late')
        self.m.tick(0.03)
        self.assertEqual(self.m.brain.got, ['typed instead'])

    def test_heard_nothing(self):
        e = self.listen()
        e.heard('text', '')
        self.m.tick(0.03)
        self.assertIn("didn't hear", self.shown[-1])
        self.assertEqual(self.m.brain.got, [])
        e = self.listen()
        e.heard('error', 'There is no microphone.')
        self.m.tick(0.03)
        self.assertEqual(self.shown[-1], 'There is no microphone.')
        self.assertIsNone(self.m.hearing)

    def test_answer_by_voice(self):
        got = []
        self.m('do it')
        t = threading.Thread(target=lambda: got.append(self.m.brain.box.ask('Wipe the disk?')))
        t.start()
        self.run_until(lambda: any('Yes or no?' in s for s in self.shown))
        shown = len(self.shown)
        e = self.listen()
        e.heard('status', 'listening')
        self.m.tick(0.03)
        self.assertEqual(self.shown[shown:], [])    # the question stays
        e.heard('text', 'Yes.')
        self.run_until(lambda: got)
        t.join(5)
        self.assertEqual(got, [True])
        self.assertEqual(self.m.brain.got, ['do it'])

    def test_mic_button(self):
        from marcus_ai import popout
        self.m.box = box = popout.Popout(start=False)
        e = self.listen()
        self.m.tick(0.03)
        self.assertEqual(box.mic, 'listening')
        e.heard('status', 'transcribing')
        self.m.tick(0.03)
        e.heard('text', '')
        self.m.tick(0.03)
        mics = []
        while not box._todo.empty():
            item = box._todo.get()
            if item[0] == 'mic':
                mics.append(item[1])
        self.assertEqual(mics, ['listening', 'transcribing', None])


class Boxes(unittest.TestCase):

    def test_log(self):
        log = chatbox.Log()
        log.add('You', 'Hello')
        log.add('Marcus', 'Hi.', go_on=True)
        log.add('Marcus', 'Soup?', go_on=True)
        self.assertEqual(log.lines(), ['You: Hello', 'Marcus: Hi. Soup?'])
        log.end()
        log.add('Marcus', 'More.', go_on=True)
        self.assertEqual(log.lines()[-1], 'Marcus: More.')
        log.status = '(thinking)'
        self.assertEqual(log.lines()[-1], '(thinking)')

    def test_size(self):
        log = chatbox.Log()
        for i in range(100):
            log.add('You', f'{i} ' + 'word ' * 30)
        self.assertEqual(len(log.lines()), chatbox.ROWS)
        self.assertTrue(all(len(s) <= chatbox.COLS for s in log.lines()))
        self.assertLessEqual(len(log.entries), chatbox.KEPT)
        # All of what is asked about shows
        log.status = '\n'.join(f'line {i}' for i in range(40)) + '\n\nYes or no?'
        self.assertEqual(len(log.lines()), 42)
        self.assertEqual(log.lines()[0], 'line 0')

    def test_buttons(self):
        # Field, Mic and Pop side by side, half a margin apart and from the edges
        c = chatbox
        pop, mic = c.button_centers()
        self.assertAlmostEqual(pop + c.BUTTON / 2 + c.MARGIN / 2, c.WIDTH / 2)
        self.assertAlmostEqual(pop - mic, c.BUTTON + c.MARGIN / 2)
        field_right = -c.WIDTH / 2 + c.MARGIN / 2 + c.FIELD_WIDTH
        self.assertAlmostEqual(mic - c.BUTTON / 2 - c.MARGIN / 2, field_right)
        self.assertLessEqual(len(c.MIC_TEXT) * c.CHAR, c.BUTTON)
        self.assertGreater(c.TYPED_COLS, 30)

    def test_rows(self):
        log = chatbox.Log(rows=16)
        for i in range(40):
            log.add('You', str(i))
        self.assertEqual(len(log.lines()), 16)

    def test_load(self):
        log = chatbox.Log()
        log.load([{'role': 'user', 'parts': [{'text': 'Hello'}]},
                  {'role': 'model', 'parts': [{'functionCall': {}}]},
                  {'role': 'user', 'parts': [{'functionResponse': {}}]},
                  {'role': 'model', 'parts': [{'text': 'hm', 'thought': True},
                                              {'text': '[Greeting] Hi, [Worry] Robert.'}]}])
        self.assertEqual(log.lines(), ['You: Hello', 'Marcus: Hi, Robert.'])


class Popouts(unittest.TestCase):

    def test_like_a_box(self):
        from marcus_ai import popout
        log = chatbox.Log()
        log.add('You', 'Hi')
        box = popout.Popout(log, start=False)
        m = chat.Marcus(FakeBrain)
        m.box = box
        self.assertFalse(m.typing)
        box.add('Marcus', 'Hello.', go_on=True)
        box.status('(thinking)')
        shown = None
        while not box._todo.empty():
            shown = box._todo.get()
        self.assertEqual(shown, ('show', [('You', 'Hi'), ('Marcus', 'Hello.')], '(thinking)'))
        box._sent.put('one')
        box._sent.put('two')
        self.assertEqual(box.sent(), ['one', 'two'])
        self.assertEqual(box.sent(), [])
        self.assertFalse(box.pressed_mic())
        box._mic.put(True)
        box._mic.put(True)
        self.assertTrue(box.pressed_mic())
        self.assertFalse(box.pressed_mic())
        box.hearing('listening')
        self.assertEqual((box.mic, box._todo.get()), ('listening', ('mic', 'listening')))
        box.close()
        self.assertTrue(box.closed)

    def test_place(self):
        from marcus_ai.popout import place_beside
        screen = (1920, 1080)
        self.assertEqual(place_beside((100, 0, 820, 1280), (420, 640), screen), (820, 320))
        self.assertEqual(place_beside((1400, 100, 1900, 700), (420, 640), screen), (980, 80))
        self.assertEqual(place_beside(None, (420, 640), screen), (750, 220))
        x, _ = place_beside((0, 0, 1800, 1080), (420, 640), screen)
        self.assertEqual(x, 1380)

    def test_not_in_game(self):
        from marcus_ai import popout
        import ctypes
        front = ctypes.WinDLL('user32').GetForegroundWindow() if os.name == 'nt' else None
        if not front:
            self.skipTest('no foreground window')
        popout.windows.add(front)
        try:
            self.assertFalse(chat.in_game())
        finally:
            popout.windows.discard(front)


class Guard(unittest.TestCase):

    def test_leaving_the_game(self):
        focus = []
        m = chat.Marcus(FakeBrain)
        m.actor, m.body = NS(), NS()
        m.chat = lambda: focus.append('chat')
        text3d = types.ModuleType('actors.pyactor_text3d')
        text3d.PyActorText3D = NS(_unfocus=lambda: focus.append('left'))
        with mock.patch.dict(sys.modules, {'actors.pyactor_text3d': text3d}), \
                mock.patch.object(chat.Marcus, 'typing', new_callable=mock.PropertyMock) as typing, \
                mock.patch.object(chat, 'in_game') as here:
            typing.return_value, here.return_value = True, True
            m._guard_typing()
            self.assertEqual(focus, [])
            here.return_value = False
            m.run('my password')                    # typed in another program
            self.assertIsNone(m.brain)
            m._guard_typing()
            typing.return_value = False
            m._guard_typing()
            self.assertEqual(focus, ['left'])
            here.return_value = True
            m._guard_typing()
            m._guard_typing()
            self.assertEqual(focus, ['left', 'chat'])


def load_map():
    from importlib import util
    spec = util.spec_from_file_location('marcus_map_main', os.path.join(
        config.HERE, '..', 'maps', 'marcus_map', 'pyactor_main.py'))
    fake = types.ModuleType('unreal_engine')
    fake.FRotator = fake.FVector = object
    with mock.patch.dict(sys.modules, {'unreal_engine': fake}):
        main = util.module_from_spec(spec)
        spec.loader.exec_module(main)
    return main


class Framing(unittest.TestCase):

    def test_feet_on_the_bottom_edge(self):
        import math
        main = load_map()
        across = math.tan(math.radians(main.FOV / 2))
        for view, height in (((720, 1280), 100.0), ((720, 1280), 500.0),
                             ((720, 1280), 2000.0), ((1600, 900), 100.0)):
            (cx, cy, cz), (bx, by, bz), scale = main.framing((50.0, 20.0, 10.0), 350.0,
                                                             height, view)
            d, down = 50.0 - cx, across * view[1] / view[0]
            self.assertAlmostEqual(cz - d * down, 10.0)                 # feet at the bottom
            self.assertLessEqual(bz + height + main.TOP, cz + d * down + 1e-6)  # box in sight
            self.assertLessEqual(350.0 / 2 + main.SIDE, d * across + 1e-6)
            self.assertEqual((by, cy), (20.0, 20.0))                    # straight above him
            self.assertAlmostEqual(bz, 10.0 + scale * main.HEAD + main.GAP)  # right on his head
            self.assertGreaterEqual(scale * main.HEAD, main.MIN_HEIGHT - 1e-6)
        # A shorter box: Marcus bigger, the camera where it was
        a = main.framing((0, 0, 0), 350.0, 100.0, (720, 1280))
        b = main.framing((0, 0, 0), 350.0, 300.0, (720, 1280))
        self.assertGreater(a[2], b[2])
        self.assertEqual(a[0], b[0])
        self.assertAlmostEqual(a[2] - b[2], 200.0 / main.HEAD)
        # and the box top stays at the top
        self.assertAlmostEqual(a[1][2] + 100.0, b[1][2] + 300.0)
        # No box at all (popped out): he has the whole height, the camera stays
        c = main.framing((0, 0, 0), 350.0, 0.0, (720, 1280), gap=0.0)
        self.assertEqual(c[0], a[0])
        self.assertAlmostEqual(c[2] - a[2], (100.0 + main.GAP) / main.HEAD)

    def test_rows(self):
        main = load_map()
        self.assertEqual(main.rows_for(50.0, 350.0, (720, 1280), 13.0, 50.0), 0)
        self.assertEqual(main.rows_for(50.0 + 13.0 * 7.4, 350.0, (720, 1280), 13.0, 50.0), 7)
        most = main.rows_for(10 ** 6, 350.0, (720, 1280), 13.0, 50.0)
        box = 50.0 + 13.0 * most
        self.assertGreaterEqual(main.framing((0, 0, 0), 350.0, box, (720, 1280))[2] * main.HEAD,
                                main.MIN_HEIGHT - 1e-6)


class Gaze(unittest.TestCase):

    def test_aim(self):
        from marcus_ai import gaze
        # facing -X (yaw 180): straight ahead, then to his left (+Y in the world... -Y)
        self.assertEqual(tuple(round(v, 6) for v in gaze.aim(-1, 0, 0, 180)), (0.0, 0.0))
        side, up = gaze.aim(-1, 0, 1, 180)
        self.assertAlmostEqual(up, 45.0)
        self.assertAlmostEqual(side, 0.0)
        left, _ = gaze.aim(-1, -1, 0, 180)
        right, _ = gaze.aim(-1, 1, 0, 180)
        self.assertAlmostEqual(left, -right)
        self.assertAlmostEqual(abs(left), 45.0)

    def test_share(self):
        from marcus_ai import gaze
        (hs, hu), (es, eu) = gaze.share(60.0, -10.0)
        self.assertEqual((hs, hu, es, eu), (45.0, -10.0, 15.0, 0.0))
        (hs, _), (es, _) = gaze.share(-200.0, 0.0)
        self.assertEqual((hs, es), (-45.0, -25.0))

    def test_ray(self):
        from marcus_ai import gaze
        self.assertEqual(gaze.ray(360, 640, (720, 1280), 90.0), (1.0, 0.0, 0.0))
        x, y, z = gaze.ray(720, 0, (720, 1280), 90.0)
        self.assertAlmostEqual(y, 1.0)
        self.assertAlmostEqual(z, 640 / 360)


if __name__ == '__main__':
    unittest.main()
