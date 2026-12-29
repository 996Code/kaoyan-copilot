<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NButton, NEmpty, NProgress, NSpin, NTag, useDialog, useMessage } from 'naive-ui'
import { api } from '../api'
import { getTrack, subjectShort, subjectsForTrack, trackCfg } from '../track.js'
import { watchTrack } from '../composables/useTrack'

const message = useMessage()
const dialog = useDialog()

const subjects = ref([])
const subject = ref('gz199')
const mode = ref('full') // full=整卷 / partial=专项
const difficulty = ref('standard')
const focusWeak = ref(false) // 优先补薄弱（按错题考点分布定向）
const selected = ref([]) // 专项卷勾选的模块码
const jobs = ref([])
const loading = ref(true)
const creating = ref(false)
let pollTimer = null

const moduleList = computed(() => {
  const s = subjects.value.find((x) => x.code === subject.value)
  return s ? s.modules : []
})

// 薄弱考点预览（正确率 < 70% 的，最多 6 个；无作答数据时隐藏）
const weakKps = ref([])
async function loadWeakKps() {
  try {
    // kp/stats 现在分页返回 { items, ... }；这里只要「练过的」考点（mode=active）
    const data = await api(`/api/kp/stats?subject=${subject.value}&mode=active&limit=50`)
    const items = data.items || data
    weakKps.value = items
      .filter((k) => k.attempted > 0 && (k.accuracy == null || k.accuracy < 0.7))
      .slice(0, 6)
  } catch { /* 静默：预览性数据 */ }
}
watch(subject, loadWeakKps)
const weakLabel = (k) => `${k.name} ${k.accuracy == null ? '—' : Math.round(k.accuracy * 100) + '%'}`
const subjectName = (c) => subjectShort(c, subjects.value.find((x) => x.code === c)?.name)
const DIFF = { basic: '基础', standard: '标准', advanced: '冲刺' }
const fmtTime = (iso) => String(iso || '').replace('T', ' ').slice(5, 16)

function toggleModule(code) {
  const i = selected.value.indexOf(code)
  if (i >= 0) selected.value.splice(i, 1)
  else selected.value.push(code)
}

async function load() {
  loading.value = true
  try {
    const [subs, js] = await Promise.all([api('/api/subjects'), api('/api/ai-paper/jobs')])
    // AI 出卷引擎按考研真题结构命制，只有开启 ai_paper_gen 的域可用（其他域隐藏科目而非报错）
    subjects.value = trackCfg(getTrack()).features?.ai_paper_gen ? subjectsForTrack(subs) : []
    jobs.value = js
    const running = js.find((j) => j.status === 'queued' || j.status === 'generating')
    if (running) startPolling(running.id)
  } catch (e) {
    if (e.status !== 401) message.error(e.message)
  } finally {
    loading.value = false
  }
}

function patchJob(job) {
  const i = jobs.value.findIndex((j) => j.id === job.id)
  if (i >= 0) jobs.value[i] = job
}

function startPolling(jobId) {
  stopPolling()
  pollTimer = setInterval(async () => {
    try {
      const job = await api(`/api/ai-paper/jobs/${jobId}`)
      patchJob(job)
      if (job.status === 'done' || job.status === 'failed') {
        stopPolling()
        if (job.status === 'done') message.success('AI 试卷生成完成，可以开考了')
      }
    } catch { /* 网络抖动：下个周期继续 */ }
  }, 3000)
}
function stopPolling() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

async function create() {
  if (creating.value) return
  if (mode.value === 'partial' && !selected.value.length) {
    message.warning('专项卷请先选择至少一个模块')
    return
  }
  creating.value = true
  try {
    const job = await api('/api/ai-paper/jobs', {
      method: 'POST',
      body: {
        subject: subject.value, mode: mode.value, difficulty: difficulty.value,
        modules: mode.value === 'partial' ? selected.value : [],
        focus_weak: focusWeak.value,
      },
    })
    jobs.value.unshift(job)
    startPolling(job.id)
    message.success('生成任务已开始，可离开此页，完成后出现在列表里')
  } catch (e) {
    dialog.error({ title: '创建失败', content: String(e.message || e) })
  } finally {
    creating.value = false
  }
}

function retry(job) {
  if (creating.value) return
  creating.value = true
  api('/api/ai-paper/jobs', {
    method: 'POST',
    body: {
      subject: job.subject, mode: job.params?.mode || 'full',
      difficulty: job.params?.difficulty || 'standard',
      modules: job.params?.modules || [],
    },
  }).then((nj) => {
    jobs.value.unshift(nj)
    startPolling(nj.id)
  }).catch((e) => {
    dialog.error({ title: '重试失败', content: String(e.message || e) })
  }).finally(() => { creating.value = false })
}

