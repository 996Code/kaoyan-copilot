<script setup>
import { computed, onMounted, ref } from 'vue'
import { NButton, NCard, NEmpty, NTag } from 'naive-ui'
import { api } from '../api'
import AppIcon from '../components/AppIcon.vue'
import { useMediaQuery } from '../composables/useMediaQuery'
import { watchTrack } from '../composables/useTrack'
import { recall } from '../memory'
import { getTrack, has, subjectLabel, subjectShort, subjectsForTrack, trackCfg } from '../track.js'
import { daysLeftText, calendarEmptyText } from '../examdate.js'
import { scoreView } from '../score'

const plan = ref(null)
/** 功能开关（track.js 镜像配置）：新增考试域只改配置，不动本视图 */
const caps = computed(() => {
  const f = trackCfg(getTrack()).features || {}
  return {
    vocab: !!f.vocab,
    calendar: !!f.calendar,
    examCountdown: !!f.exam_countdown,
    goalProbability: !!f.goal_probability,
  }
})
/** 当前域的目标分摘要（用于首页文案，避免各域硬编码）。
 *  科目多时只列前 3 个 + 「等 N 科」，与目标卡保持同一口径。 */
const defaultGoalSummary = computed(() => {
  const subs = trackCfg(getTrack()).subjects || []
  if (!subs.length) return ''
  if (subs.length === 1) return `${subs[0].short} ${subs[0].goal} 分`
  const head = subs.slice(0, 3).map((s) => `${s.short} ${s.goal}`).join(' · ')
  return subs.length > 3 ? `${head} 等 ${subs.length} 科` : head
})
/** 首页主标题：考研域显示倒计时，其余域显示考试体系名（各域在 track.js 里声明 hero） */
const heroTitle = computed(() => trackCfg(getTrack()).hero || (trackCfg(getTrack()).name + '备考'))
const history = ref([])
const trends = ref(null)
const calendar = ref(null)
const dataTab = ref('mods')
const isMobile = useMediaQuery('(max-width: 768px)')
const hasTrends = computed(() => Object.values(trends.value?.subjects || {}).some(s => s.count > 0))
const showTab = (name) => !isMobile.value || dataTab.value === name
const error = ref('')

const wrongActive = ref(null) // 待巩固错题总数（两科合计）
const resumeInfo = ref(null) // 练习断点（未做完的会话）
/** 备考目标（目标分 + 分析结论）——首页给一个入口和一句结论 */
const goals = ref([])
const goalAnalysis = ref(null)

async function loadAll() {
  const tk = getTrack()
  try {
    // 看板按当前考试类别出数（薄弱/模考建议/趋势都随 track）
    const tq = 'track=' + tk
    plan.value = await api('/api/plan/today?' + tq)
    // 模考记录按当前体系取（后端按 track 过滤，避免高项域看到考研的卷）
    history.value = await api('/api/exams/history?track=' + tk)
    trends.value = await api('/api/plan/trends?' + tq)
    if (hasTrends.value) dataTab.value = 'trend'
    calendar.value = await api('/api/plan/calendar?' + tq)
  } catch (e) {
    error.value = e.message
  }
  // 备考目标（失败静默：没目标也能正常用）
  try {
    const g = await api('/api/goals?track=' + tk)
    goals.value = g.goals || []
    const withAnalysis = goals.value.find((x) => x.analysis)
    if (withAnalysis) goalAnalysis.value = withAnalysis.analysis
  } catch { /* 静默 */ }
  // 错题重刷数量（非到期口径，而是待巩固全量）与练习断点，失败均静默
  try {
    const codes = subjectsForTrack(await api('/api/subjects'), tk).map((x) => x.code)
    const stats = await Promise.all(codes.map((c) => api(`/api/wrongbook/stats?subject=${c}`)))
    wrongActive.value = stats.reduce(
      (n, d) => n + Object.values(d || {}).reduce((m, x) => m + (x.active || 0), 0), 0
    )
  } catch { /* 静默 */ }
  // 练习断点按域隔离（memory.js）：当前域没有断点就没有「继续练习」入口
  resumeInfo.value = null
  const saved = recall('pf_session', null)
  if (saved && saved.questions?.length && (saved.idx || 0) < saved.questions.length
      && Date.now() - (saved.savedAt || 0) < 7 * 24 * 3600 * 1000) {
    resumeInfo.value = saved
  }
}

