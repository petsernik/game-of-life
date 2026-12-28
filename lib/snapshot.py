"""Stream shared subtrees once per snapshot, including the decorative layer."""

import ast
import json

from lib import hashlife
from lib.cell import CellStorage, prepare_color
from globals import Global


HEADER = "HashLife 1"


def _write_tree(stream, node, indices):
    if node not in indices:
        if node.level == 1:
            record = ["colors", *node.children]
        else:
            record = ["node", *(_write_tree(stream, child, indices) for child in node.children)]
        indices[node] = len(indices)
        stream.write(json.dumps(record, separators=(",", ":")) + "\n")
    return indices[node]


def save(stream):
    cs = CellStorage
    cs.update_figures()
    stream.write(HEADER + "\n")
    indices = {}
    live = _write_tree(stream, cs.history.root, indices)
    fake = _write_tree(stream, cs.fake, indices)
    json.dump(dict(live=live, fake=fake, view=[cs.x, cs.y, cs.size],
                   patterns=cs.patterns, index=cs.pattern_index, delay=Global.dt,
                   color=cs.color, hidden=Global.hidden_mode, music=Global.use_music), stream)


def _read_tree(stream):
    nodes = []
    for line in stream:
        data = json.loads(line)
        if isinstance(data, dict):
            live, fake = nodes[data['live']], nodes[data['fake']]
            if min(live.level, fake.level) < 2:
                raise ValueError("Invalid root level")
            return live, fake, data
        tag, *values = data
        if tag == "colors":
            children = [prepare_color(c) if c is not None else None for c in values]
        elif tag == "node":
            children = [nodes[i] for i in values]
            if len({c.level for c in children}) != 1:
                raise ValueError("Inconsistent quadrant sizes")
        else:
            raise ValueError("Unknown node type")
        nodes.append(hashlife.join(*children))
    raise ValueError("Incomplete snapshot")


def _legacy(view, stream, full):
    positions = ast.literal_eval(stream.readline())
    # Pygame-CE writes PNG brush colors as Color(r, g, b, a) in repr().
    colors = ast.literal_eval(stream.readline().replace("Color(", "("))
    live = hashlife.edit(hashlife.empty(), ((x, y, prepare_color(c))
                                          for (x, y), c in zip(positions, colors, strict=True)))
    if not full:
        return live, None, None
    index = int(stream.readline())
    patterns = ast.literal_eval(stream.readline())
    delay = float(stream.readline())
    points = ast.literal_eval(stream.readline())
    fake = hashlife.edit(hashlife.empty(), ((x, y, CellStorage.colors['fake']) for x, y in points))
    return live, fake, dict(view=list(map(float, view.split())), index=index, patterns=patterns,
                            delay=delay, color=ast.literal_eval(stream.readline()),
                            hidden=int(stream.readline()), music=stream.readline().strip() == 'True')


def load(stream, full=True):
    header = stream.readline().strip()
    live, fake, data = _read_tree(stream) if header == HEADER else _legacy(header, stream, full)
    cs = CellStorage
    if full:
        x, y, size = map(int, data["view"])
        patterns = [[tuple(point) for point in pattern] for pattern in data["patterns"]]
        index = data["index"]
        delay = data["delay"]
        color = prepare_color(data["color"])
        if not (0 <= index < len(patterns) and 1 <= size <= 64 and delay > 0):
            raise ValueError("Invalid snapshot settings")
        cs.x, cs.y, cs.size = x, y, size
        cs.fake = fake
        cs.pattern_index = index
        cs.update_figures(patterns)
        cs.set_color(color)
        cs.transparency = color[3]
        Global.dt = delay
        Global.dt_music = max(2 * delay, 1 / 8)
        Global.hidden_mode = data["hidden"]
        Global.use_music = data["music"]
    cs.history.replace(live)
