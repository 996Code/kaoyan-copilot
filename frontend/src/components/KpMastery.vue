<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { NButton, NSpin, NModal } from 'naive-ui'
import { api } from '../api'
import { renderRich } from '../markdown'
import { subjectLabel, subjectsForTrack } from '../track.js'

// 考点掌握：列出全部考点 + 正确率 + 待巩固错题；点考点跳错题本深链筛选
const props = defineProps({ embedded: { type: Boolean, default: false } })

const subjects = ref([]) // 当前考试类别下的科目
const subject = ref('')
const stats = ref([])
const loading = ref(true)

const subjectName = (c) => subjectLabel(c)
// 考点内容弹层：点考点先看讲解（LLM 离线预生成），再决定去错题
const kpView = ref(null)
function openKp(k) {
  kpView.value = k
}
// 考点路径「A>B」展示成「A › B」，长名靠 title 看全
const prettyKp = (name) => String(name || '').replace(/>/g, ' › ')

// 有作答的考点按正确率升序（薄弱在前），未作答的排后面灰显
const ordered = computed(() => {
  const studied = stats.value.filter((k) => k.attempted > 0)
  const fresh = stats.value.filter((k) => !k.attempted)
  studied.sort((a, b) => (a.accuracy ?? 1) - (b.accuracy ?? 1))
  return [...studied, ...fresh]
})
const summary = computed(() => {
  const studied = stats.value.filter((k) => k.attempted > 0)
  const attempted = studied.reduce((s, k) => s + k.attempted, 0)
  const correct = studied.reduce((s, k) => s + k.correct, 0)
  const wrongOpen = stats.value.reduce((s, k) => s + k.wrong_open, 0)
  return {
    studiedCount: studied.length,
    total: stats.value.length,
    attempted,
    accuracy: attempted ? Math.round((correct / attempted) * 100) : null,
    wrongOpen,
  }
})

const pct = (k) => (k.accuracy == null ? null : Math.round(k.accuracy * 100))
const barClass = (k) => (k.accuracy == null ? '' : k.accuracy < 0.5 ? 'bad' : k.accuracy < 0.8 ? 'mid' : 'ok')

async function init() {
  subjects.value = subjectsForTrack(await api('/api/subjects'))
  if (!subject.value) subject.value = subjects.value[0]?.code || ''
  else load()
}
async function load() {
  if (!subject.value) return
  loading.value = true
  try {
    stats.value = await api(`/api/kp/stats?subject=${subject.value}`)
  } catch { /* 静默 */ } finally {
    loading.value = false
  }
}
watch(subject, load)
onMounted(init)
</script>

