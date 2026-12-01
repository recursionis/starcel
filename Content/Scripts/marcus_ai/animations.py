"""
animations.py - what Marcus's clips (Content/Models/marcus/animations) mean

Every clip is here. Descriptions are of what the model is seen doing in it and
go into Gemini's instructions, so that it can pick clips itself. Nothing here
needs Unreal.

A reply from Gemini has clip names in square brackets before the words they go
with; parse_reply() splits it:

    "[Greeting] Hi, Robert. [Question] Where is my soup?"
"""

import difflib
import random
import re

PATH = '/Game/Models/marcus/animations/neon_mo_{0}.neon_mo_{0}'

# One-shot gestures, played standing. name -> what it looks like; when to use it
GESTURES = {
    # greeting and leaving
    'Greeting':      'polite bow hello',
    'Introduction':  'arm out; introducing himself, someone or something',
    'Goodbye':       'waves; farewell',
    'GetOut':        'shooing motion; go away, rejection',
    'LetsGo':        'raises a fist high; setting off on a mission, hype',
    'Summon':        'sweeping casting gesture; conjuring or spawning something',
    'TakeOut':       'reaches out and holds something up; here, take this',
    'Erase':         'wide wiping swipe; deleting, dismissing, never mind',
    # feelings
    'Happy':         'sways cheerfully; content, pleased',
    'Glad':          'arms up, delighted; good news',
    'Frolic':        'bouncy wiggle dance; silly, playful',
    'Laugh':         'laughs with an arm out',
    'Surprise':      'startled, hands up; shock, panic',
    'Worry':         'nervous fidgeting; anxious, guilty, in trouble',
    'Lonely':        'arms out, forlorn; sad, whining, begging',
    'Positive':      'leans in with fists clenched; determined, encouraging, yes',
    'Praise':        'clasps hands; well done, compliment',
    'Interest':      'leans in curiously; intrigued, suspicious',
    'Pose':          'strikes a proud pose with a raised hand; showing off, smug',
    'SeeFarAway':    'reaches forward and looks into the distance; searching, lookout',
    # talking
    'Question':      'shifts and shrugs; asking, confused',
    'Explanation':   'one hand up by his face; explaining, making a point, bureaucratic',
    'Speaking1':     'small talking gesture with hands low',
    'Speaking2':     'talking gesture with one hand raised',
    'LowTalking':    'long swaying mumble; secretive, conspiratorial, hushed',
    # doing things
    'Operation':     'taps at an invisible control panel; working on the computer',
    'Read':          'holds and reads a document; reading a file',
    'PlayPiano':     'plays an invisible piano; music, showing off',
    'Water':         'bends down and scoops; gardening, picking something up',
    'Stroke':        'crouches and pets something; comforting a small creature',
    'Drink':         'sits and drinks; thirsty, tea, soup',
    # bigger reactions, stepping forward
    'ResultClearSS':     'crouches, then throws his arms wide; spectacular triumph',
    'ResultClearA':      'big victory jump; success',
    'ResultClearB':      'happy hop with hands up; modest success',
    'ResultHighTouch':   'lunges and winds up for a high five; celebrating together',
    'ResultFind':        'peers through his hands and spots something; found it',
    'ResultFindSpecial': 'amazed at a find, hands by face; found something special',
    'ResultFailed':      'staggers, leaning back; failure, disaster, injury',
    'ResultFailed2':     'slumps over, dejected; disappointment, apology',
    # flying tricks
    'FlyDolphin_L':   'swims through the air like a dolphin, on his left',
    'FlyDolphin_R':   'the same on his right',
    'FlyMoonsault_L': 'flying backflip from the left',
    'FlyMoonsault_R': 'flying backflip from the right',
    'FlyDive_L':      'arcs up and dives from the left',
    'FlyDive_R':      'the same from the right',
    'FlySpike_L':     'shoots up from below and to the left',
    'FlySpike_R':     'the same to the right',
    'FlyNor2High_L':  'swoops from his left out to the far right',
    'FlyNor2High_R':  'the same mirrored',
    'FlyShake_L':     'trembling flight; turbulence, on his left',
    'FlyShake_R':     'the same on his right',
    'StandFlyingLeft':  'hovers and banks to the left',
    'StandFlyingRight': 'hovers and banks to the right',
    'ResultStart':    'launches from below and lands; dramatic entrance',
    'FlyingIntro':    'takes off and flies away into the distance; dramatic exit',
}