onMounted(loadAll)
// 切换考试体系 → 首页整体重算（看板/目标/错题数/断点都跟着换）
watchTrack(() => loadAll())

const dueTotal = computed(() =>
  plan.value ? Object.values(plan.value.due).reduce((sum, n) => sum + n, 0) : 0
)
const weakTop = computed(() => plan.value?.weak_modules?.[0] || null)
const wordPercent = computed(() =>
  plan.value ? Math.round((plan.value.words.learned_total / plan.value.words.total) * 100) : 0
)
const maxAcc = computed(() =>
  Math.max(100, ...(plan.value?.recent_accuracy || []).map((x) => x.accuracy))
)
/** 近 7 天正确率固定画 7 格（今天在最右）：后端只回「有作答的日子」，不补齐的话
 *  新用户只有 1 天数据时，那一根柱子会被 flex 拉成整行宽，看着像一条满格进度条。 */
const weekBars = computed(() => {
  const byDate = new Map((plan.value?.recent_accuracy || []).map((d) => [d.date, d]))
  const out = []
  for (let i = 6; i >= 0; i--) {
    const dt = new Date()
    dt.setDate(dt.getDate() - i)
    const key = `${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`
    out.push(byDate.get(key) || { date: key, accuracy: null, attempts: 0 })
  }
  return out
})
const sortedModules = computed(() =>
  [...(plan.value?.modules_accuracy || [])].sort((a, b) => (a.accuracy ?? 0) - (b.accuracy ?? 0))
)
/** 目标摘要：多科 → 「管综 150 · 英二 60」；单科 → 「管综 150 分」。
 *  科目很多时（会计 5 科）只列前 3 个 + 「等 N 科」，避免卡片标题被撑爆。 */
const goalText = computed(() => {
  if (!goals.value.length) return ''
  const list = goals.value
  const head = list.slice(0, 3).map((g) => `${g.subject_short} ${g.target_score}`).join(' · ')
  return list.length > 3 ? `${head} 等 ${list.length} 科` : head
})
/** 是否所有科目都自定义过目标（没自定义过 → 引导去设定） */
const goalCustomized = computed(() => goals.value.length > 0 && goals.value.every((g) => g.customized))
const goalVerdict = computed(() => goalAnalysis.value?.verdict || '')
const goalAnalysisSummary = computed(() => goalAnalysis.value?.summary || '')
/** 目标卡主文案：有分析结论 → 结论；已自定义 → 已设目标；用域默认值 → 「默认 N 分」
 *  （以前直接写「未设置」，但平台其实拿域默认目标分在算趋势/过线概率，
 *    首页 hero 也写着「目标 高项 45 分」——两处自相矛盾，用户会以为没目标） */
const goalMain = computed(() => {
  if (goalVerdict.value) return goalVerdict.value
  if (goalCustomized.value) return '已设目标'
  const g = goals.value[0]
  return g ? `默认 ${g.target_score} 分` : '未设置'
})
/** 目标卡副文案：有分析摘要 → 摘要；已设定 → 引导看分析；用默认值 → 引导改成自己的目标 */
const goalSub = computed(() => {
  if (goalAnalysisSummary.value) return goalAnalysisSummary.value
  if (goalCustomized.value) return '目标已设定，点开看可达性分析'
  return '点开改成你的目标分与目标院校'
})
/** 最近模考的卷名：直接显示真卷名（原来只显示「试卷 #ID」，用户认不出是哪套） */
const histTitle = (h) => h.paper_name || `试卷 #${h.paper_id}`
/** 最近模考的成绩：口径与模考记录页一致（纯主观卷不再显示 0/0） */
const histScore = (h) => {
  const v = scoreView(h)
  if (v.value == null || !v.total) return '未评分'
  const one = (x) => (Math.round(x * 10) / 10)
  return `${one(v.value)}/${one(v.total)}`
}
</script>

