/** 模考成绩的统一口径 —— 首页 / 模考记录 / 报告页共用同一套判断。
 *
 *  一张卷可能：
 *   - 只有客观题（高项综合知识 75）
 *   - 只有主观题（高项案例分析 / 论文 75）
 *   - 两者都有（管综 135 客观 + 65 主观）
 *
 *  以前各处只回显 objective_score / objective_total → **纯主观卷显示成
 *  「客观题得分 0 / 0」**，用户完全看不懂这是怎么回事。
 *  这里按「本卷有哪些题」决定标签与分母：
 *   - 客观分母 = objective_total，主观分母 = subjective_total（= 全部可批改主观题分值之和）
 *   - 主观题批完（done / partial）→ 显示总分（客观 + AI 主观）
 *   - 还没批完 → 只显示客观分；纯主观卷则显示主观分（分母仍是卷面满分）
 */

const num = (v) => (v == null ? 0 : Number(v))

/** 分数取整到 1 位小数（四舍五入）。
 *
 *  与后端 `app/core/scores.py` 的 ROUND_HALF_UP 口径一致 ——
 *  报告页「AI 评分 / 题目得分 / 卷面总分」三处必须显示同一个数。
 *
 *  为什么不能直接用 `Math.round(v * 10) / 10`：浮点误差
 *  （0.15 * 10 = 1.4999999999999998 → 取整成 0.1，应该是 0.2）。
 */
export function roundScore(v) {
  const n = num(v)
  if (!Number.isFinite(n)) return 0
  return Math.round((n + Number.EPSILON) * 10) / 10
}

/** 逐题分数求和（先各自取整，再取整一次）。 */
export function sumScores(values) {
  let total = 0
  for (const v of values) total += roundScore(v)
  return roundScore(total)
}

/** 主观题是否已批完（done = 全批完，partial = 部分批完） */
export function isGraded(r) {
  return r?.grading_status === 'done' || r?.grading_status === 'partial'
}

/** 是否正在批改（交卷后后台 LLM 判分中） */
export function isGrading(r) {
  return r?.grading_status === 'pending' || r?.grading_status === 'grading'
}

/**
 * 成绩视图。
 * @returns {{label:string, value:number|null, total:number|null, graded:boolean, pending:boolean, hasObjective:boolean, hasSubjective:boolean}}
 */
export function scoreView(r) {
  const objTotal = num(r?.objective_total)
  const subTotal = num(r?.subjective_total)
  const objScore = num(r?.objective_score)
  const subScore = num(r?.subjective_score)
  const graded = isGraded(r)
  const pending = isGrading(r)
  const hasObjective = objTotal > 0
  const hasSubjective = subTotal > 0

  let label = '成绩'
  let value = null
  let total = null
  if (hasObjective && hasSubjective) {
    if (graded) {
      label = '总分（客观 + AI 主观）'
      value = roundScore(objScore + subScore)
      total = roundScore(objTotal + subTotal)
    } else {
      label = '客观题得分'
      value = roundScore(objScore)
      total = roundScore(objTotal)
    }
  } else if (hasObjective) {
    label = '客观题得分'
    value = roundScore(objScore)
    total = roundScore(objTotal)
  } else if (hasSubjective) {
    label = graded ? '总分（AI 主观）' : '主观题得分'
    value = roundScore(subScore)
    total = roundScore(subTotal)
  }
  return { label, value, total, graded, pending, hasObjective, hasSubjective }
}

/** 成绩是否达到卷面一半（用于 ok / bad 配色；分母未知时不着色） */
export function scoreRatio(sv) {
  if (sv.value == null || !sv.total) return null
  return sv.value / sv.total
}