# Flight in stages. Played by name on request; not worth describing one by one.
FLIGHT = ['FlyStart', 'FlyLow', 'FlyNear_L', 'FlyNear_R', 'FlyNear2Nor_L', 'FlyNear2Nor_R',
          'FlyNor2Near_L', 'FlyNor2Near_R', 'FlyHigh2Near_L', 'FlyHigh2Near_R',
          'FlyHigh2Nor_L', 'FlyHigh2Nor_R', 'FlyHigh2Nor2_L', 'FlyHigh2Nor2_R',
          'FlyHighSpeed_L', 'FlyHighSpeed_R', 'FlyShakeStart_L', 'FlyShakeStart_R']

# Ways of staying put: name -> (enter, loop, leave, description). He stays in
# one until told otherwise; a standing gesture leaves it first.
POSTURES = {
    'Stand':  (None, 'Idle', None, 'stand normally'),
    'Squat':  ('StartSquat', 'Squat', 'EndSquat', 'squat down'),
    'Crouch': ('StartHalfRising', 'HalfRising', 'EndHalfRising',
               'bend right over; exhausted, sick, hiding'),
    'Chair':  ('ChairSit', 'ChairCharge', 'ChairStand',
               'sit on an invisible chair; resting, recharging'),
    'Sofa':   ('SofaSit', 'SofaIdle', 'SofaStand', 'lounge on an invisible sofa'),
    'Sleep':  ('SofaSit', 'SofaSleep', 'SofaStand', 'fall asleep sitting'),
    'Hover':  (None, 'StandFlying', None, 'hover in the air'),
    'Perch':  ('ResultStartIn', 'ResultStartIdle', 'ResultStartOut',
               'rocket 8 meters up and wait there; leaving it lands him again'),
}

# Used by the actor itself
IDLE, LISTEN, WALK = 'Idle', 'Listen', 'WalkFwdLoop'
TURN = {-1: 'Turn_L', 1: 'Turn_R'}
WARP_OUT, WARP_IN = 'GoodbyeWarp', 'Warp'
TALK = ('Speaking1', 'Speaking2', 'Explanation')
FIDGETS = ('SeeFarAway', 'Interest', 'Frolic', 'Happy', 'Pose', 'Question', 'Lonely')

# Clips that only make sense in a posture
NEEDS = {'Drink': 'Sofa', 'Stroke': 'Squat',
         'StandFlyingLeft': 'Hover', 'StandFlyingRight': 'Hover'}
SEATED_LISTEN = {'Sofa': 'SofaListen'}

# What he does while a tool of tools.py runs
TOOL_CLIPS = {
    'read_file': 'Read', 'list_directory': 'Operation', 'search_files': 'SeeFarAway',
    'write_file': 'Operation', 'open_file': 'TakeOut', 'run_python': 'Operation',
    'console_command': 'Operation', 'list_actors': 'SeeFarAway', 'get_actor': 'Interest',
    'player_info': 'Interest', 'move_actor': 'Summon', 'spawn_text': 'Summon',
    'spawn_shape': 'Summon', 'spawn_file': 'Summon', 'color_actor': 'Summon',
    'set_text': 'Operation', 'destroy_actor': 'Erase', 'change_background': 'Summon',
    'look': 'SeeFarAway',
}

ALL = sorted(set(GESTURES) | set(FLIGHT) | set(TURN.values()) | set(SEATED_LISTEN.values())
             | {IDLE, LISTEN, WALK, WARP_OUT, WARP_IN}
             | {c for p in POSTURES.values() for c in p[:3] if c})
