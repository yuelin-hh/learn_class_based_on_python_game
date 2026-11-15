from collections import deque
from dataclasses import dataclass
from typing import Tuple

DEFAULT_MAP_SIZE = (16, 16)
DEFAULT_TILE_SIZE = 40


def build_walls(map_size, wall_h_list=(), wall_v_list=()):
    width, height = int(map_size[0]), int(map_size[1])
    wall_h = [[False] * (height + 1) for _ in range(width)]
    wall_v = [[False] * height for _ in range(width + 1)]

    for x in range(width):
        wall_h[x][0] = True
        wall_h[x][height] = True
    for y in range(height):
        wall_v[0][y] = True
        wall_v[width][y] = True

    for x_start, x_end, y in wall_h_list:
        if not 0 <= y <= height:
            continue
        for x in range(max(0, int(x_start)), min(width, int(x_end))):
            wall_h[x][y] = True

    for x, y_start, y_end in wall_v_list:
        if not 0 <= x <= width:
            continue
        for y in range(max(0, int(y_start)), min(height, int(y_end))):
            wall_v[x][y] = True

    return wall_h, wall_v


@dataclass(frozen=True)
class MapLayout:
    """一张比赛地图：墙体 + 吃豆人出生点 + 鬼出生点。"""

    name: str = "map"
    wall_h_list: Tuple[Tuple[int, int, int], ...] = ()
    wall_v_list: Tuple[Tuple[int, int, int], ...] = ()
    pacman_position: Tuple[int, int] = (8, 8)
    ghost_positions: Tuple[Tuple[int, int], ...] = ((1, 1), (14, 14))
    map_size: Tuple[int, int] = DEFAULT_MAP_SIZE
    tile_size: int = DEFAULT_TILE_SIZE

    def spawn_positions(self):
        """所有出生点，用于避免在这些格子上放豆子。"""
        blocked = {tuple(self.pacman_position)}
        blocked.update(tuple(position) for position in self.ghost_positions)
        return frozenset(blocked)

    def bean_positions(self):
        """默认豆子位置：所有格子去掉出生点。"""
        blocked = self.spawn_positions()
        return [
            (x, y)
            for x in range(int(self.map_size[0]))
            for y in range(int(self.map_size[1]))
            if (x, y) not in blocked
        ]


def reachable_cells(layout):
    """从吃豆人出生点出发能走到的所有格子。"""
    width, height = int(layout.map_size[0]), int(layout.map_size[1])
    wall_h, wall_v = build_walls(layout.map_size, layout.wall_h_list, layout.wall_v_list)

    start = (int(layout.pacman_position[0]), int(layout.pacman_position[1]))
    if not (0 <= start[0] < width and 0 <= start[1] < height):
        return frozenset()

    queue = deque([start])
    seen = {start}
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if dx != 0:
                blocked = wall_v[max(x, nx)][y]
            else:
                blocked = wall_h[x][max(y, ny)]
            if blocked or (nx, ny) in seen:
                continue
            seen.add((nx, ny))
            queue.append((nx, ny))
    return frozenset(seen)


def validate_layout(layout):
    """检查一张地图，返回问题描述列表；空列表表示没有问题。"""
    problems = []
    width, height = int(layout.map_size[0]), int(layout.map_size[1])

    spawns = [("pacman", tuple(layout.pacman_position))]
    spawns += [
        ("ghost {}".format(index + 1), tuple(position))
        for index, position in enumerate(layout.ghost_positions)
    ]
    for label, position in spawns:
        if not (0 <= position[0] < width and 0 <= position[1] < height):
            problems.append("{} spawn {} is outside the {}x{} board".format(
                label, position, width, height))

    if len(spawns) != len({position for _, position in spawns}):
        problems.append("spawn points must be different from each other")

    reachable = reachable_cells(layout)
    missing = [
        (x, y)
        for x in range(width)
        for y in range(height)
        if (x, y) not in reachable
    ]
    if missing:
        problems.append("{} unreachable cells, for example {}".format(
            len(missing), missing[:8]))

    for index, position in enumerate(layout.ghost_positions):
        if tuple(position) not in reachable:
            problems.append("ghost {} spawn {} cannot reach the pacman".format(
                index + 1, tuple(position)))

    return problems


def validate_layouts(layouts=None):
    """检查三张地图，返回带地图编号的问题描述列表。"""
    layouts = MAP_LAYOUTS if layouts is None else layouts
    problems = []
    for index, layout in enumerate(layouts):
        for problem in validate_layout(layout):
            problems.append("round {} ({}): {}".format(index + 1, layout.name, problem))
    return problems


