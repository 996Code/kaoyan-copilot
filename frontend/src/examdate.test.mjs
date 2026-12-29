import { test } from 'node:test'
import assert from 'node:assert/strict'
import { daysLeftText, heroDays, calendarEmptyText, calendarDaysLeft } from './examdate.js'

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

test('calendarEmptyText：考试日已过 / 未设置日期都要给一句说明，不能留空白卡片', () => {
  // 「考试已结束」由 daysLeftText 放在右上角，空态正文只补「接下来会怎样」，不重复
  assert.match(calendarEmptyText(-10), /重新排出冲刺计划/)
  assert.doesNotMatch(calendarEmptyText(-10), /考试已结束/)
  assert.equal(calendarEmptyText(null), '还没有设置考试日期')
  assert.equal(calendarEmptyText(undefined), '还没有设置考试日期')
})

test('calendarDaysLeft：按日历天数算，全天同一个数（不按 09:00 开考向上取整）', () => {
  // 12-30 到 2027-12-18 是 353 天：凌晨与上午必须是同一个数，否则顶栏与首页日历同屏打架
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2026, 11, 30, 0, 14)), 353)
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2026, 11, 30, 8, 59)), 353)
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2026, 11, 30, 9, 1)), 353)
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2026, 11, 30, 23, 59)), 353)
  // 考试当天 = 0，前一天 = 1，已过为负
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2027, 11, 18, 7, 0)), 0)
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2027, 11, 17, 23, 0)), 1)
  assert.equal(calendarDaysLeft('2027-12-18', new Date(2027, 11, 19, 0, 30)), -1)
  // 未配置 / 格式不对 → null
  assert.equal(calendarDaysLeft(null), null)
  assert.equal(calendarDaysLeft('2027/12/18'), null)
})
