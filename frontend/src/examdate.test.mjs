import { test } from 'node:test'
import assert from 'node:assert/strict'
import { daysLeftText, heroDays } from './examdate.js'

test('daysLeftText：正数拼「N天后考试」', () => {
  assert.equal(daysLeftText(40), '40天后考试')
  assert.equal(daysLeftText(1), '1天后考试')
})

test('daysLeftText：考试当天与已过不能出现 0天 / 负数', () => {
  assert.equal(daysLeftText(0), '今天考试')
  assert.equal(daysLeftText(-10), '考试已结束')
  assert.equal(daysLeftText(null), '')
  assert.equal(daysLeftText(undefined), '')
})

test('heroDays：不再把 0 当「没配置」回落成 40', () => {
  assert.equal(heroDays(40), 40)
  assert.equal(heroDays(0), 0)
  assert.equal(heroDays(-10), null)
  assert.equal(heroDays(null), null)
})