_BY_LOWER = {n.lower(): n for n in ALL}
_BY_LOWER.update({p.lower(): p for p in POSTURES})      # "Squat" is the posture


def lift(clip):
    """How far to raise the model for *clip*, in UU. Flight clips are made
    around the origin, so they would be in the floor."""
    if clip.startswith(('FlyDive', 'FlyMoonsault', 'FlyLow', 'FlySpike')):
        return 340.0
    if clip.startswith('Fly') and clip != 'FlyingIntro':
        return 120.0
    return 40.0 if clip.startswith('StandFlying') else 0.0


def blend(clip):
    """Seconds of cross-fade into *clip*."""
    return 0.6 if clip.startswith(('Fly', 'ResultStart', 'StandFlying')) else 0.25


def find(name):
    """The clip or posture called *name*, whatever its case and prefix, or None."""
    name = re.sub(r'^neon_mo_', '', name.strip(), flags=re.I)
    name = re.sub(r'[\s-]', '', name).lower()
    if name not in _BY_LOWER:       # Gemini misspells some
        name = (difflib.get_close_matches(name, _BY_LOWER, 1, 0.85) or [None])[0]
    return _BY_LOWER.get(name)


_TAG = re.compile(r'\[([A-Za-z][A-Za-z0-9_ -]{1,30})\]')


def parse_reply(text):
    """[(clip or posture or None, words)] of a reply. Brackets that aren't
    the name of a clip stay in the words."""
    parts, clip, words, at = [], None, '', 0
    for m in _TAG.finditer(text):
        name = find(m.group(1))
        if name is None:
            continue
        words += text[at:m.start()]
        at = m.end()
        if words.strip() or clip:
            parts.append((clip, _tidy(words)))
        clip, words = name, ''
    words += text[at:]
    if words.strip() or clip:
        parts.append((clip, _tidy(words)))
    return parts


def _tidy(words):
    return re.sub(r'[ \t]+', ' ', words).strip()


# Reactions to what the user types, shown while Gemini is still thinking
_REACTIONS = [
    (r'\b(bye|goodbye|good night|see ya)\b', 'Goodbye'),
    (r'\b(hi|hello|hey|yo|sup|howdy|good (morning|evening|afternoon))\b', 'Greeting'),
    (r'\b(lol|lmao|haha\w*|funny|joke)\b', 'Laugh'),
    (r'\b(thanks|thank you|good job|love you|great|awesome)\b', 'Glad'),
    (r'\b(shut up|stupid|idiot|hate|ugly|fired)\b', 'Surprise'),
    (r'\b(sad|sorry|died)\b', 'Lonely'),
    (r'\b(dance|party)\b', 'Frolic'),
    (r'\b(find|search|look for|where)\b', 'SeeFarAway'),
]


def reaction(message):
    """A clip to answer *message* with at once, or None."""
    for pattern, clip in _REACTIONS:
        if re.search(pattern, message.lower()):
            return clip
    return 'Question' if message.rstrip().endswith('?') else None


def talk_clip(last=None):
    return random.choice([c for c in TALK if c != last])


def instructions():
    """The part of Gemini's instructions about animations."""
    gestures = '\n'.join(f'{n}: {d}' for n, d in GESTURES.items())
    postures = '\n'.join(f'{n}: {v[3]}' for n, v in POSTURES.items())
    return f'''Animation
Your body acts out animation names that you write in square brackets, right before the words they go with, like:
[Greeting] Hi, Robert. [Worry] The soup situation has developed.
Put one before your first words, and another wherever the emotion clearly changes; one to three per reply. Choose by what the words mean, vary them, and use Speaking1, Speaking2 or Explanation when nothing stronger fits. Use only these names. Brackets are never spoken. Big jumps and flying are for moments that earn them or when asked.
Gestures:
{gestures}
Other flight clips: {', '.join(FLIGHT)}
Postures, which last until you change them (Stand gets you up; change one only when it fits or when asked):
{postures}
To walk or teleport somewhere use the go_to tool instead.'''
