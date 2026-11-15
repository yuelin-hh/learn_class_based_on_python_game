"""每小局的计分规则（纯数据计算，不依赖 pygame / opencv）。

一局比赛满分 100 分：
- 存活时间得分：30 * 存活秒数 / 每局时长（3 * 60 = 180 秒）
- 吃豆得分：70 * 吃豆颗数 / 该地图的总豆数

豆子被吃光时本局立即结束，并且存活时间得分按满分 30 分计算。
"""

from dataclasses import dataclass

MAX_TIME_SCORE = 30.0
MAX_BEAN_SCORE = 70.0
MAX_ROUND_SCORE = MAX_TIME_SCORE + MAX_BEAN_SCORE

OUTCOME_CLEARED = "cleared"
OUTCOME_CAUGHT = "caught"
OUTCOME_TIMEOUT = "timeout"


@dataclass(frozen=True)
class RoundScore:
    """一小局的结算结果，界面只读取这些字段。"""

    round_index: int
    map_name: str
    outcome: str
    survival_seconds: float
    beans_eaten: int
    total_beans: int
    time_score: float
    bean_score: float

    @property
    def total(self):
        return self.time_score + self.bean_score

    @property
    def round_number(self):
        return self.round_index + 1


def compute_round_score(survival_seconds, beans_eaten, total_beans, round_duration,
                        cleared=False, round_index=0, map_name=""):
    """按比赛规则算出一小局的分数。

    ``cleared`` 为 True 时表示豆子已经吃完，存活时间得分直接给满分。
    """
    duration = max(float(round_duration), 1e-6)
    survival = min(max(float(survival_seconds), 0.0), duration)

    if cleared:
        time_ratio = 1.0
        outcome = OUTCOME_CLEARED
    else:
        time_ratio = survival / duration
        outcome = OUTCOME_TIMEOUT if survival >= duration else OUTCOME_CAUGHT

    if total_beans > 0:
        bean_ratio = min(max(float(beans_eaten), 0.0) / float(total_beans), 1.0)
    else:
        bean_ratio = 1.0

    return RoundScore(
        round_index=int(round_index),
        map_name=str(map_name),
        outcome=outcome,
        survival_seconds=survival,
        beans_eaten=int(beans_eaten),
        total_beans=int(total_beans),
        time_score=MAX_TIME_SCORE * time_ratio,
        bean_score=MAX_BEAN_SCORE * bean_ratio,
    )
