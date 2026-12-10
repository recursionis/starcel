"""Offline tests of world_save with stand-ins for unreal_engine and ue_spawn.

    python test_world_save.py
"""
import os
import shutil
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault('test_world_save', sys.modules[__name__])  # for Hooked


# stand-ins

class FVector:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


class FRotator:
    def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
        self.roll, self.pitch, self.yaw = roll, pitch, yaw


class FTransform:
    def __init__(self, loc, rot, scale):
        self.translation, self.rotation, self.scale = loc, rot, scale


class Text3D:
    def __init__(self, text):
        self.Text = text


class Actor:
    def __init__(self, world, name, proxy=None, loc=(0, 0, 0), rot=(0, 0, 0),
                 scale=(1, 1, 1)):
        self.world, self.name, self.proxy = world, name, proxy
        self.t = FTransform(FVector(*loc), FRotator(*rot), FVector(*scale))
        self.destroyed = False
        self.components = {}
        if proxy is not None:
            proxy.uobject = self
        world.actors.append(self)

    def get_py_proxy(self):
        return self.proxy

    def get_name(self):
        return self.name

    get_actor_label = get_name

    def get_actor_location(self):
        return self.t.translation

    def get_actor_rotation(self):
        return self.t.rotation

    def get_actor_scale(self):
        return self.t.scale

    def set_actor_transform(self, t):
        self.t = t

    def get_actor_component(self, name):
        return self.components.get(name)

    def actor_destroy(self):
        self.destroyed = True
        self.world.actors.remove(self)


class World:
    def __init__(self, name='TestMap'):
        self.name, self.actors = name, []

    def all_actors(self):
        return list(self.actors)

    def get_name(self):
        return self.name


def proxy_class(key, **attrs):
    module, _, name = key.rpartition('.')
    cls = type(name, (), dict(attrs))
    cls.__module__, cls.__qualname__ = module, name
    return cls


Plotter = proxy_class('actors.pyactor_plotter.PyActorPlotter',
                      function_expr='sin(x)+cos(y)', plot_type='surface',
                      mesh_mode='mesh_section', curve_mode='tube',
                      orientation='ground_table', resolution=32,
                      x_range=(-3, 3), y_range=(-3, 3), z_range=(-2, 2),
                      units_per_uu=100.0, show_grid=True, colormap='viridis',
                      color_function=None)
Executor = proxy_class('actors.pyactor_text3d_executor.PyActorText3DExecutor')
Cursor = proxy_class('actors.pyactor_cursor.PyActorCursor')
Generic = proxy_class('mymod.Generic', saveable=True)


class Hooked:
    def save_state(self):
        return {'n': self.n}

    @classmethod
    def restore_state(cls, state, loc, rot, scale, label):
        a = Actor(WORLD, label, Hooked())
        a.proxy.n = state['n']
        return a


Hooked.__module__ = 'test_world_save'

WORLD = World()
SPAWNED = []


def _spawn(kind):
    def spawn(**kw):
        name = kw.get('name') or kind
        proxy = {'plot': Plotter, 'exec': Executor}[kind]()
        a = Actor(WORLD, name, proxy)
        SPAWNED.append((kind, kw))
        if kind == 'plot':
            for k, v in kw.items():
                if hasattr(Plotter, k):
                    setattr(proxy, k, v)
        if kind == 'exec':
            child = Actor(WORLD, name + '_text')
            child.components['Text3DComponent'] = Text3D(kw['text'])
            a.text3d_actor = child
        return a
    return spawn


def spawn_pyactor(module, cls, location=None, rotation=None, scale=None,
                  name=None):
    SPAWNED.append(('pyactor', dict(module=module, cls=cls)))
    return Actor(WORLD, name, Generic())


ue = types.ModuleType('unreal_engine')
ue.FVector, ue.FRotator, ue.FTransform = FVector, FRotator, FTransform
ue.log = ue.log_warning = lambda msg: None
sys.modules['unreal_engine'] = ue
fake_spawn = types.ModuleType('ue_spawn')
fake_spawn.spawn_plot = _spawn('plot')
fake_spawn.spawn_text3d_executor = _spawn('exec')
fake_spawn.spawn_pyactor = spawn_pyactor
sys.modules['ue_spawn'] = fake_spawn

