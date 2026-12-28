import math
import random
import unittest
from collections import defaultdict
from unittest.mock import patch

from lib.hashlife import advance, cells, edit, empty, get, successor
from lib.history import History


RED = (230, 0, 0, 255)
BLUE = (0, 0, 200, 0)


def reference(field):
    neighbors = defaultdict(list)
    for (x, y), color in field.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    neighbors[x + dx, y + dy].append(color)
    result = {}
    for pos, colors in neighbors.items():
        if pos in field and len(colors) in (2, 3):
            result[pos] = field[pos]
        elif len(colors) == 3:
            result[pos] = tuple(math.ceil((sum(v**2 for v in channel) // 3)**0.5)
                                for channel in zip(*colors))
    return result


def unpack(root):
    return {(x, y): color for x, y, color in cells(root)}


class HashLifeTests(unittest.TestCase):
    def test_random_colored_fields_and_jumps(self):
        rng = random.Random(7)
        for offset in (-33, 0, 8):
            field = {(x + offset, y - offset): tuple(rng.randbytes(4))
                     for x in range(-8, 8) for y in range(-8, 8) if rng.random() < .42}
            root = edit(empty(), ((x, y, c) for (x, y), c in field.items()))
            current = root
            for n in range(17):
                self.assertEqual(unpack(current), field)
                self.assertEqual(unpack(advance(root, n)), field)
                expected = reference(field)
                new = advance(current)
                self.assertEqual({(x, y): c for x, y, c in cells(new, previous=current)},
                                 {p: c for p, c in expected.items() if p not in field})
                current, field = new, expected

    def test_glider_crosses_boundaries(self):
        glider = [(0, 2), (1, 2), (2, 2), (2, 1), (1, 0)]
        root = edit(empty(), [(x, y, RED) for x, y in glider])
        self.assertEqual(unpack(advance(root, 65536)),
                         {(x + 16384, y + 16384): RED for x, y in glider})

    def test_edit_clip_and_sharing(self):
        points = [(x, y, RED) for x in range(-2, 2) for y in range(-2, 2)]
        root = edit(empty(), points)
        self.assertIs(root, edit(empty(), reversed(points)))
        self.assertEqual(len(set(root.children)), 1)
        updated = edit(root, [(0, 0, None), (10**9, -10**9, BLUE), (1, 1, BLUE)])
        self.assertEqual(get(updated, 10**9, -10**9), BLUE)
        self.assertIsNone(get(updated, 0, 0))
        self.assertEqual(get(root, 0, 0), RED)
        self.assertEqual(list(cells(updated, (0, 0, 2, 1))), [(1, 0, RED)])
        self.assertIs(edit(updated, [(10**9, -10**9, None), (0, 0, RED), (1, 1, RED)]), root)

    def test_archived_rewind_and_forward_never_recompute(self):
        rng = random.Random(123)
        points = [(x, y, tuple(rng.randbytes(4))) for x in range(16) for y in range(16)
                  if rng.random() < .36]
        points.extend((x, y, (0, 0, 0, 0)) for x in (-20, -19) for y in (20, 21))
        history = History(edit(empty(), points))
        expected = [unpack(history.root)]
        for _ in range(72):
            history.move(1)
            expected.append(unpack(history.root))

        with patch('lib.history.advance', side_effect=AssertionError("recomputed a visited frame")):
            for delta in (-1, 1):
                for _ in range(72):
                    history.move(delta)
                    self.assertEqual(unpack(history.root), expected[history.frame])

        history.move(-60)
        history.replace(empty())
        self.assertEqual(len(history), 13)
        history.move(25)
        history.move(-25)
        self.assertIs(history.root, empty())
        history.move(-1)
        self.assertEqual(unpack(history.root), expected[11])
        history.move(2)
        self.assertIs(history.root, empty())

    def test_history_replay_and_branch(self):
        bar = edit(empty(), [(x, 0, RED) for x in range(-1, 2)])
        history = History(bar)
        for _ in range(1200):
            history.move(1)
        self.assertIs(history.root, bar)
        self.assertLessEqual(len(history.recent), history.LIVE_FRAMES)
        self.assertEqual(len(history), 1201)
        history.move(-1197)
        self.assertIs(history.root, advance(bar))
        history.replace(empty())
        history.move(100)
        self.assertIs(history.root, empty())
        history.move(-101)
        self.assertIs(history.root, bar)
        history.move(1)
        self.assertIs(history.root, empty())
        history.move(-2)
        history.replace(bar)
        for _ in range(100):
            history.prefetch()
        self.assertEqual(len(history), history.frame + history.LOOKAHEAD + 1)
        history.move(2)
        self.assertIs(history.root, bar)
        self.assertLessEqual(successor.cache_info().currsize, 1024)