onMounted(() => {
  load()
  loadWeakKps()
})
onBeforeUnmount(stopPolling)
// 切换考试体系 → 可用科目重算（AI 出卷目前只支持考研域）
watchTrack(() => load())
</script>

<template>
  <div>
    <h2 class="page-h2" style="margin:2px 0 4px">AI 模拟卷</h2>
    <p class="muted aip-sub" style="margin:0 0 14px">LLM 按真题结构命制新卷，客观题经二次解答校验；交卷自动批改主观题</p>

    <!-- 高项域：AI 出卷引擎按考研真题结构命制，暂不可用 -->
    <div v-if="!subjects.length" class="panel" style="padding:18px 16px; margin-bottom:14px; font-size:13.5px; color:var(--t2)">
      AI 出卷按考研真题结构命制，高项域即将支持——先用「真题模考」刷高项历年真题。
    </div>
    <!-- 出卷设置：桌面/移动端都是 2×2 紧凑网格（科目|卷型 / 难度|定向） -->
    <div v-else class="gen-form panel">
      <div class="fgroup">
        <span class="fg-label muted">科目</span>
        <div class="seg">
          <n-button v-for="c in ['gz199', 'en2']" :key="c" size="small" :aria-pressed="subject === c"
            :type="subject === c ? 'primary' : 'default'" @click="subject = c">{{ subjectName(c) }}</n-button>
        </div>
      </div>
      <div class="fgroup">
        <span class="fg-label muted">卷型</span>
        <div class="seg">
          <n-button size="small" :aria-pressed="mode === 'full'" :type="mode === 'full' ? 'primary' : 'default'"
            @click="mode = 'full'">整卷模考</n-button>
          <n-button size="small" :aria-pressed="mode === 'partial'" :type="mode === 'partial' ? 'primary' : 'default'"
            @click="mode = 'partial'">专项小卷</n-button>
        </div>
      </div>
      <div v-if="mode === 'partial'" class="fgroup fg-wide">
        <span class="fg-label muted">模块（可多选）</span>
        <div class="mod-chips" role="group" aria-label="专项模块">
          <n-button v-for="m in moduleList" :key="m.code" size="small" :disabled="creating"
            :aria-pressed="selected.includes(m.code)"
            :type="selected.includes(m.code) ? 'primary' : 'default'" @click="toggleModule(m.code)">
            {{ m.name }}
          </n-button>
        </div>
      </div>
      <div class="fgroup">
        <span class="fg-label muted">难度</span>
        <div class="seg">
          <n-button v-for="(label, key) in DIFF" :key="key" size="small" :aria-pressed="difficulty === key"
            :type="difficulty === key ? 'primary' : 'default'" @click="difficulty = key">{{ label }}</n-button>
        </div>
      </div>
      <div class="fgroup">
        <span class="fg-label muted">定向</span>
        <div class="seg">
          <n-button size="small" :aria-pressed="!focusWeak" :type="!focusWeak ? 'primary' : 'default'"
            @click="focusWeak = false">均衡出题</n-button>
          <n-button size="small" :aria-pressed="focusWeak" :type="focusWeak ? 'primary' : 'default'"
            @click="focusWeak = true">优先补薄弱</n-button>
        </div>
      </div>
      <!-- 补薄弱时的考点预览（有错题数据才显示） -->
      <div v-if="focusWeak && weakKps.length" class="weak-kps" aria-label="薄弱考点">
        <span class="muted weak-kps-label">薄弱考点</span>
        <span v-for="k in weakKps" :key="k.name" class="weak-chip">{{ weakLabel(k) }}</span>
      </div>
      <div v-else-if="focusWeak && !weakKps.length" class="weak-kps">
        <span class="muted weak-kps-label">暂无考点作答数据，先做几题再来定向</span>
      </div>
      <n-button type="primary" :loading="creating" class="gen-btn" @click="create">生成试卷</n-button>
      <p class="muted aip-hint">
        整卷按真题题量（管综 57 题 / 英二 48 题）；专项小卷约 5-10 分钟、整卷约 15-25 分钟，
        客观题逐题独立校验答案，可离开此页稍后回来
      </p>
    </div>

    <div v-if="loading" style="display:flex;justify-content:center;padding:60px 0"><n-spin size="large" /></div>
    <n-empty v-else-if="!jobs.length" description="还没有生成记录，设置参数生成第一份 AI 模拟卷" style="margin:48px 0" />

    <!-- 任务/试卷列表 -->
    <div v-else class="job-list">
      <div v-for="job in jobs" :key="job.id" class="job-card panel">
        <template v-if="job.status === 'done'">
          <div class="jc-main">
            <div class="jc-name">
              {{ job.paper?.name || 'AI 模拟卷' }}
              <n-tag size="tiny" type="info" :bordered="false">{{ DIFF[job.params?.difficulty] || '标准' }}</n-tag>
            </div>
            <div class="jc-meta muted">
              {{ job.question_count }} 题 · {{ job.paper?.total_score ?? '—' }} 分 · {{ job.paper?.duration_minutes ?? '—' }} 分钟
            </div>
            <div class="muted jc-date">生成于 {{ fmtTime(job.created_at) }}</div>
          </div>
          <n-button type="primary" @click="$router.push(`/exam/${job.paper_id}`)">开始模考</n-button>
        </template>

        <template v-else-if="job.status === 'failed'">
          <div class="jc-main">
            <div class="jc-name">生成失败</div>
            <div class="jc-err">{{ job.error || '未知错误' }}</div>
          </div>
          <n-button :loading="creating" @click="retry(job)">重试</n-button>
        </template>

        <template v-else>
          <div class="jc-main">
            <div class="jc-name jc-running">生成中 · {{ job.stage || '排队中…' }}</div>
            <n-progress type="line" :percentage="job.progress || 0" :height="8"
              :show-indicator="false" processing />
            <div class="muted jc-date">完成后出现在此列表 · 可离开此页</div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-h2 { font-size: 20px; }
