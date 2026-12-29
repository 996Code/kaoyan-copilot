/**
 * 考试类别（track）与能力开关 —— 与后端 app/core/tracks.py 保持同一份语义。
 *
 *  新增考试体系时：后端加一份 TrackCfg，前端只加一条 TRACKS 配置，
 *  各页面用 has(feature) 决定显示什么，不再写 if (track === 'xxx')。
 *
 *  **服务端配置优先**：本文件的配置是**离线兜底**，页面启动时会拉一次
 *  /api/tracks 用后端权威配置覆盖（科目、目标分、考试日期、功能开关）。
 *  之前只有本地镜像 → 管理员在后台改考试日期后前端不跟随，
 *  出现「首页显示新天数、顶栏显示写死的旧天数」两个数字打架。 */

import { ref, watch } from 'vue'

const KEY = 'kaoyan_track'

/** 功能开关语义（与后端 FEATURES 一致） */
export const FEATURES = {
  vocab: '背单词',
  calendar: '冲刺日历',
  exam_countdown: '考试倒计时',
  writing_templates: '写作模板',
  knowledge_cards: '知识速成卡',
  ai_paper_gen: 'AI 出卷',
  goal_probability: '过线概率',
  auto_grade: '主观题自动批改',
  kp_mastery: '考点掌握',
  material_share: '共享材料题组',
}

/** 考试类别的大类分组（登录页手风琴用）。
 *  一个大类下若干个考试体系——大类讲「考什么性质」，子类讲「具体哪个考试」。
 *  分类口径：按选拔方式与计分方式归类（选拔总分 / 固定及格线 / 排名录取）。 */
export const CATEGORIES = [
  { key: 'postgrad', name: '研究生考试', desc: '选拔性录取 · 看总分与院校线' },
  { key: 'pro', name: '专业技术资格', desc: '机考 · 固定及格线' },
  { key: 'finance', name: '财税与审计', desc: '机考 · 固定及格线' },
  { key: 'civil', name: '公务员与选调', desc: '排名录取 · 看岗位竞争' },
]

export const TRACKS = {
  kaoyan: {
    name: '考研冲刺', short: '考研', desc: '199 管综 + 英语二', category: 'postgrad',
    // 首页主标题：离线兜底用中性文案；在线时 /api/tracks 会按**生效考试日**下发
    // 「距 20xx 考研初试」（后端 kaoyan_hero 推年份，考试日一改年份跟着改）
    hero: '考研备考',
    // 考试日期：**兜底值**，服务端 /api/tracks 会用后台配置覆盖
    exam_date: '2026-12-19',
    subjects: [
      { code: 'gz199', name: '199 管理类联考综合能力', short: '管综', goal: 120, full: 200 },
      { code: 'en2', name: '考研英语（二）', short: '英二', goal: 55, full: 100 },
    ],
    // 试卷分块（卷名关键词 → 块）：空表示不做分块筛选
    paperBlocks: [],
    papersNote: '',
    features: {
      vocab: true, calendar: true, exam_countdown: true, writing_templates: true,
      knowledge_cards: true, ai_paper_gen: true, goal_probability: true,
      auto_grade: true, kp_mastery: true, material_share: true,
    },
  },
  gaoxiang: {
    name: '软考高级资格', short: '软考', desc: '高项 / 分析师 / 架构师 / 网规师 / 规管师', category: 'pro',
    hero: '软考备考',
    subjects: [
      { code: 'gaoxiang', name: '信息系统项目管理师', short: '高项', goal: 45, full: 75 },
      { code: 'analyst', name: '系统分析师', short: '分析师', goal: 45, full: 75 },
      { code: 'architect', name: '系统架构设计师', short: '架构师', goal: 45, full: 75 },
      { code: 'network', name: '网络规划设计师', short: '网规师', goal: 45, full: 75 },
      { code: 'planner', name: '系统规划与管理师', short: '规管师', goal: 45, full: 75 },
    ],
    paperBlocks: [
      { key: '综合知识', label: '综合知识', match: ['综合知识'] },
      { key: '案例分析', label: '案例分析', match: ['案例分析'] },
      { key: '论文', label: '论文', match: ['论文'] },
    ],
    papersNote: '软考高级资格一年两考（5 月 / 11 月，机考），同场考试分多批次上机，各批次题本不同——「第1/第2批次」均为真实批次卷，历年真题间部分题目复用属考试常态。',
    features: {
      vocab: false, calendar: false, exam_countdown: false, writing_templates: false,
      knowledge_cards: false, ai_paper_gen: false, goal_probability: true,
      auto_grade: true, kp_mastery: true, material_share: true,
    },
  },
  chuji: {
    name: '会计职称', short: '会计', desc: '初级会计 + 中级会计（5 科）', category: 'finance',
    hero: '会计职称备考',
    subjects: [
      { code: 'chuji_sw', name: '初级会计实务', short: '初级实务', goal: 60, full: 100 },
      { code: 'chuji_fagui', name: '初级经济法基础', short: '初级经济法', goal: 60, full: 100 },
      { code: 'zhongji_sw', name: '中级会计实务', short: '中级实务', goal: 60, full: 100 },
      { code: 'zhongji_fagui', name: '中级经济法', short: '中级经济法', goal: 60, full: 100 },
      { code: 'zhongji_caiwu', name: '中级财务管理', short: '中级财管', goal: 60, full: 100 },
    ],
    paperBlocks: [],
    papersNote: '会计职称为机考随机抽题，无固定整卷；这里按「真题卷」与「章节练习卷」提供限时练习。',
    features: {
      vocab: false, calendar: false, exam_countdown: false, writing_templates: false,
      knowledge_cards: false, ai_paper_gen: false, goal_probability: true,
      auto_grade: true, kp_mastery: true, material_share: true,
    },
  },
  gongkao: {
    name: '公务员考试', short: '公考', desc: '行测 + 申论（国考 / 省考）', category: 'civil', ranking_based: true,
    hero: '公务员考试备考',
    subjects: [
      { code: 'xingce', name: '行政能力测验', short: '行测', goal: 60, full: 100 },
      { code: 'shenlun', name: '申论', short: '申论', goal: 60, full: 100 },
    ],
    // 行测 / 申论 已由科目页签区分，不再做卷名分块（否则出现第二个年份下拉 + 恒为 0 的块）
    paperBlocks: [],
    papersNote: '行测按国考 / 省考分别成卷，同年多省题目有重叠属考试常态；申论为主观题，交卷后由 AI 按评分档次批改。',
    features: {
      vocab: false, calendar: false, exam_countdown: false, writing_templates: false,
      knowledge_cards: false, ai_paper_gen: false, goal_probability: false,
      auto_grade: true, kp_mastery: true, material_share: true,
    },
  },
}

