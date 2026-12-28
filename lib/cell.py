import math
import pygame

from lib import hashlife
from lib.history import History
from lib.music import play_note


def prepare_color(color):
    if len(color) == 4:
        return tuple(color)
    if len(color) == 3:
        return color[0], color[1], color[2], 255
    raise ValueError("unexpected color")


_tiles = {}


def draw_rect_alpha(surface, color, rect):
    if color[3] == 255:
        surface.fill(color, rect)
        return
    size = pygame.Rect(rect).size
    if size not in _tiles:
        _tiles[size] = pygame.Surface(size, pygame.SRCALPHA)
    shape_surf = _tiles[size]
    shape_surf.fill(color)
    surface.blit(shape_surf, rect)


def colorless(color):
    return color[0], color[1], color[2], color[3] // 3


def color_set_alpha(color, alpha=255):
    return color[0], color[1], color[2], alpha


def update_mode(mode, cur_mode, number_of_modes):
    if mode is None:
        return cur_mode + 1 if cur_mode + 1 < number_of_modes else 0
    else:
        return mode


class CellStorage:
    x, y = 0, 0
    x2, y2 = 0, 0
    size = 64
    size2 = 64
    pause = True
    point_mode, figure_mode, art_mode = 0, 1, 2
    draw_mode = point_mode
    number_of_draw_modes = 3
    erase_mode = False
    grid_mode = False
    transparency_init, transparency_max = 0, 1
    transparency_mode = transparency_init
    number_of_transparency_modes = 2
    history = History()
    fake = hashlife.empty()
    colors = {
        "red": (230, 0, 0, 255),
        "green": (0, 200, 0, 255),
        "blue": (0, 0, 200, 255),
        "yellow": (255, 255, 0, 255),
        "black": (0, 0, 0, 255),
        "fake": (190, 190, 190, 255),
        "gray": (222, 222, 222, 255),
        "white": (255, 255, 255, 255),
    }
    color = colors["red"]
    transparency = 255
    point = [(0, 0, None)]
    figure = point
    pattern_index = 0
    patterns = [
        [
            (0, 1, None),
            (1, 0, None),
            (-1, -1, None), (0, -1, None), (1, -1, None)
        ],
        [
            (0, 1, None),
            (-1, 0, None), (0, 0, None), (1, 0, None),
            (-1, -1, None), (1, -1, None)
        ],
        [(i, j, None) for i in range(-1, 2) for j in range(-1, 2)],
        [(2, 1, None), (3, 1, None), (4, 1, None), (1, 2, None), (1, 3, None), (1, 4, None), (2, 6, None), (3, 6, None),
         (4, 6, None), (6, 4, None), (6, 3, None), (6, 2, None), (1, -2, None), (1, -3, None), (1, -4, None),
         (2, -1, None), (3, -1, None), (4, -1, None), (2, -6, None), (3, -6, None), (4, -6, None), (6, -2, None),
         (6, -3, None), (6, -4, None), (-1, -2, None), (-1, -4, None), (-1, -3, None), (-2, -1, None), (-3, -1, None),
         (-4, -1, None), (-2, 1, None), (-3, 1, None), (-4, 1, None), (-1, 2, None), (-1, 3, None), (-1, 4, None),
         (-2, 6, None), (-3, 6, None), (-4, 6, None), (-2, -6, None), (-3, -6, None), (-4, -6, None), (-6, -2, None),
         (-6, -3, None), (-6, -4, None), (-6, 4, None), (-6, 3, None), (-6, 2, None)],
        []
    ]
    art_index = 0
    arts = [[]]
    screen = None
    grid = None
    running_screen = 1

    @staticmethod
    def update_transparency_mode(mode=None):
        CellStorage.transparency_mode = \
            update_mode(mode, CellStorage.transparency_mode, CellStorage.number_of_transparency_modes)

    @staticmethod
    def update_draw_mode(mode=None):
        CellStorage.draw_mode = update_mode(mode, CellStorage.draw_mode, CellStorage.number_of_draw_modes)
        if (
                mode is None
                and
                (CellStorage.draw_mode == CellStorage.figure_mode and CellStorage.patterns[0] == []
                 or
                 CellStorage.draw_mode == CellStorage.art_mode and CellStorage.arts[0] == [])
        ):
            CellStorage.update_draw_mode()
            return
        if CellStorage.draw_mode == CellStorage.point_mode:
            CellStorage.figure = CellStorage.point
        elif CellStorage.draw_mode == CellStorage.figure_mode:
            CellStorage.figure = CellStorage.patterns[CellStorage.pattern_index]
        elif CellStorage.draw_mode == CellStorage.art_mode:
            CellStorage.figure = CellStorage.arts[CellStorage.art_index]

    @staticmethod
    def update_grid(s2=False):
        cs_size = CellStorage.size2 if s2 else CellStorage.size

        a, b = CellStorage.screen.get_size()
        a += cs_size
        b += cs_size

        if CellStorage.grid is not None and CellStorage.grid.get_size() == (a, b):
            return
        CellStorage.grid = pygame.Surface((a, b))
        CellStorage.grid.set_alpha(40)
        CellStorage.grid.fill((255, 255, 255))

        for i in range(int(a / cs_size) + 1):
            pygame.draw.aaline(CellStorage.grid,
                               CellStorage.colors['black'],
                               [i * cs_size, 0],
                               [i * cs_size, b])

        for j in range(int(b / cs_size) + 1):
            pygame.draw.aaline(CellStorage.grid,
                               CellStorage.colors['black'],
                               [0, j * cs_size],
                               [a, j * cs_size])

    @staticmethod
    def update_collection_by_figure(fig=None):
        if fig is None:
            fig = CellStorage.figure
        if CellStorage.draw_mode == CellStorage.figure_mode:
            CellStorage.patterns[CellStorage.pattern_index] = fig
        elif CellStorage.draw_mode == CellStorage.art_mode:
            CellStorage.arts[CellStorage.art_index] = fig

    @staticmethod
    def rotate():
        CellStorage.figure = [(j, -i, c) for i, j, c in CellStorage.figure]
        CellStorage.update_collection_by_figure()

    @classmethod
    def left_frame(cls):
        cls.history.move(-1)

    @staticmethod
    def increase_default_transparency():
        CellStorage.transparency = min(CellStorage.transparency + 10, 255)
        CellStorage.color = color_set_alpha(CellStorage.color, CellStorage.transparency)

    @staticmethod
    def decrease_default_transparency():
        CellStorage.transparency = max(CellStorage.transparency - 10, 0)
        CellStorage.color = color_set_alpha(CellStorage.color, CellStorage.transparency)

    @classmethod
    def right_frame(cls):
        cls.history.move(1)

    @classmethod
    def draw_field(cls):
        width, height = cls.screen.get_size()
        left, top = cls.get_ij(0, 0)
        right, bottom = cls.get_ij(width - 1, height - 1)
        bounds = left, bottom, right + 1, top + 1
        for root in (cls.fake, cls.history.root):
            for x, y, color in hashlife.cells(root, bounds):
                cls.s_draw(x, y, color)

    @staticmethod
    def on_screen_with_rect(i, j, s2=False) -> (bool, (int, int, int, int)):
        cs_size = CellStorage.size if not s2 else CellStorage.size2
        cs_x, cs_y = (CellStorage.x, CellStorage.y) if not s2 else (CellStorage.x2, CellStorage.y2)
        x, y = cs_x + i * cs_size, cs_y - j * cs_size
        a, b = CellStorage.screen.get_size()
        on_screen, rect = -cs_size <= x <= a and -cs_size <= y <= b, (x, y, cs_size, cs_size)
        return on_screen, rect

    @staticmethod
    def s_draw(i, j, color=None, s2=False, ignore_t_mode=False):
        if color is None:
            color = CellStorage.color
        on_screen, rect = CellStorage.on_screen_with_rect(i, j, s2)
        if on_screen:
            if CellStorage.transparency_mode == CellStorage.transparency_max and not ignore_t_mode:
                draw_rect_alpha(CellStorage.screen, color_set_alpha(color, 255), rect)
            else:
                draw_rect_alpha(CellStorage.screen, color, rect)

    @staticmethod
    def draw_pale(i, j):
        if CellStorage.draw_mode == CellStorage.figure_mode:
            for x, y, color in CellStorage.figure:
                CellStorage.s_draw(x + i, y + j, colorless(CellStorage.color),
                                   ignore_t_mode=True)
        elif CellStorage.draw_mode == CellStorage.art_mode:
            for x, y, color in CellStorage.arts[CellStorage.art_index]:
                CellStorage.s_draw(x + i, y + j, colorless(color), ignore_t_mode=True)

    @staticmethod
    def draw_grid(s2=False):
        cs_size = CellStorage.size2 if s2 else CellStorage.size
        cs_x, cs_y = (CellStorage.x2, CellStorage.y2) if s2 else (CellStorage.x, CellStorage.y)

        CellStorage.update_grid(s2)
        CellStorage.screen.blit(CellStorage.grid, (cs_x % cs_size - cs_size, cs_y % cs_size - cs_size))

    @staticmethod
    def set_color(color):
        if isinstance(color, str):
            if CellStorage.transparency_mode == CellStorage.transparency_max:
                CellStorage.color = CellStorage.colors[color]
            else:
                CellStorage.color = color_set_alpha(CellStorage.colors[color], CellStorage.transparency)
        if isinstance(color, tuple):
            CellStorage.color = color

    @staticmethod
    def set_figure_i(i):
        CellStorage.pattern_index = i

    @staticmethod
    def get_figure_i():
        return CellStorage.pattern_index

    @classmethod
    def play_music(cls, note_dur: float):
        if not cls.history.frame or cls.history.frame in cls.history.edits:
            return
        previous = cls.history.at(cls.history.frame - 1)
        count = 0
        squares = [0, 0, 0]
        rightmost = {}
        for x, y, color in hashlife.cells(cls.history.root, previous=previous):
            count += 1
            for i in range(3):
                squares[i] += color[i] ** 2
            if cls.on_screen_with_rect(x, y)[0]:
                key = color[3], x % 8
                rightmost[key] = max(rightmost.get(key, -1), y % 8)
        if count:
            tonality = sum(1 << i for i, value in enumerate(squares)
                           if math.ceil(math.sqrt(value // count)) >= 128)
            for (alpha, row), column in sorted(rightmost.items()):
                play_note(tonality, column, row, note_dur=(2 - alpha / 255) * note_dur)

    @staticmethod
    def mouse_cell_coord(s2=False):
        x, y = pygame.mouse.get_pos()
        i, j = CellStorage.get_ij(x, y, s2)
        return i, j

    @staticmethod
    def resize(k, s2=False):
        if not s2:
            if 1 <= CellStorage.size * k <= 64:
                x, y = pygame.mouse.get_pos()
                i, j = CellStorage.mouse_cell_coord()
                CellStorage.size = int(CellStorage.size * k)
                CellStorage.x = x - i * CellStorage.size
                CellStorage.y = y + j * CellStorage.size
        else:
            if 1 <= CellStorage.size2 * k <= 64:
                CellStorage.size2 = int(CellStorage.size2 * k)

    @classmethod
    def paint(cls, i, j, fake=False, toggle=False):
        root = cls.fake if fake else cls.history.root
        erase = cls.erase_mode or (toggle and cls.draw_mode == cls.point_mode
                                   and hashlife.get(root, i, j) is not None)
        changes = ((i + dx, j + dy, None if erase else
                    cls.colors["fake"] if fake else color or cls.color)
                   for dx, dy, color in cls.figure)
        updated = hashlife.edit(root, changes)
        if fake:
            cls.fake = updated
        elif updated is not root:
            cls.history.replace(updated)

    @classmethod
    def get_ij(cls, x, y, s2=False):
        left, top, size = (cls.x2, cls.y2, cls.size2) if s2 else (cls.x, cls.y, cls.size)
        return (x - left) // size, -((y - top) // size)

    @classmethod
    def clear(cls, fake=False):
        if fake:
            cls.fake = hashlife.empty()
        else:
            cls.history.replace(hashlife.empty())

    @staticmethod
    def set_prev_figure(s2=False):
        if CellStorage.draw_mode == CellStorage.figure_mode or s2:
            CellStorage.pattern_index = max(CellStorage.pattern_index - 1, 0)
            CellStorage.figure = CellStorage.patterns[CellStorage.pattern_index]
        elif CellStorage.draw_mode == CellStorage.art_mode:
            CellStorage.art_index = max(CellStorage.art_index - 1, 0)
            CellStorage.figure = CellStorage.arts[CellStorage.art_index]

    @staticmethod
    def set_next_figure(empty_allow=False, s2=False):
        if CellStorage.draw_mode == CellStorage.figure_mode or s2:
            index = CellStorage.pattern_index
            collection = CellStorage.patterns
        elif CellStorage.draw_mode == CellStorage.art_mode:
            index = CellStorage.art_index
            collection = CellStorage.arts
        else:
            return

        if index == len(collection) - 1 and len(collection[index]) > 0:
            collection.append([])
        index = min(index + 1, len(collection) - 1)
        if not empty_allow and len(collection[index]) == 0 and index > 0:
            index -= 1

        if CellStorage.draw_mode == CellStorage.figure_mode or s2:
            CellStorage.pattern_index = index
            CellStorage.figure = CellStorage.patterns[index]
        elif CellStorage.draw_mode == CellStorage.art_mode:
            CellStorage.art_index = index
            CellStorage.figure = CellStorage.arts[CellStorage.art_index]

    @staticmethod
    def art_by_png(img):
        art = []
        w, h = img.get_width(), img.get_height()
        colors = [[img.get_at((i, j)) for j in range(h)] for i in range(w)]
        for i in range(w):
            for j in range(h):
                if colors[i][j][3]:
                    art.append((i - (w >> 1), (h >> 1) - j, colors[i][j]))
        return art

    @staticmethod
    def add_art_by_png(img):
        CellStorage.arts.append(CellStorage.art_by_png(img))

    @classmethod
    def edit_pattern(cls, i, j, *, toggle):
        pattern = cls.patterns[cls.pattern_index]
        point = (i, j, None)
        if point in pattern:
            if toggle or cls.erase_mode:
                pattern.remove(point)
        elif not cls.erase_mode:
            pattern.append(point)

    @staticmethod
    def update_figures(new_figures=None):
        if new_figures is None:
            figure = CellStorage.patterns[CellStorage.pattern_index]
            CellStorage.patterns = list(filter(lambda x: len(x) > 0, CellStorage.patterns))
            CellStorage.patterns.append([])
            CellStorage.pattern_index = CellStorage.patterns.index(figure)
        else:
            for i in range(len(new_figures)):
                for j in range(len(new_figures[i])):
                    if len(new_figures[i][j]) == 2:
                        new_figures[i][j] = (new_figures[i][j][0], new_figures[i][j][1], None)
            CellStorage.patterns = new_figures

    @staticmethod
    def update_arts(new_arts=None):
        if new_arts is None:
            # art = CellStorage.arts[CellStorage.art_index]
            CellStorage.arts = list(filter(lambda x: len(x) > 0, CellStorage.arts))
            CellStorage.arts.append([])
            # CellStorage.art_index = CellStorage.arts.index(art)
        else:
            CellStorage.arts = new_arts

    @staticmethod
    def enter_s1():
        if CellStorage.draw_mode == CellStorage.point_mode:
            CellStorage.figure = CellStorage.point
        elif CellStorage.draw_mode == CellStorage.figure_mode:
            if len(CellStorage.figure) == 0:
                CellStorage.pattern_index = max(CellStorage.pattern_index - 1, 0)
            CellStorage.figure = CellStorage.patterns[CellStorage.pattern_index]
        elif CellStorage.draw_mode == CellStorage.art_mode:
            if len(CellStorage.figure) == 0:
                CellStorage.art_index = max(CellStorage.art_index - 1, 0)
            CellStorage.figure = CellStorage.arts[CellStorage.art_index]

    @staticmethod
    def enter_s2():
        CellStorage.figure = CellStorage.patterns[CellStorage.pattern_index]

    @staticmethod
    def draw_figure(s2=False):
        for i, j, color in CellStorage.figure:
            CellStorage.s_draw(i, j, color, s2)
