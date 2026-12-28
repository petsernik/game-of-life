"""Persistent, centered HashLife trees. Quadrants are ordered by x, then y."""

from dataclasses import dataclass
from functools import cache, lru_cache
from math import ceil, sqrt
from weakref import WeakValueDictionary


# At level one the children are RGBA tuples or None. Above that they are
# canonical nodes, so hashing a key never traverses its descendants.
@dataclass(frozen=True, eq=False, slots=True, weakref_slot=True)
class Node:
    children: tuple
    level: int
    population: int


_nodes = WeakValueDictionary()


def join(a, b, c, d):
    children = (a, b, c, d)
    node = _nodes.get(children)
    if node is None:
        if isinstance(a, Node):
            node = Node(children, a.level + 1, a.population + b.population + c.population + d.population)
        else:
            node = Node(children, 1, 4 - children.count(None))
        _nodes[children] = node
    return node


@cache
def empty(level=2):
    child = empty(level - 1) if level > 1 else None
    return join(child, child, child, child)


def expand(node):
    """Double the side without moving the origin at the center."""
    z = empty(node.level - 1)
    a, b, c, d = node.children
    return join(join(z, z, z, a), join(z, z, b, z),
                join(z, c, z, z), join(d, z, z, z))


def center(node):
    return _middle(*node.children)


def _middle(a, b, c, d):
    return join(a.children[3], b.children[2], c.children[1], d.children[0])


def trim(node):
    if not node.population:
        return empty()
    while node.level > 2:
        inner = center(node)
        if inner.population != node.population:
            break
        node = inner
    return node


def get(node, x, y):
    half = 1 << (node.level - 1)
    if not (-half <= x < half and -half <= y < half):
        return None
    x, y = int(x) + half, int(y) + half
    while isinstance(node, Node):
        node = node.children[bool(x & half) + 2 * bool(y & half)]
        half >>= 1
    return node


