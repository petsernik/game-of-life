"""Rewind without running the simulation again, even for distant frames."""

from array import array
from struct import Struct
from weakref import WeakKeyDictionary

from lib.hashlife import advance, empty, join


# Four child indices for a branch, or four RGBA values for a leaf. Bit 4
# distinguishes leaves (including an empty leaf) and bits 0..3 mark live cells.
_RECORD = Struct("<B4I")
_LEAF = 0x10


class _Archive:
    """Append-only, compact copy of the shared HashLife DAG for older frames."""

    def __init__(self):
        self._data = bytearray()
        self._indices = WeakKeyDictionary()
        self._roots = array("I")
        self._ends = array("Q")

    def __len__(self):
        return len(self._roots)

    def _store(self, node):
        index = self._indices.get(node)
        if index is not None:
            return index
        if node.level == 1:
            mask = _LEAF
            values = []
            for i, color in enumerate(node.children):
                if color is not None:
                    mask |= 1 << i
                values.append(int.from_bytes(bytes(color), "little") if color is not None else 0)
        else:
            mask = 0
            values = [self._store(child) for child in node.children]
        index = len(self._data) // _RECORD.size
        self._data.extend(_RECORD.pack(mask, *values))
        self._indices[node] = index
        return index

    def append(self, root):
        self._roots.append(self._store(root))
        # A repeating pattern can reuse an earlier root, so its index alone
        # does not tell us where to truncate the archive after an edit.
        self._ends.append(len(self._data))

    def _restore(self, index, decoded):
        if index not in decoded:
            mask, *values = _RECORD.unpack_from(self._data, index * _RECORD.size)
            if mask & _LEAF:
                children = [tuple(value.to_bytes(4, "little")) if mask & (1 << i) else None
                            for i, value in enumerate(values)]
            else:
                children = [self._restore(child, decoded) for child in values]
            decoded[index] = join(*children)
        return decoded[index]

    def read(self, frame):
        return self._restore(self._roots[frame], {})

    def truncate(self, frame):
        if frame >= len(self):
            return
        end = self._ends[frame - 1] if frame else 0
        del self._data[end:]
        del self._roots[frame:]
        del self._ends[frame:]
        self._indices.clear()


class History:
    LOOKAHEAD = 4
    LIVE_FRAMES = 2 * LOOKAHEAD + 1

    def __init__(self, root=None):
        self.frame = 0
        self.root = root if root is not None else empty()
        self.edits = {0}
        self._archive = _Archive()
        self.recent = [self.root]

    def __len__(self):
        return len(self._archive) + len(self.recent)

    def replace(self, root):
        """A manual edit starts a new branch at the displayed generation."""
        if self.frame + 1 < len(self):
            self.edits = {k for k in self.edits if k < self.frame}
        self._archive.truncate(self.frame)
        del self.recent[self.frame - len(self._archive):]
        self.recent.append(root)
        self.root = root
        self.edits.add(self.frame)

    def at(self, frame):
        if frame < 0:
            raise IndexError(frame)
        if frame < len(self._archive):
            return self._archive.read(frame)
        while frame >= len(self):
            root = advance(self.recent[-1])
            if len(self.recent) >= self.LIVE_FRAMES:
                self._archive.append(self.recent[0])
                self.recent.pop(0)
            self.recent.append(root)
        return self.recent[frame - len(self._archive)]

    def move(self, delta):
        frame = max(0, self.frame + delta)
        if frame == self.frame:
            return
        self.root = self.at(frame)
        self.frame = frame

    def next_missing(self):
        if len(self) <= self.frame + self.LOOKAHEAD:
            return len(self)
        return None

    def prefetch(self):
        """Compute at most one missing generation per call for the turtle mode."""
        frame = self.next_missing()
        if frame is not None:
            self.at(frame)
