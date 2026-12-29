import MarkdownIt from 'markdown-it'
import { markdownItTable } from 'markdown-it-table'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import { markNoaskHtml, markAnswerableBlank } from './noask'
import { extractImageSlots, escapeAttr } from './imgslots'

// 表格：资料分析的材料是一整张统计表（markdown 的 | 行），没有表格插件会被当成
// 普通段落，竖线原样显示，材料完全读不懂。markdown-it-table 把它渲染成真表格。
const md = new MarkdownIt({ html: false, linkify: false, typographer: false }).use(markdownItTable)

/**
 * SVG 安全提取：题目数据里的 <svg>...</svg>（管综几何图形）。
 * 仅放行 svg 标签（黑名单剔除 script/事件属性/外部引用），其余 HTML 依旧被 md 转义为文本。
 *
 * **href/xlink:href 只允许片段引用**（`#xxx`）：`href="javascript:..."` 能执行脚本，
 * 而原黑名单只拦 `href="http`，漏掉 javascript: 与 data:。
 */
function extractSvgs(text) {
  const out = { text, svgs: [] }
  const re = /<svg[\s\S]*?<\/svg>/gi
  out.text = String(text).replace(re, (m) => {
    // 安全校验：拒绝 script、事件属性、外部引用
    if (/<script|on\w+\s*=|xlink:href\s*=\s*["']?(?!#)|href\s*=\s*["']?(?:http|javascript|data)/i.test(m)) {
      return '[不安全的图形已屏蔽]'
    }
    m = m.replace(/\s(on\w+|script)\s*=/gi, ' data-blocked=')
    out.svgs.push(m)
    return `\n@@SVG${out.svgs.length - 1}@@\n`
  })
  return out
}

/**
 * 图片提取：题库里混有两种写法，markdown-it 的 html:false 会把它们都转义成文本。
 *   - `<img flag="tex" src="/paper-assets/gwy/xxx.png" />`（HTML，深标库/整卷库）
 *   - `![](图片/assets-fenbi-xxx/yyy.png)`（markdown，gwy-zhenti 申论卷）
 * 统一转成受控的 <img> 占位符（只允许 /paper-assets/ 与 data: 开头的 src），
 * 渲染完再回填，避免 md 吞图。
 *
 * 抽取与「行内 / 块级」判定都在 imgslots.js（纯 JS，可单测）。
 */
function extractImages(text) {
  const out = extractImageSlots(text)
  return out
}

/**
 * mermaid 代码块提取：题库里的结构图以 ```mermaid 围栏块的形式存着
 * （上游「结构化重绘示意」——把原卷图转成 mermaid 源码）。
 * markdown-it 不认识 mermaid，会把它当普通代码块渲染成一大坨英文源码，
 * 学生看到的是一堆 `flowchart TB` —— **图等于没给**。
 *
 * 做法：把 mermaid 块换成占位符，另存源码；渲染完再回填成
 * `<div class="mermaid-block" data-mermaid="<序号>">`，由 mermaid.js 异步渲染。
 * 渲染失败（语法不认识 / 引擎异常）时回退成 `<pre><code>` 原文 —— 宁可给源码，
 * 也不能给空白。
 */
const MERMAID_FENCE = /```mermaid[ \t]*\n([\s\S]*?)```/gi

function extractMermaid(text) {
  const out = { text, blocks: [] }
  out.text = String(text).replace(MERMAID_FENCE, (_m, code) => {
    out.blocks.push(String(code).trim())
    return `\n@@MERMAID${out.blocks.length - 1}@@\n`
  })
  return out
}

/** markdown + 行内/块级 LaTeX 公式 -> HTML（公式先占位再渲染，避免下划线等被 md 吞掉） */
export function renderRich(text) {
  if (!text) return ''
  const svgCtx = extractSvgs(text)
  text = svgCtx.text
  const imgCtx = extractImages(text)
  text = imgCtx.text
  const mermaidCtx = extractMermaid(text)
  text = mermaidCtx.text
  const math = []
  const stash = (tex, display) => {
    try {
      math.push(katex.renderToString(tex, { displayMode: display, throwOnError: false }))
    } catch {
      math.push(`<code>${md.utils.escapeHtml(tex)}</code>`)
    }
    return `@@MATH${math.length - 1}@@`
  }
  let s = String(text)
  s = s.replace(/\$\$([\s\S]+?)\$\$/g, (_, tex) => stash(tex, true))
  s = s.replace(/\$([^$\n]+?)\$/g, (_, tex) => stash(tex, false))
  let html = md.render(s)
  html = html.replace(/@@MATH(\d+)@@/g, (_, i) => math[Number(i)])
  // SVG 回填（原样输出已 sanitize 的图形）
  html = html.replace(/@@SVG(\d+)@@/g, (_, i) => svgCtx.svgs[Number(i)] || '')
  // 图片回填
  // **必须 eager（不写 loading="lazy"）**：题面配图是**题目内容**（案例大题的
  // 拓扑图 / 计算题的表格 / 图形推理选项），图不显示 = 这道题没法做。
  // `loading="lazy"` 依赖 IntersectionObserver 触发加载，在部分内核
  // （实测 Electron 内置浏览器）里观察器不触发 → 图片永远停在 0×0。
  // 性能上安全：答题 / 复盘 / 错题本都是**一题一屏**渲染，一屏最多几张图。
  html = html.replace(/@@IMG(\d+)@@/g, (_, i) => {
    const src = imgCtx.imgs[Number(i)]
    if (!src) return ''
    // 夹在句中的图（高项案例答案里的行内数学符号）→ 行内渲染，
    // 否则句子被断成两截，语义直接读不通（见 inlineimg.js）。
    const cls = imgCtx.inline[Number(i)] ? ' class="inline-img"' : ''
    // **src 必须属性级转义**：题面来自上游题库，这里最终进 v-html，
    // 不转义就是一个存储型 XSS 的入口（引号闭合属性 → onerror 生效）。
    return `<img${cls} src="${escapeAttr(src)}" alt="" decoding="async" />`
  })
  // 表格包一层可横向滚动的容器：资料分析的材料是一整张宽统计表，
  // 直接放会把「材料左 / 题目右」双栏撑破，表格溢出到题目列上。
  html = html.replace(/<table>/g, '<div class="table-wrap"><table>').replace(/<\/table>/g, '</table></div>')
  // mermaid 回填：占位符 → <div class="mermaid-block">（源码放在 div 文本里，
  // 由 mermaid.js 异步渲染；渲染失败会就地回退成 <pre><code>）
  html = html.replace(
    /<p>\s*@@MERMAID(\d+)@@\s*<\/p>/g,
    (_m, i) => `<div class="mermaid-block">${md.utils.escapeHtml(mermaidCtx.blocks[Number(i)] || '')}</div>`,
  )
  html = html.replace(
    /@@MERMAID(\d+)@@/g,
    (_m, i) => `<div class="mermaid-block">${md.utils.escapeHtml(mermaidCtx.blocks[Number(i)] || '')}</div>`,
  )
  // 「（不作答）」弱化：软考一题多空的兄弟空在题面上原样印着会让学生以为
  // 「这题不用做」→ 换成灰色标记，并把唯一可填的空高亮（详见 src/noask.js）
  html = markNoaskHtml(html)
  html = markAnswerableBlank(html)
  return html
}

/** 完形语段：把 {{n}} 占位替换为高亮空位标记 */
export function splitCloze(material) {
  if (!material) return []
  return material.split(/(\{\{\d+\}\})/)
}
export function isClozeBlank(seg) {
  return /^\{\{(\d+)\}\}$/.test(seg)
}
export function clozeNum(seg) {
  const m = seg.match(/^{{(\d+)}}$/)
  return m ? Number(m[1]) : null
}
