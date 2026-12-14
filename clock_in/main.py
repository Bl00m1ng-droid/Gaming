import array     #for the sound samples
import math
import os
import random
from collections import deque   # for the shortest route search

import pygame
from OpenGL.GL import *

TILE = 44                          # size of one maze square 
COLS, ROWS = 25, 15                # number od columns and rows in the maze
MAZE_W, MAZE_H = COLS * TILE, ROWS * TILE
HUD = 60                           # height of the information bar
WIDTH, HEIGHT = MAZE_W, MAZE_H + HUD
FPS = 60

PLAYER_SIZE = 24                   # size of the player's collision box (smaller than the maze square so it can fit through)
SPEED = 210                        # player speed in pixels per second
HAZARD_DAMAGE = 20                 # how much energy is lost when the player touches a hazard
CLOCK_BONUS = 5                    # extra seconds added by the clock
MAX_ENERGY = 100

LAWN = (141, 198, 63)
HEDGE_DARK = (47, 93, 43)
GOLD = (242, 182, 0)
RED = (217, 72, 43)
BLUE = (45, 127, 249)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

# name, seconds, hazards, clocks  (every level is a NEW random maze)
LEVELS = [
    ("Home Garden", 70, 3, 5),
    ("The Park", 60, 5, 3),
    ("City Blocks", 55, 7, 2),
    ("Market Square", 50, 8, 2),
    ("Industrial Zone", 45, 9, 3),
    ("Downtown", 40, 6, 5),
    ("Riverside Docks", 38, 6, 3),
    ("Suburban Streets", 36, 7, 0),
    ("Highway Overpass", 35, 7, 0),
    ("The Office", 35, 7, 0),
]

# One theme per level name. The theme chooses what the walls, floor, ground and scenery look like.
#   wall    : which wall picture to draw (see make_wall_texture)
#   color   : main colour of the walls        floor / ground : colours of the path and the outside
#   style   : how the floor is decorated      height : how tall the walls are
#   props   : the 3D scenery placed around the maze
THEMES = {
    "Home Garden":      dict(wall="hedge", color=(78, 125, 42), floor=(242, 235, 217), style="pebbles", ground=(141, 198, 63), height=30, props="tree"),
    "The Park":         dict(wall="flowers", color=(66, 134, 58), floor=(226, 206, 165), style="pebbles", ground=(112, 186, 86), height=30, props="tree"),
    "City Blocks":      dict(wall="windows", color=(150, 150, 160), floor=(205, 205, 212), style="tiles", ground=(110, 114, 124), height=40, props="building"),
    "Market Square":    dict(wall="stall", color=(200, 66, 58), floor=(222, 196, 152), style="cobble", ground=(190, 160, 115), height=34, props="crate"),
    "Industrial Zone":  dict(wall="metal", color=(120, 128, 140), floor=(165, 165, 165), style="tiles", ground=(88, 90, 98), height=40, props="barrel"),
    "Downtown":         dict(wall="glass", color=(70, 130, 190), floor=(182, 188, 198), style="tiles", ground=(60, 72, 96), height=44, props="building"),
    "Riverside Docks":  dict(wall="planks", color=(150, 100, 55), floor=(176, 136, 90), style="deck", ground=(58, 130, 190), height=28, props="crate"),
    "Suburban Streets": dict(wall="picket", color=(250, 250, 245), floor=(172, 172, 178), style="asphalt", ground=(128, 190, 92), height=26, props="tree"),
    "Highway Overpass": dict(wall="barrier", color=(168, 168, 162), floor=(78, 80, 88), style="asphalt", ground=(118, 118, 112), height=28, props="lamp"),
    "The Office":       dict(wall="partition", color=(236, 239, 243), floor=(166, 182, 208), style="carpet", ground=(222, 226, 234), height=38, props="plant"),
}
DEFAULT_THEME = THEMES["Home Garden"]          # used when a level name has no theme

# camera angle and distance from the player (the target point). The camera can be switched between these two modes.
CAMERAS = [dict(tilt=90, dist=1010),            # 0 = shows the whole maze 
           dict(tilt=52, dist=330)]            # 1 = follows the player
FOV = 45                                       # field of view in degrees


# MAZE + LEVEL
def make_maze(cells_x, cells_y):
    """This function generates a random maze using the 'depth-first' method: walk to a random unvisited neighbour,
    knocking down the wall between; when stuck, walk back.
      '#' = wall, '.' = path."""
    grid = [["#"] * (cells_x * 2 + 1) for _ in range(cells_y * 2 + 1)]
    grid[1][1] = "."
    visited = {(0, 0)}
    stack = [(0, 0)]     # stack remembers the path so we can backtrack when stuck
    while stack:
        x, y = stack[-1]
        options = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                   if 0 <= x + dx < cells_x and 0 <= y + dy < cells_y and (x + dx, y + dy) not in visited]
        if options:
            nx, ny = random.choice(options)
            grid[2 * ny + 1][2 * nx + 1] = "."
            grid[y + ny + 1][x + nx + 1] = "."
            visited.add((nx, ny))
            stack.append((nx, ny))
        else:
            stack.pop()    # backtrack when stuck or there are no unvisited neighbours
    return grid


