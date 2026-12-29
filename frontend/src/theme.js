/* naive-ui 主题覆盖：由 tokens.css 的设计变量翻译而来。
 *
 * 背景：naive-ui 的弹窗 / 卡片 / 对话框各带一套「通用控件风」的默认样式
 * （自带投影、自带 3px 小圆角、自带灰底），和本站的扁平卡片语言（白底 +
 * 1px 描边 + 弱投影，见 styles/tokens.css）不是一回事——页面像钉钉工作台，
 * 弹窗像另一个产品。之前每个弹窗各写一套内联样式，越加越散。
 *
 * 做法：tokens.css 是全站唯一设计源，这里把它的变量读出来喂给 naive-ui 的
 * theme-overrides，让所有浮层与页面共用同一套颜色 / 圆角 / 阴影。
 * 读不到值（CSS 未加载 / 非浏览器环境）时回落到与 tokens.css 一致的默认值，
 * 不至于整站失去配色。
 */

/** 读取 :root 上的设计变量；缺失时用 fallback（与 tokens.css 保持一致） */
function readTokens() {
  const fallback = {
    blue: '#1677FF', blueSoft: '#3C8DFF', blueDeep: '#0E5FD8', blueBg: '#E8F1FF',
    bg: '#F5F7FA', card: '#FFFFFF', cardHover: '#FAFBFD',
    line: '#E6E9F0', lineSoft: '#EEF1F6',
    t1: '#171A1F', t2: '#5A6072', t3: '#8A90A3',
    ok: '#00B578', okInk: '#00794E', warn: '#FF8F1F', warnInk: '#B35B00',
    bad: '#F5484D', badInk: '#C33135',
    rCard: '8px', rBtn: '6px', shadowPop: '0 8px 24px rgba(23, 42, 84, 0.14)',
  }
  if (typeof window === 'undefined' || typeof document === 'undefined') return fallback
  const cs = getComputedStyle(document.documentElement)
  const v = (name, fb) => (cs.getPropertyValue(name) || '').trim() || fb
  return {
    blue: v('--blue', fallback.blue),
    blueSoft: v('--blue-soft', fallback.blueSoft),
    blueDeep: v('--blue-deep', fallback.blueDeep),
    blueBg: v('--blue-bg', fallback.blueBg),
    bg: v('--bg', fallback.bg),
    card: v('--card', fallback.card),
    cardHover: v('--card-hover', fallback.cardHover),
    line: v('--line', fallback.line),
    lineSoft: v('--line-soft', fallback.lineSoft),
    t1: v('--t1', fallback.t1),
    t2: v('--t2', fallback.t2),
    t3: v('--t3', fallback.t3),
    ok: v('--ok', fallback.ok),
    okInk: v('--ok-ink', fallback.okInk),
    warn: v('--warn', fallback.warn),
    warnInk: v('--warn-ink', fallback.warnInk),
    bad: v('--bad', fallback.bad),
    badInk: v('--bad-ink', fallback.badInk),
    rCard: v('--r-card', fallback.rCard),
    rBtn: v('--r-btn', fallback.rBtn),
    shadowPop: v('--shadow-pop', fallback.shadowPop),
  }
}

/**
 * 生成 n-config-provider 的 theme-overrides。
 *
 * 结构说明（naive-ui 的主题约定）：
 *   - common：全局变量（主色、文字色、描边色、圆角…）
 *   - Card / Dialog / Modal：各组件的 self 变量，键名与组件样式表里的变量同名
 *   - Modal.peers.Card / Modal.peers.Dialog：只在「Modal 里渲染的 Card/Dialog」
 *     上生效的覆盖，优先级高于全局同名覆盖 —— 弹窗里的卡片要跟弹窗一致，
 *     页面里的卡片要跟页面一致。
 */
