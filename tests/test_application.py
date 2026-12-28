import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")

import pygame

import main
from globals import Global
from lib import hashlife, snapshot
from lib.cell import CellStorage as cs
from lib.history import History
from lib.rect import SaveBox
from lib.screens import update_screen


GLIDER = cs.patterns[0].copy()


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        # The app uses class attributes for UI state.
        self.enterContext(patch.multiple(cs, history=History(), fake=hashlife.empty(),
                                         patterns=[[(0, 0, None)], []], arts=[[]], pattern_index=0,
                                         figure=cs.point, draw_mode=cs.point_mode, erase_mode=False,
                                         x=0, y=0, size=64, color=cs.colors['red'], transparency=255,
                                         screen=None, grid=None, grid_mode=False, pause=True))
        self.enterContext(patch.multiple(Global, hidden_mode=0, use_music=False, dt=.25, dt_music=.5))

    def test_snapshot_and_rollback(self):
        root = hashlife.edit(hashlife.empty(), ((x, y, (4, 5, 6, 7)) for x in range(64) for y in range(64)))
        cs.history.replace(root)
        cs.paint(-5, 15, fake=True)
        buffer = io.StringIO()
        snapshot.save(buffer)
        self.assertLess(len(buffer.getvalue()), 1500)
        cs.clear()
        cs.clear(fake=True)
        cs.x = 42
        buffer.seek(0)
        snapshot.load(buffer, full=False)
        self.assertIs(cs.history.root, root)
        self.assertEqual(cs.x, 42)
        self.assertEqual(cs.fake.population, 0)
        buffer.seek(0)
        snapshot.load(buffer)
        self.assertEqual(cs.x, 0)
        self.assertEqual(hashlife.get(cs.fake, -5, 15), cs.colors['fake'])
        self.assertEqual(cs.patterns[0], [(0, 0, None)])

    def test_legacy_save(self):
        snapshot.load(io.StringIO(
            "10.0 20.0 8.0\n[(-9.0, 30.0), (0, 0)]\n[(1, 2, 3), Color(7, 8, 9, 10)]\n0\n[[(0, 0)], []]\n"
            "0.125\n[(4, 4)]\n(1, 2, 3, 128)\n1\nFalse\n"))
        self.assertEqual(hashlife.get(cs.history.root, -9, 30), (1, 2, 3, 255))
        self.assertEqual(cs.patterns[0], [(0, 0, None)])
        self.assertEqual(hashlife.get(cs.history.root, 0, 0), (7, 8, 9, 10))
        self.assertEqual(cs.fake.population, 1)
        self.assertFalse(Global.use_music)
        self.assertEqual(cs.transparency, 128)
        self.assertEqual(cs.get_ij(10, 20), (0, 0))

    def test_music_from_births_only(self):
        cs.screen = pygame.Surface((640, 480))
        cs.x, cs.y = 320, 240
        for x in range(-1, 2):
            cs.paint(x, 0)
        cs.right_frame()
        with patch("lib.cell.play_note") as play:
            cs.play_music(1.0)
            play.assert_called_once_with(1, 7, 0, note_dur=1.0)

    def test_glider_color_click_and_immediate_drag(self):
        cs.patterns = [GLIDER.copy(), []]
        cs.size = 16

        def exercise(ctx):
            def pos(i):
                return cs.x + i * cs.size + 8, cs.y + 8

            def key(code):
                return [pygame.event.Event(t, key=code) for t in (pygame.KEYDOWN, pygame.KEYUP)]

            def mouse(kind, i):
                return pygame.event.Event(kind, pos=pos(i), button=1)

            def cycle(*events):
                for event in events:
                    pygame.event.post(event)
                update_screen(ctx)

            def check_glider(i, color):
                x, y = pos(i)
                for dx, dy, _ in GLIDER:
                    self.assertEqual(hashlife.get(cs.history.root, i + dx, dy), cs.colors[color])
                    pixel = cs.screen.get_at((x + dx * cs.size, y - dy * cs.size))
                    self.assertEqual(pixel, cs.colors[color])

            with patch('lib.screens.time', return_value=100.0) as now:
                cycle(*key(pygame.K_p), *key(pygame.K_2), mouse(pygame.MOUSEBUTTONDOWN, -6))
                check_glider(-6, 'green')
                now.return_value += .016
                cycle(*key(pygame.K_3), mouse(pygame.MOUSEMOTION, 0), mouse(pygame.MOUSEBUTTONUP, 0))
                check_glider(-6, 'green')
                check_glider(0, 'blue')
                self.assertEqual(cs.history.root.population, 10)

                cs.pause = False
                Global.dt = 1 / 128
                ctx.refresh_rate = 144
                Global.t = now.return_value - Global.dt
                cycle(*key(pygame.K_4), mouse(pygame.MOUSEBUTTONDOWN, 6), mouse(pygame.MOUSEBUTTONUP, 6))
                check_glider(6, 'yellow')
                self.assertEqual(cs.history.frame, 0)
                now.return_value += Global.dt
                cycle()
                self.assertEqual(cs.history.frame, 1)
                self.assertEqual(cs.history.root.population, 15)
            ctx.running = False

        with patch.object(SaveBox, 'upd_by_file'), patch.object(main, 'update_screen', exercise):
            main.main()

    def test_playback_draws_each_glider_phase_even_after_a_stall(self):
        def exercise(ctx):
            cs.pause = False
            Global.dt = 1 / 128
            Global.t = 100.0
            glider = [(0, 2), (1, 2), (2, 2), (2, 1), (1, 0)]
            cs.history.replace(hashlife.edit(hashlife.empty(), ((x, y, cs.color) for x, y in glider)))
            presented = []

            def record_frame():
                visible = {(x, y) for y in range(-1, 5) for x in range(-1, 5)
                           if cs.screen.get_at((cs.x + x * cs.size, cs.y - y * cs.size)) == cs.color}
                presented.append((cs.history.frame, visible))

            with patch('lib.screens.time') as now, patch('pygame.display.update', record_frame):
                for tick in (1, 2, 3, 4, 10, 11):
                    now.return_value = 100.0 + tick / 128
                    update_screen(ctx)
                self.assertEqual([frame for frame, _ in presented], list(range(1, 7)))
                self.assertEqual(presented[3][1], {(x + 1, y + 1) for x, y in glider})
                self.assertEqual(len({frozenset(points) for _, points in presented[:4]}), 4)

                ctx.refresh_rate = 120
                now.return_value = Global.t + 1 / 128
                update_screen(ctx)
                self.assertEqual(cs.history.frame, 6)
                now.return_value = Global.t + 1 / 120
                update_screen(ctx)
                self.assertEqual(presented[-1][0], 7)
            ctx.running = False

        with patch.object(SaveBox, 'upd_by_file'), patch.object(main, 'update_screen', exercise), \
                patch('pygame.display.get_current_refresh_rate', return_value=144):
            main.main()

    def test_headless_input_pause_and_inventory(self):
        def key(code):
            return [pygame.event.Event(t, key=code) for t in (pygame.KEYDOWN, pygame.KEYUP)]

        def cycle(ctx, *events):
            for event in events:
                pygame.event.post(event)
            update_screen(ctx)

        def exercise(ctx):
            cycle(ctx)
            with patch("pygame.event.wait", return_value=pygame.event.Event(pygame.NOEVENT)) as wait, \
                    patch("pygame.display.update") as draw:
                cycle(ctx)
                wait.assert_called_once()
                draw.assert_not_called()
            click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(cs.x + 1, cs.y + 1), button=1)
            cycle(ctx, click)
            self.assertEqual(cs.history.root.population, 1)
            cycle(ctx, *key(pygame.K_b))
            self.assertEqual(cs.history.root.population, 0)
            cycle(ctx, *key(pygame.K_v), *key(pygame.K_g))
            self.assertEqual(cs.history.root.population, 1)
            cycle(ctx, *key(pygame.K_SPACE))
            Global.t -= Global.dt
            cycle(ctx)
            self.assertGreaterEqual(cs.history.frame, 1)
            # Holding V must suppress playback even before key repeat starts.
            cs.history.move(72)
            start = cs.history.frame
            with patch("lib.history.advance", side_effect=AssertionError("unexpected simulation")):
                cycle(ctx, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_v))
                Global.t -= Global.dt
                cycle(ctx)
                self.assertEqual(cs.history.frame, start - 1)
                ctx.keyboard['v'].seconds -= 1
                for _ in range(12):
                    Global.t -= Global.dt
                    cycle(ctx)
                self.assertEqual(cs.history.frame, start - 13)
                cycle(ctx, pygame.event.Event(pygame.KEYUP, key=pygame.K_v),
                      pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
                ctx.keyboard['b'].seconds -= 1
                for _ in range(12):
                    Global.t -= Global.dt
                    cycle(ctx)
                cycle(ctx, pygame.event.Event(pygame.KEYUP, key=pygame.K_b))
                self.assertEqual(cs.history.frame, start)
                self.assertFalse(cs.pause)
            cycle(ctx, *key(pygame.K_SPACE), *key(pygame.K_i))
            cycle(ctx, *key(pygame.K_F1))
            self.assertEqual(ctx.running_screen, 2)
            self.assertIsNotNone(ctx.surf)
            cycle(ctx, *key(pygame.K_ESCAPE))
            cycle(ctx)
            self.assertEqual(ctx.running_screen, 1)
            cycle(ctx, pygame.event.Event(pygame.QUIT))
            self.assertFalse(ctx.running)

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(main, 'SaveBox', lambda _, img: SaveBox(str(Path(folder) / 'test'), img)), \
                patch.object(main, 'update_screen', exercise):
            main.main()
