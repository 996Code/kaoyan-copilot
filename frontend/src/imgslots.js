/**
 * 图片引用抽取：把题面/答案/解析里的图片引用换成受控占位符，
 * 并判定每张图是「行内公式」还是「独占一段」。
 *
 * 为什么单独一个模块（2026-12-26）
 * --------------------------------
 * `markdown.js` 引 katex 的 css，node 直接加载不了 → 渲染层的逻辑没法写单测。
 * 而**行内图不能被切成独立段落**恰恰是这里的核心逻辑，必须有测试兜底，
 * 所以把「抽取 + 判定 + 占位符摆放」抽到这个纯 JS 模块里。
 *
 * 关键点：行内图要**留在原来那一段里**
 * ------------------------------------
 * 上游把行内公式写在自己的一行上：
 *     「…至少有1人签约的概率是\n<img flag="tex" …/>\n，小王签约的概率是…」
 * 如果占位符两侧都补换行（老写法 `\n@@IMG@@\n`），原文那一行的换行 +
 * 补出来的换行 = **空行** → markdown-it 把它切成三个段落 →
 * 学生看到的是「概率是」/「一个不明图形」/「，小王签约的概率是」三截，
 * 句子直接断掉（公考域实测 2.8 万处公式图都是这个毛病）。
 *
 * 所以行内图的占位符**不补换行**，并顺手吃掉紧邻的「软换行」（单个 \n，
 * 不是空行）→ 公式与前后文字落在**同一个 <p>** 里，读起来是一整句。
 * 块级图（网络图 / 时标图 / 表格图 / 选项图）仍然独占一段。
 */
import { hasTexFlag, isInlineImageAt } from './inlineimg.js'

/**
 * 只放行站内素材路径与 data:（外部图不入库，也不留可见的 <img> 文本）。
 *
 * **必须整体匹配 + 禁止引号/尖括号**：`/^(\/paper-assets\/|data:image\/)/` 这种
 * 前缀匹配挡不住属性注入 —— markdown 图片语法 `![](url)` 的捕获组允许含 `"`，
 * 于是 `![](data:image/png;base64,AAA"onerror=alert(1)//)` 会被原样塞进
 * `<img src="…">` 里闭合属性 → 存储型 XSS（题面来自上游题库，最终走 v-html）。
 * 所以这里要求：站内路径不许含引号/尖括号/空白；data: 必须是
 * `data:image/(png|jpe?g|gif|webp);base64,<base64 字符集>`。
 */
const ALLOWED = /^(\/paper-assets\/[^\s"'<>]+|data:image\/(?:png|jpe?g|gif|webp);base64,[A-Za-z0-9+/=]+)$/

/** 属性级转义（回填进 HTML 时用；见 markdown.js） */
export function escapeAttr(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

const HTML_IMG = /<img\b[^>]*?\bsrc=["']([^"']+)["'][^>]*>/gi
const MD_IMG = /!\[[^\]]*\]\(([^)\s]+)\)/g

/**
 * @param {string} text 原始文本
 * @returns {{text: string, imgs: string[], inline: boolean[]}}
 *   `text`  —— 换好占位符的文本；`imgs` —— 占位符顺序对应的图片地址；
 *   `inline` —— 每张图是否行内渲染。
 */
export function extractImageSlots(text) {
  const s0 = String(text ?? '')
  const imgs = []
  const inline = []

  // ① 收集所有图片引用（HTML 写法 + markdown 写法），按出现位置排序
  const refs = []
  let m
  const htmlRe = new RegExp(HTML_IMG.source, 'gi')
  while ((m = htmlRe.exec(s0))) {
    refs.push({ start: m.index, end: m.index + m[0].length, src: m[1], tex: hasTexFlag(m[0]) })
  }
  const mdRe = new RegExp(MD_IMG.source, 'g')
  while ((m = mdRe.exec(s0))) {
    refs.push({ start: m.index, end: m.index + m[0].length, src: m[1], tex: false })
  }
  refs.sort((a, b) => a.start - b.start)

  // ② 逐个替换成占位符
  let out = ''
  let pos = 0
  for (const ref of refs) {
    if (ref.start < pos) continue // 防御：理论上不会重叠
    const src = String(ref.src || '').trim()
    if (!ALLOWED.test(src)) {
      // 外部图：整段引用删掉（markdown-it 的 html:false 会把 <img> 转义成
      // 一行可见文本，露在页面上比不显示更糟）
      out += s0.slice(pos, ref.start)
      pos = ref.end
      continue
    }
    const isInline = isInlineImageAt(s0, ref.start, ref.end, { tex: ref.tex })
    imgs.push(src)
    inline.push(isInline)
    const ph = `@@IMG${imgs.length - 1}@@`
    let pre = s0.slice(pos, ref.start)
    if (isInline) {
      // 吃掉紧邻的软换行（单个 \n）→ 与前后文字接成同一段
      if (pre.endsWith('\n') && !pre.endsWith('\n\n')) pre = pre.slice(0, -1)
      out += pre + ph
      pos = ref.end
      if (s0.startsWith('\n', pos) && !s0.startsWith('\n\n', pos)) pos += 1
    } else {
      // 块级图：独占一段（前后都补换行 → markdown-it 切成独立段落）
      out += pre + '\n' + ph + '\n'
      pos = ref.end
    }
  }
  out += s0.slice(pos)
  return { text: out, imgs, inline }
}
