import assert from 'node:assert/strict'
import test from 'node:test'

import { extractImageSlots, escapeAttr } from './imgslots.js'

test('行内公式（flag="tex"）占位符不补换行 → 与前后文字同段', () => {
  const text = '小张、小李2人中至少有1人签约的概率是\n<img flag="tex" src="/paper-assets/gwy/f.png" />\n，小王签约的概率是'
  const out = extractImageSlots(text)
  assert.equal(out.imgs.length, 1)
  assert.equal(out.inline[0], true)
  // 占位符前后没有换行 → markdown-it 不会切段
  assert.ok(!out.text.includes('\n@@IMG0@@'))
  assert.ok(out.text.includes('概率是@@IMG0@@，小王'))
})

test('行内公式独占一行（原上游写法）→ 同样并回同一段', () => {
  const text = '绝对黑体：“能将所有吸收的能量以‘光’的形式释放”\n<img flag="tex" src="/paper-assets/gwy/f.png" />\n开始被加热'
  const out = extractImageSlots(text)
  assert.equal(out.inline[0], true)
  assert.ok(!out.text.includes('\n@@IMG0@@'))
  assert.ok(out.text.includes('释放”@@IMG0@@开始'))
})

test('块级图占位符独占一行（前后有换行）→ markdown-it 切成独立段落', () => {
  const text = '下图为当工期为21天时的关键路径\n\n![](/paper-assets/ruankao/net.png)\n\n下图为D活动压缩1天后'
  const out = extractImageSlots(text)
  assert.equal(out.inline[0], false)
  assert.ok(out.text.includes('\n@@IMG0@@\n'))
})

test('选项图 A[图]B → 块级', () => {
  const text = 'A![](/paper-assets/gwy/o1.png)B![](/paper-assets/gwy/o2.png)C'
  const out = extractImageSlots(text)
  assert.deepEqual(out.inline, [false, false])
})

test('外部图片引用被整段删掉（不留可见的 <img> 文本）', () => {
  const text = '看图 ![](https://example.com/x.png) 结束'
  const out = extractImageSlots(text)
  assert.equal(out.imgs.length, 0)
  assert.ok(!out.text.includes('example.com'))
  assert.ok(!out.text.includes('<img'))
})

test('data: 图片放行', () => {
  const text = '图 ![](data:image/png;base64,AAAA)'
  const out = extractImageSlots(text)
  assert.equal(out.imgs.length, 1)
  assert.equal(out.inline[0], false)
})

test('多张图混合：行内 + 块级，顺序不乱', () => {
  const text = [
    '题干开始',
    '<img flag="tex" src="/paper-assets/gwy/a.png" />',
    '中间文字',
    '![](/paper-assets/gwy/b.png)',
    '结尾',
  ].join('\n')
  const out = extractImageSlots(text)
  assert.deepEqual(out.imgs, ['/paper-assets/gwy/a.png', '/paper-assets/gwy/b.png'])
  assert.deepEqual(out.inline, [true, false])
})

/* ---- 安全：图片 src 不得成为属性注入的入口（存储型 XSS） ---- */

test('src 里带引号 → 整段拒掉（不能闭合 <img> 的属性）', () => {
  const text = '题 ![](data:image/png;base64,AAA"onerror=alert(1)//) 尾'
  const out = extractImageSlots(text)
  assert.equal(out.imgs.length, 0)
  assert.ok(!out.text.includes('onerror'))
})

test('站内路径里带引号/尖括号 → 拒掉', () => {
  const text = '题 ![](/paper-assets/gwy/a.png"onload="x) 尾'
  const out = extractImageSlots(text)
  assert.equal(out.imgs.length, 0)
})

test('非 base64 的 data: 图 → 拒掉', () => {
  const text = '题 ![](data:text/html;base64,AAAA) 尾'
  const out = extractImageSlots(text)
  assert.equal(out.imgs.length, 0)
})

test('escapeAttr 把属性分隔符转义掉', () => {
  assert.equal(escapeAttr('a"b'), 'a&quot;b')
  assert.equal(escapeAttr("a'b"), 'a&#39;b')
  assert.equal(escapeAttr('a<b>c'), 'a&lt;b&gt;c')
  assert.equal(escapeAttr('a&b'), 'a&amp;b')
})
