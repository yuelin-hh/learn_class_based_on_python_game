try:
    from .config import config
    from .map_layouts import build_walls
except ImportError:  # Running main.py directly from the pac_man directory.
    from config import config
    from map_layouts import build_walls
import cv2

class Map:
    def __init__(self, layout=None):
        self.layout = None
        self.wall_h = []
        self.wall_v = []
        if layout is None:
            self._build(config.map_size,
                        config.map_config.wall_h_list,
                        config.map_config.wall_v_list)
        else:
            self.load_layout(layout)

    def _build(self, map_size, wall_h_list, wall_v_list):
        self.wall_h, self.wall_v = build_walls(map_size, wall_h_list, wall_v_list)

    def load_layout(self, layout):
        """切换到一张地图：同时更新地图大小、墙体、出生点和豆子位置。"""
        config.map_size = tuple(layout.map_size)
        config.tile_size = int(layout.tile_size)
        config.pacman_config.position = list(layout.pacman_position)
        config.ghost_config.positions = [tuple(p) for p in layout.ghost_positions]
        self._build(config.map_size, layout.wall_h_list, layout.wall_v_list)
        config.bean_config.positions[:] = layout.bean_positions()
        self.layout = layout
        return self


    def on_render(self, frame):
        for i in range(config.map_size[0]):
            for j in range(config.map_size[1] + 1):
                if(self.wall_h[i][j]):
                    cv2.line(frame, 
                             (i * config.tile_size, j * config.tile_size - 1),
                             ((i+ 1) * config.tile_size, j * config.tile_size - 1),
                             config.map_config.wall_color, 3)
        for i in range(config.map_size[0] + 1):
            for j in range(config.map_size[1]):
                if(self.wall_v[i][j]):
                    cv2.line(frame, 
                             (i * config.tile_size - 1, j * config.tile_size),
                             (i * config.tile_size - 1, (j + 1) * config.tile_size),
                             config.map_config.wall_color, 3)

    def check_wall(self, position, target):
        """Return True when the edge between two neighbouring cells is blocked."""
        if(position[0] == target[0] and position[1] == target[1]):
            return True
        elif(position[0] == target[0] and position[1] != target[1]):
            if(position[1] < target[1]):
                return self.wall_h[position[0]][target[1]]
            else:
                return self.wall_h[position[0]][position[1]]
        elif(position[0] != target[0] and position[1] == target[1]):
            if(position[0] < target[0]):
                return self.wall_v[target[0]][position[1]]
            else:
                return self.wall_v[position[0]][position[1]]
        return True

    def in_bounds(self, position):
        return (0 <= position[0] < config.map_size[0] and
                0 <= position[1] < config.map_size[1])

    def can_move(self, position, target):
        """Return True when a one-cell move is legal."""
        if not self.in_bounds(position) or not self.in_bounds(target):
            return False
        if abs(position[0] - target[0]) + abs(position[1] - target[1]) != 1:
            return False
        return not self.check_wall(position, target)

    def neighbors(self, position):
        directions = ((1, 0), (0, 1), (-1, 0), (0, -1))
        return tuple(
            target for dx, dy in directions
            for target in [(position[0] + dx, position[1] + dy)]
            if self.can_move(position, target)
        )

    def walkable_positions(self):
        """All cells inside the board, exposed as an immutable snapshot source."""
        return frozenset(
            (x, y)
            for x in range(config.map_size[0])
            for y in range(config.map_size[1])
        )
    
map = Map()
