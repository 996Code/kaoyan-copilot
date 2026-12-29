/* ---------------------------------------------------------------- 长标题断行
 *
 * 背景（2026-12-24，页面截图评审）
 * ---------------------------------
 * 公考卷名很长：`2026年浙江省公务员录用考试《行测》题（A类）`（24 字 ≈ 333px），
 * 而试卷卡的正文盒只有 328px（390px 视口下）。
 *
 * **为什么 CSS 断行属性全都不管用**（实测 Chromium 152 / IAB）：
 *   `overflow-wrap: anywhere` / `word-break: break-all` / `word-break: break-word` /
 *   `line-break: anywhere` / `text-wrap: balance|pretty` / `hanging-punctuation`
 *   —— 逐个在真实 DOM 上试过，**全部无效**：`scrollWidth - clientWidth` 恒为 5~6px。
 *
 * 原因是 **ICU 断行规则**：`《`、`（` 之后不许断，`》`、`）` 之前不许断，
 * 于是 `题（A类）` 这段被粘成一个「词」；Chromium 在这一串整体放不下时，
 * 既不换行也不压缩 → 文本**溢出自己的盒子**（父卡片的 padding 还有富余，
 * 所以肉眼看不出来，但会撑出 5~6px 的 scrollWidth 差）。
 *
 * **怎么修**
 * 唯一的可靠办法是**显式给出断行机会**：在 `《`/`（`/`【`/`「` 之前插 `<wbr>`
 * （`<wbr>` 只在需要换行时才生效，不换行时完全不影响排版）。
 *
 *   `2026年浙江省公务员录用考试《行测》题（A类）`
 *    → `2026年浙江省公务员录用考试<wb r>《行测》题<wbr>（A类）`
 *
 * 实测 320~434px 全宽度区间：溢出 6px → 0px，且不影响其它试卷名的排版。
 */

/** 需要在其前面给出断行机会的中文/全角符号 */
const BREAK_BEFORE = /(?=[（《【「『《])/

/**
 * 把长标题切成「可断行片段」。
 *
 * 返回的数组每项是一段文本，**段间可以插入 `<wbr>`**：
 *   breakableSegments('A《B》（C）') → ['A', '《B》', '（C）']
 */
export function breakableSegments(text) {
  const t = String(text ?? '')
  if (!t) return []
  return t.split(BREAK_BEFORE).filter((s) => s !== '')
}
