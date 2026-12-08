"""
marcus_ai - Marcus, a Gemini chatbot with a body

    from marcus_ai import marcus
    marcus("Hello")             talk to him (spawns him if needed)

In a Text3D executor `marcus` is already there. Or click him and type.

    chat.py         marcus(): conversation, speech and questions, per tick
    chatbox.py      the panel of MarcusMap with the conversation and a line to type into
    body.py         his clips, postures, walking, mouth and eyes
    brain.py        Gemini, on a background thread
    tools.py        what Gemini may do, and what it has to ask for
    game.py         the tools that touch Unreal, and spawn_marcus()
    animations.py   what each clip means
    voice.py        TikTok voice and lip movements
    ears.py         the microphone and Google Cloud Speech-to-Text: marcus.listen()
    config.py       keys and settings: Saved/Marcus/config.json
    persona.txt     who he is
    tests.py        python -m marcus_ai.tests, in Content/Scripts

actors/pyactor_marcus.py is his actor.
"""

from marcus_ai.chat import marcus      # noqa: F401
