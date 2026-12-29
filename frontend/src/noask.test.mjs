import assert from 'node:assert/strict'
import test from 'node:test'

// noask.js 不依赖 DOM / CSS，可以直接 import。
const { hasNoask, markNoaskHtml, markAnswerableBlank, NOASK_HINT } = await import('./noask.js')

test('hasNoask 只认「（不作答）」的括号形态', () => {
  assert.equal(hasNoask('其中（ ）管理强调…，（不作答）管理则…'), true)
  assert.equal(hasNoask('其中（不作答）管理'), true)
  assert.equal(hasNoask('其中(不作答)管理'), true)
  assert.equal(hasNoask('其中（ 不作答 ）管理'), true)
  // 普通正文里的「不作答」不算（管综数学题里有真句子「其余2人不作答」）
  assert.equal(hasNoask('其余2人不作答，每题由1人抢答'), false)
  assert.equal(hasNoask('（ ）'), false)
  assert.equal(hasNoask(''), false)
  assert.equal(hasNoask(null), false)
})

test('markNoaskHtml 把「（不作答）」换成弱化标记', () => {
  const html = markNoaskHtml('<p>其中（ ）管理强调…，（不作答）管理则…</p>')
  assert.ok(html.includes('<span class="noask-blank"'), '应有 noask-blank 标记')
  assert.ok(html.includes('（不作答）'), '文字本身保留（不能删，句子要读得通）')
  assert.ok(html.includes('（ ）'), '本题要答的空不受影响')
})

test('markNoaskHtml 不动代码块里的内容（那是数据污染，要看得见）', () => {
  const html = markNoaskHtml('<p>见下</p><pre><code>Close（不作答）</code></pre>')
  assert.ok(!html.includes('noask-blank'), '代码块内不应被弱化')
  assert.ok(html.includes('Close（不作答）'), '代码块内应原样保留')
})

test('markNoaskHtml 对无关 HTML 是 no-op', () => {
  const src = '<p>普通题干（ ）</p>'
  assert.equal(markNoaskHtml(src), src)
  assert.equal(markNoaskHtml(''), '')
})

test('markNoaskHtml 支持多处标记', () => {
  const html = markNoaskHtml('<p>（ ）甲，（不作答）乙，（不作答）丙</p>')
  const n = (html.match(/noask-blank/g) || []).length
  assert.equal(n, 2)
})

test('markAnswerableBlank 高亮唯一那个可填的空', () => {
  const html = markAnswerableBlank('<p>其中（ ）管理强调…，（不作答）管理则…</p>')
  assert.ok(html.includes('<span class="answerable-blank"'), '应高亮本题要答的空')
  assert.ok(html.includes('（不作答）'), '兄弟空不受影响')
})

test('markAnswerableBlank 在多个空时不高亮（宁可不高亮也不要指错）', () => {
  // 真实场景：正文里一个可填空 + 表格里还有一个「活动历时（ ）天」
  const src = '<p>总浮动时间是（ ）天，项目工期是（不作答）天。活动历时（ ）天</p>'
  assert.equal(markAnswerableBlank(src), src)
})

test('markAnswerableBlank 对普通题（没有「不作答」）是 no-op', () => {
  const src = '<p>下列（ ）说法错误的是</p>'
  assert.equal(markAnswerableBlank(src), src)
})

test('markAnswerableBlank 不动代码块里的空括号', () => {
  const src = '<pre><code>foo()</code></pre><p>（ ）甲，（不作答）乙</p>'
  const html = markAnswerableBlank(src)
  assert.ok(html.includes('<code>foo()</code>'), '代码块原样')
  assert.ok(html.includes('answerable-blank'), '正文里的空仍高亮')
})

test('NOASK_HINT 说清了「只考一个空」', () => {
  assert.ok(NOASK_HINT.includes('只考一个空'))
  assert.ok(NOASK_HINT.includes('不作答'))
})