<template>
  <div :class="embedded ? '' : 'page'">
    <div v-if="subjects.length > 1" class="subj-bar" role="group" aria-label="考点科目">
      <n-button v-for="c in subjects" :key="c.code" size="small"
        :aria-pressed="subject === c.code" :type="subject === c.code ? 'primary' : 'default'" @click="subject = c.code">
        {{ subjectName(c.code) }}
      </n-button>
    </div>

    <!-- 汇总 -->
    <div class="kp-sum panel" v-if="!loading && summary.total">
      <div class="sum-item">
        <b>{{ summary.studiedCount }}<span class="muted sum-of"> / {{ summary.total }}</span></b>
        <span class="muted">考点已练</span>
      </div>
      <div class="sum-item"><b :class="summary.accuracy != null && summary.accuracy < 60 ? 'bad' : ''">{{ summary.accuracy == null ? '—' : summary.accuracy + '%' }}</b><span class="muted">总正确率</span></div>
      <div class="sum-item"><b :class="summary.wrongOpen ? 'bad' : ''">{{ summary.wrongOpen }}</b><span class="muted">待巩固错题</span></div>
    </div>

    <div v-if="loading" style="display:flex;justify-content:center;padding:60px 0"><n-spin size="large" /></div>

    <div v-else-if="ordered.length" class="kp-list">
      <button v-for="k in ordered" :key="k.name" type="button" class="kp-item panel"
        :class="{ fresh: !k.attempted }"
        :aria-label="`${k.name}，${k.attempted ? `正确率 ${pct(k)}%` : '未作答'}，点击查看考点讲解`"
        @click="openKp(k)">
        <span class="ki-name" :title="k.name">{{ prettyKp(k.name) }}</span>
        <span class="ki-bar"><span class="ki-fill" :class="barClass(k)" :style="{ width: k.attempted ? Math.max(4, pct(k)) + '%' : '0%' }"></span></span>
        <span class="ki-val" :class="{ bad: k.accuracy != null && k.accuracy < 0.5 }">
          {{ k.attempted ? pct(k) + '%' : '未作答' }}
        </span>
        <span class="ki-meta muted">{{ k.attempted }} 题<template v-if="k.wrong_open"> · 待巩固 {{ k.wrong_open }}</template></span>
        <span v-if="k.wrong_open" class="ki-go">错题 ›</span>
        <span v-else class="ki-go muted" style="visibility:hidden" aria-hidden="true">错题 ›</span>
      </button>
    </div>

    <p v-else class="muted" style="text-align:center; padding:48px 0">考点数据尚未就绪</p>
    <p class="muted kp-hint" style="font-size:12px; text-align:center; margin:10px 0 0">
      正确率来自 AI 模拟卷与专项练习的作答 · 点考点看讲解与该考点的待巩固错题
    </p>

    <!-- 考点讲解弹层 -->
    <n-modal :show="!!kpView" preset="card" style="max-width:640px"
      content-style="max-height:70dvh; overflow-y:auto; background:#fff;"
      :title="kpView ? prettyKp(kpView.name) : ''" @update:show="(v) => { if (!v) kpView = null }">
      <div v-if="kpView" class="kp-view">
        <div v-if="kpView.desc" class="rich" v-html="renderRich(kpView.desc)"></div>
        <div v-else class="muted" style="padding:8px 0">
          考点内容生成中，稍后回来看——先去刷这个考点的错题吧。
        </div>
        <div style="margin-top:14px; display:flex; gap:10px; justify-content:flex-end">
          <n-button size="small" @click="kpView = null">关闭</n-button>
          <n-button size="small" type="primary" @click="$router.push({ path: '/wrongbook', query: { subject, kp: kpView.name } }); kpView = null">
            错题{{ kpView.wrong_open ? `（${kpView.wrong_open}）` : '' }} ›
          </n-button>
        </div>
      </div>
    </n-modal>
  </div>
</template>

<style scoped>
.subj-bar { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 4px; padding: 4px; border-radius: 8px; background: var(--line-soft); margin: 12px 0; max-width: 360px; }
.subj-bar .n-button { min-height: 36px; }
.kp-sum { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; padding: 12px; border-radius: var(--r-card); margin-bottom: 10px; text-align: center; }
.sum-item b { display: block; font-size: 20px; font-variant-numeric: tabular-nums; }
.sum-item span { font-size: 12px; }
.sum-of { font-size: 13px; font-weight: 400; }
.kp-list { display: grid; gap: 8px; }
.kp-item { display: grid; grid-template-columns: minmax(170px, 1.2fr) minmax(60px, 1fr) 52px minmax(84px, auto) auto; gap: 10px; align-items: center; padding: 10px 12px; border-radius: 8px; cursor: pointer; text-align: left; font-size: 13px; min-height: 44px; }
.kp-item:hover { border-color: var(--blue); }
.kp-item.fresh { opacity: .55; }
.ki-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1 1 220px; min-width: 200px; }
.ki-bar { height: 8px; border-radius: 99px; background: var(--line-soft); overflow: hidden; }
.ki-fill { display: block; height: 100%; border-radius: 99px; }
.ki-fill.bad { background: var(--bad); } .ki-fill.mid { background: var(--warn-ink); } .ki-fill.ok { background: var(--ok); }
.ki-val { text-align: right; font-variant-numeric: tabular-nums; }
.ki-val.bad { color: var(--bad); font-weight: 700; }
.ki-meta { font-size: 12px; text-align: right; white-space: nowrap; }
.ki-go { color: var(--blue); font-size: 13px; white-space: nowrap; }
@media (max-width: 768px) {
  .subj-bar { max-width: none; margin-top: 0; }
  .kp-item { grid-template-columns: minmax(0, 1fr) 52px minmax(70px, auto); }
  .ki-name { grid-row: 1; }
  .ki-bar { grid-column: 1 / -1; grid-row: 2; }
  .ki-meta { grid-row: 1; }
  .ki-go { display: none; }
}
</style>