def shortest_route(grid):
    """This function finds the shortest route from the start to the goal in a maze. It uses a breadth-first search."""
    start, goal = (1, 1), (COLS - 2, ROWS - 2)
    came = {start: None}
    queue = deque([start])
    while queue:
        cur = queue.popleft()
        if cur == goal:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1] + dy)
            if nxt not in came and grid[nxt[1]][nxt[0]] == ".":
                came[nxt] = cur
                queue.append(nxt)
    route, cur = [], goal
    while cur:
        route.append(cur)
        cur = came[cur]
    return route


class Level:
    """Everything about one level. Walls, hazards and clocks are pygame Rects (flat, 2D)."""

    def __init__(self, index):
        self.index = index
        self.name, self.time, n_hazards, n_clocks = LEVELS[index]
        self.theme = THEMES.get(self.name, DEFAULT_THEME)

        #create a maze that is not too long (so the player can finish it in time)
        longest_ok = int(self.time * SPEED / TILE * 0.55)
        for _ in range(100):
            self.grid = make_maze(COLS // 2, ROWS // 2)
            route = shortest_route(self.grid)
            if len(route) <= longest_ok:
                break

        self.walls, self.floors = [], []
        self.wall_groups = [[], [], []]                  # (col, row) of every wall, split in 3 picture variants
        free = []
        on_route = set(route)
        for row in range(ROWS):
            for col in range(COLS):
                rect = self.tile(col, row)
                if self.grid[row][col] == "#":
                    self.walls.append(rect)
                    self.wall_groups[(col * 7 + row * 13) % 3].append((col, row))
                else:
                    self.floors.append((col, row))
                    # items go on path squares away from the start and NOT on the shortest route,
                    # so a perfect player can always win and hazards punish wrong turns
                    if abs(col - 1) + abs(row - 1) >= 8 and (col, row) not in on_route:
                        free.append(rect)
        random.shuffle(free)
        self.hazards = [free.pop() for _ in range(min(n_hazards, len(free)))]
        self.clocks = [free.pop() for _ in range(min(n_clocks, len(free)))]
        self.start = self.tile(1, 1)
        self.goal = self.tile(COLS - 2, ROWS - 2)

    def is_wall(self, col, row):
        return 0 <= col < COLS and 0 <= row < ROWS and self.grid[row][col] == "#"

    @staticmethod
    def tile(col, row):
        return pygame.Rect(col * TILE, row * TILE, TILE, TILE)


# TEXTURE PICTURES 
def supersample(width, height, draw, k=4):
    big = pygame.Surface((width * k, height * k), pygame.SRCALPHA)
    draw(big, k)
    return pygame.transform.smoothscale(big, (width, height))


def shade(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def make_wall_texture(kind, color, variant):
    """The picture on the SIDES of the walls. Which picture depends on the level theme."""
    rng = random.Random(variant * 31 + len(kind))
    dark, light = shade(color, 0.62), shade(color, 1.22)

    def draw(s, k):
        t = TILE * k
        s.fill(color)
        if kind in ("hedge", "flowers"):
            for _ in range(10):
                pygame.draw.circle(s, light, (rng.randint(6, TILE - 6) * k, rng.randint(6, TILE - 6) * k), rng.randint(3, 6) * k)
            for _ in range(6):
                pygame.draw.circle(s, dark, (rng.randint(6, TILE - 6) * k, rng.randint(6, TILE - 6) * k), rng.randint(2, 4) * k)
            if kind == "flowers":
                for _ in range(7):
                    col = rng.choice(((255, 255, 255), (240, 150, 180), (250, 220, 90)))
                    pygame.draw.circle(s, col, (rng.randint(5, TILE - 5) * k, rng.randint(5, TILE - 5) * k), 2 * k)
        elif kind in ("windows", "glass"):
            lit = (255, 226, 130) if kind == "windows" else (190, 225, 250)
            off = (88, 98, 118) if kind == "windows" else (40, 85, 140)
            for gx in range(3):
                for gy in range(4):
                    c = lit if rng.random() < 0.4 else off
                    pygame.draw.rect(s, c, ((5 + gx * 13) * k, (4 + gy * 10) * k, 9 * k, 6 * k), border_radius=k)
            if kind == "glass":
                pygame.draw.line(s, (235, 245, 255), (0, t), (t, 0), 3 * k)
        elif kind == "stall":
            for i in range(6):                                   # striped awning on top, wood below
                pygame.draw.rect(s, WHITE if i % 2 else color, (i * t // 6, 0, t // 6 + 1, t * 6 // 10))
            pygame.draw.rect(s, (150, 104, 60), (0, t * 6 // 10, t, t * 4 // 10))
            for i in range(1, 4):
                pygame.draw.line(s, (110, 74, 40), (0, t * 6 // 10 + i * t // 10), (t, t * 6 // 10 + i * t // 10), k)
        elif kind == "metal":
            for i in range(0, TILE, 4):                          # corrugated steel
                pygame.draw.line(s, dark if (i // 4) % 2 else light, (i * k, 0), (i * k, t), 2 * k)
            for i in range(-TILE, TILE, 12):                     # yellow and black hazard band
                pygame.draw.polygon(s, (240, 200, 0), [((i) * k, t), ((i + 6) * k, t), ((i + 18) * k, t - 8 * k), ((i + 12) * k, t - 8 * k)])
        elif kind == "planks":
            for i in range(0, TILE, 9):
                pygame.draw.rect(s, dark, (0, i * k, t, k))
                for _ in range(2):
                    pygame.draw.line(s, shade(color, 0.85), (rng.randint(0, TILE) * k, i * k), (rng.randint(0, TILE) * k, (i + 8) * k), k)
        elif kind == "picket":
            s.fill((196, 214, 186))
            for i in range(0, TILE, 7):
                pygame.draw.rect(s, WHITE, (i * k + k, 4 * k, 5 * k, t - 8 * k))
                pygame.draw.polygon(s, WHITE, [(i * k + k, 4 * k), (i * k + 6 * k, 4 * k), (i * k + 3.5 * k, 0)])
            pygame.draw.rect(s, (225, 225, 220), (0, 14 * k, t, 4 * k))
            pygame.draw.rect(s, (225, 225, 220), (0, 30 * k, t, 4 * k))
        elif kind == "barrier":
            pygame.draw.rect(s, dark, (0, t * 7 // 10, t, t * 3 // 10))
            for i in range(-TILE, TILE, 14):
                pygame.draw.polygon(s, (240, 200, 0), [(i * k, t * 6 // 10), ((i + 7) * k, t * 6 // 10), ((i + 14) * k, t * 3 // 10), ((i + 7) * k, t * 3 // 10)])
        elif kind == "partition":
            pygame.draw.rect(s, (170, 205, 230), (3 * k, 8 * k, t - 6 * k, 20 * k))
            pygame.draw.line(s, WHITE, (6 * k, 26 * k), (22 * k, 10 * k), 2 * k)
            pygame.draw.rect(s, shade(color, 0.8), (3 * k, 8 * k, t - 6 * k, 20 * k), k)
        pygame.draw.rect(s, dark, s.get_rect(), 2 * k)           # outline so tiles read as blocks
    return supersample(TILE, TILE, draw)


def make_top_texture(kind, color):
    """The picture on the TOP of the walls (hedges stay leafy, buildings get a flat roof)."""
    if kind in ("hedge", "flowers"):
        return make_wall_texture(kind, color, 9)
    top = shade(color, 1.05 if kind not in ("barrier", "metal") else 0.9)

    def draw(s, k):
        s.fill(top)
        pygame.draw.rect(s, shade(top, 0.7), s.get_rect(), 3 * k)
        pygame.draw.rect(s, shade(top, 1.15), (10 * k, 10 * k, (TILE - 20) * k, (TILE - 20) * k), k)
    return supersample(TILE, TILE, draw)


def make_floor_texture(style, color):
    rng = random.Random(len(style))
    dark = shade(color, 0.9)

    def draw(s, k):
        t = TILE * k
        s.fill(color)
        if style == "pebbles":
            for _ in range(8):
                pygame.draw.circle(s, shade(color, 0.93), (rng.randint(3, TILE - 3) * k, rng.randint(3, TILE - 3) * k), rng.choice((1, 2)) * k)
        elif style == "cobble":
            for gx in range(4):
                for gy in range(4):
                    pygame.draw.circle(s, shade(color, rng.uniform(0.88, 1.06)), (int((gx + 0.5) * t / 4), int((gy + 0.5) * t / 4)), int(t / 9))
        elif style == "deck":
            for i in range(0, TILE, 11):
                pygame.draw.line(s, shade(color, 0.7), (0, i * k), (t, i * k), 2 * k)
        elif style == "asphalt":
            for _ in range(30):
                pygame.draw.circle(s, shade(color, rng.choice((0.85, 1.15))), (rng.randint(0, TILE) * k, rng.randint(0, TILE) * k), k)
        elif style == "carpet":
            for _ in range(40):
                pygame.draw.circle(s, shade(color, rng.choice((0.94, 1.06))), (rng.randint(0, TILE) * k, rng.randint(0, TILE) * k), k)
        else:                                                    # tiles
            pygame.draw.line(s, dark, (t // 2, 0), (t // 2, t), k)
            pygame.draw.line(s, dark, (0, t // 2), (t, t // 2), k)
        pygame.draw.rect(s, dark, s.get_rect(), k)
    return supersample(TILE, TILE, draw)


def draw_clock_face():
    def draw(s, k):
        c = 20 * k
        pygame.draw.circle(s, GOLD, (c, c), 19 * k)
        pygame.draw.circle(s, WHITE, (c, c), 14 * k)
        pygame.draw.line(s, BLACK, (c, c), (c, c - 9 * k), 2 * k)
        pygame.draw.line(s, BLACK, (c, c), (c + 7 * k, c + 3 * k), 2 * k)
    return supersample(40, 40, draw)


def draw_office_face():
    def draw(s, k):
        s.fill((236, 239, 241))
        for wx in (6, 24):
            for wy in (5, 16, 27):
                pygame.draw.rect(s, (110, 160, 215), (wx * k, wy * k, 12 * k, 8 * k), border_radius=2 * k)
        pygame.draw.rect(s, (60, 90, 140), (16 * k, 34 * k, 12 * k, 10 * k))
        pygame.draw.rect(s, (205, 210, 215), s.get_rect(), 2 * k)
    return supersample(44, 44, draw)


def draw_home_mat():
    def draw(s, k):
        pygame.draw.rect(s, (250, 244, 228), (9 * k, 20 * k, 26 * k, 20 * k), border_radius=2 * k)
        pygame.draw.polygon(s, (160, 102, 43), [(5 * k, 22 * k), (22 * k, 6 * k), (39 * k, 22 * k)])
        pygame.draw.rect(s, BLUE, (18 * k, 28 * k, 8 * k, 12 * k), border_top_left_radius=3 * k, border_top_right_radius=3 * k)
    return supersample(44, 44, draw)


#  OPENGL HELPERS
class Texture:
    def __init__(self, surface):
        """Copy a pygame picture into the graphics card as an OpenGL texture."""
        self.w, self.h = surface.get_size()
        pixels = pygame.image.tostring(surface, "RGBA", False)
        self.id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, self.id)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.w, self.h, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels)


def init_opengl():
    glEnable(GL_BLEND)                                   # transparent pictures
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glEnable(GL_COLOR_MATERIAL)                          # glColor also sets the material colour (for lighting)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glEnable(GL_NORMALIZE)
    glEnable(GL_LIGHT0)
    glLightfv(GL_LIGHT0, GL_AMBIENT, (0.50, 0.50, 0.52, 1))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.80, 0.78, 0.72, 1))
    glAlphaFunc(GL_GREATER, 0.1)


# ----- 2D mode: used for the HUD and the messages -----
def set_2d():
    """Flat drawing: (0,0) is the top-left corner and 1 unit = 1 pixel."""
    glViewport(0, 0, WIDTH, HEIGHT)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glOrtho(0, WIDTH, HEIGHT, 0, -1, 1)                  # orthographic = flat camera
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    glDisable(GL_DEPTH_TEST)
    glDisable(GL_LIGHTING)


def draw_rect(color, x, y, w, h, alpha=1.0):
    glDisable(GL_TEXTURE_2D)
    glColor4f(color[0] / 255, color[1] / 255, color[2] / 255, alpha)
    glBegin(GL_QUADS)
    glVertex2f(x, y)
    glVertex2f(x + w, y)
    glVertex2f(x + w, y + h)
    glVertex2f(x, y + h)
    glEnd()


def draw_sprite(texture, x, y):
    """One picture centred on (x, y)."""
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, texture.id)
    glColor4f(1, 1, 1, 1)
    hw, hh = texture.w / 2, texture.h / 2
    glBegin(GL_QUADS)
    glTexCoord2f(0, 0); glVertex2f(x - hw, y - hh)
    glTexCoord2f(1, 0); glVertex2f(x + hw, y - hh)
    glTexCoord2f(1, 1); glVertex2f(x + hw, y + hh)
    glTexCoord2f(0, 1); glVertex2f(x - hw, y + hh)
    glEnd()


_fonts, _text_cache = {}, {}


def draw_text(text, size, color, x, y, center=True):
    """pygame draws the letters into a picture, OpenGL shows it (pictures are cached)."""
    key = (text, size, color)
    if key not in _text_cache:
        if size not in _fonts:
            _fonts[size] = pygame.font.Font(None, size)
        _text_cache[key] = Texture(_fonts[size].render(text, True, color))
    tex = _text_cache[key]
    draw_sprite(tex, x if center else x + tex.w / 2, y if center else y + tex.h / 2)


# ----- 3D mode: used for the game world -----
def set_3d(cam):
    """Perspective camera that orbits a target point. x = right, y = UP, z = down the screen."""
    view_h = HEIGHT - HUD                                # the 3D picture sits under the HUD bar
    glViewport(0, 0, WIDTH, view_h)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    near, far = 10.0, 5000.0
    top = near * math.tan(math.radians(FOV) / 2)
    right = top * WIDTH / view_h
    glFrustum(-right, right, -top, top, near, far)       # perspective: far things look smaller
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    glTranslatef(0, 0, -cam["dist"])                     # step back from the target
    glRotatef(cam["tilt"], 1, 0, 0)                      # tilt down (90 = straight down)
    glTranslatef(-cam["x"], 0, -cam["z"])                # move the world so the target is in the middle
    glEnable(GL_DEPTH_TEST)                              # near things hide far things
    glEnable(GL_LIGHTING)
    glLightfv(GL_LIGHT0, GL_POSITION, (-0.4, 1.0, 0.6, 0.0))   # sun from above (w = 0 means "far away")


def color3(c):
    glColor3f(c[0] / 255, c[1] / 255, c[2] / 255)


# ----- 3D shapes (each face gets a normal so lighting works) -----
def quad(normal, verts):
    glNormal3f(*normal)
    for (u, v), (x, y, z) in zip(((0, 0), (1, 0), (1, 1), (0, 1)), verts):
        glTexCoord2f(u, v)
        glVertex3f(x, y, z)


def cylinder(x, y, z, r, h, color, sides=16):
    glDisable(GL_TEXTURE_2D)
    color3(color)
    glBegin(GL_QUAD_STRIP)
    for i in range(sides + 1):
        a = 2 * math.pi * i / sides
        glNormal3f(math.cos(a), 0, math.sin(a))
        glVertex3f(x + r * math.cos(a), y + h, z + r * math.sin(a))
        glVertex3f(x + r * math.cos(a), y, z + r * math.sin(a))
    glEnd()
    glBegin(GL_TRIANGLE_FAN)                             # the lid
    glNormal3f(0, 1, 0)
    glVertex3f(x, y + h, z)
    for i in range(sides + 1):
        a = 2 * math.pi * i / sides
        glVertex3f(x + r * math.cos(a), y + h, z + r * math.sin(a))
    glEnd()


def cone(x, y, z, r, h, color, sides=14):
    glDisable(GL_TEXTURE_2D)
    color3(color)
    glBegin(GL_TRIANGLE_FAN)
    glNormal3f(0, 1, 0)
    glVertex3f(x, y + h, z)
    for i in range(sides + 1):
        a = 2 * math.pi * i / sides
        glNormal3f(math.cos(a) * h, r, math.sin(a) * h)
        glVertex3f(x + r * math.cos(a), y, z + r * math.sin(a))
    glEnd()


def sphere(x, y, z, r, color, slices=14, stacks=9):
    glDisable(GL_TEXTURE_2D)
    color3(color)
    for i in range(stacks):
        a0, a1 = math.pi * i / stacks - math.pi / 2, math.pi * (i + 1) / stacks - math.pi / 2
        glBegin(GL_QUAD_STRIP)
        for j in range(slices + 1):
            b = 2 * math.pi * j / slices
            for a in (a1, a0):
                nx, ny, nz = math.cos(a) * math.cos(b), math.sin(a), math.cos(a) * math.sin(b)
                glNormal3f(nx, ny, nz)
                glVertex3f(x + r * nx, y + r * ny, z + r * nz)
        glEnd()


def box(x, y, z, w, h, d, color, side_tex=None, top_tex=None):
    """A solid block: corner (x, y, z), width w (x), height h (y), depth d (z)."""
    for tex, faces in ((side_tex, "sides"), (top_tex or side_tex, "top")):
        if tex:
            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, tex.id)
            glColor3f(1, 1, 1)
        else:
            glDisable(GL_TEXTURE_2D)
            color3(color)
        glBegin(GL_QUADS)
        if faces == "top":
            quad((0, 1, 0), [(x, y + h, z), (x + w, y + h, z), (x + w, y + h, z + d), (x, y + h, z + d)])
        else:
            quad((0, 0, -1), [(x, y + h, z), (x + w, y + h, z), (x + w, y, z), (x, y, z)])
            quad((0, 0, 1), [(x, y + h, z + d), (x + w, y + h, z + d), (x + w, y, z + d), (x, y, z + d)])
            quad((-1, 0, 0), [(x, y + h, z), (x, y + h, z + d), (x, y, z + d), (x, y, z)])
            quad((1, 0, 0), [(x + w, y + h, z), (x + w, y + h, z + d), (x + w, y, z + d), (x + w, y, z)])
        glEnd()


def blob_shadow(x, z, r):
    """A soft dark disc on the floor under an object, so it does not look like it floats."""
    glDisable(GL_LIGHTING)
    glDisable(GL_TEXTURE_2D)
    glColor4f(0, 0, 0, 0.32)
    glBegin(GL_TRIANGLE_FAN)
    glVertex3f(x, 0.6, z)
    for i in range(17):
        a = 2 * math.pi * i / 16
        glVertex3f(x + r * math.cos(a), 0.6, z + r * math.sin(a))
    glEnd()
    glEnable(GL_LIGHTING)


def goal_ring(x, z, r):
    """Pulsing gold ring on the floor around the office door."""
    glDisable(GL_LIGHTING)
    glDisable(GL_TEXTURE_2D)
    glColor4f(GOLD[0] / 255, GOLD[1] / 255, GOLD[2] / 255, 0.95)
    glBegin(GL_QUAD_STRIP)
    for i in range(25):
        a = 2 * math.pi * i / 24
        glVertex3f(x + (r - 4) * math.cos(a), 0.8, z + (r - 4) * math.sin(a))
        glVertex3f(x + (r + 2) * math.cos(a), 0.8, z + (r + 2) * math.sin(a))
    glEnd()
    glEnable(GL_LIGHTING)


#  3D SCENERY
_theme_cache = {}


class ThemeTextures:
    """The pictures of one theme, turned into OpenGL textures (made once, then reused)."""

    def __init__(self, theme):
        self.sides = [Texture(make_wall_texture(theme["wall"], theme["color"], i)) for i in range(3)]
        self.top = Texture(make_top_texture(theme["wall"], theme["color"]))
        self.floor = Texture(make_floor_texture(theme["style"], theme["floor"]))


def theme_textures(theme):
    if id(theme) not in _theme_cache:
        _theme_cache[id(theme)] = ThemeTextures(theme)
    return _theme_cache[id(theme)]


def draw_prop(kind, x, z, size, theme, tex, rng):
    """One piece of scenery standing outside the maze."""
    if kind == "tree":
        cylinder(x, 0, z, 4 * size, 18 * size, (110, 76, 44), 10)
        cone(x, 12 * size, z, 17 * size, 30 * size, shade(theme["color"], 1.0) if theme["wall"] in ("hedge", "flowers") else (70, 140, 60))
        cone(x, 28 * size, z, 12 * size, 24 * size, (88, 160, 72))
    elif kind == "building":
        h = rng.randint(55, 85)
        box(x - 22, 0, z - 22, 44, h, 44, theme["color"], tex.sides[rng.randint(0, 2)], tex.top)
    elif kind == "crate":
        box(x - 12, 0, z - 12, 24 * size, 24 * size, 24 * size, (178, 128, 70))
        if rng.random() < 0.5:
            box(x - 8, 24 * size, z - 8, 18, 18, 18, (160, 112, 60))
    elif kind == "barrel":
        cylinder(x, 0, z, 10 * size, 26 * size, rng.choice(((60, 110, 190), (190, 80, 50), (230, 190, 40))), 14)
    elif kind == "lamp":
        cylinder(x, 0, z, 2.5, 62, (90, 90, 96), 8)
        sphere(x, 66, z, 6, (255, 238, 170))
    else:                                                # plant
        cylinder(x, 0, z, 8 * size, 12 * size, (170, 110, 70), 12)
        sphere(x, 20 * size, z, 11 * size, (70, 150, 80))


def build_scene(level):
    """Compile all the STATIC 3D parts of a level (ground, floor, walls, scenery, office)
    into one display list. OpenGL then replays it every frame very quickly."""
    theme, tex = level.theme, theme_textures(level.theme)
    rng = random.Random(level.index * 17 + 3)
    lst = glGenLists(1)
    glNewList(lst, GL_COMPILE)

    # ground around the maze (grass, water, asphalt...) - a huge flat quad
    glDisable(GL_TEXTURE_2D)
    color3(theme["ground"])
    glBegin(GL_QUADS)
    glNormal3f(0, 1, 0)
    for gx, gz in ((-3000, -3000), (4000, -3000), (4000, 4000), (-3000, 4000)):
        glVertex3f(gx, -1, gz)
    glEnd()

    # floor tiles of the paths
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tex.floor.id)
    glColor3f(1, 1, 1)
    glBegin(GL_QUADS)
    for col, row in level.floors:
        x, z = col * TILE, row * TILE
        quad((0, 1, 0), [(x, 0, z), (x + TILE, 0, z), (x + TILE, 0, z + TILE), (x, 0, z + TILE)])
    glEnd()

    # walls: draw only the faces you can actually see (a face between two walls is hidden)
    h = theme["height"]
    for variant in range(3):
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, tex.sides[variant].id)
        glColor3f(1, 1, 1)
        glBegin(GL_QUADS)
        for col, row in level.wall_groups[variant]:
            x, z = col * TILE, row * TILE
            if not level.is_wall(col, row - 1):
                quad((0, 0, -1), [(x, h, z), (x + TILE, h, z), (x + TILE, 0, z), (x, 0, z)])
            if not level.is_wall(col, row + 1):
                quad((0, 0, 1), [(x, h, z + TILE), (x + TILE, h, z + TILE), (x + TILE, 0, z + TILE), (x, 0, z + TILE)])
            if not level.is_wall(col - 1, row):
                quad((-1, 0, 0), [(x, h, z), (x, h, z + TILE), (x, 0, z + TILE), (x, 0, z)])
            if not level.is_wall(col + 1, row):
                quad((1, 0, 0), [(x + TILE, h, z), (x + TILE, h, z + TILE), (x + TILE, 0, z + TILE), (x + TILE, 0, z)])
        glEnd()
    glBindTexture(GL_TEXTURE_2D, tex.top.id)             # all the roofs / hedge tops with one picture
    glBegin(GL_QUADS)
    for group in level.wall_groups:
        for col, row in group:
            x, z = col * TILE, row * TILE
            quad((0, 1, 0), [(x, h, z), (x + TILE, h, z), (x + TILE, h, z + TILE), (x, h, z + TILE)])
    glEnd()

    # scenery around the maze (never closer than 2.5 squares, so it does not hide the maze)
    margin = int(TILE * 2.5)
    placed = 0
    while placed < 40:
        x, z = rng.uniform(-420, MAZE_W + 420), rng.uniform(-420, MAZE_H + 420)
        if -margin < x < MAZE_W + margin and -margin < z < MAZE_H + margin:
            continue
        draw_prop(theme["props"], x, z, rng.uniform(0.8, 1.3), theme, tex, rng)
        placed += 1

    # the office building on the goal square (the same picture on all four sides)
    gx, gz = level.goal.x, level.goal.y
    office = Texture(draw_office_face())
    box(gx + 6, 0, gz + 6, TILE - 12, 50, TILE - 12, (236, 239, 241), office, None)
    box(gx + 4, 50, gz + 4, TILE - 8, 4, TILE - 8, GOLD)
    glEndList()
    return lst


# SOUND
def make_beep(notes, volume=0.35):
    """Tiny sound maker: a list of (pitch in Hz, seconds) becomes a short beep."""
    freq, _, channels = pygame.mixer.get_init()
    samples = array.array("h")
    for pitch, seconds in notes:
        count = int(freq * seconds)
        for i in range(count):
            fade = math.exp(-4 * i / count)
            value = int(32767 * volume * fade * math.sin(2 * math.pi * pitch * i / freq))
            samples.extend([value] * channels)
    return pygame.mixer.Sound(buffer=samples.tobytes())


def start_sound():
    """Background ambience: nature (music stream) + city traffic (loop), plus beeps."""
    sounds = {"city": None}
    try:
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "audio")
        pygame.mixer.music.load(os.path.join(folder, "nature_ambience.mp3"))
        pygame.mixer.music.play(-1)
        sounds["city"] = pygame.mixer.Sound(os.path.join(folder, "city_ambience.mp3"))
        sounds["city"].play(-1)
        sounds["pickup"] = make_beep([(660, 0.07), (880, 0.14)])
        sounds["hit"] = make_beep([(140, 0.15), (95, 0.18)], 0.5)
        sounds["win"] = make_beep([(523, 0.11), (659, 0.11), (784, 0.30)])
        sounds["lose"] = make_beep([(392, 0.15), (311, 0.15), (233, 0.34)])
    except (pygame.error, FileNotFoundError) as error:
        print("Some sound could not start:", error)
    return sounds


def set_volume(sounds, level_index, muted):
    """Nature fades out and city traffic fades in as the levels get closer to work."""
    progress = level_index / max(1, len(LEVELS) - 1)             # 0.0 at the first level, 1.0 at the last
    nature, city = 0.8 - 0.6 * progress, 0.15 + 0.6 * progress
    if muted:
        nature = city = 0
    pygame.mixer.music.set_volume(nature)
    if sounds.get("city"):
        sounds["city"].set_volume(city)


def play(sounds, name, muted):
    if name in sounds and not muted:
        sounds[name].play()


# 3D MODELS + MAIN GAME
def draw_player(x, z, heading, walk):
    """The commuter, built from simple shapes. The model faces -z (up the screen) before rotating."""
    blob_shadow(x, z, 12)
    swing = math.sin(walk * math.pi) * 5                           # legs swing while walking
    bob = abs(math.cos(walk * math.pi)) * 1.5                      # body bobs up and down
    glPushMatrix()
    glTranslatef(x, 0, z)
    glRotatef(-heading, 0, 1, 0)                                   # turn to face the way we walk
    glScalef(1.3, 1.3, 1.3)                                        # a little bigger so it is easy to see
    box(-7, 0, -3 + swing, 5, 9, 6, (30, 60, 120))                 # legs
    box(2, 0, -3 - swing, 5, 9, 6, (30, 60, 120))
    glTranslatef(0, bob, 0)
    cylinder(0, 8, 0, 9, 15, BLUE)                                 # body
    box(9, 9, -5, 4, 10, 11, (160, 102, 43))                       # briefcase
    sphere(0, 29, 0, 7.5, (246, 206, 170))                         # head
    sphere(0, 30, 2.2, 7.6, (62, 42, 30))                          # hair (covers the back of the head)
    sphere(-2.6, 29.5, -6.6, 1.1, BLACK)                           # eyes
    sphere(2.6, 29.5, -6.6, 1.1, BLACK)
    glPopMatrix()


def draw_coin(x, z, t, clock_tex):
    """A spinning gold coin with a clock face."""
    glPushMatrix()
    glTranslatef(x, 20 + 3 * math.sin(t * 3 + x), z)
    glRotatef(t * 90, 0, 1, 0)
    glPushMatrix()
    glRotatef(90, 1, 0, 0)                                         # stand the cylinder on its edge
    cylinder(0, -3, 0, 14, 6, GOLD, 20)
    glPopMatrix()
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, clock_tex.id)
    glColor3f(1, 1, 1)
    glEnable(GL_ALPHA_TEST)                                        # skip the see-through corners
    glBegin(GL_QUADS)
    quad((0, 0, 1), [(-14, 14, 3.2), (14, 14, 3.2), (14, -14, 3.2), (-14, -14, 3.2)])
    quad((0, 0, -1), [(14, 14, -3.2), (-14, 14, -3.2), (-14, -14, -3.2), (14, -14, -3.2)])
    glEnd()
    glDisable(GL_ALPHA_TEST)
    glPopMatrix()
    blob_shadow(x, z, 10)


def draw_hazard(x, z, t):
    """A red warning cone that slowly turns and pulses."""
    pulse = 1 + 0.08 * math.sin(t * 5 + x)
    glPushMatrix()
    glTranslatef(x, 0, z)
    glRotatef(t * 40, 0, 1, 0)
    glScalef(pulse, pulse, pulse)
    cylinder(0, 0, 0, 14, 3, (150, 40, 25))
    cone(0, 3, 0, 12, 28, RED)
    cylinder(0, 12, 0, 8.8, 3, WHITE, 14)                         # white stripe
    glPopMatrix()
    blob_shadow(x, z, 13)


def lerp(a, b, k):
    return a + (b - a) * k


def main():
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption("Clock In (3D)")
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)        # we need a depth buffer for 3D
    pygame.display.set_mode((WIDTH, HEIGHT), pygame.DOUBLEBUF | pygame.OPENGL)
    init_opengl()
    clock = pygame.time.Clock()

    clock_tex, home_tex = Texture(draw_clock_face()), Texture(draw_home_mat())
    sounds = start_sound()
    muted = False

    level_index = 0
    level = Level(level_index)
    scene = build_scene(level)
    player = pygame.Rect(0, 0, PLAYER_SIZE, PLAYER_SIZE)
    player.center = level.start.center
    x, y = float(player.centerx), float(player.centery)
    heading, walk = 0.0, 0.0                                         # direction we face, walking animation
    time_left, energy, flash = level.time, MAX_ENERGY, 0.0
    state, message, t = "playing", "", 0.0                           # playing | paused | won | lost | finished
    cam_mode = 0
    cam = dict(CAMERAS[0], x=MAZE_W / 2, z=MAZE_H / 2)
    set_volume(sounds, level_index, muted)

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000, 0.05)
        t += dt

        # ---------- EVENTS ----------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_m:
                    muted = not muted
                    set_volume(sounds, level_index, muted)
                elif event.key == pygame.K_c:
                    cam_mode = 1 - cam_mode                           # overview <-> chase
                elif event.key == pygame.K_p and state in ("playing", "paused"):
                    state = "paused" if state == "playing" else "playing"
                elif event.key == pygame.K_RETURN and state in ("won", "lost", "finished"):
                    if state == "won":
                        level_index += 1
                    elif state == "finished":
                        level_index = 0
                    level = Level(level_index)                        # a brand-new random maze
                    glDeleteLists(scene, 1)
                    scene = build_scene(level)                        # ... and its themed 3D scenery
                    x, y = level.start.center
                    time_left, energy, state = level.time, MAX_ENERGY, "playing"
                    set_volume(sounds, level_index, muted)

        # ---------- UPDATE (game logic is flat 2D, exactly as before) ----------
        flash = max(0.0, flash - dt)
        if state == "playing":
            time_left -= dt
            keys = pygame.key.get_pressed()
            dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
            dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
            if dx or dy:
                want = math.degrees(math.atan2(dx, -dy))              # 0 = up the screen
                heading += ((want - heading + 180) % 360 - 180) * min(1, 14 * dt)   # turn smoothly the short way
                walk += SPEED * dt / 40                               # advance the walking animation
            if dx and dy:
                dx *= 0.7071
                dy *= 0.7071

            x += dx * SPEED * dt                                      # move on X, fix wall collisions ...
            player.centerx = round(x)
            for wall in level.walls:
                if player.colliderect(wall):
                    if dx > 0:
                        player.right = wall.left
                    elif dx < 0:
                        player.left = wall.right
                    x = player.centerx
            y += dy * SPEED * dt                                      # ... then on Y (so we slide along walls)
            player.centery = round(y)
            for wall in level.walls:
                if player.colliderect(wall):
                    if dy > 0:
                        player.bottom = wall.top
                    elif dy < 0:
                        player.top = wall.bottom
                    y = player.centery

            for c in level.clocks[:]:
                if player.colliderect(c):
                    level.clocks.remove(c)
                    time_left += CLOCK_BONUS
                    play(sounds, "pickup", muted)
            for h in level.hazards[:]:
                if player.colliderect(h):
                    level.hazards.remove(h)
                    energy -= HAZARD_DAMAGE
                    flash = 0.25
                    play(sounds, "hit", muted)

            if player.colliderect(level.goal):
                state = "won" if level_index < len(LEVELS) - 1 else "finished"
                play(sounds, "win", muted)
            elif time_left <= 0:
                state, message = "lost", "You missed the 08:00 meeting!"
                play(sounds, "lose", muted)
            elif energy <= 0:
                state, message = "lost", "You ran out of energy!"
                play(sounds, "lose", muted)

        # ---------- CAMERA: glide towards the wanted view ----------
        goal_cam = CAMERAS[cam_mode]
        tx, tz = (MAZE_W / 2, MAZE_H / 2) if cam_mode == 0 else (player.centerx, player.centery)
        k = 1 - math.exp(-6 * dt)
        cam["x"], cam["z"] = lerp(cam["x"], tx, k), lerp(cam["z"], tz, k)
        cam["tilt"], cam["dist"] = lerp(cam["tilt"], goal_cam["tilt"], k), lerp(cam["dist"], goal_cam["dist"], k)

        # ---------- DRAW ----------
        glClearColor(*(c / 255 * 0.8 for c in level.theme["ground"]), 1)   # sky colour matches the theme
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        set_3d(cam)
        glCallList(scene)                                           # ground, floor, walls, scenery, office
        glEnable(GL_TEXTURE_2D)                                     # "home" picture lying on the start square
        glBindTexture(GL_TEXTURE_2D, home_tex.id)
        glColor3f(1, 1, 1)
        sx, sz = level.start.x, level.start.y
        glBegin(GL_QUADS)
        quad((0, 1, 0), [(sx, 0.5, sz), (sx + TILE, 0.5, sz), (sx + TILE, 0.5, sz + TILE), (sx, 0.5, sz + TILE)])
        glEnd()
        goal_ring(level.goal.centerx, level.goal.centery, 22 + 3 * math.sin(t * 4))
        for c in level.clocks:
            draw_coin(c.centerx, c.centery, t, clock_tex)
        for h in level.hazards:
            draw_hazard(h.centerx, h.centery, t)
        draw_player(x, y, heading, walk)

        set_2d()                                                    # now the flat HUD on top
        if flash > 0:
            draw_rect(RED, 0, HUD, WIDTH, HEIGHT - HUD, flash * 1.2)
        draw_rect(HEDGE_DARK, 0, 0, WIDTH, HUD)
        draw_text("Level %d: %s" % (level_index + 1, level.name), 34, WHITE, 16, 18, center=False)
        draw_text("Time: %d" % max(0, math.ceil(time_left)), 40, RED if time_left < 10 else WHITE, 440, 16, center=False)
        draw_text("Energy", 30, WHITE, 640, 21, center=False)
        draw_rect((60, 70, 60), 730, 18, 200, 24)
        draw_rect((90, 200, 110), 730, 18, 2 * max(0, energy), 24)
        draw_text("P pause  M mute  C camera", 20, (220, 235, 200), 900, 25, center=False)

        if state != "playing":
            draw_rect(BLACK, 0, 0, WIDTH, HEIGHT, 0.6)
            mx, my = WIDTH // 2, HEIGHT // 2
            if state == "paused":
                draw_text("PAUSED - press P", 70, WHITE, mx, my)
            elif state == "won":
                draw_text("You made it to work!", 70, GOLD, mx, my - 30)
                draw_text("Press Enter for the next level", 40, WHITE, mx, my + 30)
            elif state == "lost":
                draw_text(message, 70, RED, mx, my - 30)
                draw_text("Press Enter to try again", 40, WHITE, mx, my + 30)
            else:
                draw_text("YOU CLOCKED IN - YOU WIN!", 70, GOLD, mx, my - 30)
                draw_text("Press Enter to play again", 40, WHITE, mx, my + 30)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()