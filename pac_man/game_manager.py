import cv2
import numpy as np

try:
    from . import pac_man
    from . import bean
    from .config import config
    from .ghost import Ghost
    from .interfaces import BattleState, Direction, call_brain
    from .map import map
    from .map_layouts import MAP_LAYOUTS
    from .scoring import compute_round_score
    from .strategies import ChaseGhostBrain, GreedyPacManBrain
except ImportError:  # Running main.py directly from the pac_man directory.
    import pac_man
    import bean
    from config import config
    from ghost import Ghost
    from interfaces import BattleState, Direction, call_brain
    from map import map
    from map_layouts import MAP_LAYOUTS
    from scoring import compute_round_score
    from strategies import ChaseGhostBrain, GreedyPacManBrain


class GameManager:
    """Runs a battle while keeping strategy code outside the game engine.

    一场比赛由若干小局组成（默认 ``MAP_LAYOUTS`` 里的三张地图，一小局一张），
    每小局限时 ``round_duration`` 秒（默认 180 秒）。吃光豆子会立即结束本局，
    并且存活时间得分按满分计算。
    """

    RUNNING = "running"
    WIN = "win"
    LOSE = "lose"
    TIME_UP = "time_up"

    def __init__(self, pacman_brain=None, ghost_brains=None, turn_interval=0.18,
                 map_layouts=None, round_duration=None):
        self.pacman_brain = pacman_brain
        self.ghost_brains = list(ghost_brains or [])
        self.turn_interval = turn_interval
        self.round_duration = float(
            config.round_duration if round_duration is None else round_duration
        )
        self.layouts = list(MAP_LAYOUTS if map_layouts is None else map_layouts)
        self.round_index = 0
        self.round_results = []
        self.round_score = None
        self._turn_timer = 0.0
        self.reset()

    def reset(self):
        """开始（或重开）当前这一小局，并载入该局对应的地图。"""
        if self.layouts:
            map.load_layout(self.layouts[self.round_index])
        self.player = pac_man.PacMan()
        ghost_positions = config.ghost_config.positions
        colors = config.ghost_config.colors
        self.ghosts = [
            Ghost(position, colors[i % len(colors)])
            for i, position in enumerate(ghost_positions)
        ]
        self.bean_list = [bean.Bean(position) for position in config.bean_config.positions]
        self.total_beans = len(self.bean_list)
        self.turn = 0
        self.status = self.RUNNING
        self.round_score = None
        self._turn_timer = 0.0
        self._ghost_move_credit = [0.0 for _ in self.ghosts]
        self.elapsed_time = 0.0
        self.finished_time = None
        config.is_end = False

    # ------------------------------------------------------------------
    # 比赛 / 小局信息
    # ------------------------------------------------------------------
    @property
    def layout(self):
        """当前小局使用的地图（MapLayout）。"""
        if not self.layouts:
            return None
        return self.layouts[self.round_index]

    @property
    def round_number(self):
        return self.round_index + 1

    @property
    def round_count(self):
        return max(1, len(self.layouts))

    @property
    def has_next_round(self):
        return self.round_index + 1 < len(self.layouts)

    @property
    def match_over(self):
        return self.status != self.RUNNING and not self.has_next_round

    def start_round(self, index=0):
        """切换到指定的一小局并重新开始（0 表示第一小局）。

        重打某一局时，会把这一局以及之后的小局成绩一起清空，
        保证 ``round_results`` 里每一局最多只有一条记录。
        """
        if not self.layouts:
            self.round_index = 0
        else:
            self.round_index = max(0, min(int(index), len(self.layouts) - 1))
        self.round_results = [
            result for result in self.round_results
            if result.round_index < self.round_index
        ]
        self.reset()

    def start_next_round(self):
        """进入下一小局；已经打完最后一局时返回 False。"""
        if not self.has_next_round:
            return False
        self.round_index += 1
        self.reset()
        return True

    @property
    def beans_eaten(self):
        return self.total_beans - len(self.bean_list)

    @property
    def beans_left(self):
        return len(self.bean_list)

    @property
    def time_left(self):
        return max(0.0, self.round_duration - self.elapsed_time)

    @property
    def survival_seconds(self):
        """本局已经存活（或被抓住时一共存活）的秒数，最大不超过每局时长。"""
        return min(self.elapsed_seconds, self.round_duration)

    def _score_snapshot(self):
        if self.round_score is not None:
            return self.round_score
        return compute_round_score(
            survival_seconds=self.elapsed_time,
            beans_eaten=self.beans_eaten,
            total_beans=self.total_beans,
            round_duration=self.round_duration,
            cleared=(self.status == self.WIN),
            round_index=self.round_index,
            map_name=self.layout.name if self.layout else "",
        )

    @property
    def time_score(self):
        return self._score_snapshot().time_score

    @property
    def bean_score(self):
        return self._score_snapshot().bean_score

    @property
    def score(self):
        """本局得分（比赛过程中是实时分，结束后是最终分）。"""
        return self._score_snapshot().total

    @property
    def total_score(self):
        """已经打完的所有小局的得分之和。"""
        return sum(result.total for result in self.round_results)

    @property
    def result(self):
        return self.status

    def on_input(self, key):
        """Keep the original keyboard mode available when no Pac-Man brain is set."""
        if self.pacman_brain is None and self.status == self.RUNNING:
            self.player.on_input(key)

    def on_update(self, delta):
        if self.status != self.RUNNING:
            return
        # 计时最多累计到每局时长，保证一小局正好 3 分钟。
        self.elapsed_time = min(
            self.elapsed_time + max(0.0, delta), self.round_duration
        )
        for current_bean in self.bean_list:
            current_bean.on_update(delta)

        if self.elapsed_time >= self.round_duration:
            self._check_time_up()
            return

        if self.pacman_brain is None:
            self.player.on_update(delta)
            self._eat_beans()
            if not self.bean_list:
                self._finish(self.WIN)
                return
            if self._check_collision():
                self._finish(self.LOSE)
                return
            return

        self._turn_timer += delta
        while self._turn_timer >= self.turn_interval and self.status == self.RUNNING:
            self._turn_timer -= self.turn_interval
            self.step()

    def step(self):
        """Run exactly one simultaneous strategy turn and return the result."""
        if self.status != self.RUNNING:
            return self.status
        before_pacman = tuple(self.player.position)
        before_ghosts = tuple(ghost.position for ghost in self.ghosts)
        state = self._state()

        pacman_direction = self._direction(
            call_brain(self.pacman_brain, state, ghost_index=None)
        )
        ghost_directions = [
            self._direction(
                call_brain(self._ghost_brain(index), state, ghost_index=index)
            )
            for index in range(len(self.ghosts))
        ]

        if pacman_direction is not None:
            self.player.move(pacman_direction)
        for index, (ghost, direction) in enumerate(zip(self.ghosts, ghost_directions)):
            if direction is not None and self._ghost_ready(index):
                ghost.move(direction)

        self.turn += 1
        if self._check_collision(before_pacman, before_ghosts):
            self._finish(self.LOSE)
        else:
            self._eat_beans()
            if not self.bean_list:
                self._finish(self.WIN)
        return self.status

    def _ghost_ready(self, ghost_index):
        """鬼的速度是吃豆人的 ``config.ghost_config.speed_ratio`` 倍。

        吃豆人每回合走 1 格，鬼每回合积攒同样倍率的“移动额度”，
        攒满 1 格才真正走一步：0.9 倍就是吃豆人走 10 格、鬼走 9 格。
        """
        self._ghost_move_credit[ghost_index] += config.ghost_config.speed_ratio
        if self._ghost_move_credit[ghost_index] + 1e-9 < 1.0:
            return False
        self._ghost_move_credit[ghost_index] = max(
            0.0, self._ghost_move_credit[ghost_index] - 1.0
        )
        return True

    def _check_time_up(self):
        """每局 3 分钟，时间用完就结束本局。"""
        if self.status == self.RUNNING and self.elapsed_time >= self.round_duration:
            self._finish(self.TIME_UP)

    def _finish(self, status):
        if self.status != self.RUNNING:
            return
        self.status = status
        self.finished_time = self.elapsed_time
        self.round_score = compute_round_score(
            survival_seconds=self.elapsed_time,
            beans_eaten=self.beans_eaten,
            total_beans=self.total_beans,
            round_duration=self.round_duration,
            cleared=(status == self.WIN),
            round_index=self.round_index,
            map_name=self.layout.name if self.layout else "",
        )
        self.round_results.append(self.round_score)
        config.is_end = True

    @property
    def elapsed_seconds(self):
        """The final time after the match, or the live time while running."""
        if self.finished_time is not None:
            return self.finished_time
        return self.elapsed_time

    def _direction(self, value):
        return value if isinstance(value, Direction) else None

    def _ghost_brain(self, index):
        if not self.ghost_brains:
            return None
        # One submitted ghost brain can control every ghost in a match.
        return self.ghost_brains[min(index, len(self.ghost_brains) - 1)]

    def _state(self):
        walkable_positions = map.walkable_positions()
        legal_moves = frozenset(
            (position, direction.move(position))
            for position in walkable_positions
            for direction in Direction
            if map.can_move(position, direction.move(position))
        )
        return BattleState(
            turn=self.turn,
            map_size=tuple(config.map_size),
            pacman_position=tuple(self.player.position),
            ghost_positions=tuple(ghost.position for ghost in self.ghosts),
            bean_positions=frozenset(tuple(current_bean.position) for current_bean in self.bean_list),
            walkable_positions=walkable_positions,
            legal_moves=legal_moves,
        )

    def _eat_beans(self):
        current_position = tuple(self.player.position)
        self.bean_list = [
            current_bean for current_bean in self.bean_list
            if tuple(current_bean.position) != current_position
        ]

    def _check_collision(self, before_pacman=None, before_ghosts=None):
        pacman_position = tuple(self.player.position)
        ghost_positions = [ghost.position for ghost in self.ghosts]
        if pacman_position in ghost_positions:
            return True
        if before_pacman is not None and before_ghosts is not None:
            for before_ghost, ghost in zip(before_ghosts, ghost_positions):
                if before_pacman == ghost and before_ghost == pacman_position:
                    return True
        return False

    def on_render(self):
        frame = self.__create_frame()
        map.on_render(frame)
        for current_bean in self.bean_list:
            current_bean.on_render(frame)
        for ghost in self.ghosts:
            ghost.on_render(frame)
        self.player.on_render(frame)
        self._draw_hud(frame)
        return frame

    def _draw_hud(self, frame):
        """左上角显示：第几局 / 地图 / 剩余时间 / 豆子 / 实时得分。"""
        map_name = self.layout.name if self.layout else ""
        lines = [
            "Round {}/{}  {}".format(self.round_number, self.round_count, map_name),
            "Time left: {:.1f}s   Beans: {}/{}".format(
                self.time_left, self.beans_eaten, self.total_beans),
            "Score: {:.1f} = time {:.1f} + bean {:.1f}".format(
                self.score, self.time_score, self.bean_score),
        ]
        for row, text in enumerate(lines):
            position = (10, 22 + row * 20)
            cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, (255, 255, 255), 1, cv2.LINE_AA)

    def __create_frame(self):
        frame = np.zeros(
            (config.map_size[1] * config.tile_size,
             config.map_size[0] * config.tile_size, 3),
            dtype=np.uint8,
        )
        for i in range(config.map_size[0]):
            cv2.line(
                frame, (i * config.tile_size, 0),
                (i * config.tile_size, config.map_size[1] * config.tile_size),
                (120, 120, 120), 1,
            )
        for i in range(config.map_size[1]):
            cv2.line(
                frame, (0, i * config.tile_size),
                (config.map_size[0] * config.tile_size, i * config.tile_size),
                (120, 120, 120), 1,
            )
        return frame

    def show_win(self):
        """保留原来的方法名：显示本局结算画面（含得分）。"""
        return self.show_round_result()

    def show_round_result(self):
        """本局结算画面：存活时间、吃豆数量、时间分、吃豆分和本局总分。"""
        frame = np.zeros(
            (config.map_size[1] * config.tile_size,
             config.map_size[0] * config.tile_size, 3),
            dtype=np.uint8,
        )
        result = self.round_score if self.round_score is not None else self._score_snapshot()
        titles = {
            self.WIN: "All beans cleared!",
            self.LOSE: "Caught by a ghost!",
            self.TIME_UP: "Time up!",
        }
        cv2.putText(
            frame,
            "Round {}/{}   {}".format(self.round_number, self.round_count,
                                       result.map_name),
            (30, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2, cv2.LINE_AA,
        )
        cv2.putText(
            frame, titles.get(self.status, "Round finished"),
            (30, 130), cv2.FONT_HERSHEY_DUPLEX, 1.2, config.tex_color, 2, cv2.LINE_AA,
        )
        lines = [
            "Survived : {:6.1f} s".format(result.survival_seconds),
            "Beans    : {} / {}".format(result.beans_eaten, result.total_beans),
            "Time score : {:5.1f} / 30".format(result.time_score),
            "Bean score : {:5.1f} / 70".format(result.bean_score),
        ]
        for row, text in enumerate(lines):
            cv2.putText(frame, text, (30, 200 + row * 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(
            frame, "Round score: {:.1f}".format(result.total),
            (30, 400), cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 240, 255), 2, cv2.LINE_AA,
        )
        hint = ("Press any key for round {}".format(self.round_number + 1)
                if self.has_next_round else "Press any key for the final score")
        cv2.putText(frame, hint, (30, 470),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1, cv2.LINE_AA)
        cv2.putText(frame, "Press ESC to quit", (30, 500),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1, cv2.LINE_AA)
        return frame

    def show_final_score(self):
        """三小局全部结束后的总分画面。"""
        frame = np.zeros(
            (config.map_size[1] * config.tile_size,
             config.map_size[0] * config.tile_size, 3),
            dtype=np.uint8,
        )
        cv2.putText(frame, "Match over", (30, 70),
                    cv2.FONT_HERSHEY_DUPLEX, 1.3, config.tex_color, 2, cv2.LINE_AA)
        max_total = 100 * max(1, len(self.round_results))
        for row, result in enumerate(self.round_results):
            text = "Round {}  {:<14} {:5.1f} + {:5.1f} = {:5.1f}".format(
                result.round_number, result.map_name,
                result.time_score, result.bean_score, result.total)
            cv2.putText(frame, text, (30, 140 + row * 34),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(
            frame,
            "Total score: {:.1f} / {}".format(self.total_score, max_total),
            (30, 300), cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 240, 255), 2, cv2.LINE_AA,
        )
        cv2.putText(frame, "Press any key to quit", (30, 370),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1, cv2.LINE_AA)
        return frame


# Students can replace these two objects in main.py without touching the engine.
gamemanager = GameManager(
    pacman_brain=GreedyPacManBrain(),
    ghost_brains=[ChaseGhostBrain()],
)
