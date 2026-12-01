import unreal_engine as ue


# Python proxy of Marcus, the Gemini chatbot (marcus_ai/game.py spawn_marcus).
#
# UEP reloads this module whenever the actor spawns, so nothing is kept here:
# the conversation is marcus_ai.chat.marcus. Clicking him opens the prompt.

class PyActorMarcus:

    def begin_play(self):
        self._body = None
        self._mouse_was_down = True
        self._failed = False
        self.uobject.SetActorTickEnabled(True)
        from click_helpers import setup_player_controller
        self._pc = setup_player_controller(self.uobject)

    def tick(self, dt):
        if self._failed:
            return
        from marcus_ai.chat import marcus
        if self._body is None:
            # Components are added after begin_play
            try:
                self._start(marcus)
            except Exception as e:
                self._failed = True
                ue.log_warning(f'marcus: could not start: {e}')
                return
        if marcus.actor is None:
            marcus.attach(self.uobject, self._body)     # the other one is gone
        if marcus.actor is not self.uobject and marcus.actor != self.uobject:
            return          # another Marcus has been spawned since
        marcus.tick(min(dt, 0.1))
        self._poll_click(marcus)

    def _start(self, marcus):
        from marcus_ai.body import Body
        mesh = self.uobject.get_actor_component('Body')
        if mesh is None:
            raise RuntimeError('spawn him with marcus_ai.game.spawn_marcus()')
        self._body = Body(self.uobject, mesh)
        if marcus.actor is not None:
            marcus.detach(marcus.actor)
        marcus.attach(self.uobject, self._body)
        self._body.mind.do('Warp')

    def _poll_click(self, marcus):
        from click_helpers import cursor_hit_actor, is_mouse_down
        down = is_mouse_down(self._pc)
        if down and not self._mouse_was_down:
            from gizmo_edit_mode import GizmoEditMode
            if (getattr(GizmoEditMode, 'active', None) is None
                    and cursor_hit_actor(self.uobject, self._pc) == self.uobject):
                marcus.chat()
        self._mouse_was_down = down

    def end_play(self, reason):
        from marcus_ai.chat import marcus
        marcus.detach(self.uobject)