/** 大类 → 属于该大类的考试体系（按 TRACKS 声明顺序） */
export function tracksInCategory(catKey) {
  return Object.entries(TRACKS)
    .filter(([, t]) => (t.category || '') === catKey)
    .map(([key, t]) => ({ key, ...t }))
}

/** 从 cookie / localStorage 读出当前考试域（cookie 优先：跨子域与持久策略双写） */
function readStoredTrack() {
  try {
    const m = document.cookie.match(new RegExp('(?:^|; )' + KEY + '=([^;]*)'))
    const v = m ? decodeURIComponent(m[1]) : localStorage.getItem(KEY)
    return TRACKS[v] ? v : 'kaoyan'
  } catch {
    return 'kaoyan'
  }
}

/** 当前考试域（响应式单例）。
 *
 *  以前各视图在 setup 里 `const track = getTrack()` 快照一次，切域后页面还停在
 *  上一个考试体系的数据上（目标页显示成「公务员考试目标 / 行测 / 申论」）。
 *  改成响应式单例后：视图用 computed/watch 跟着 currentTrack 走，
 *  切域即刷新，不用整页 reload 也能正确切换。 */
const currentTrack = ref(readStoredTrack())

export { currentTrack }

/** 当前考试域（同步读法：给非响应式上下文用，如拼 URL、算 key） */
export function getTrack() {
  return currentTrack.value
}

/** 把存储里的考试域拉回响应式单例（路由切换 / 多标签页同步时调用） */
export function syncTrack() {
  const v = readStoredTrack()
  if (v !== currentTrack.value) currentTrack.value = v
  return v
}

export function setTrack(track) {
  const v = TRACKS[track] ? track : 'kaoyan'
  localStorage.setItem(KEY, v)
  document.cookie = `${KEY}=${v}; path=/; max-age=31536000; samesite=lax`
  currentTrack.value = v
}

// 多标签页：A 标签切了考试体系，B 标签跟着换（localStorage 写入会广播 storage 事件）
if (typeof window !== 'undefined') {
  window.addEventListener('storage', (e) => {
    if (e.key === KEY) syncTrack()
  })
}
/** 配置版本号：服务端配置覆盖后递增，供 computed 依赖（倒计时、功能开关） */
export const configVersion = ref(0)

/** 当前考试域配置（永不返回 undefined）。
 *  顺手读一下 configVersion：调用方几乎都是 computed，这样它们会自动订阅
 *  「服务端配置已覆盖」——否则 hero / 目标分 / 功能开关会停在首帧算出的离线兜底值
 *  （移动端 hero 曾显示兜底的「考研备考」而不是服务端的「距 2028 考研初试」）。 */
export function trackCfg(track = getTrack()) {
  void configVersion.value
  return TRACKS[track] || TRACKS.kaoyan
}

/**
 * 拉一次 /api/tracks，用后端权威配置覆盖本地镜像。
 *
 * 只覆盖「后端有的字段」：exam_date / subjects / features / hero / desc /
 * ranking_based / category；paperBlocks / papersNote 是纯前端的东西（卷名分块
 * 与说明文案），后端没有 → 保留本地值。
 * 拉不到（离线 / 未登录）就静默保留本地兜底，不影响使用。
 */
