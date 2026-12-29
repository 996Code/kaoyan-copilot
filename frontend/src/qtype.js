/** 题型语义（与后端 app/core/grading_objective.py 保持一致）。
 *
 *  平台支持多选 / 不定项 / 判断题后，「是不是客观题」不能再用 qtype === 'single_choice' 判断，
 *  否则多选与判断题会被误当主观题：报告页分区统计、主观题筛选、AI 批改入口全部错位。 */

/** 客观题（可自动判分） */
export const OBJECTIVE_QTYPES = ['single_choice', 'multi_choice', 'judge', 'uncertain']

/** 主观题（需 AI 批改） */
export const SUBJECTIVE_QTYPES = ['translation', 'writing', 'essay']

export function isObjective(qtype) {
  return OBJECTIVE_QTYPES.includes(qtype || 'single_choice')
}

export function isSubjective(qtype) {
  return !isObjective(qtype)
}

/** 题型角标文案（多选 / 不定项 / 判断） */
export function qtypeHint(qtype) {
  if (qtype === 'multi_choice') return '多选'
  if (qtype === 'uncertain') return '不定项'
  if (qtype === 'judge') return '判断'
  return ''
}
