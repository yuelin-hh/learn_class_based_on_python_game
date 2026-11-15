### 运行

```
# 先cd进入learn_class_based_on_python_game目录
python3 ./pac_man/main.py
```

### 操作

默认由两个自动策略进行对战，窗口会实时显示当前是第几局、地图名、剩余时间、
已吃豆子数以及实时得分。

一场比赛（match）由三小局（round）组成，一小局换一张地图，每局限时 3 分钟：

| 小局 | 地图 | 说明 |
| --- | --- | --- |
| 1 | `Classic Garden` | 原来的对称迷宫 |
| 2 | `Four Rooms` | 4×4 个房间，隔墙留门形成回环 |
| 3 | `Serpentine` | 三条竖井 + 蛇形长廊 |

每局结束（吃光豆子 / 被抓 / 时间到）会显示结算画面，按任意键进入下一局；
三局打完后显示总分。

按下esc或关闭窗口退出

### 比赛规则

- 鬼的移动速度是吃豆人的 **0.9 倍**（`config.ghost_config.speed_ratio`）：
  吃豆人每走 10 格，鬼只走 9 格。
- 每小局限时 **3 分钟**（`config.round_duration = 180` 秒）。
- 每小局满分 100 分：
  - **存活时间 30 分**：`30 * 存活秒数 / 180`；
  - **吃豆 70 分**：`70 * 已吃豆子 / 该地图总豆子`；
  - 吃光本局所有豆子会立即结束本局，并且存活时间按满分 30 分计算。
- 三局得分累加为比赛总分（满分 300 分），结算画面会逐局列出得分。

计分函数放在 `scoring.py`，是一个纯数据函数，方便单独测试：

```python
from scoring import compute_round_score

score = compute_round_score(
    survival_seconds=120,   # 本局存活秒数
    beans_eaten=100,        # 本局吃掉的豆子
    total_beans=253,        # 本局地图豆子总数
    round_duration=180,     # 每局时长
    cleared=False,          # 是否吃光豆子
)
print(score.time_score, score.bean_score, score.total)
```

### 更换 / 修改地图

地图数据集中在 `map_layouts.py` 的 `MAP_LAYOUTS` 里，一小局一张 `MapLayout`：
`wall_h_list`、`wall_v_list` 描述墙体线段，`pacman_position`、`ghost_positions`
是出生点，豆子会自动铺在所有非出生点的格子上（外墙由引擎自动生成）。

```python
MAP_LAYOUTS = (MAP_ROUND_1, MAP_ROUND_2, MAP_ROUND_3)   # 想换顺序或增减地图就改这里
```

改完地图后运行自检，确认出生点合法、所有格子连通：

```bash
python pac_man/map_layouts.py
```

也可以在创建 `GameManager` 时传参数，不用改全局配置（比如临时把每局缩短到 120 秒）：

```python
from game_manager import GameManager
from map_layouts import MAP_LAYOUTS

gamemanager = GameManager(map_layouts=MAP_LAYOUTS, round_duration=120)
gamemanager.start_round(0)        # 从第一局开始
gamemanager.start_next_round()    # 进入下一局，最后一局返回 False
gamemanager.show_round_result()   # 本局结算画面
gamemanager.show_final_score()    # 三局总分画面
```

### 对战教学模式

`pac_man` 支持“自动吃豆人 vs 自动鬼”的对战。地图、碰撞、吃豆和结算由
`GameManager` 负责，每个学生只需要实现一个 `decide` 方法。

#### 调用接口

```python
from interfaces import Direction

class MyPacMan:
    def decide(self, state):
        # 返回 Direction，或者返回 None 表示原地等待
        for direction, target in state.neighbors(state.pacman_position):
            if target in state.bean_positions:
                return direction
        return None

class MyGhost:
    def decide(self, state, ghost_index=0):
        position = state.ghost_positions[ghost_index]
        return state.neighbors(position)[0][0]
```

`state` 提供 `turn`、`map_size`、`pacman_position`、`ghost_positions`、
`bean_positions`，以及 `neighbors(position)` 和 `can_move(position, direction)`。
坐标都是 `(x, y)` 格子坐标；方向只能从 `Direction.RIGHT`、`DOWN`、`LEFT`、
`UP` 中选择。`state` 是只读快照，策略不应直接修改它或访问 `GameManager`。

#### 运行不同小组的代码

把 `student_bots.py` 复制成每个小组自己的文件，只修改 `decide` 中的寻路
逻辑。然后在 `main.py` 的策略组装位置替换两个对象：

```python
from team_a_bots import StudentPacMan
from team_b_bots import StudentGhost
from game_manager import GameManager

gamemanager = GameManager(
    pacman_brain=StudentPacMan(),
    ghost_brains=[StudentGhost()],
)
```

窗口演示直接运行 `python main.py`。默认使用 `strategies.py` 中的参考策略；
比赛过程和计时都会在窗口中展示。