import world_save  # noqa: E402


class SaveLoad(unittest.TestCase):
    def setUp(self):
        WORLD.actors.clear()
        SPAWNED.clear()
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, 'w.world.pkl')

    def tearDown(self):
        shutil.rmtree(self.dir)

    def populate(self):
        p = Plotter()
        p.function_expr = 'x*y'
        p.color_function = lambda x, y, z: x      # can't be pickled
        Actor(WORLD, 'Plot1', p, loc=(1, 2, 3), rot=(0, 10, 20), scale=(2, 2, 2))
        e = Actor(WORLD, 'Cell', Executor(), loc=(5, 0, 0))
        child = Actor(WORLD, 'Cell_text')
        child.components['Text3DComponent'] = Text3D('print(1)')
        e.text3d_actor = child
        out = Actor(WORLD, 'Out', Executor())           # e's output cell
        e.proxy._output_parent = out
        Actor(WORLD, 'Cursor', Cursor())
        Actor(WORLD, 'Static')                           # no proxy
        g = Generic()
        g.count, g.handle = 7, (lambda: None)
        Actor(WORLD, 'Gen', g)
        h = Hooked()
        h.n = 42
        Actor(WORLD, 'Hook', h)

    def test_capture_picks_saveable_only(self):
        self.populate()
        recs = {r['label']: r for r in world_save.capture(WORLD)}
        self.assertEqual(set(recs), {'Plot1', 'Cell', 'Gen', 'Hook'})
        self.assertEqual(recs['Plot1']['state']['function_expr'], 'x*y')
        self.assertIsNone(recs['Plot1']['state']['color_function'])
        self.assertEqual(recs['Plot1']['transform'],
                         ((1, 2, 3), (0, 10, 20), (2, 2, 2)))
        self.assertEqual(recs['Cell']['state'], {'text': 'print(1)'})
        self.assertEqual(recs['Gen']['state'], {'count': 7})
        self.assertEqual(recs['Hook']['how'], world_save.HOOK)

    def test_round_trip(self):
        self.populate()
        world_save.save_world(self.path, world=WORLD)
        actors = world_save.load_world(self.path, world=WORLD)
        self.assertEqual(len(actors), 4)
        names = sorted(a.name for a in WORLD.actors)
        # old saveable actors, their children and output cell are gone
        self.assertEqual(names, sorted(['Cursor', 'Static', 'Plot1', 'Cell',
                                        'Cell_text', 'Gen', 'Hook']))
        by = {a.name: a for a in WORLD.actors}
        self.assertEqual(by['Plot1'].proxy.function_expr, 'x*y')
        self.assertEqual(by['Plot1'].t.scale.x, 2)
        self.assertEqual(by['Plot1'].t.rotation.yaw, 20)
        self.assertEqual(by['Cell'].t.translation.x, 5)
        self.assertEqual(by['Gen'].proxy.count, 7)
        self.assertEqual(by['Hook'].proxy.n, 42)
        self.assertIn(('pyactor', dict(module='mymod', cls='Generic')), SPAWNED)

    def test_load_without_clear_keeps_existing(self):
        self.populate()
        world_save.save_world(self.path, world=WORLD)
        before = len(WORLD.actors)
        world_save.load_world(self.path, clear=False, world=WORLD)
        self.assertEqual(len(WORLD.actors), before + 5)   # 4 + the cell's text

    def test_one_failure_does_not_stop_the_rest(self):
        self.populate()
        world_save.save_world(self.path, world=WORLD)
        orig = fake_spawn.spawn_plot
        fake_spawn.spawn_plot = lambda **kw: 1 / 0
        try:
            actors = world_save.load_world(self.path, world=WORLD)
        finally:
            fake_spawn.spawn_plot = orig
        self.assertEqual(len(actors), 3)

    def test_save_path(self):
        self.assertEqual(world_save.save_path('lab'),
                         os.path.join(world_save.SAVE_DIR, 'lab.world.pkl'))
        self.assertTrue(world_save.SAVE_DIR.endswith(os.path.join('Starcel9',
                                                                  'Saved', 'Worlds')))


if __name__ == '__main__':
    unittest.main()
