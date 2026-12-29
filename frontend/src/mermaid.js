/**
 * mermaid 结构图渲染（懒加载 + 全局兜底扫描）。
 *
 * 背景（2026-12-25）
 * ------------------
 * 软考架构师案例题的「结构化重绘示意」在上游题库里存成 ```mermaid 围栏块。
 * markdown-it 不认识 mermaid → 页面上是一大坨 `flowchart TB` 源码，
 * **学生等于没拿到图**（实测：架构师 2019 下半年「材料 9」的核心题就是看图作答）。
 *
 * 为什么懒加载
 * -----------
 * mermaid 全量 dist 约 1 MB（gzip ~314 KB，含 d3/dagre/cytoscape…），
 * 而全站只有软考架构师一个域、23 处用到它 —— 首屏就把 mermaid 塞进主包
 * 会拖慢**所有**页面（首页/模考/错题本都没有图）。
 * 这里改成「用到才下载」：动态 import，浏览器按需拉那个 chunk。
 *
 * 渲染失败怎么办
 * ------------
 * 渲染失败（语法不认识 / 引擎异常）时**回退成源码 `<pre><code>`** ——
 * 宁可给源码，也不能给空白（空白 = 学生以为题目缺图）。
 *
 * 为什么用 MutationObserver 而不是逐个组件调用
 * -------------------------------------------
 * 题面、选项、解析、参考答案、知识点卡片都用 `v-html="renderRich(...)"`，
 * 散在 10 处调用点；漏一处就有一处图不渲染。这里全局盯 DOM：
 * 凡是 `.mermaid-block` 出现就渲染，**新增调用点零改动**。
 */
let mermaidPromise = null
let initPromise = null
let observer = null
let pending = null

/** 动态载入 mermaid（只载一次） */
function loadMermaid() {
  if (!mermaidPromise) {
    mermaidPromise = import('mermaid')
      .then((mod) => {
        const m = mod.default || mod
        m.initialize({
          startOnLoad: false,
          theme: 'base',
          securityLevel: 'strict',
          fontFamily: 'inherit',
          themeVariables: {
            fontSize: '13px',
            primaryColor: '#E8F1FF',
            primaryTextColor: '#171A1F',
            primaryBorderColor: '#1677FF',
            lineColor: '#5A6072',
            clusterBkg: '#F5F7FA',
            clusterBorder: '#E6E9F0',
            edgeLabelBackground: '#FFFFFF',
          },
          flowchart: { htmlLabels: false, curve: 'linear' },
        })
        initPromise = Promise.resolve(m)
        return m
      })
      .catch((err) => {
        mermaidPromise = null
        throw err
      })
  }
  return mermaidPromise
}

/** 源码 → 源码的 HTML 回退（渲染失败时用） */
function fallbackHtml(code) {
  const esc = String(code)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  return `<pre class="mermaid-src"><code>${esc}</code></pre>`
}

let seq = 0

/**
 * 渲染一个容器里的 mermaid 源码。
 * @param {HTMLElement} el 容器（内容是 mermaid 源码文本）
 */
async function renderOne(el) {
  const code = (el.textContent || '').trim()
  if (!code) return
  const id = `mmd-${Date.now().toString(36)}-${seq++}`
  try {
    const m = await loadMermaid()
    const { svg } = await m.render(id, code)
    el.innerHTML = svg
    el.classList.add('mermaid-ok')
  } catch (err) {
    // 渲染失败 → 回退源码，不留空白
    el.innerHTML = fallbackHtml(code)
    el.classList.add('mermaid-fallback')
    if (typeof console !== 'undefined' && console.warn) {
      console.warn('[mermaid] 渲染失败，回退源码：', err && err.message ? err.message : err)
    }
  }
}

/**
 * 扫描并渲染所有 .mermaid-block 容器。
 * @param {Element} root 搜索根（默认 document）
 */
export async function renderMermaidBlocks(root) {
  const scope = root || (typeof document !== 'undefined' ? document : null)
  if (!scope) return
  const nodes = scope.querySelectorAll('.mermaid-block:not([data-mermaid-done])')
  for (const el of nodes) {
    el.setAttribute('data-mermaid-done', '1')
    await renderOne(el)
  }
}

/**
 * 全局安装：盯住 DOM，任何 `.mermaid-block` 出现就渲染。
 * 幂等 —— 重复调用只装一次。
 */
export function installMermaid() {
  if (observer || typeof document === 'undefined') return
  const schedule = () => {
    if (pending) return
    pending = setTimeout(() => {
      pending = null
      renderMermaidBlocks(document)
    }, 0)
  }
  observer = new MutationObserver(schedule)
  observer.observe(document.body, { childList: true, subtree: true })
  schedule()
}

/** 已就绪的引擎（供测试/预热用） */
export function mermaidReady() {
  return initPromise || loadMermaid().then(() => initPromise)
}
