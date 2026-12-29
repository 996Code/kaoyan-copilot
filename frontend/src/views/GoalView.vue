<script setup>
import { computed, onMounted, ref } from 'vue'
import { NButton, NInput, NInputNumber, NSpin, NTag } from 'naive-ui'
import { api } from '../api'
import { useTrack, watchTrack } from '../composables/useTrack'
import { useMessage } from 'naive-ui'

const message = useMessage()
// 当前考试体系（响应式）：切换体系后科目与分析都跟着换，不再停在上一个体系
const { track, cfg } = useTrack()
const loading = ref(true)
const saving = ref('')
const goals = ref([])
const analyzing = ref(false)
const labelDraft = ref({}) // subject_code -> 目标院校/岗位 输入
const editing = ref(false)

const shortOf = (code) => goals.value.find((g) => g.subject_code === code)?.subject_short || code

/** 分析面板当前看哪一科。默认：有缓存分析的科目 → 第一科（原先就是这个口径）。
 *  多科目时（软考 5 科 / 会计 5 科）必须能切 —— 否则只能看第一科的分析，
 *  另外几科的目标虽然设了，却永远看不到「能不能达到、怎么提分」。 */
const analysisSubject = ref('')
const analysisTab = computed(() =>
  goals.value.find((g) => g.subject_code === analysisSubject.value) || goals.value[0] || null)

/** 各科的分析结果缓存：subject_code → 分析对象（没有分析结果的科目存 null）。
 *
 *  以前只有一个 `analysis` ref，页签高亮看 analysisSubject、正文看 analysis，
 *  两份状态各走各的：保存某科目标后正文换成了那一科、页签还停在原来那一科；
 *  点回「正在显示」的那科时又被 early-return 拦掉，页签永远回不去。
 *  改成按科目缓存 + 由 analysisSubject 派生展示对象，
 *  页签与正文永远同源，不可能再错位。 */
const analysisCache = ref({})
const analysis = computed(() => analysisCache.value[analysisSubject.value] || null)

async function load() {
  loading.value = true
  const tk = track.value
  try {
    const d = await api(`/api/goals?track=${tk}`)
    // 拉取期间可能又切了体系 → 丢弃过期响应
    if (tk !== track.value) return
    goals.value = d.goals || []
    labelDraft.value = Object.fromEntries(
      goals.value.map((g) => [g.subject_code, g.target_label || ''])
    )
    // 各科分析结果按科目缓存起来（页签切换时直接命中，不用再打接口）
    const cache = {}
    goals.value.forEach((g) => {
      cache[g.subject_code] = g.analysis ? { subject_code: g.subject_code, ...g.analysis } : null
    })
    analysisCache.value = cache
    // 默认展示第一个科目的分析（若有缓存）
    const first = goals.value.find((g) => g.analysis) || goals.value[0]
    analysisSubject.value = first?.subject_code || ''
  } catch (e) {
    message.error(e.message)
  } finally {
    if (tk === track.value) loading.value = false
  }
}

/** 拉某一科的分析（读缓存接口，不触发 LLM），结果写进 analysisCache */
async function loadAnalysis(code) {
  const tk = track.value
  try {
    const d = await api(`/api/goals/${code}/analysis?track=${tk}`)
    if (tk !== track.value) return
    analysisCache.value = {
      ...analysisCache.value,
      [code]: d.analysis ? { subject_code: code, ...d.analysis } : null,
    }
  } catch {
    analysisCache.value = { ...analysisCache.value, [code]: null }
  }
}

async function saveGoal(g) {
  saving.value = g.subject_code
  try {
    const label = (labelDraft.value[g.subject_code] || '').trim()
    await api('/api/goals', {
      method: 'POST',
      body: {
        track: track.value,
        subject_code: g.subject_code,
        target_score: g.target_score,
        target_label: label || null,
      },
    })
    message.success(`${g.subject_short} 目标已更新为 ${g.target_score} 分`)
    editing.value = false
    const d = await api(`/api/goals?track=${track.value}`)
    goals.value = d.goals || []
    // 目标改了 → 后端会作废该科旧分析，这里同步清掉本地缓存再拉新的
    analysisCache.value = { ...analysisCache.value, [g.subject_code]: null }
    await loadAnalysis(g.subject_code)
  } catch (e) {
    message.error(e.message)
  } finally {
    saving.value = ''
  }
}

