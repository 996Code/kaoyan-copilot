<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NCard, NEmpty, NSpin, NTag, useDialog } from 'naive-ui'
import { api } from '../api'
import { renderRich } from '../markdown'
import QuestionItem from '../components/QuestionItem.vue'
import GroupMaterial from '../components/GroupMaterial.vue'
import AiPanel from '../components/AiPanel.vue'
import { isMatFlowGroup, isChoiceReadingGroup } from '../matflow'
import { isObjective, isSubjective } from '../qtype'
import { paperShortTitle } from '../track.js'
import { scoreView, roundScore, sumScores } from '../score'

const props = defineProps({ examId: { type: String, required: true } })
const router = useRouter()
const dialog = useDialog()

const loading = ref(true)
const exam = ref(null)
const paper = ref(null)
const results = ref({})
const answers = ref({})
const filter = ref('wrong') // wrong | unanswered | subjective | all
// 解析默认展开于桌面、折叠于移动端（移动端报告页太长）
const isDesktop = typeof window !== 'undefined' && window.innerWidth > 768
const openAnalysis = ref({})
function analysisOpen(id) {
  const v = openAnalysis.value[id]
  return v === undefined ? isDesktop : v
}
const gradeResults = reactive({}) // qid -> {loading, data, error}

/* ---------- 收藏题：报告页也可顺手标记重点 ---------- */
const favSet = ref(new Set())
async function loadFavorites() {
  try { favSet.value = new Set(await api('/api/favorites')) } catch { /* 静默 */ }
}
async function toggleFav() {
  const q = currentItem.value?.q
  if (!q) return
  try {
    const r = await api(`/api/favorites/${q.id}`, { method: 'POST' })
    const next = new Set(favSet.value)
    if (r.favorited) next.add(q.id); else next.delete(q.id)
    favSet.value = next
  } catch { /* 静默：增强功能不打断复习流 */ }
}
const idx = ref(0)
const showNav = ref(false)
const currentItem = computed(() => filtered.value[idx.value] || null)

watch(filter, () => {
  idx.value = 0
  showNav.value = false
})

function goto(i) {
  if (i < 0 || i >= filtered.value.length) return
  idx.value = i
  showNav.value = false
  window.scrollTo({ top: 0 })
  // 阅读双区：换题后题目区回顶，材料区位置不动
  nextTick(() => document.querySelector('.reading-flow .rf-q')?.scrollTo({ top: 0 }))
}

async function doGrade(q) {
  if (gradeResults[q.id]?.loading) return
  gradeResults[q.id] = { loading: true }
  try {
    const res = await api('/api/ai/grade', {
      method: 'POST',
      body: { exam_id: Number(props.examId), question_id: q.id },
    })
    gradeResults[q.id] = { loading: false, data: res.result, cached: res.cached }
  } catch (e) {
    gradeResults[q.id] = { loading: false, error: e.message }
  }
}

/* ---------- 主观题自动批改：轮询 + 完成后刷新 ---------- */
const grading = computed(() => exam.value?.grading_status || 'none')
const gradingDone = computed(() => ['done', 'partial'].includes(grading.value))
const gradingBusy = computed(() => ['pending', 'grading'].includes(grading.value))
let gradeTimer = null

function startGradePoll() {
  if (gradeTimer) return
  gradeTimer = setInterval(async () => {
    try {
      const d = await api(`/api/exams/${Number(props.examId)}/grading`)
      if (d.grading_status === 'pending' || d.grading_status === 'grading') {
        exam.value.grading_status = d.grading_status // 轻量更新状态
        gradeProgress.value = { graded: d.graded_count ?? 0, total: d.subjective_count ?? 0 }
        return
      }
      stopGradePoll()
      await reload()
    } catch { /* 网络抖动：下个周期继续 */ }
  }, 4000)
}
function stopGradePoll() {
  if (gradeTimer) { clearInterval(gradeTimer); gradeTimer = null }
}

/* 批改进度：「已批 N / M 题」——整卷主观题常有十几道，只转圈用户不知道还剩几题 */
const gradeProgress = ref({ graded: 0, total: 0 })

/* 一键批改本卷全部主观题：逐题点太慢（会计一卷 20+ 题），
   这里后台整卷重跑，已批的走缓存秒回。 */
