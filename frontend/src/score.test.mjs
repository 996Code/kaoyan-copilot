import assert from 'node:assert/strict'
import test from 'node:test'

// score.js 不依赖 DOM，可以直接 import。
const { roundScore, sumScores, scoreView } = await import('./score.js')

test('roundScore 进位用四舍五入（不是银行家舍入）', () => {
  // 2.55：Python 内置 round(2.55, 1) 给 2.5（银行家舍入），
  // 但 PostgreSQL NUMERIC 与阅卷习惯都是四舍五入 → 2.6
  assert.equal(roundScore(2.55), 2.6)
  assert.equal(roundScore(2.5), 2.5)
  assert.equal(roundScore(2.45), 2.5)
})

test('roundScore 避开浮点陷阱', () => {
  // 0.15 * 10 === 1.4999999999999998 → 直接 Math.round 会给 0.1
  assert.equal(roundScore(0.15), 0.2)
  assert.equal(roundScore(1.005), 1.0)  // 1.005 实际是 1.00499… → 1.0
  assert.equal(roundScore(8.35), 8.4)
})

test('roundScore 对空值与非法值兜底', () => {
  assert.equal(roundScore(null), 0)
  assert.equal(roundScore(undefined), 0)
  assert.equal(roundScore(NaN), 0)
  assert.equal(roundScore('3.456'), 3.5)
})

test('sumScores = 逐题取整后求和', () => {
  assert.equal(sumScores([2.55, 2.55]), 5.2)   // 每题 2.6
  assert.equal(sumScores([1, 2, 3]), 6)
  assert.equal(sumScores([]), 0)
})

test('scoreView 纯主观卷显示 AI 主观总分', () => {
  const v = scoreView({
    objective_score: 0, objective_total: 0,
    subjective_score: 2.6, subjective_total: 75,
    grading_status: 'done',
  })
  assert.equal(v.label, '总分（AI 主观）')
  assert.equal(v.value, 2.6)
  assert.equal(v.total, 75)
})

test('scoreView 客观+主观混合卷：批完后显示总分', () => {
  const v = scoreView({
    objective_score: 30, objective_total: 75,
    subjective_score: 2.6, subjective_total: 75,
    grading_status: 'done',
  })
  assert.equal(v.label, '总分（客观 + AI 主观）')
  assert.equal(v.value, 32.6)
  assert.equal(v.total, 150)
})

test('scoreView 还没批改完时只显示客观分', () => {
  const v = scoreView({
    objective_score: 30, objective_total: 75,
    subjective_score: 0, subjective_total: 75,
    grading_status: 'grading',
  })
  assert.equal(v.label, '客观题得分')
  assert.equal(v.value, 30)
  assert.equal(v.total, 75)
})