async function resetGoal(g) {
  saving.value = g.subject_code
  try {
    await api(`/api/goals/${g.subject_code}?track=${track.value}`, { method: 'DELETE' })
    const d = await api(`/api/goals?track=${track.value}`)
    goals.value = d.goals || []
    analysisCache.value = { ...analysisCache.value, [g.subject_code]: null }
    message.success(`${g.subject_short} 已恢复默认目标 ${g.default_goal} 分`)
  } catch (e) {
    message.error(e.message)
  } finally {
    saving.value = ''
  }
}

async function runAnalysis() {
  // 必须用「当前页签的科目」，不能用 analysis.subject_code ——
  // 换到另一科还没分析过时 analysis 是 null，回落成 goals[0] 会分析错科目。
  const code = analysisSubject.value || goals.value[0]?.subject_code
  if (!code) return
  analyzing.value = true
  try {
    const d = await api(`/api/goals/${code}/analyze?track=${track.value}`, { method: 'POST' })
    analysisCache.value = {
      ...analysisCache.value,
      [code]: { subject_code: code, ...(d.analysis || {}) },
    }
    const g = goals.value.find((x) => x.subject_code === code)
    if (g) { g.analysis = d.analysis; g.analysis_at = d.analysis_at }
  } catch (e) {
    message.error(e.message)
  } finally {
    analyzing.value = false
  }
}

/** 切到另一科看分析（多科目域必须有，否则另外几科的分析永远看不到） */
async function pickAnalysisSubject(code) {
  if (!code || code === analysisSubject.value) return
  analysisSubject.value = code
  // 本地没缓存过这一科的分析 → 拉一次（后端只读缓存，不烧 LLM）
  if (!(code in analysisCache.value)) await loadAnalysis(code)
}

/** 结论配色：精确匹配，不要用「以可达结尾」的正则 ——
 *  「暂不可达」也以「可达」结尾 → 最差的结论被染成绿色成功。 */
const verdictType = computed(() => {
  const v = (analysis.value?.verdict || '').trim()
  if (v === '可达') return 'success'
  if (v === '基本可达') return 'info'
  if (v === '有风险') return 'warning'
  return 'error'
})

onMounted(load)
// 切换考试体系 → 重载该体系的目标与分析
watchTrack(() => {
  analysisCache.value = {}
  analysisSubject.value = ''
  editing.value = false
  load()
})
</script>