const regrading = ref(false)
async function regradeAll() {
  if (regrading.value || gradingBusy.value) return
  regrading.value = true
  try {
    await api(`/api/exams/${Number(props.examId)}/regrade`, { method: 'POST' })
    exam.value.grading_status = 'pending'
    gradeProgress.value = { graded: 0, total: 0 }
    startGradePoll()
  } catch (e) {
    dialog.error({ title: '批改启动失败', content: String(e.message || e) })
  } finally {
    regrading.value = false
  }
}

async function reload() {
  try {
    const data = await api(`/api/exams/${Number(props.examId)}`)
    exam.value = data.exam
    results.value = data.results || {}
    answers.value = data.answers || {}
    maybeAutoGrade()
  } catch { /* 刷新失败保留现状 */ }
}

// 自动批改已完成：当前题为主观题且没拉过结果 → 静默拉缓存（秒回）
function maybeAutoGrade() {
  if (!gradingDone.value || !currentItem.value) return
  const q = currentItem.value.q
  if (isSubjective(q.qtype) && !gradeResults[q.id]) doGrade(q)
}

/** 成绩口径（与首页/模考记录共用 src/score.js）：
 *  纯主观卷（高项案例 75）不该显示「客观题得分 0 / 0」→ 直接显示主观分与卷面满分。 */
const score = computed(() => scoreView(exam.value || {}))

/** 本卷是否有主观题（决定要不要显示「整卷批改」条） */
const hasSubjective = computed(() => (exam.value?.subjective_total ?? 0) > 0)

async function boot() {
  try {
    const data = await api(`/api/exams/${Number(props.examId)}`)
    if (data.exam.status !== 'submitted') {
      router.replace(`/exam/${data.exam.paper_id}`)
      return
    }
    exam.value = data.exam
    paper.value = data.paper
    results.value = data.results || {}
    answers.value = data.answers || {}
    idx.value = 0
    showNav.value = false
    filter.value = defaultFilter()
    if (['pending', 'grading'].includes(data.exam.grading_status)) startGradePoll()
    else maybeAutoGrade()
  } catch (e) {
    if (e.status === 401) return
    // 404 = 这条模考记录已被删除（试卷内容更新时整卷清记录，成绩无法复现）。
    // 这时给个能走的出口，而不是只弹一个「加载失败」——否则用户卡在白页。
    if (e.status === 404) {
      dialog.warning({
        title: '成绩记录已失效',
        content: '这份试卷的内容已更新过，旧的作答记录被清理了（成绩无法复现）。可重新考一次。',
        positiveText: '去试卷列表',
        negativeText: '留在本页',
        onPositiveClick: () => router.replace('/papers'),
      })
      return
    }
    dialog.error({ title: '加载失败', content: String(e.message || e) })
  } finally {
    loading.value = false
  }
}

onMounted(boot)
onMounted(loadFavorites)

// 路由参数变化（同组件复用，如从 /report/13 切到 /report/7）：停掉旧的批改轮询、
// 清空状态后重新载入，否则会继续显示上一份报告（onMounted 只跑一次）。
watch(() => props.examId, async (val, old) => {
  if (old === undefined || val === old) return
  stopGradePoll()
  loading.value = true
  exam.value = null
  paper.value = null
  results.value = {}
  answers.value = {}
  idx.value = 0
  showNav.value = false
  await boot()
})

onBeforeUnmount(stopGradePoll)

const items = computed(() => {
  if (!paper.value) return []
  const list = []
  paper.value.sections.forEach((sec, si) => {
    sec.blocks.forEach((b) => {
      if (b.kind === 'group') {
        b.group.questions.forEach((q) => list.push({ q, group: b.group, sectionIndex: si }))
      } else {
        list.push({ q: b.question, group: null, sectionIndex: si })
      }
    })
  })
  return list
})

const sections = computed(() => paper.value?.sections || [])

