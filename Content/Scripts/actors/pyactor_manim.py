"""
pyactor_manim.py - hosts a manim scene. Spawn with ue_spawn.spawn_manim(...).

    actor.get_py_proxy().player.click()     same as clicking its sphere
    actor.get_py_proxy().player.state       baking, ready, playing, paused, error

The player ticks itself (an engine ticker), so this needs no tick of its own:
a host Blueprint may have ticking switched off.

Everything is in ue_math.manim_render.client: UEP reloads this module for
every component, so nothing can be kept here.
"""

class PyActorManim:

    player = None

    def setup(self, scene=None, path=None, code=None, uu=40.0, fps=30,
              autoplay=False, panel=False):
        """Show a scene here, instead of the one before if there was one."""
        from ue_math.manim_render.client import ManimPlayer, make_job
        if self.player is not None:
            self.player.close()
            self.player = None
        self.player = ManimPlayer(self.uobject.get_actor_location(),
                                  make_job(scene, path, code, fps),
                                  uu=uu, autoplay=autoplay, panel=panel)
        self.player.start()
        return self.player

    def end_play(self, reason):
        if self.player is not None:
            self.player.close()
            self.player = None
