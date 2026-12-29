/**
 * 「（不作答）」标记的**呈现层**处理。
 *
 * 背景（2026-12-25，页面截图评审）
 * --------------------------------
 * 软考综合知识里有「一题多空」：一道原题有 2~3 个空，上游把它拆成多条
 * Question，每条只考其中一个空。归属脚本把**兄弟空**标成「（不作答）」
 * （现库 1597 道题），学生做题时题面上会**原样印着**「（不作答）」：
 *
 *     信息资源是企业的重要资源，其中（ ）管理强调对数据的控制，
 *     （不作答）管理则关心企业管理人员如何获取和处理信息…
 *
 * 这段文字既不是题干，也不是可填的空 —— 学生会以为「这题不用做」，
 * 或者以为漏印了内容。正确做法：
 *
 *   ① 把「（不作答）」弱化成**灰色虚线标记**（一眼能看出「这里不用填」，
 *      又不打断句子 —— 直接删掉的话句子会读不通：「……（ ）管理强调…，
 *      管理则关心…」）；
 *   ② 题下补一句**说明**，把「本题只考带下划线的那个空」讲清楚。
 *
 * **为什么放在渲染层而不是数据层**：数据层改写（「（不作答）」→ 别的字样）
 * 会让「一题多空」的归属痕迹消失 —— 而那正是多空脚本的**幂等判据**
 * （「唯一的空括号 + 其余（不作答）」= 已归一），改了就跑第二遍还会重算。
 * 渲染层改写则完全不动数据，脚本照旧幂等。
 *
 * 本模块**不依赖 CSS / DOM**（markdown.js 会引 katex 的 css，node 里加载不了），
 * 所以可以单独被单测覆盖。
 */

/** 「（不作答）」的形态：全角/半角括号，内部可有空白。 */
const NOASK_SRC = '[（(]\\s*不作答\\s*[)）]'
const NOASK_RE = new RegExp(NOASK_SRC, 'g')
const NOASK_TEST_RE = new RegExp(NOASK_SRC)

/** 题面里有没有「（不作答）」标记。 */
export function hasNoask(text) {
  return NOASK_TEST_RE.test(String(text || ''))
}

/**
 * 把 HTML 里的「（不作答）」换成弱化标记。
 *
 * **跳过 `<code>` / `<pre>` 里的内容** —— 代码块里的「（不作答）」是
 * 数据污染（多空脚本误把 `Close()` 当成空位改写了），那是**另一个问题**，
 * 在这里原样保留才能看出「这段代码被改坏了」，不该被静默美化。
 */
export function markNoaskHtml(html) {
  const src = String(html || '')
  if (!src || !NOASK_TEST_RE.test(src)) return src
  const stash = []
  // 先把代码块/行内代码摘出来占位，避免误伤
  const protectedHtml = src.replace(/<(pre|code)\b[\s\S]*?<\/\1>/g, (m) => {
    stash.push(m)
    return `@@NOCODE${stash.length - 1}@@`
  })
  const marked = protectedHtml.replace(
    NOASK_RE,
    '<span class="noask-blank" title="同一道原题的其他空，本题不用填">（不作答）</span>',
  )
  return marked.replace(/@@NOCODE(\d+)@@/g, (_m, i) => stash[Number(i)] ?? '')
}

/** 可填的空：「（ ）」/「( )」/「（）」等（内部只有空白）。 */
const EMPTY_SRC = '[（(][ \\t\\u3000]*[）)]'
const EMPTY_RE = new RegExp(EMPTY_SRC, 'g')
const EMPTY_TEST_RE = new RegExp(EMPTY_SRC)

/**
 * 一题多空时，把**唯一那个可填的空**高亮出来（本题要答的就是它）。
 *
 * 只在题面含「（不作答）」时启用 —— 那正是「一题多空」的信号。
 * 且**只在恰好有一个空括号时**高亮：多空脚本保证「唯一（ ）+ 其余（不作答）」，
 * 但仍有少数题面里混着表格里的「（ ）」（如「活动历时（ ）天」）→ 多个空时
 * 一律不高亮（宁可不高亮，也不要指错位置）。
 * 不含「（不作答）」的普通题**一律不动**（避免把案例题里成片的（1）（2）都高亮）。
 */
export function markAnswerableBlank(html) {
  const src = String(html || '')
  if (!src || !NOASK_TEST_RE.test(src)) return src
  const stash = []
  const protectedHtml = src.replace(/<(pre|code)\b[\s\S]*?<\/\1>/g, (m) => {
    stash.push(m)
    return `@@NOCODE${stash.length - 1}@@`
  })
  const found = protectedHtml.match(new RegExp(EMPTY_SRC, 'g'))
  if (!found || found.length !== 1) {
    return src
  }
  const marked = protectedHtml.replace(
    EMPTY_RE,
    (m) => `<span class="answerable-blank" title="本题要填的空">${m}</span>`,
  )
  return marked.replace(/@@NOCODE(\d+)@@/g, (_m, i) => stash[Number(i)] ?? '')
}

/**
 * 题下那句说明（只在题面含「（不作答）」时给）。
 * 放在 QuestionItem 里，紧跟题面 —— 学生第一次遇到多空题时最需要这句。
 */
export const NOASK_HINT = '本题只考一个空：题面里的「（　）」是你要答的，灰色「（不作答）」是同一道原题里的其他空，本题不用填。'