.gen-form { border-radius: var(--r-card); padding: 14px 16px; margin-bottom: 14px; display: grid; gap: 10px; }
/* 桌面：行式 label+seg */
.fgroup { display: grid; grid-template-columns: 52px minmax(0, 1fr); gap: 12px; align-items: center; }
.fg-label { font-size: 13px; }
.weak-kps { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding-left: 64px; margin-top: -2px; }
.weak-kps-label { font-size: 12px; }
.weak-chip { font-size: 12px; padding: 2px 10px; border-radius: 99px; background: var(--warn-bg); color: var(--warn-ink); white-space: nowrap; }
.seg { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 4px; padding: 3px; border-radius: 8px; background: var(--line-soft); max-width: 360px; }
.seg .n-button { min-width: 0; min-height: 36px; font-size: 13px; }
.mod-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.mod-chips .n-button { min-height: 36px; font-size: 13px; }
.gen-btn { width: 100%; min-height: 44px; }
.aip-hint { font-size: 12px; margin: 0; line-height: 1.6; }
.aip-sub { font-size: 13px; }
/* 桌面：四个条件排两排（科目|卷型 / 难度|定向），整宽元素跨双列 */
@media (min-width: 981px) {
  .gen-form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .fg-wide, .weak-kps, .gen-btn, .aip-hint { grid-column: 1 / -1; }
}
.job-list { display: flex; flex-direction: column; gap: 10px; }
.job-card { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 14px; align-items: center; padding: 14px 16px; border-radius: 8px; }
.jc-main { min-width: 0; }
.jc-name { font-weight: 700; font-size: 15px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; overflow-wrap: anywhere; }
.jc-meta { font-size: 13px; margin-top: 4px; }
.jc-date { font-size: 12px; margin-top: 4px; font-variant-numeric: tabular-nums; }
.jc-err { font-size: 13px; color: var(--bad); margin-top: 4px; overflow-wrap: anywhere; }
.jc-running { color: var(--blue); font-size: 14px; }
.job-card .n-button { min-height: 44px; }
/* 移动端：2×2 紧凑网格，按钮缩到 32px */
@media (max-width: 768px) {
  .aip-sub, .aip-hint { display: none; }
  .gen-form { padding: 12px 14px; gap: 8px; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .fgroup { grid-template-columns: minmax(0, 1fr); gap: 4px; }
  .fg-wide { grid-column: 1 / -1; }
  .fg-label { font-size: 12px; }
  .seg { max-width: none; }
  .seg .n-button { min-height: 32px; font-size: 12.5px; padding: 0 4px; }
  .mod-chips .n-button { min-height: 32px; font-size: 12.5px; }
  .weak-kps { grid-column: 1 / -1; padding-left: 0; }
  .gen-btn { grid-column: 1 / -1; min-height: 40px; }
  .job-card { grid-template-columns: minmax(0, 1fr); gap: 10px; }
  .job-card .n-button { width: 100%; }
}
</style>
