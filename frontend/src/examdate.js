/**
 * 考试倒计时的展示口径（登录页 hero / 首页冲刺日历 / 移动端头部共用）。
 *
 * 天数 ≤ 0 时不能再拼「N 天后考试」：考试日已过的库（如服务器上默认的 2026-12-19）
 * 会显示「-10天后考试」，考试当天会显示「0天后考试」；登录页 hero 更是拿 0 当「没配置」
 * 回落成写死的 40 —— 学生看到「40 天冲刺」其实考试早就结束了。
 */
export function daysLeftText(n) {
  if (n == null || !Number.isFinite(n)) return ''
  if (n > 0) return `${n}天后考试`
  if (n === 0) return '今天考试'
  return '考试已结束'
}

/** hero 大数字：>0 显示天数；0 = 今天考试；<0 / 未配置 → null（调用方回落到体系名） */
export function heroDays(n) {
  if (n == null || !Number.isFinite(n) || n < 0) return null
  return Math.ceil(n)
}

/** 距考试日还有几个「日历天」：按本地日历日期相减，与服务端 `(exam_date - today).days` 同口径。
 *  不能按「开考时刻 09:00」向上取整——那样每天 0:00–9:00 顶栏/登录页会比首页日历多算一天
 *  （12-30 凌晨顶栏 354、日历 353，同屏两个数字打架）。考试当天 = 0，已过为负。 */
export function calendarDaysLeft(iso, now = new Date()) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || '')
  if (!m) return null
  const exam = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.round((exam - today) / 86400000)
}

/** 冲刺日历一格都没有时的说明（后端在考试日已过 / 未设置日期时回空列表）：
 *  没有这句，卡片只剩标题和图例、中间一片空白，像页面坏了。
 *  「考试已结束」已由右上角的 daysLeftText 说了，这里不重复。 */
export function calendarEmptyText(n) {
  if (n == null || !Number.isFinite(n)) return '还没有设置考试日期'
  return '新的考试日期公布后，这里会重新排出冲刺计划'
}
