"""成绩趋势外推与达标概率（纯函数，无 IO）——首页趋势页与目标分析共用。

口径说明（写清楚免得误读）：
  - 预测分 = 历次模考估分的均值 + 线性趋势外推（按「每次模考间隔约一周」折算，封顶 6 次增量）
  - sigma = 历次估分的标准差（样本不足时用满分的 12% 兜底）
  - 达标概率 = 正态分布下「预测分 ≥ 目标分」的概率
  - 排名制考试（公考）分数线随岗位与报考比浮动 → 调用方不适用该模型
"""

from __future__ import annotations

import math


def forecast(series: list[float], days_left: int, goal: float, full: float) -> dict | None:
    """线性趋势外推 + 正态达标概率。样本不足时给保守估计。"""
    n = len(series)
    if n == 0:
        return None
    mean = sum(series) / n
    if n >= 3 and days_left > 0:
        # 最小二乘斜率（按次序）
        xs = list(range(n))
        mx = sum(xs) / n
        slope = sum((x - mx) * (y - mean) for x, y in zip(xs, series)) / sum((x - mx) ** 2 for x in xs)
        pace = slope * min(days_left / 7.0, 6)  # 每次模考间隔近似一周，封顶 6 次增量
        pred = mean + max(0, pace)
    else:
        pred = mean
    pred = min(pred, full)
    sigma = (sum((y - mean) ** 2 for y in series) / n) ** 0.5 if n >= 2 else full * 0.12
    sigma = max(sigma, full * 0.05)

    z = (pred - goal) / sigma
    prob = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return {
        "mean": round(mean, 1), "predicted": round(pred, 1), "goal": goal,
        "gap": round(pred - goal, 1), "probability": round(prob * 100),
    }