const sectionStats = computed(() =>
  sections.value.map((sec, si) => {
    const secItems = items.value.filter((it) => it.sectionIndex === si)
    const objEarned = [], objTotals = [], subEarned = [], subTotals = []
    let wrong = 0, subjective = 0
    secItems.forEach(({ q }) => {
      const r = results.value[String(q.id)]
      if (isObjective(q.qtype)) {
        objTotals.push(q.score || 0)
        if (r?.is_correct) objEarned.push(r.score_earned || 0)
        else if (r && r.is_correct === false) wrong += 1
      } else {
        subjective += 1
        subTotals.push(q.score || 0)
        if (r?.score_earned != null) subEarned.push(r.score_earned)
      }
    })
    return {
      id: sec.id ?? si,
      name: sec.name,
      earned: sumScores(objEarned),
      total: sumScores(objTotals),
      wrong,
      subjective,
      subEarned: sumScores(subEarned),
      subTotal: sumScores(subTotals),
    }
  })
)

const duration = computed(() => {
  if (!exam.value?.submitted_at) return '-'
  // 超时收卷（含挂机跨天被自动交卷）时实际耗时无参考价值，展示卷面规定时长
  if (exam.value.overtime && exam.value.duration_minutes) return `${exam.value.duration_minutes}min（超时）`
  const ms = new Date(exam.value.submitted_at) - new Date(exam.value.started_at)
  const m = Math.round(ms / 60000)
  const h = Math.floor(m / 60)
  return h > 0 ? `${h}h${m % 60}m` : `${m}min`
})

/** 客观题是否「未作答」：多选题的作答是数组，空数组 [] 既不是 null 也不是 ''，
 *  不特判就会把「一个都没选」算成已作答（后端同理 → 空选还会被记成错题）。 */
function isUnanswered(r) {
  if (!r) return true
  const a = r.your_answer
  if (a == null || a === '') return true
  if (Array.isArray(a)) return a.length === 0
  return false
}

const filtered = computed(() => {
  if (filter.value === 'all') return items.value
  return items.value.filter(({ q }) => {
    const r = results.value[String(q.id)]
    if (filter.value === 'wrong') return r && r.is_correct === false
    if (filter.value === 'unanswered') return isObjective(q.qtype) && isUnanswered(r)
    if (filter.value === 'subjective') return isSubjective(q.qtype)
    return true
  })
})

const counts = computed(() => {
  const wrong = items.value.filter(({ q }) => results.value[String(q.id)]?.is_correct === false).length
  const unanswered = items.value.filter(({ q }) => {
    const r = results.value[String(q.id)]
    return isObjective(q.qtype) && isUnanswered(r)
  }).length
  return { wrong, unanswered }
})

/** 默认筛选：纯主观卷（高项案例/论文）默认看「主观题参考」，
 *  否则默认「错题」会落在一张全是主观题的卷上 → 页面空着，用户以为没成绩。 */
function defaultFilter() {
  const hasObjective = items.value.some(({ q }) => isObjective(q.qtype))
  return hasObjective ? 'wrong' : 'subjective'
}

// 切到主观题时自动拉批改结果（须在 filtered/currentItem 等全部声明之后注册，避免 TDZ）
watch(() => currentItem.value?.q?.id, maybeAutoGrade)
</script>

