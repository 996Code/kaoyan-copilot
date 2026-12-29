/**
 * 判断一张图在原文里是「夹在句中」还是「独占一段」。
 *
 * 背景（2026-12-26）
 * ------------------
 * 上游题库里有两种图：
 *   ① 独占一段（网络图、时标图、数据表、题目图）→ 该块级显示，居中占一行；
 *   ② 夹在句中 —— 图是一个**行内公式/符号**。这类图必须行内，
 *      否则句子被断成两截，学生读到「…概率是」→ 一个不明图形 → 「，小王签约…」，
 *      语义直接断掉。
 *
 * 判定口径（两条，命中任一即行内）
 * ------------------------------
 * ① **上游自己标了 `flag="tex"`** —— 上游题库用它标记「这是行内 TeX 公式」，
 *    权威度最高，直接判行内。实测公考域 28,539 处命中（公式图目录 100% 带这个标记），
 *    而**真正的题目配图（题目图目录）一个都没有这个标记** —— 所以这条规则
 *    不会把网络图/时标图误判成行内。
 *
 * ② **没有 tex 标记时**：图前后紧邻（跳过空白）的字符都是「拉丁字母或数字」，
 *    且图与两侧文字之间**都有空白**分隔。
 *
 * 为什么要求「两侧都有空白」：
 *   - 「因为CV>0，V\n[图]\n0，所以成本节约」前后是 V / 0，两侧有换行 → 行内 ✓；
 *   - 「A[图]B[图]C[图]D」（公考图形推理的选项图）图与选项字母**紧挨着**、
 *     没有空白 → 块级 ✓。这几张是 130×116 的选项图，当行内图渲染会把
 *     选项挤成一团。
 *
 * 为什么不用「前后都是文字」这种宽口径：
 *   - 「下图为当工期为21天时的关键路径\n\n[图]\n\n下图为D活动压缩1天…」前面是中文
 *     → 那是**图注 + 图**，块级才对；
 *   - 「1．\n[图]\n关键路线：…」前面是「．」→ 块级。
 */

/** 拉丁字母或数字（不含中文、不含标点）。 */
const WORD = /[0-9A-Za-z]/

/** 上游给行内公式打的标记：`flag="tex"` / `flag='tex'` / `flag=tex`。 */
const TEX_FLAG = /flag\s*=\s*["']?tex["']?/i

/**
 * 判断一个 `<img ...>` 标签是否带上游的「行内公式」标记。
 * @param {string} tagHtml 原始标签文本（markdown 图片写法没有这个属性 → false）
 * @returns {boolean}
 */
export function hasTexFlag(tagHtml) {
  return TEX_FLAG.test(String(tagHtml || ''))
}

/**
 * 图片是否**独立成段**（前后都是空行）。
 * 这种图是「独立展示的公式/图」，即使上游标了 tex，也该块级显示 ——
 * 并进上一段反而会让「可得：」后面直接贴着公式，读起来更别扭。
 *
 * 注意口径：**空行**（两个换行）才算独立成段；只是「软换行」（单个换行）
 * 不算 —— 上游行内公式就是写在自己那一行上的。
 * @param {string} text 原始文本
 * @param {number} start 图片引用的起始下标
 * @param {number} end   图片引用的结束下标（不含）
 */
function isOwnParagraph(text, start, end) {
  const before = text.slice(0, start)
  const after = text.slice(end)
  const blankBefore = before.trim() === '' || /(?:\n[ \t]*){2,}$/.test(before)
  const blankAfter = after.trim() === '' || /^(?:[ \t]*\n){2,}/.test(after)
  return blankBefore && blankAfter
}

/**
 * @param {string} text 原始文本
 * @param {number} start 图片引用**整体**（含 `![alt](...)` 或 `<img ...>`）的起始下标
 * @param {number} end   图片引用的结束下标（不含）
 * @param {{tex?: boolean}} [opts] `tex=true` 表示上游已标注为行内公式
 * @returns {boolean} true = 夹在句中（行内）
 */
export function isInlineImageAt(text, start, end, opts = {}) {
  // ① 上游显式标注的行内公式 —— 直接放行
  //    但「独立成段」的行内公式仍然块级（它是独立展示的公式）
  if (opts && opts.tex) return !isOwnParagraph(text, start, end)

  // ② 靠邻接文字判断：两侧紧邻的必须是字母/数字，且两侧都有空白分隔
  const before = text.slice(0, start)
  const after = text.slice(end)
  const prev = before.replace(/\s+$/, '').slice(-1)
  const next = after.replace(/^\s+/, '').slice(0, 1)
  if (!prev || !next) return false
  if (!WORD.test(prev) || !WORD.test(next)) return false
  const sepBefore = /\s$/.test(before)
  const sepAfter = /^\s/.test(after)
  return sepBefore && sepAfter
}
