<script setup>
import { onMounted, ref } from 'vue'
import { NButton, NCard, NEmpty, NSpin, NTag, useMessage } from 'naive-ui'
import { api } from '../api'
import { subjectLabel, subjectsForTrack, getTrack } from '../track.js'
import { watchTrack } from '../composables/useTrack'
import { scoreRatio, scoreView } from '../score'

// embedded=true 时作为子页嵌入（如真题模考页的「模考记录」页签），不渲染外层页面壳
const props = defineProps({ embedded: { type: Boolean, default: false } })

const message = useMessage()
const loading = ref(true)
const records = ref([])
const papers = ref({})

async function load() {
  loading.value = true
  try {
    const subs = subjectsForTrack(await api('/api/subjects'))
    const [hist, ...paperLists] = await Promise.all([
      // 后端按当前考试体系过滤（跨域记录不混进来）；前端再兜一层
      api('/api/exams/history?track=' + getTrack()),
      ...subs.map((x) => api(`/api/papers?subject=${x.code}`)),
    ])
    papers.value = {}
    // 试卷列表暂不返回科目字段，借各科卷单补科目归属。
    subs.forEach((sub, i) => {
      for (const p of paperLists[i]) papers.value[p.id] = { ...p, subject_code: sub.code }
    })
    // 模考记录按当前考试域过滤（切域只看本域的记录）
    records.value = hist.filter((r) => {
      const code = r.subject_code || papers.value[r.paper_id]?.subject_code
      return code && subs.some((x) => x.code === code)
    })
  } catch (e) {
    message.error(e.message)
  } finally {
    loading.value = false
  }
}

onMounted(load)
// 切换考试体系 → 模考记录按新体系重载
watchTrack(() => load())

const subjectName = (id, r) => {
  const code = r?.subject_code || papers.value[id]?.subject_code
  return code ? subjectLabel(code) : '科目待确认'
}
const paperYear = (id, r) => r?.paper_source === 'ai'
  ? 'AI' : (r?.paper_year || papers.value[id]?.year || '年份待确认')
const paperName = (id, r) => r?.paper_name || papers.value[id]?.name || '历史模考试卷'
const submittedAt = (record) => record.submitted_at
  ? String(record.submitted_at).replace('T', ' ').slice(0, 16)
  : '交卷时间待确认'
/** 成绩口径（与首页共用 src/score.js）：纯主观卷不再显示「客观题得分 0 / 0」 */
const view = (r) => scoreView(r)
const ratio = (r) => scoreRatio(scoreView(r))
const gradeState = (r) => {
  const v = scoreView(r)
  if (v.pending) return { type: 'warning', text: '批改中' }
  if (v.graded) return { type: 'success', text: 'AI 已批' }
  return null
}
</script>

<template>
  <div :class="embedded ? '' : 'page'">
    <div v-if="!embedded" class="kb-head">
      <h1 class="page-h2">模考记录</h1>
    </div>

    <div v-if="loading" style="display:flex;justify-content:center;padding:80px 0"><n-spin size="large" /></div>
    <n-empty v-else-if="!records.length" description="还没有模考记录，去真题页开始第一套" style="margin:60px 0">
      <template #extra><n-button size="small" @click="$router.push('/papers')">去模考</n-button></template>
    </n-empty>

    <div v-else class="hist-list">
      <div v-for="r in records" :key="r.id" class="hist-item panel" role="link" tabindex="0"
        :aria-label="`${paperName(r.paper_id)}，${submittedAt(r)}，查看报告`"
        @click="$router.push(`/report/${r.id}`)" @keydown.enter="$router.push(`/report/${r.id}`)">
        <div class="hi-left">
          <div class="hi-heading">
            <span class="hi-year">{{ paperYear(r.paper_id, r) }}</span>
            <span class="hi-subj tag" :class="(r.subject_code || papers[r.paper_id]?.subject_code) === 'gz199' ? 'b' : (r.subject_code || papers[r.paper_id]?.subject_code) === 'en2' ? 'g' : ''">{{ subjectName(r.paper_id, r) }}</span>
          </div>
          <span class="hi-name">{{ paperName(r.paper_id, r) }}</span>
        </div>
        <div class="hi-score">
          <span class="score-label muted">{{ view(r).label }}</span>
          <div>
            <b :class="ratio(r) == null ? '' : ratio(r) >= 0.5 ? 'ok' : 'bad'">{{ view(r).value ?? '—' }}</b>
            <span class="muted"> / {{ view(r).total ?? '—' }}</span>
          </div>
        </div>
        <span class="muted hi-date">交卷 {{ submittedAt(r) }}</span>
        <div class="hi-right">
          <n-tag v-if="r.overtime" type="error" size="small">超时</n-tag>
          <n-tag v-if="gradeState(r)" :type="gradeState(r).type" size="small" :bordered="false" style="font-size:11px">
            {{ gradeState(r).text }}
          </n-tag>
          <span class="go">查看报告 ›</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page { font-size: 14px; }
.hist-list { display: flex; flex-direction: column; gap: 10px; }
.hist-item { display: grid; grid-template-columns: minmax(0, 1fr) minmax(100px, auto) auto auto; align-items: center; gap: 16px; padding: 14px 16px; cursor: pointer; border-radius: 8px; }
.hist-item:hover { border-color: var(--blue); }
.hist-item:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
.hi-left { min-width: 0; }
.hi-heading { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.hi-year { font-size: 20px; font-weight: 800; color: var(--blue); font-variant-numeric: tabular-nums; }
.hi-subj { flex-shrink: 0; font-size: 12px; }
.hi-name { display: block; font-size: 14px; margin-top: 4px; overflow-wrap: anywhere; }
.score-label { display: block; font-size: 12px; }
.hi-score { min-width: 0; font-variant-numeric: tabular-nums; }
.hi-score > div { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px; }
.hi-score b { font-size: 22px; }
.hi-date { font-size: 12px; font-variant-numeric: tabular-nums; }
.hi-right { display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: center; gap: 8px; }
.go { color: var(--blue); font-size: 14px; min-height: 44px; display: flex; align-items: center; }
.page :deep(.n-button) { min-height: 44px; font-size: 14px; }
.ok { color: var(--ok); } .bad { color: var(--bad); }
@media (max-width: 768px) {
  .hist-item { grid-template-columns: minmax(0, 1fr) minmax(88px, auto); gap: 12px; padding: 14px; }
  .hi-score { text-align: right; align-self: start; }
  .hi-score > div { justify-content: flex-end; }
  .hi-date { align-self: center; overflow-wrap: anywhere; line-height: 1.6; }
  .hi-right { gap: 6px; }
}
</style>