<template>
  <div class="page">
    <!-- 任务头 -->
    <div class="m-hero">
      <div v-if="caps.examCountdown && plan?.days_left > 0" class="mh-num">{{ plan.days_left }}<small>天</small></div>
      <div v-else-if="caps.examCountdown && plan?.days_left === 0" class="mh-num" style="font-size:30px; letter-spacing:2px">今天考试</div>
      <div v-else class="mh-num" style="font-size:30px; letter-spacing:2px">{{ trackCfg(getTrack()).short }}</div>
      <div class="mh-text">
        <b>{{ heroTitle }}</b>
        <span class="mh-sub">{{ defaultGoalSummary }}</span>
      </div>
    </div>

    <div class="kb-head">
      <h1>今日任务</h1>
      <span class="sub">{{ plan?.today || '' }} · 目标 {{ defaultGoalSummary }}</span>
    </div>

    <div v-if="error" class="muted" style="padding:20px 0">{{ error }}</div>

    <!-- 未设目标：引导去定目标分与目标院校（各考试域通用） -->
    <div v-if="goals.length && !goalCustomized" class="goal-tip" @click="$router.push('/goal')">
      <AppIcon name="target" :size="18" />
      <span>现在用的是系统默认目标分 · 设成你自己的目标分与目标院校，平台才能算出可达性</span>
      <span class="go">去设定 ›</span>
    </div>

    <div class="task-grid">
      <div class="task panel" @click="$router.push('/review')">
        <div class="th">
          <div class="ic"><AppIcon name="review" /></div>
          <div><b>复习到期</b><span>{{ caps.vocab ? '先错题后单词' : '错题重排复习' }}</span></div>
        </div>
        <div class="tv hot">{{ dueTotal }}</div>
        <div class="tl">
          <span v-if="plan">{{ caps.vocab ? '错题 ' + plan.due.wrong_question + ' · 单词 ' + plan.due.word : '错题 ' + plan.due.wrong_question }}</span>
          <span v-else>&nbsp;</span>
          <span class="go">开始复习 ›</span>
        </div>
      </div>

      <div class="task panel" @click="$router.push('/wrongbook')">
        <div class="th">
          <div class="ic warn"><AppIcon name="wrong" /></div>
          <div><b>错题重刷</b><span>只看待巩固</span></div>
        </div>
        <div class="tv" style="color:var(--warn)">{{ wrongActive ?? '—' }}</div>
        <div class="tl">
          <span>刷对自动推迟重现</span>
          <span class="go">去刷题 ›</span>
        </div>
      </div>

      <div v-if="resumeInfo" class="task panel" @click="$router.push('/practice')">
        <div class="th">
          <div class="ic"><AppIcon name="practice" /></div>
          <div><b>继续练习</b><span>{{ resumeInfo.label }}</span></div>
        </div>
        <div class="tv" style="font-size:17px">第 {{ resumeInfo.idx + 1 }}<small>/{{ resumeInfo.questions.length }} 题</small></div>
        <div class="tl">
          <span>已答 {{ resumeInfo.stats?.done || 0 }} 题</span>
          <span class="go">接着练 ›</span>
        </div>
      </div>

      <div v-if="caps.vocab" class="task panel" @click="$router.push('/vocab')">
        <div class="th">
          <div class="ic"><AppIcon name="vocab" /></div>
          <div><b>背新单词</b><span>词频排序 · 每日 {{ plan?.words?.daily_target ?? 50 }}</span></div>
        </div>
        <div class="tv">{{ plan?.words?.remaining_today ?? '—' }}<small>个待背</small></div>
        <div class="tl">
          <span>今天背完就收工 · 词频序优先</span>
          <span class="go">去背词 ›</span>
        </div>
        <div class="track"><i :style="{ width: wordPercent + '%' }"></i></div>
      </div>

      <div v-if="weakTop" class="task panel" @click="$router.push(`/practice?subject=${weakTop.subject_code}&module=${weakTop.module_code}`)">
        <div class="th">
          <div class="ic warn"><AppIcon name="target" /></div>
          <div><b>专项强化</b><span>最弱模块优先</span></div>
        </div>
        <div class="tv" style="color:var(--warn)">{{ weakTop.accuracy }}%</div>
        <div class="tl">
          <span>{{ weakTop.module_name }} · 近 {{ weakTop.attempts }} 次作答</span>
          <span class="go">去练 ›</span>
        </div>
      </div>

      <div v-if="plan?.mock_suggestion" class="task panel" @click="$router.push(`/papers/${plan.mock_suggestion.subject_code}`)">
        <div class="th">
          <div class="ic ok"><AppIcon name="exam" /></div>
          <div><b>整卷模考</b><span>限时找手感</span></div>
        </div>
        <div class="tv" style="font-size:17px">{{ plan.mock_suggestion.year }} 年<small>{{ subjectLabel(plan.mock_suggestion.subject_code) }}</small></div>
        <div class="tl">
          <span>{{ plan.exams_today }} 场今日已考</span>
          <span class="go">查看 ›</span>
        </div>
      </div>

      <!-- 备考目标：设目标分 + 目标院校，按错题给提分建议 -->
      <div class="task panel goal-task" @click="$router.push('/goal')">
        <div class="th">
          <div class="ic goal"><AppIcon name="target" /></div>
          <div><b>备考目标</b><span>{{ goalText || '设目标分与目标院校' }}</span></div>
        </div>
        <div class="tv" style="font-size:15px; line-height:1.4" :class="{ bad: goalVerdict.includes('不可达') }">
          {{ goalMain }}
        </div>
        <div class="tl">
          <span class="goal-sum">{{ goalSub }}</span>
          <span class="go">{{ goalCustomized ? '看分析 ›' : '去设定 ›' }}</span>
        </div>
      </div>
    </div>

    <!-- 冲刺日历 -->
    <div v-if="caps.calendar && calendar && calendar.days" class="cal panel" style="margin-bottom:12px">
      <div class="panel-h"><b>冲刺日历</b>
        <span class="cal-hint muted">{{ daysLeftText(calendar.days_left) }}</span>
      </div>
      <div v-if="calendar.days.length" class="cal-grid">
        <div v-for="d in calendar.days.slice(0, 14)" :key="d.date" class="cal-day"
          :class="{ today: d.is_today, past: d.is_past, exam: d.is_exam_day, studied: d.studied }"
          :title="d.date + ' · ' + d.phase + (d.studied ? ' · 已学习' : '')">
          <span class="cd-num">{{ d.days_to_exam > 0 ? d.days_to_exam : '考' }}</span>
          <span class="cd-dot" :class="{ on: d.studied, exam: d.is_exam_day }"></span>
        </div>
      </div>
      <!-- 考试日已过 / 未设置日期：后端回空列表，给一句说明而不是留一片空白 -->
      <div v-else class="cal-empty muted">{{ calendarEmptyText(calendar.days_left) }}</div>
      <div v-if="calendar.days.length" class="cal-legend muted">天数 · ●已学 · ◆考试日</div>
    </div>

    <!-- 数据区 Tab（置于面板上方，移动端显示） -->
    <div class="data-tabs">
      <n-button size="small" :type="dataTab === 'trend' ? 'primary' : 'default'" v-if="hasTrends && caps.goalProbability" @click="dataTab = 'trend'">过线预测</n-button>
      <n-button size="small" :type="dataTab === 'trend' ? 'primary' : 'default'" v-else-if="hasTrends" @click="dataTab = 'trend'">成绩趋势</n-button>
      <n-button size="small" :type="dataTab === 'mods' ? 'primary' : 'default'" @click="dataTab = 'mods'">模块正确率</n-button>
      <n-button size="small" :type="dataTab === 'week' ? 'primary' : 'default'" @click="dataTab = 'week'">近况</n-button>
    </div>

    <!-- 模考趋势与过线预测 -->
    <div v-if="trends && Object.values(trends.subjects || {}).some((x) => x.count)" style="margin-bottom: 12px" v-show="showTab('trend')">
      <div class="panel">
        <div class="panel-h"><b>模考成绩趋势</b></div>
        <details class="trend-method">
          <summary>估分与预测口径</summary>
          <p>估分为客观得分与已批改主观得分之和，未批改部分不代表零分。趋势预测只供复盘参考，非经校准的考试通过概率。</p>
        </details>
        <div class="trend-grid">
          <div v-for="(sub, code) in trends.subjects" :key="code" class="tr-col" v-show="sub.count">
            <div class="tr-head">
              <b>{{ subjectShort(code, code) }}</b>
              <span class="muted" style="font-size:12px">{{ sub.count }} 场<template v-if="caps.goalProbability"> · 目标 {{ sub.goal }}</template></span>
            </div>
            <div v-if="sub.forecast" class="tr-nums">
              <div class="tr-cell">
                <span class="tr-v">{{ sub.forecast.predicted }}</span>
                <span class="tr-l">预测分</span>
              </div>
              <div class="tr-cell">
                <span class="tr-v" :style="{ color: sub.forecast.probability >= 60 ? 'var(--ok)' : sub.forecast.probability >= 30 ? 'var(--warn)' : 'var(--bad)' }">{{ sub.forecast.probability }}%</span>
                <span class="tr-l">过线概率</span>
              </div>
              <div class="tr-cell">
                <span class="tr-v" :style="{ color: sub.forecast.gap >= 0 ? 'var(--ok)' : 'var(--bad)' }">{{ sub.forecast.gap >= 0 ? '+' : '' }}{{ sub.forecast.gap }}</span>
                <span class="tr-l">距目标</span>
              </div>
            </div>
            <div class="tr-bars">
              <div v-for="(e, i) in sub.exams" :key="e.exam_id" class="tr-bar-col" :title="`${e.year} 年 ${e.date}：估 ${e.estimate}（客观 ${e.objective}）`">
                <div class="tr-bar-wrap">
                  <div class="tr-bar" :style="{ height: Math.max(3, e.estimate / sub.full * 100) + '%' }"></div>
                </div>
                <span class="tr-bar-v">{{ e.estimate }}</span>
                <span class="tr-bar-d">{{ e.date }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 数据区（移动端 Tab 切换，Tab 条已上移至趋势面板前） -->
    <div class="data-grid" v-if="plan">
      <div class="panel" v-show="showTab('mods')">
        <div class="panel-h"><b>各模块正确率</b></div>
        <table class="mods">
          <tr v-for="m in sortedModules" :key="m.module_code + m.subject_code">
            <td class="nm">{{ subjectLabel(m.subject_code) }} · {{ m.module_name }}</td>
            <td class="pc" :style="{ color: (m.accuracy ?? 200) < 60 ? 'var(--bad)' : (m.accuracy ?? 200) < 75 ? 'var(--warn)' : 'var(--t1)' }">
              {{ m.accuracy ?? '—' }}%
            </td>
            <td class="bar-cell">
              <div class="stat-bar">
                <i :style="{ width: (m.accuracy || 0) + '%', background: (m.accuracy ?? 0) < 60 ? 'var(--bad)' : (m.accuracy ?? 0) < 75 ? 'var(--warn)' : 'var(--blue)' }"></i>
              </div>
            </td>
            <td class="cnt">{{ m.attempts }} 题</td>
          </tr>
          <tr v-if="!sortedModules.length"><td class="cnt" colspan="4">还没有作答数据，先去练两手</td></tr>
        </table>
      </div>

      <div v-show="showTab('week')">
        <div class="panel">
          <div class="panel-h"><b>近 7 天正确率</b></div>
          <div class="week" :class="{ bare: !plan.recent_accuracy.length }">
            <div v-for="d in weekBars" :key="d.date" class="wc">
              <span class="wv">{{ d.accuracy == null ? '' : d.accuracy + '%' }}</span>
              <div class="wbar-wrap"><div v-if="d.accuracy != null" class="wbar" :class="{ lo: d.accuracy < 60 }"
                :style="{ height: (d.accuracy / maxAcc) * 100 + '%' }"></div></div>
              <span class="wd">{{ d.date }}</span>
            </div>
            <div v-if="!plan.recent_accuracy.length" class="cnt week-empty">近 7 天还没有作答，练几题就能看到走势</div>
          </div>
        </div>
        <div class="panel">
          <div class="panel-h"><b>最近模考</b></div>
          <div v-for="h in history.slice(0, 3)" :key="h.id" class="hist" @click="$router.push(`/report/${h.id}`)">
            <span class="hy" :title="h.paper_name || ''">{{ histTitle(h) }}</span>
            <span class="hs">{{ (h.submitted_at || '').replace('T', ' ').slice(5, 16) }}</span>
            <n-tag :type="h.overtime ? 'error' : 'success'" size="small">
              {{ histScore(h) }}{{ h.overtime ? ' 超时' : '' }}
            </n-tag>
            <span class="go">报告 ›</span>
          </div>
          <div v-if="!history.length" class="cnt" style="padding:14px 18px">还没有模考记录</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.kb-head { display: flex; align-items: baseline; gap: 12px; margin: 6px 0 14px; }
.kb-head h1 { font-size: 20px; font-weight: 700; margin: 0; }
.kb-head .sub { color: var(--t3); font-size: 13px; }

/* 任务卡：flex 换行，而不是固定列数的栅格。
   卡片数随考试域与作答情况在 5~7 张之间浮动（背单词 / 继续练习 / 专项强化 /
   整卷模考 都可能不出现）。固定 4 列时 5 张会把末行留出 3 个空槽，栅格 auto-fill
   也会在末行留一个空格子——看上去像少了一张卡。flex 每行都能填满：
   末行 2 张时各占一半，末行 1 张时独占整行。 */
.task-grid { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
.task { flex: 1 1 300px; min-width: 0; }
.task { padding: 16px; cursor: pointer; transition: border-color .15s; }
.task:hover { border-color: var(--blue); }
.th { display: flex; gap: 11px; align-items: center; margin-bottom: 12px; }
.th b { font-size: 14.5px; display: block; }
.th span { display: block; color: var(--t3); font-size: 11.5px; margin-top: 1px; }
.ic { width: 38px; height: 38px; border-radius: 9px; background: var(--blue-bg); color: var(--blue); display: flex; align-items: center; justify-content: center; flex: none; }
.ic svg { width: 19px; height: 19px; }
.ic.warn { background: var(--warn-bg); color: var(--warn); }
.ic.ok { background: var(--ok-bg); color: var(--ok); }
.ic.goal { background: var(--blue-bg); color: var(--blue); }
.tv { font-size: 26px; font-weight: 800; font-variant-numeric: tabular-nums; line-height: 1.1; }
.tv.hot { color: var(--warn); }
.tv small { font-size: 12px; color: var(--t3); font-weight: 500; margin-left: 4px; }
.tl { display: flex; justify-content: space-between; align-items: center; margin-top: 8px; font-size: 12px; color: var(--t3); }
.go { color: var(--blue); }
/* 目标卡：结论 + 一句摘要（摘要长时截断，别把卡片撑高） */
.goal-task .tv.bad { color: var(--bad); }
.goal-sum { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.track { height: 6px; border-radius: 3px; background: var(--line-soft); overflow: hidden; margin-top: 10px; }
.track i { display: block; height: 100%; background: var(--blue); border-radius: 3px; }

.data-grid { display: grid; grid-template-columns: 1.55fr 1fr; gap: 12px; }
.data-grid > * { min-width: 0; }
.data-grid > div:last-child { display: grid; gap: 12px; align-content: start; }
.trend-method { padding: 10px 16px; color: var(--t2); font-size: 13px; }
.trend-method summary { cursor: pointer; }
.trend-method p { margin-bottom: 0; line-height: 1.65; }
.mods { width: 100%; border-collapse: collapse; font-size: 13.5px; }
.mods td { padding: 11px 18px; border-bottom: 1px solid var(--line-soft); }
.mods tr:last-child td { border-bottom: none; }
.mods tr:hover td { background: var(--card-hover); }
.nm { font-weight: 600; }
.pc { font-weight: 800; font-size: 15px; width: 56px; font-variant-numeric: tabular-nums; }
.bar-cell { width: 160px; }
.cnt { color: var(--t3); font-size: 12.5px; }

/* 140px：扣掉上下内边距和两行标签，柱子本身还有 ~70px，100% 与 30% 一眼能分出来 */
.week { position: relative; display: flex; gap: 10px; align-items: flex-end; height: 140px; padding: 14px 16px; }
.wc { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 6px; justify-content: flex-end; height: 100%; }
/* 每格底部一道细基线：没作答的日子也看得出是「空着的格」而不是没有这一天 */
.wbar-wrap { flex: 1; width: 64%; display: flex; align-items: flex-end;
  background: linear-gradient(to top, var(--line-soft) 0 2px, transparent 2px); }
.wbar { width: 100%; min-height: 3px; border-radius: 4px 4px 0 0; background: linear-gradient(180deg, #4D9AFF, var(--blue)); }
.wbar.lo { background: linear-gradient(180deg, #FFB87E, var(--warn)); }
.wv { font-size: 11.5px; color: var(--t2); font-variant-numeric: tabular-nums; }
.wd { font-size: 10.5px; color: var(--t3); }
/* 一笔作答都没有：坐标轴淡出，中间给一句引导 */
.week.bare .wc { opacity: .45; }
.week-empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; text-align: center;
  padding: 0 24px; font-size: 13px; }

.hist { display: flex; align-items: center; gap: 10px; padding: 11px 18px; border-bottom: 1px solid var(--line-soft); cursor: pointer; font-size: 13px; }
.hist:last-child { border-bottom: none; }
.hist:hover { background: var(--card-hover); }
.hy { font-weight: 600; }
.hs { color: var(--t3); font-size: 12px; }
.go { margin-left: auto; color: var(--blue); font-size: 12.5px; }

.mh-sub { font-size: 11px; opacity: .82; margin-top: 2px; }
.tr-hint { font-size: 10px; margin-left: 6px; white-space: nowrap; }
.cal-hint { font-size: 10px; margin-left: 6px; white-space: nowrap; }
/* 冲刺日历 */
.mh-streak { font-size: 13px; color: #fff; background: rgba(255,255,255,.2); border-radius: 99px; padding: 2px 10px; margin-left: 8px; vertical-align: 2px; }
.cal { border-radius: var(--r-card); }
.cal-grid { display: flex; gap: 4px; padding: 10px 12px; overflow-x: auto; scrollbar-width: none; }
.cal-grid::-webkit-scrollbar { display: none; }
.cal-day {
  flex: none; width: 38px; height: 44px; border-radius: 8px; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 3px; border: 1px solid var(--line);
}
.cal-day.today { outline: 2px solid var(--blue); outline-offset: 1px; }
.cal-day.past { opacity: .45; }
.cal-day.exam { background: var(--bad); border-color: var(--bad); }
.cal-day.studied { background: var(--blue-bg); border-color: var(--blue-line); }
.cd-num { font-size: 13px; font-weight: 700; font-variant-numeric: tabular-nums; }
.cd-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--line); }
.cd-dot.on { background: var(--blue); }
.cd-dot.exam { background: #fff; }
.cal-legend { display: flex; gap: 12px; font-size: 10.5px; padding: 0 12px 8px; }
.cal-empty { padding: 12px; font-size: 12.5px; line-height: 1.6; }
.exam-mark { color: var(--bad); }

/* 移动端 hero：仅手机显示 */
.m-hero { display: none; }

.trend-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0; }
.tr-col { padding: 14px 18px; }
.tr-col + .tr-col { border-left: 1px solid var(--line-soft); }
.tr-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }
.tr-nums { display: flex; gap: 22px; margin-bottom: 12px; }
.tr-cell { text-align: center; }
.tr-v { display: block; font-size: 24px; font-weight: 800; font-variant-numeric: tabular-nums; }
.tr-l { font-size: 11.5px; color: var(--t3); }
.tr-bars { display: flex; gap: 8px; align-items: flex-end; height: 64px; }
.tr-bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; }
.tr-bar-wrap { flex: 1; width: 62%; display: flex; align-items: flex-end; }
.tr-bar { width: 100%; border-radius: 3px 3px 0 0; background: linear-gradient(180deg, var(--blue-soft), var(--blue)); min-height: 3px; }
.tr-bar-v { font-size: 10.5px; color: var(--t2); font-variant-numeric: tabular-nums; }
.tr-bar-d { font-size: 9px; color: var(--t3); white-space: nowrap; }

.data-tabs { display: none; }

@media (max-width: 768px) {
  .data-tabs { display: flex; gap: 8px; margin: 2px 0 10px; }
  .tr-col { padding: 12px 14px; }
  .tr-nums { gap: 0; justify-content: space-around; }
  .tr-v { font-size: 17px; }
  .tr-l { font-size: 12px; }
  .tr-cell { min-width: 0; }
  .tr-v { white-space: nowrap; }
  .tr-bar-v, .tr-bar-d, .wd, .wv, .cal-legend { font-size: 12px; }
  /* 7 格柱状图在 390px 下每格只有 ~40px：收窄间距，日期「12-29」才不挤 */
  .week { gap: 6px; padding: 12px 10px; }
  .tr-bars { overflow-x: auto; }
  .tr-bar-col { min-width: 44px; }
  .trend-grid { grid-template-columns: minmax(0, 1fr); }
  .tr-col + .tr-col { border-left: none; border-top: 1px solid var(--line-soft); }
  .m-hero {
    display: flex; align-items: center; gap: 16px;
    background: linear-gradient(120deg, var(--blue) 0%, var(--blue-deep) 100%);
    border-radius: var(--r-card); color: #fff;
    padding: 18px 20px; margin: 10px 0 14px;
  }
  .mh-num { font-size: 40px; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
  .mh-text { min-width: 0; }
  .mh-num { flex-shrink: 0; }
  .mh-num small { font-size: 15px; font-weight: 600; margin-left: 2px; opacity: .85; }
  .mh-text b { display: block; font-size: 16px; }
  .mh-text span { display: block; font-size: 12px; opacity: .9; margin-top: 4px; }
  .kb-head { display: none; }

  /* 任务卡 2 列紧凑排版 */
  .task-grid { gap: 8px; }
  .task { flex: 1 1 calc(50% - 4px); }
  .task { padding: 12px; }
  .th { margin-bottom: 8px; gap: 8px; }
  .th .ic { width: 30px; height: 30px; border-radius: 8px; }
  .th .ic svg { width: 15px; height: 15px; }
  .th b { font-size: 13px; }
  .th span { display: none; }
  .tv { font-size: 20px; }
  .tv small { font-size: 12px; }
  .tl { font-size: 12px; min-height: 20px; flex-wrap: wrap; }
  .tl .go { display: none; }
  .track { margin-top: 6px; }

  .data-grid { grid-template-columns: 1fr; }
  .bar-cell { width: auto; }
  .mods .cnt { display: none; }
}
</style>
