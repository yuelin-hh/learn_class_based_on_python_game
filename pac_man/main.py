import os
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)

try:
    from .game_manager import GameManager
    from .strategies import ChaseGhostBrain, GreedyPacManBrain
    from .config import config
except ImportError:  # Running main.py directly from the pac_man directory.
    from game_manager import GameManager
    from strategies import ChaseGhostBrain, GreedyPacManBrain
    from config import config

import cv2
import time

# 课堂上只需要替换这两个对象，不要修改游戏循环。
# from team_a_bots import StudentPacMan
# from team_b_bots import StudentGhost
gamemanager = GameManager(
    pacman_brain=GreedyPacManBrain(),
    ghost_brains=[ChaseGhostBrain()],
)


def _window_closed():
    return cv2.getWindowProperty(config.window_name, cv2.WND_PROP_VISIBLE) < 1


def play_round(gamemanager):
    last = time.time()
    while gamemanager.status == gamemanager.RUNNING:
        key = cv2.waitKey(1) & 0xFF
        if(key == 27 or _window_closed()):
            return False
        gamemanager.on_input(key)
        now = time.time()
        delta = now - last
        if(delta <= 1 / config.fps):
            time.sleep(1 / config.fps - (delta))
            gamemanager.on_update(1 / config.fps)
        else:
            gamemanager.on_update(delta)
        last = time.time()

        frame = gamemanager.on_render()
        cv2.imshow(config.window_name, frame)
    return True


def wait_for_key(make_frame):
    """显示一张结算画面并等待玩家按任意键；按 ESC 或关窗口返回 False。"""
    cv2.imshow(config.window_name, make_frame())
    while True:
        key = cv2.waitKey(30) & 0xFF
        if(key == 27 or _window_closed()):
            return False
        if(key != 255):
            return True


def main():
    cv2.namedWindow(config.window_name, cv2.WINDOW_AUTOSIZE)
    # 一共三局，每局换一张地图，每局限时 3 分钟
    gamemanager.start_round(0)
    while True:
        if not play_round(gamemanager):
            break
        # 小局结算：存活时间、吃豆数量、时间分、吃豆分、本局总分
        if not wait_for_key(gamemanager.show_round_result):
            break
        if not gamemanager.start_next_round():
            # 三局打完，显示总分
            wait_for_key(gamemanager.show_final_score)
            break

    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