def edit(node, changes):
    """Batch (x, y, color) writes. None erases, including over a transparent cell."""
    points = [(int(x), int(y), tuple(color) if color is not None else None)
              for x, y, color in changes]
    if not points:
        return node
    half = 1 << (node.level - 1)
    for x, y, color in points:
        if color is not None:
            while not (-half <= x < half and -half <= y < half):
                node = expand(node)
                half *= 2

    def write(block, left, bottom, batch):
        children = list(block.children)
        if block.level == 1:
            for x, y, color in batch:
                children[(x - left) + 2 * (y - bottom)] = color
        else:
            size = 1 << (block.level - 1)
            groups = [[], [], [], []]
            for point in batch:
                x, y, _ = point
                groups[(x >= left + size) + 2 * (y >= bottom + size)].append(point)
            for i, group in enumerate(groups):
                if group:
                    children[i] = write(children[i], left + (i % 2) * size, bottom + (i // 2) * size, group)
        return join(*children)

    inside = [p for p in points if -half <= p[0] < half and -half <= p[1] < half]
    return trim(write(node, -half, -half, inside))


def cells(node, bounds=None, previous=None):
    """Yield (x, y, RGBA), optionally clipped to half-open bounds or just births."""
    if previous is not None:
        while previous.level < node.level:
            previous = expand(previous)
        while previous.level > node.level:
            previous = center(previous)

    def visit(block, x, y, old):
        if not block.population or block is old:
            return
        size = 1 << (block.level - 1)
        if bounds is not None:
            x0, y0, x1, y1 = bounds
            if x >= x1 or y >= y1 or x + 2 * size <= x0 or y + 2 * size <= y0:
                return
        for i, child in enumerate(block.children):
            cx, cy = x + (i % 2) * size, y + (i // 2) * size
            before = old.children[i] if old is not None else None
            if block.level > 1:
                yield from visit(child, cx, cy, before)
            elif child is not None and before is None:
                if bounds is None or (x0 <= cx < x1 and y0 <= cy < y1):
                    yield cx, cy, child

    half = 1 << (node.level - 1)
    yield from visit(node, -half, -half, previous)


def _base(node):
    """One step on a 4x4 or 8x8 block, avoiding temporary overlapping nodes."""
    if node.level == 2:
        a, b, c, d = (child.children for child in node.children)
        grid = (a[0], a[1], b[0], b[1], a[2], a[3], b[2], b[3],
                c[0], c[1], d[0], d[1], c[2], c[3], d[2], d[3])
        offsets = (-5, -4, -3, -1, 1, 3, 4, 5)
    else:
        # Only the inner 6x6 contributes to the central 4x4.
        a, b, c, d = (child.children for child in node.children)

        def row(left, right, y):
            start = y & 2
            i = (y % 2) * 2
            p, q = left[start].children, left[start + 1].children
            r, s = right[start].children, right[start + 1].children
            return p[i+1], q[i], q[i+1], r[i], r[i+1], s[i]

        grid = (row(a, b, 1) + row(a, b, 2) + row(a, b, 3) +
                row(c, d, 0) + row(c, d, 1) + row(c, d, 2))
        offsets = (-7, -6, -5, -1, 1, 5, 6, 7)

    def life(i):
        neighbors = [grid[i + j] for j in offsets if grid[i + j] is not None]
        if grid[i] is not None:
            return grid[i] if len(neighbors) in (2, 3) else None
        if len(neighbors) == 3:
            p, q, r = neighbors
            if p == q == r:
                return p
            return tuple(ceil(sqrt((x*x + y*y + z*z) // 3)) for x, y, z in zip(p, q, r))

    if node.level == 2:
        return join(life(5), life(6), life(9), life(10))
    return join(*(join(life(i), life(i+1), life(i+6), life(i+7)) for i in (7, 9, 19, 21)))


def _horizontal(left, right):
    a, b = left.children, right.children
    return join(a[1], b[0], a[3], b[2])


def _vertical(low, high):
    a, b = low.children, high.children
    return join(a[2], a[3], b[0], b[1])


@lru_cache(maxsize=1024)
def successor(node, steps):
    """Central half after up to 2**(level-2) steps, with no outside dependencies."""
    if node.level < 2 or not 0 <= steps <= 1 << (node.level - 2):
        raise ValueError("Not enough padding for this jump")
    if steps == 0:
        return center(node)
    if node.population < 3:
        return empty(node.level - 1)
    if node.level <= 3 and steps == 1:
        return _base(node)

    # Nine overlapping squares, then four. A single generation needs only
    # a crop in the first pass. Longer jumps split the light cone in two.
    a, b, c, d = node.children
    first = steps // 2
    if first:
        squares = (a, _horizontal(a, b), b,
                   _vertical(a, c), center(node), _vertical(b, d),
                   c, _horizontal(c, d), d)
        mid = [successor(s, first) for s in squares]
    else:
        # Fuse overlap and crop to avoid interning five temporary nodes.
        p, q, r, s = a.children, b.children, c.children, d.children
        mid = (center(a), _middle(p[1], q[0], p[3], q[2]), center(b),
               _middle(p[2], p[3], r[0], r[1]), _middle(p[3], q[2], r[1], s[0]),
               _middle(q[2], q[3], s[0], s[1]),
               center(c), _middle(r[1], s[0], r[3], s[2]), center(d))
    return join(*(successor(join(mid[i], mid[i+1], mid[i+3], mid[i+4]), steps - first)
                  for i in (0, 1, 3, 4)))


def advance(node, steps=1):
    if steps < 0:
        raise ValueError("HashLife cannot run backwards")
    if not steps or not node.population:
        return node
    # Leave at least 'steps' cells to the edge of the *result*, even if
    # the pattern touches the old boundary. Expansion keeps coordinates fixed.
    while (1 << (node.level - 2)) < steps or center(node).population != node.population:
        node = expand(node)
    return trim(successor(expand(node), steps))