<template>
  <div class="page">
    <div v-if="loading" style="display:flex;justify-content:center;padding-top:100px"><n-spin size="large" /></div>
    <template v-else-if="paper">
      <div class="report-head">
        <div class="report-title-row">
          <h2>
            <span class="rp-full">{{ paper.name }}</span>
            <span class="rp-short">{{ paperShortTitle(paper) }}成绩</span>
          </h2>
          <div class="report-meta">
            <span class="rp-time muted">用时 {{ duration }}</span>
            <n-tag v-if="exam.overtime" type="error" size="small">超时</n-tag>
          </div>
        </div>
        <div class="report-actions">
          <n-button @click="$router.push(`/papers/${paper.subject_code}`)">返回试卷列表</n-button>
          <n-button type="primary" @click="$router.push(`/exam/${paper.id}`)">再考一次</n-button>
        </div>
      </div>

      <!-- 主观题整卷批改：会计一卷 20+ 道主观题，逐题点「AI 批改本题」太慢 -->
      <div v-if="hasSubjective && (grading === 'none' || grading === 'failed' || gradingDone)" class="regrade-bar">
        <span class="muted rb-text">
          {{ grading === 'failed'
            ? 'AI 批改未完成，可重新批改本卷主观题。'
            : gradingDone
              ? '已批改的主观题可直接查看结果；想重来一次可整卷重新批改。'
              : '本卷主观题尚未批改，可一键让 AI 按采分点评分。' }}
        </span>
        <n-button size="small" type="primary" ghost :loading="regrading" :disabled="gradingBusy" @click="regradeAll">
          AI 批改全部主观题
        </n-button>
      </div>
      <div v-else-if="hasSubjective && gradingBusy" class="regrade-bar">
        <n-spin size="small" />
        <span class="muted rb-text">
          批改中{{ gradeProgress.total ? `（已批 ${gradeProgress.graded} / ${gradeProgress.total} 题）` : '…' }}
        </span>
      </div>

      <div class="score-cards">
        <n-card class="score-card main" :bordered="false">
          <div class="sc-label">{{ score.label }}</div>
          <div class="sc-value">
            {{ score.value == null ? '—' : score.value }}
            <small> / {{ score.total ?? '—' }}</small>
          </div>
        </n-card>
        <n-card class="score-card" :bordered="false">
          <div class="sc-label">主观题 AI 评分</div>
          <div v-if="gradingBusy" class="sc-value sc-grading">
            <n-spin size="small" /><small>批改中…</small>
          </div>
          <div v-else-if="gradingDone && exam.subjective_score != null" class="sc-value">
            {{ roundScore(exam.subjective_score) }}<small> / {{ roundScore(exam.subjective_total) }}</small>
          </div>
          <div v-else-if="grading === 'failed'" class="sc-value sc-failed">批改失败</div>
          <div v-else-if="exam.subjective_total > 0" class="sc-value sc-subjective muted2">
            {{ roundScore(exam.subjective_score ?? 0) }}<small> / {{ roundScore(exam.subjective_total) }} · 未批改</small>
          </div>
          <div v-else class="sc-value sc-subjective muted2">本卷无主观题</div>
        </n-card>
        <n-card class="score-card" :bordered="false">
          <div class="sc-label">卷面满分</div>
          <div class="sc-value">{{ paper.total_score }}</div>
        </n-card>
        <n-card class="score-card" :bordered="false">
          <div class="sc-label">错题 / 未答</div>
          <div class="sc-value">{{ counts.wrong }} <small>/ {{ counts.unanswered }}</small></div>
        </n-card>
      </div>

      <n-card :bordered="false" style="border-radius:8px; margin-bottom:16px">
        <div class="sec-table">
          <div class="sec-row sec-head-row">
            <span>分区</span><span>客观得分</span><span>错题</span><span>主观题</span>
          </div>
          <div v-for="s in sectionStats" :key="s.id" class="sec-row">
            <span>{{ s.name }}</span>
            <!-- 纯主观分区没有客观题 → 「客观得分」列显示「—」而不是「0 / 0」 -->
            <span class="bold">{{ s.total ? `${s.earned} / ${s.total}` : '—' }}</span>
            <span :style="s.wrong ? 'color:var(--bad)' : ''">{{ s.wrong }}</span>
            <span class="muted">
              {{ s.subjective ? `${s.subEarned} / ${s.subTotal}` : '—' }}
            </span>
          </div>
        </div>
      </n-card>

      <div class="filter-bar">
        <n-button size="small" :type="filter === 'wrong' ? 'primary' : 'default'" @click="filter = 'wrong'">
          错题 {{ counts.wrong }}
        </n-button>
        <n-button size="small" :type="filter === 'unanswered' ? 'primary' : 'default'" @click="filter = 'unanswered'">
          客观未答 {{ counts.unanswered }}
        </n-button>
        <n-button size="small" :type="filter === 'subjective' ? 'primary' : 'default'" @click="filter = 'subjective'">
          主观题参考
        </n-button>
        <n-button size="small" :type="filter === 'all' ? 'primary' : 'default'" @click="filter = 'all'">全部</n-button>
      </div>

      <n-empty v-if="!filtered.length" class="review-empty"
        :description="filter === 'wrong' ? '本次没有错题' : filter === 'unanswered' ? '客观题均已作答' : filter === 'subjective' ? '本卷没有主观题' : '本卷暂无题目'">
        <template v-if="filter !== 'all' && items.length" #extra>
          <n-button @click="filter = 'all'">查看全部题目</n-button>
        </template>
      </n-empty>

      <!-- 导航条 + 答题卡开关 -->
      <div v-if="filtered.length" class="nav-bar panel" style="margin-bottom:12px">
        <n-button quaternary size="small" :disabled="idx === 0" @click="goto(idx - 1)">‹ 上一题</n-button>
        <span class="nav-pos">{{ idx + 1 }} / {{ filtered.length }}</span>
        <n-button size="small" @click="showNav = !showNav">答题卡</n-button>
        <n-button quaternary size="small" :disabled="idx >= filtered.length - 1" @click="goto(idx + 1)">下一题 ›</n-button>
      </div>

      <!-- 答题卡面板 -->
      <div v-if="showNav && filtered.length" class="nav-grid panel" style="margin-bottom:12px;padding:12px 14px">
        <div class="anscard">
          <button v-for="(it, i) in filtered" :key="it.q.id" type="button" class="cell"
            :class="{ answered: results[String(it.q.id)]?.is_correct === true, current: i === idx }"
            :aria-label="`第 ${it.q.pos ?? it.q.number ?? '未标号'} 题，${sections[it.sectionIndex]?.name}`"
            :aria-current="i === idx ? 'step' : undefined"
            @click="goto(i)">{{ it.q.pos ?? it.q.number ?? '—' }}</button>
        </div>
        <div class="muted nav-legend">深色＝答对 · 橙框＝当前</div>
      </div>

      <div v-if="currentItem" :key="currentItem.q.id" class="review-card">
        <div class="rc-head">
          <n-tag :type="results[String(currentItem.q.id)]?.is_correct === true ? 'success'
            : results[String(currentItem.q.id)]?.is_correct === false ? 'error' : 'info'" size="small">
            {{ results[String(currentItem.q.id)]?.is_correct === true ? '答对'
              : results[String(currentItem.q.id)]?.is_correct === false ? '答错' : isObjective(currentItem.q.qtype) ? '未作答' : '主观题' }}
          </n-tag>
          <n-tag v-if="currentItem.q.kps?.length" size="small" :bordered="false" class="kp-tag">
            {{ currentItem.q.kps.join(' · ') }}
          </n-tag>
          <n-tag v-if="currentItem.q.disputed" type="warning" size="small">该题答案存在版本争议</n-tag>
          <span class="muted" style="font-size:12px">
            第 {{ currentItem.q.pos ?? currentItem.q.number }} 题 · {{ sections[currentItem.sectionIndex]?.name }} · 得分
            {{ results[String(currentItem.q.id)]?.score_earned != null ? roundScore(results[String(currentItem.q.id)].score_earned) : '—' }}/{{ currentItem.q.score ?? '—' }}
          </span>
        </div>

        <!-- 阅读题（含新题型）：材料/题目双区；桌面选择题另起材料左/题目右双栏 -->
        <div v-if="isMatFlowGroup(currentItem.group)" class="reading-flow"
          :class="{ 'desk-2col': isChoiceReadingGroup(currentItem.group) }">
          <GroupMaterial :group="currentItem.group" />
          <div class="rf-q">
            <QuestionItem :q="currentItem.q" :model-value="answers[String(currentItem.q.id)]" mode="review"
              :result="{ your_answer: results[String(currentItem.q.id)]?.your_answer, correct_answer: currentItem.q.answer }"
              :shared-options="currentItem.group?.options" show-fav :favorited="favSet.has(currentItem.q.id)"
              :structured="currentItem.q.structured" @toggle-fav="toggleFav" />
          </div>
        </div>
        <template v-else>
        <GroupMaterial v-if="currentItem.group" :group="currentItem.group" />

        <QuestionItem :q="currentItem.q" :model-value="answers[String(currentItem.q.id)]" mode="review"
          :result="{ your_answer: results[String(currentItem.q.id)]?.your_answer, correct_answer: currentItem.q.answer }"
          :shared-options="currentItem.group?.options" show-fav :favorited="favSet.has(currentItem.q.id)"
          :structured="currentItem.q.structured" @toggle-fav="toggleFav" />
        </template>

        <div class="verdict">
          <div v-if="isObjective(currentItem.q.qtype)">
            你的答案：<b :class="results[String(currentItem.q.id)]?.is_correct ? 'ok' : 'bad'">
              {{ results[String(currentItem.q.id)]?.your_answer || '未作答' }}</b>
            <span style="margin-left:14px">正确答案：<b class="ok">{{ currentItem.q.answer }}</b></span>
          </div>
          <div v-else>
            <div class="section-title">参考答案</div>
            <!-- 源数据缺参考答案（申论 31 题 / 上游未提供）→ 说清楚，别留一块空白让人以为页面坏了 -->
            <div v-if="!currentItem.q.answer" class="muted no-answer">
              这道题暂缺参考答案（源数据未收录），可对照下方 AI 批改的采分点评分建议自查。
            </div>
            <div v-else class="rich" v-html="renderRich(currentItem.q.answer)"></div>
          </div>
        </div>

        <div v-if="currentItem.q.analysis" class="analysis">
          <div class="section-title toggle"
            @click="openAnalysis[currentItem.q.id] = !analysisOpen(currentItem.q.id)">
            {{ analysisOpen(currentItem.q.id) ? '▾ 收起解析' : '▸ 显示解析' }}
          </div>
          <div v-show="analysisOpen(currentItem.q.id)" class="rich" v-html="renderRich(currentItem.q.analysis)"></div>
        </div>

        <!-- 错题：AI 讲解 -->
        <AiPanel v-if="results[String(currentItem.q.id)]?.is_correct === false"
          :key="`explain-${exam.id}-${currentItem.q.id}`"
          :endpoint="`/api/ai/explain/${currentItem.q.id}?student_answer=${encodeURIComponent(results[String(currentItem.q.id)]?.your_answer || '')}`" />

        <!-- 主观题：AI 批改（交卷后自动跑，此处展示/兜底手动） -->
        <div v-if="isSubjective(currentItem.q.qtype)" class="ai-grade">
          <div v-if="['pending', 'grading'].includes(grading) && !gradeResults[currentItem.q.id]?.data" class="grade-pending">
            <n-spin size="small" /> AI 自动批改中，完成后此处显示评分…
          </div>
          <n-button v-else-if="!gradeResults[currentItem.q.id]?.data" size="small" type="warning" ghost
            :loading="gradeResults[currentItem.q.id]?.loading" @click="doGrade(currentItem.q)">
            {{ grading === 'none' ? 'AI 批改本题' : '重新批改本题' }}
          </n-button>
          <template v-if="gradeResults[currentItem.q.id]?.data">
            <div class="grade-card">
              <div class="grade-score">
                AI 评分：<b>{{ roundScore(gradeResults[currentItem.q.id].data.score) }}</b> / {{ roundScore(gradeResults[currentItem.q.id].data.max_score) }}
              </div>
              <div class="grade-dims">
                <div v-for="(d, di) in gradeResults[currentItem.q.id].data.dimensions" :key="di" class="dim-row">
                  <span class="dim-name">{{ d.name }}</span>
                  <span class="dim-score">{{ roundScore(d.score) }}/{{ roundScore(d.max) }}</span>
                  <span class="muted dim-comment">{{ d.comment }}</span>
                </div>
              </div>
              <div v-if="gradeResults[currentItem.q.id].data.suggestions?.length" class="grade-sug">
                <div class="section-title">改进建议</div>
                <ul>
                  <li v-for="(s, si) in gradeResults[currentItem.q.id].data.suggestions" :key="si">{{ s }}</li>
                </ul>
              </div>
            </div>
          </template>
          <div v-else-if="gradeResults[currentItem.q.id]?.error" class="muted" style="font-size:13px; margin-top:6px">
            {{ gradeResults[currentItem.q.id].error }}
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page { font-size: 14px; }
.report-head { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: 18px 0 14px; }
/* 标题与「用时」紧邻成组，不再被 space-between 推到最右（中间会裂开一大块空白）；
   操作按钮整体靠右，与标题组之间留白。 */