MAP_ROUND_1 = MapLayout(
    name="Broad",
    wall_h_list=(
        (1, 4, 1), (12, 15, 1),
        (2, 14, 2),
        (3, 6, 3), (10, 13, 3),
        (1, 3, 4), (13, 15, 4),
        (4, 6, 4), (10, 12, 4),
        (5, 11, 5),
        (4, 6, 9), (7, 9, 9), (10, 12, 9),
        (1, 4, 11), (12, 15, 11),
        (1, 2, 12), (4, 6, 12), (10, 12, 12), (14, 15, 12),
        (6, 10, 14),
        (5, 7, 15), (9, 11, 15),
    ),
    wall_v_list=(
        (8, 0, 1),
        (1, 1, 3), (15, 1, 3),
        (8, 3, 5),
        (4, 4, 8), (12, 4, 8),
        (2, 4, 10), (14, 4, 10),
        (7, 7, 9), (9, 7, 9),
        (3, 7, 11), (13, 7, 11),
        (6, 9, 12), (10, 9, 12),
        (1, 12, 15), (15, 12, 15),
        (8, 11, 14),
        (3, 14, 16), (13, 14, 16),
        (5, 13, 15), (11, 13, 15),
    ),
    pacman_position=(8, 8),
    ghost_positions=((1, 1), (14, 14)),
)

MAP_ROUND_2 = MapLayout(
    name="Break",
    wall_h_list=(
        (1, 4, 1), (12, 15, 1),

        (6, 7, 2), (9, 10, 2),
        (6, 7, 3), (9, 10, 3),

        (4, 5, 2), (11, 12, 2),
        (4, 5, 3), (11, 12, 3),

        (3, 6, 4), (10, 13, 4),
        (2, 5, 5), (11, 14, 5),

        (5, 11, 7),
        (3, 7, 8), (9, 13, 8),
        (5, 11, 9),
        (2, 6, 10), (10, 14, 10),
        (0, 4, 11), (12, 16, 11),
        (2, 6, 12), (10, 14, 12),

        (6, 10, 14),
        (7, 9, 15),

        (1, 4, 15), (12, 15, 15),

    ),
    wall_v_list=(
        (1, 1, 4), (15, 1, 4),
        (1, 5, 8), (15, 5, 8),
        (8, 0, 1),
        (7, 1, 2), (9, 1, 2),
        (8, 2, 3),
        (7, 3, 4), (9, 3, 4),
        (8, 4, 5),
        (2, 2, 4), (14, 2, 4),
        (7, 5, 6), (9, 5, 6),
        (8, 6, 7),
        (3, 6, 8), (13, 6, 8),
        (2, 7, 9), (14, 7, 9),
        (8, 10, 12),
        (7, 11, 13), (9, 11, 13), 
        (3, 12, 14), (13, 12, 14),
        
        (1, 12, 15), (15, 12, 15),
        (5, 13, 16), (11, 13, 16), 
    ),
    pacman_position=(8, 8),
    ghost_positions=((0, 0), (15, 15)),
)


MAP_ROUND_3 = MapLayout(
    name="Balance",
    wall_h_list=(
        (1, 4, 1), (12, 15, 1),
        (2, 14, 2),
        (5, 11, 3),
        (7, 9, 5),
        (7, 9, 6),

        (5, 6, 7), (10, 11, 7),

        (2, 4, 8), (12, 14, 8),
        (1, 5, 10), (11, 15, 10),
        (0, 2, 11), (4, 6, 11), (10, 12, 11), (14, 16, 11),
        (2, 4, 12), (12, 14, 12),

        (6, 10, 13),
        (4, 12, 14),
        (1, 3, 15), (4, 6, 15), (7, 9, 15) , (10, 12, 15), (13, 15, 15)

    ),
    wall_v_list=(
        (8, 1, 2),
        (1, 1, 3), (15, 1, 3),
        (8, 3, 5),
        (8, 6, 13),
        (3, 2, 8), (13, 2, 8),
        (2, 3, 7), (4, 3, 6), (12, 3, 6), (14, 3, 7),
        (5, 4, 7), (11, 4, 7),
        (1, 6, 9), (15, 6, 9),
        (6, 7, 9), (10, 7, 9),
        (2, 8, 9), (4, 8, 9), (12, 8, 9), (14, 8, 9),
        (1, 14, 15), (15, 14, 15)
    ),
    pacman_position=(7, 2),
    ghost_positions=((2, 11), (13, 11)),
)

MAP_LAYOUTS = (MAP_ROUND_1, MAP_ROUND_2, MAP_ROUND_3)


if __name__ == "__main__":
    for index, layout in enumerate(MAP_LAYOUTS):
        reachable = len(reachable_cells(layout))
        total = int(layout.map_size[0]) * int(layout.map_size[1])
        print("round {} {:<16} cells {}/{}  beans {}  pacman {}  ghosts {}".format(
            index + 1,
            layout.name,
            reachable,
            total,
            len(layout.bean_positions()),
            tuple(layout.pacman_position),
            tuple(layout.ghost_positions),
        ))
    problems = validate_layouts()
    if problems:
        print("\n".join(problems))
    else:
        print("all maps ok")