export function buildThemeOverrides() {
  const t = readTokens()

  /* 页面里的卡片：白底、1px 描边、8px 圆角，不加投影（工作台风格） */
  const cardCommon = {
    color: t.card,
    colorModal: t.card,
    colorPopover: t.card,
    colorEmbedded: t.cardHover,
    colorEmbeddedModal: t.cardHover,
    colorEmbeddedPopover: t.cardHover,
    borderColor: t.line,
    borderRadius: t.rCard,
    boxShadow: 'none',
    titleTextColor: t.t1,
    textColor: t.t2,
    titleFontWeight: '600',
    closeIconColor: t.t3,
    closeIconColorHover: t.t1,
    closeIconColorPressed: t.t1,
    closeColorHover: t.lineSoft,
    closeColorPressed: t.lineSoft,
    actionColor: t.cardHover,
  }

  /* 对话框（preset="dialog" / useDialog 的确认框）：紧凑一些，留白小一点 */
  const dialogCommon = {
    color: t.card,
    titleTextColor: t.t1,
    textColor: t.t2,
    border: `1px solid ${t.line}`,
    borderRadius: '12px',
    titleFontWeight: '600',
    titleFontSize: '15.5px',
    iconSize: '24px',
    actionSpace: '8px',
    contentMargin: '8px 0 16px 0',
    closeIconColor: t.t3,
    closeIconColorHover: t.t1,
    closeIconColorPressed: t.t1,
    closeColorHover: t.lineSoft,
    closeColorPressed: t.lineSoft,
  }

  return {
    common: {
      /* 主色：钉钉蓝 */
      primaryColor: t.blue,
      primaryColorHover: t.blueSoft,
      primaryColorPressed: t.blueDeep,
      primaryColorSuppl: t.blue,
      primaryColorHoverSuppl: t.blueSoft,
      primaryColorPressedSuppl: t.blueDeep,
      /* 语义色与本站 token 对齐（标签 / 消息 / 对话框图标统一） */
      infoColor: t.blue,
      infoColorHover: t.blueSoft,
      infoColorPressed: t.blueDeep,
      infoColorSuppl: t.blue,
      successColor: t.ok,
      successColorHover: t.ok,
      successColorPressed: t.okInk,
      successColorSuppl: t.ok,
      warningColor: t.warn,
      warningColorHover: t.warn,
      warningColorPressed: t.warnInk,
      warningColorSuppl: t.warn,
      errorColor: t.bad,
      errorColorHover: t.bad,
      errorColorPressed: t.badInk,
      errorColorSuppl: t.bad,
      /* 文字与描边 */
      textColor1: t.t1,
      textColor2: t.t2,
      textColor3: t.t3,
      dividerColor: t.lineSoft,
      borderColor: t.line,
      /* 圆角：控件用 --r-btn；卡片 / 弹窗在各自覆盖里再放大 */
      borderRadius: t.rBtn,
      /* 表面色 */
      bodyColor: t.bg,
      cardColor: t.card,
      modalColor: t.card,
      popoverColor: t.card,
      tableColor: t.card,
    },
    Card: cardCommon,
    Dialog: dialogCommon,
    Modal: {
      /* 浮层本身：白底、弱投影（令牌值直接来自 tokens.css） */
      color: t.card,
      textColor: t.t2,
      boxShadow: t.shadowPop,
      peers: {
        /* 弹窗里的卡片：圆角略大、投影用浮层令牌 */
        Card: {
          ...cardCommon,
          borderRadius: '12px',
          boxShadow: t.shadowPop,
          titleFontSizeMedium: '15.5px',
        },
        /* 弹窗里的对话框 */
        Dialog: {
          ...dialogCommon,
          borderRadius: '12px',
        },
      },
    },
    /* 轻提示（toast）：与弹窗同一套表面与投影 */
    Message: {
      color: t.card,
      textColor: t.t2,
      borderRadius: '10px',
      boxShadow: t.shadowPop,
      border: `1px solid ${t.line}`,
    },
  }
}