.report-title-row { display: flex; align-items: baseline; flex-wrap: wrap; gap: 10px; min-width: 0; flex: 1; }
.report-title-row h2 { min-width: 0; margin: 0; font-size: 20px; overflow-wrap: anywhere; }
.report-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; flex-shrink: 0; }
.rp-time { font-size: 13px; font-weight: 400; white-space: nowrap; }
.report-actions { display: flex; flex-wrap: wrap; gap: 8px; flex-shrink: 0; }
.regrade-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin: -4px 0 14px; padding: 8px 12px; border: 1px dashed var(--line); border-radius: 8px; }
.regrade-bar .rb-text { font-size: 13px; flex: 1 1 240px; min-width: 0; }
.score-cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }
.score-card { border-radius: 8px; text-align: center; min-width: 0; }
.score-card.main { background: var(--blue-bg); }
.sc-label { font-size: 13px; color: var(--t3); }
.sc-value { font-size: 28px; font-weight: 800; color: var(--blue); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.sc-value small { font-size: 14px; color: var(--t3); font-weight: 500; }
.sc-subjective { font-size: 24px; }
.sec-table { font-size: 14px; }
.sec-row { display: grid; grid-template-columns: minmax(0, 2fr) minmax(75px, 1fr) 48px 60px; gap: 10px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--line-soft); }
.sec-row > span { min-width: 0; overflow-wrap: anywhere; }
.sec-row > span:not(:first-child) { text-align: right; }
.sec-row:last-child { border-bottom: none; }
.sec-head-row { color: var(--t3); font-size: 12px; }
.filter-bar { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 14px; }
.review-empty { padding: 32px 0; }
.review-card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 16px 18px; margin-bottom: 14px; }
.rc-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }
.kp-tag { font-size: 12px; background: var(--blue-bg); color: var(--blue-deep); }
.rc-head > span { min-width: 0; overflow-wrap: anywhere; }
.verdict { margin-top: 10px; padding: 8px 12px; background: var(--line-soft); border-radius: 8px; }
.no-answer { font-size: 13px; line-height: 1.7; }
.ok { color: var(--ok); } .bad { color: var(--bad); }
.analysis { margin-top: 10px; }
.rp-short { display: none; }
.nav-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; padding: 8px 10px; gap: 6px; }
.nav-pos { font-size: 14px; color: var(--t2); font-variant-numeric: tabular-nums; }
.nav-legend { font-size: 12px; margin-top: 10px; }
.anscard { gap: 8px; }
.anscard .cell { width: 44px; height: 44px; font-size: 14px; font-family: inherit; }
.toggle { cursor: pointer; user-select: none; min-height: 44px; display: flex; align-items: center; }
.page :deep(.n-button) { min-height: 44px; font-size: 14px; }
.ai-grade { margin-top: 10px; }
.grade-pending { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--t2); min-height: 34px; }
.sc-grading { display: flex; align-items: center; justify-content: center; gap: 8px; font-size: 16px; color: var(--t2); }
.sc-failed { color: var(--bad); font-size: 20px; }
.muted2 { color: var(--t3); font-size: 18px; }
.grade-card { margin-top: 8px; border: 1px solid var(--line); background: var(--warn-bg); border-radius: 8px; padding: 12px 14px; }
.grade-score { font-size: 15px; margin-bottom: 8px; }
.grade-score b { font-size: 22px; color: var(--warn-ink); }
.grade-dims { display: grid; gap: 10px; }
.dim-row { display: grid; grid-template-columns: 110px 70px minmax(0, 1fr); gap: 10px; font-size: 14px; align-items: baseline; }
.dim-name { font-weight: 600; overflow-wrap: anywhere; }
.dim-score { color: var(--warn-ink); font-variant-numeric: tabular-nums; }
.dim-comment { overflow-wrap: anywhere; }
.grade-sug ul { margin: 4px 0; padding-left: 20px; }
@media (max-width: 768px) {
  .rp-full { display: none; }
  .rp-short { display: inline; }
  .report-head { flex-direction: column; align-items: stretch; gap: 10px; padding: 8px 0; }
  .report-title-row { width: 100%; gap: 8px; }
  .report-title-row h2 { font-size: 18px; }
  /* 移动端两个操作按钮各占一半宽：贴右会留大片空白，等分则视觉稳定、点击区更大 */
  .report-actions { width: 100%; justify-content: stretch; gap: 8px; }
  .report-actions :deep(.n-button) { flex: 1 1 0; min-width: 0; }
  .score-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .score-card :deep(.n-card__content) { padding: 12px 8px; }
  .sc-value { font-size: 24px; }
  .sec-row { grid-template-columns: minmax(0, 1fr) 76px 32px 42px; gap: 6px; }
  .sec-table { font-size: 14px; }
  .review-card { padding: 12px; }
  .dim-row { grid-template-columns: minmax(0, 1fr) auto; gap: 4px 10px; }
  .dim-score { text-align: right; }
  .dim-comment { grid-column: 1 / -1; }
}
</style>