export async function loadTrackConfig() {
  try {
    const { api } = await import('./api.js')
    const d = await api('/api/tracks')
    for (const t of d.tracks || []) {
      const local = TRACKS[t.key]
      if (!local) continue
      if (t.exam_date) local.exam_date = t.exam_date
      if (t.hero) local.hero = t.hero
      if (t.desc) local.desc = t.desc
      if (typeof t.ranking_based === 'boolean') local.ranking_based = t.ranking_based
      if (t.category) local.category = t.category
      if (t.features) {
        for (const [k, v] of Object.entries(t.features)) {
          if (typeof v === 'boolean') local.features[k] = v
        }
      }
      if (Array.isArray(t.subjects) && t.subjects.length) {
        local.subjects = t.subjects.map((s) => ({ ...s }))
      }
    }
    configVersion.value += 1
    return true
  } catch {
    return false
  }
}

/** 当前域是否启用某功能 */
export function has(feature, track = getTrack()) {
  return !!trackCfg(track).features?.[feature]
}

/** 当前域是否按排名录取（排名制 → 过线模型无意义） */
export function isRankingBased(track = getTrack()) {
  return !!trackCfg(track).ranking_based
}

/** 域内科目 code 列表（配置里声明的，用于与后端科目对齐） */
export function cfgSubjectCodes(track = getTrack()) {
  return (trackCfg(track).subjects || []).map((s) => s.code)
}

/** 科目代号 → 展示名（完整/简短）。新科目回退用后端 name。 */
export const SUBJECT_LABEL = {
  gz199: '管综', en2: '英二', gaoxiang: '高项',
  analyst: '分析师', architect: '架构师', network: '网规师', planner: '规管师',
}
export const SUBJECT_SHORT = {
  gz199: '199 管综', en2: '英语二', gaoxiang: '高项',
  analyst: '分析师', architect: '架构师', network: '网规师', planner: '规管师',
}

/** 跨域查科目配置：按 code 反查各域声明的 subject（新增域无需再改映射表） */
function findSubjectCfg(code) {
  if (!code) return null
  for (const t of Object.values(TRACKS)) {
    const s = (t.subjects || []).find((x) => x.code === code)
    if (s) return s
  }
  return null
}

/** 科目 code → 展示名：手写映射 → 域配置 short → 域配置 name → 原始 code */
export function subjectLabel(code) {
  if (!code) return ''
  if (SUBJECT_LABEL[code]) return SUBJECT_LABEL[code]
  const cfg = findSubjectCfg(code)
  return cfg?.short || cfg?.name || code
}

/** 科目 code → 短展示名（窄栏/移动端）：手写映射 → 域配置 short → 后端 name → 域配置 name → code */
export function subjectShort(code, name) {
  if (!code) return name || ''
  if (SUBJECT_SHORT[code]) return SUBJECT_SHORT[code]
  const cfg = findSubjectCfg(code)
  return cfg?.short || name || cfg?.name || code
}

/** 按当前考试类别过滤科目列表（/api/subjects 返回带 track）。 */
export function subjectsForTrack(subjects, track = getTrack()) {
  return (subjects || []).filter((s) => (s.track || 'kaoyan') === track)
}

/**
 * 试卷短标题（窄栏 / 移动端顶栏）。
 *
 * 之前的写法是 `${paper.year} ${subjectLabel}真题` —— 对真题没问题，
 * 但高项的模拟卷/练习卷（案例分析模拟题、押题密卷、章节练习…）会被标成
 * 「2026 高项真题」：**年份是编的、性质也标错了**（明明不是真题）。
 *
 * 判据用卷名本身：真题卷的名字都以年份开头（`2017年上半年 综合知识`、
 * `2024《初级会计实务》真题…`、`2025年上海市公务员…《行测》题`），
 * 模拟/练习卷没有年份前缀。
 */
export function paperShortTitle(paper) {
  if (!paper) return ''
  if (paper.source === 'ai') return 'AI 模拟卷'
  const name = paper.name || ''
  if (/^\d{4}/.test(name)) return `${paper.year} ${subjectLabel(paper.subject_code)}真题`
  return name.length > 12 ? name.slice(0, 12) + '…' : name
}

/* ---------------------------------------------------------------- 站点标题
 *
 * 之前 title / manifest 是写死的「考研助手 · 40 天冲刺」——
 * 切到软考、会计、公务员后，浏览器标签页还写着「40 天冲刺」，
 * 与当前考试体系完全对不上。
 *
 * 现在标题跟着**当前考试域**走（见 app/brand.js）：
 *   考研 → 考研助手 · 冲刺（天数是倒计时的事，由首页/登录页按考试日算，
 *          标签页不再写死「40 天」——考试日一改这个数就是假的）
 *   软考 → 备考助手 · 软考高级资格
 *   …
 */
export const APP_NAME = '备考助手'

/** 域 → 标题构成（[站点名, 后缀]） */
const BRAND = {
  kaoyan: ['考研助手', '冲刺'],
  gaoxiang: [APP_NAME, '软考高级资格'],
  chuji: [APP_NAME, '会计职称'],
  gongkao: [APP_NAME, '公务员考试'],
}

/** 当前域的文档标题（不含页面名） */
export function brandTitle(track = getTrack()) {
  const [name, suffix] = BRAND[track] || [APP_NAME, trackCfg(track).short || '']
  return suffix ? `${name} · ${suffix}` : name
}