<template>
  <div class="page goal-page">
    <div class="page-h2">
      <h1>备考目标</h1>
      <p class="muted">设目标分与目标院校/岗位，平台按你的错题与模考表现给出「能不能达到、怎么提分」。</p>
    </div>

    <div v-if="loading" style="display:flex;justify-content:center;padding:60px 0"><n-spin size="large" /></div>

    <template v-else>
      <!-- 目标设置 -->
      <div class="panel goal-panel">
        <div class="panel-h">
          <b>{{ cfg.name }}目标</b>
          <n-button size="small" :type="editing ? 'primary' : 'default'" @click="editing = !editing">
            {{ editing ? '完成编辑' : '修改目标' }}
          </n-button>
        </div>
        <div class="goal-list">
          <div v-for="g in goals" :key="g.subject_code" class="goal-row">
            <div class="gr-name">
              <b>{{ g.subject_short }}</b>
              <span class="muted">{{ g.subject_name }} · 满分 {{ g.full }}</span>
            </div>
            <div class="gr-target">
              <template v-if="editing">
                <n-input-number v-model:value="g.target_score" :min="0" :max="g.full" :step="1"
                  style="width:110px" size="small" />
                <n-input v-model:value="labelDraft[g.subject_code]" size="small" style="flex:1;min-width:120px"
                  placeholder="目标院校 / 目标岗位（可选）" />
                <n-button size="small" type="primary" :loading="saving === g.subject_code" @click="saveGoal(g)">保存</n-button>
                <n-button v-if="g.customized" size="small" quaternary :loading="saving === g.subject_code" @click="resetGoal(g)">
                  恢复默认
                </n-button>
              </template>
              <template v-else>
                <span class="gr-score">{{ g.target_score }}<small> / {{ g.full }}</small></span>
                <span v-if="g.customized" class="tag b">自定义</span>
                <span v-else class="tag">默认 {{ g.default_goal }}</span>
                <span v-if="g.target_label" class="gr-label muted">{{ g.target_label }}</span>
              </template>
            </div>
          </div>
        </div>
      </div>

      <!-- AI 分析 -->
      <div class="panel an-panel">
        <div class="panel-h">
          <b>{{ analysisTab ? shortOf(analysisTab.subject_code) + ' 目标分析' : '目标分析' }}</b>
          <n-button size="small" type="primary" :loading="analyzing" @click="runAnalysis">
            {{ analysis ? '重新分析' : '开始分析' }}
          </n-button>
        </div>

        <!-- 多科目时：科目页签（软考/会计 5 科；不切页签就只看得到第一科的分析） -->
        <div v-if="goals.length > 1" class="subj-tabs" role="group" aria-label="分析科目">
          <n-button v-for="g in goals" :key="g.subject_code" size="small"
            :aria-pressed="analysisSubject === g.subject_code"
            :type="analysisSubject === g.subject_code ? 'primary' : 'default'"
            @click="pickAnalysisSubject(g.subject_code)">
            {{ g.subject_short }}<template v-if="g.customized"> · {{ g.target_score }}</template>
          </n-button>
        </div>

        <div v-if="analyzing" class="an-empty"><n-spin size="small" /> 正在结合错题与模考表现分析…</div>

        <div v-else-if="!analysis" class="an-empty">
          还没有分析结果。点「开始分析」，平台会读取你的错题分布、考点掌握度与模考趋势，
          判断目标是否可达，并给出优先提分的考点清单。
        </div>

        <div v-else class="an-body">
          <div class="an-verdict">
            <n-tag :type="verdictType" size="large">{{ analysis.verdict }}</n-tag>
            <p class="an-summary">{{ analysis.summary }}</p>
          </div>

          <div v-if="analysis.gap_breakdown?.length" class="an-sec">
            <div class="section-title">失分来源</div>
            <div class="gap-list">
              <div v-for="(g, i) in analysis.gap_breakdown" :key="i" class="gap-item">
                <span class="gi-name">{{ g.item }}</span>
                <span class="gi-pts">{{ g.points }} 分</span>
                <span class="gi-detail muted">{{ g.detail }}</span>
              </div>
            </div>
          </div>
          <div v-else class="an-sec">
            <div class="section-title">失分来源</div>
            <p class="an-note muted">
              还没有可回收的失分——把错题消灭掉、考点练起来，这里会列出每一项能拿回多少分。
            </p>
          </div>

          <div v-if="analysis.priorities?.length" class="an-sec">
            <div class="section-title">优先提分（按可回收分数排序）</div>
            <div class="pri-list">
              <div v-for="(p, i) in analysis.priorities" :key="i" class="pri-item">
                <div class="pri-head">
                  <b>{{ i + 1 }}. {{ p.title }}</b>
                  <span v-if="p.gain > 0" class="pri-gain">约 +{{ p.gain }} 分</span>
                </div>
                <div class="pri-why muted">{{ p.why }}</div>
                <ul class="pri-actions">
                  <li v-for="(a, ai) in p.actions || []" :key="ai">{{ a }}</li>
                </ul>
              </div>
            </div>
          </div>

          <div v-if="analysis.risks?.length" class="an-sec">
            <div class="section-title">风险提示</div>
            <ul class="an-list risk"><li v-for="(r, i) in analysis.risks" :key="i">{{ r }}</li></ul>
          </div>

          <div v-if="analysis.suggestions?.length" class="an-sec">
            <div class="section-title">整体建议</div>
            <ul class="an-list"><li v-for="(s, i) in analysis.suggestions" :key="i">{{ s }}</li></ul>
          </div>

          <!-- 提分地图（确定性数据，不是 AI 编的） -->
          <div v-if="analysis.stats?.knowledge_points?.length" class="an-sec">
            <div class="section-title">提分地图（考点失分）</div>
            <table class="kp-table">
              <tr v-for="k in analysis.stats.knowledge_points.slice(0, 12)" :key="k.name">
                <td class="nm">{{ k.name }}</td>
                <td class="pc">{{ k.accuracy ?? '—' }}%</td>
                <td class="pc2">{{ k.wrong_open }} 道</td>
                <td class="pt">{{ k.lost_points }} 分</td>
              </tr>
            </table>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.goal-page { max-width: 980px; }
