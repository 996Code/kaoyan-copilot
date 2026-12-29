import assert from 'node:assert/strict'
import test from 'node:test'

import { hasTexFlag, isInlineImageAt } from './inlineimg.js'

/** 找到图片引用整体（`![alt](src)` 或 `<img ...>`）在文本里的位置 */
function locate(text, src) {
  const idx = text.indexOf(src)
  assert.ok(idx > 0, 'fixture 里要有这张图')
  const start = text.lastIndexOf('!', idx)
  const lt = text.lastIndexOf('<img', idx)
  const s = lt > start ? lt : start
  const end = text.indexOf('>', idx) + 1 || text.indexOf(')', idx) + 1
  return { start: s, end }
}

test('因为CV>0，V[符号图]0 —— 行内', () => {
  const text = '1. 问题3因为CV>0，V\n![](/paper-assets/ruankao/a165fec.png)\n0，所以成本节约，进度滞后。'
  const { start, end } = locate(text, '/paper-assets/ruankao/a165fec.png')
  assert.equal(isInlineImageAt(text, start, end), true)
})

test('记作A[公式图]B —— 行内', () => {
  const text = '如在模块A后连接模块B，记作A\n<img src="/paper-assets/gwy/formula.png" />\nB。例如，输入2后'
  const { start, end } = locate(text, '/paper-assets/gwy/formula.png')
  assert.equal(isInlineImageAt(text, start, end), true)
})

test('图注 + 图（前面是中文）→ 块级', () => {
  const text = '下图为当工期为21天时的关键路径\n\n![](/paper-assets/ruankao/29425e3.png)\n\n下图为D活动压缩1天后'
  const { start, end } = locate(text, '/paper-assets/ruankao/29425e3.png')
  assert.equal(isInlineImageAt(text, start, end), false)
})

test('整段只有一个图 → 块级', () => {
  const text = '![](/paper-assets/ruankao/64ed894.png)'
  const { start, end } = locate(text, '/paper-assets/ruankao/64ed894.png')
  assert.equal(isInlineImageAt(text, start, end), false)
})

test('编号 + 图 + 正文 → 块级（前面是句号）', () => {
  const text = '1．\n![](/paper-assets/ruankao/e820351.png)\n关键路线：ADCEIJ总工期：21天'
  const { start, end } = locate(text, '/paper-assets/ruankao/e820351.png')
  assert.equal(isInlineImageAt(text, start, end), false)
})

test('图前后有空格隔开也算行内（前后紧邻的是字母数字）', () => {
  const text = '记作 A \n![](/paper-assets/gwy/f.png)\n B'
  const { start, end } = locate(text, '/paper-assets/gwy/f.png')
  assert.equal(isInlineImageAt(text, start, end), true)
})

// --- 上游的 flag="tex" 标记（行内公式的权威口径） ---

test('hasTexFlag 识别上游的行内公式标记', () => {
  assert.equal(hasTexFlag('<img flag="tex" src="/paper-assets/gwy/f.png" />'), true)
  assert.equal(hasTexFlag("<img flag='tex' src='/paper-assets/gwy/f.png' />"), true)
  assert.equal(hasTexFlag('<img flag=tex src="/paper-assets/gwy/f.png" />'), true)
  assert.equal(hasTexFlag('<img src="/paper-assets/gwy/f.png" />'), false)
  assert.equal(hasTexFlag('![]( /paper-assets/gwy/f.png)'), false)
})

test('带 flag="tex" 的图 → 一定行内（哪怕两侧是中文）', () => {
  // 公考原题：…概率是\n<img flag="tex" …/>\n，小王签约的概率是…
  const text = '小张、小李2人中至少有1人签约的概率是\n<img flag="tex" src="/paper-assets/gwy/f.png" />\n，小王签约的概率是'
  const { start, end } = locate(text, '/paper-assets/gwy/f.png')
  assert.equal(isInlineImageAt(text, start, end, { tex: true }), true)
})

test('带 flag="tex" 的图即使独占一行也判行内', () => {
  const text = '绝对黑体：“能将所有吸收的能量以‘光’的形式释放”\n<img flag="tex" src="/paper-assets/gwy/f.png" />\n开始被加热'
  const { start, end } = locate(text, '/paper-assets/gwy/f.png')
  assert.equal(isInlineImageAt(text, start, end, { tex: true }), true)
})

// --- 「两侧都要有空白」这条约束（避免把选项图当行内图） ---

test('选项图 A[图]B[图]C[图]D（图与字母紧挨、没有空白）→ 块级', () => {
  const text = 'A![](/paper-assets/gwy/opt1.png)B![](/paper-assets/gwy/opt2.png)C'
  const { start, end } = locate(text, '/paper-assets/gwy/opt1.png')
  assert.equal(isInlineImageAt(text, start, end), false)
})

test('图紧贴前面的字母（后面有空格）→ 块级', () => {
  const text = 'A![](/paper-assets/gwy/opt1.png) B'
  const { start, end } = locate(text, '/paper-assets/gwy/opt1.png')
  assert.equal(isInlineImageAt(text, start, end), false)
})

test('图紧贴后面的字母（前面有空格）→ 块级', () => {
  const text = 'A ![](/paper-assets/gwy/opt1.png)B'
  const { start, end } = locate(text, '/paper-assets/gwy/opt1.png')
  assert.equal(isInlineImageAt(text, start, end), false)
})