.goal-panel { margin-bottom: 12px; }
.goal-list { padding: 4px 0; }
.goal-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; padding: 12px 16px;
  border-bottom: 1px solid var(--line-soft); }
.goal-row:last-child { border-bottom: none; }
.gr-name { min-width: 150px; }
.gr-name b { font-size: 14.5px; display: block; }
.gr-name span { font-size: 11.5px; }
.gr-target { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.gr-score { font-size: 20px; font-weight: 800; font-variant-numeric: tabular-nums; color: var(--blue); }
.gr-score small { font-size: 12px; color: var(--t3); font-weight: 500; }
.gr-label { font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; }

.an-panel { margin-bottom: 12px; }
/* 科目页签：flex 换行（科目数随域而变：考研 2 / 软考 5 / 会计 5），
   固定列数会在末行留孤按钮 */
.subj-tabs { display: flex; flex-wrap: wrap; gap: 4px; padding: 8px 16px 0; }
.subj-tabs .n-button { min-height: 34px; font-size: 12.5px; padding: 0 10px; }
.an-empty { padding: 26px 18px; color: var(--t3); font-size: 13px; line-height: 1.7;
  display: flex; align-items: center; gap: 8px; }
.an-body { padding: 14px 16px 16px; }
.an-verdict { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; margin-bottom: 4px; }
.an-summary { margin: 0; font-size: 13.5px; line-height: 1.75; color: var(--t2); flex: 1; min-width: 220px; }
.an-sec { margin-top: 16px; }
.an-note { margin: 0; font-size: 13px; line-height: 1.75; }
.gap-list { display: grid; gap: 5px; }
.gap-item { display: flex; gap: 10px; align-items: baseline; font-size: 13px; padding: 5px 0;
  border-bottom: 1px dashed var(--line-soft); }
.gi-name { font-weight: 600; min-width: 90px; }
.gi-pts { color: var(--bad); font-weight: 700; font-variant-numeric: tabular-nums; min-width: 62px; }
.gi-detail { flex: 1; min-width: 0; font-size: 12.5px; }
.pri-list { display: grid; gap: 10px; }
.pri-item { border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; background: var(--card-hover); }
.pri-head { display: flex; justify-content: space-between; gap: 10px; align-items: baseline; }
.pri-head b { font-size: 13.5px; }
.pri-gain { font-size: 12.5px; font-weight: 700; color: var(--ok); flex: none; }
.pri-why { font-size: 12.5px; margin-top: 3px; }
.pri-actions { margin: 6px 0 0; padding-left: 18px; font-size: 12.5px; color: var(--t2); line-height: 1.7; }
.an-list { margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.8; color: var(--t2); }
.an-list.risk li { color: var(--warn-ink); }
.kp-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.kp-table td { padding: 7px 10px; border-bottom: 1px solid var(--line-soft); }
.kp-table .nm { font-weight: 600; }
.kp-table .pc { width: 62px; text-align: right; font-variant-numeric: tabular-nums; }
.kp-table .pc2 { width: 62px; text-align: right; color: var(--t3); }
.kp-table .pt { width: 72px; text-align: right; color: var(--bad); font-weight: 700; font-variant-numeric: tabular-nums; }
@media (max-width: 768px) {
  .goal-row { padding: 12px 14px; }
  .gr-name { min-width: 0; width: 100%; }
  .an-body { padding: 12px 14px 14px; }
  .kp-table .pc2 { display: none; }
}
</style>
