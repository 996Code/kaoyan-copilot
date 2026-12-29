<script setup>
/** 登录后的目标设定引导：设目标分 + 目标院校/岗位。
 *  触发时机由登录流程置位（sessionStorage 一次性标记），刷新页面不再打扰。 */
import { ref, watch } from 'vue'
import { NButton, NInput, NInputNumber, NModal, useMessage } from 'naive-ui'
import { api } from '../api'

const props = defineProps({
  show: { type: Boolean, default: false },
  track: { type: String, default: 'kaoyan' },
  goals: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:show', 'saved'])

const message = useMessage()
const saving = ref(false)
/** code -> { score, label }：本地草稿，点保存才落库 */
const drafts = ref({})

watch(
  () => props.goals,
  (list) => {
    const d = {}
    for (const g of list || []) {
      d[g.subject_code] = { score: g.target_score, label: g.target_label || '' }
    }
    drafts.value = d
  },
  { immediate: true }
)

/** 岗位类考试（公考）填「目标岗位」，学历类考试填「目标院校 / 分数线」 */
function labelPlaceholder(name) {
  return name.includes('公务员') || name.includes('申论') || name.includes('行测')
    ? '目标岗位 / 职位（可选）'
    : '目标院校 / 分数线（可选）'
}

async function save() {
  saving.value = true
  try {
    for (const [code, d] of Object.entries(drafts.value)) {
      await api('/api/goals', {
        method: 'POST',
        body: {
          track: props.track,
          subject_code: code,
          target_score: Number(d.score) || 0,
          target_label: (d.label || '').trim() || null,
        },
      })
    }
    message.success('目标已保存，去「目标」页看可达性分析')
    emit('saved')
    emit('update:show', false)
  } catch (e) {
    message.error(e.message)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <n-modal
    :show="show"
    preset="card"
    title="先定个目标"
    class="modal-w-md"
    :mask-closable="false"
    :close-on-esc="false"
    @update:show="(v) => emit('update:show', v)"
  >
    <p class="gs-intro">
      设好目标分和目标院校，平台会按你的错题分布与模考表现，判断目标能不能达到，
      并给出优先提分的考点清单。
    </p>

    <div class="gs-list">
      <div v-for="g in goals" :key="g.subject_code" class="gs-row">
        <div class="gs-name">
          <b>{{ g.subject_short }}</b>
          <span class="muted">满分 {{ g.full }}</span>
        </div>
        <div class="gs-fields">
          <n-input-number
            v-model:value="drafts[g.subject_code].score"
            :min="0"
            :max="g.full"
            :step="1"
            size="small"
            class="gs-num"
          />
          <n-input
            v-model:value="drafts[g.subject_code].label"
            size="small"
            class="gs-label"
            :placeholder="labelPlaceholder(g.subject_name)"
          />
        </div>
      </div>
    </div>

    <template #footer>
      <div class="modal-actions">
        <n-button quaternary size="small" @click="emit('update:show', false)">稍后再说</n-button>
        <n-button type="primary" size="small" :loading="saving" @click="save">保存目标</n-button>
      </div>
    </template>
  </n-modal>
</template>

<style scoped>
.gs-intro { margin: 0 0 14px; font-size: 13px; line-height: 1.75; color: var(--t2); }
.gs-list { display: grid; gap: 10px; max-height: 46vh; overflow-y: auto; overscroll-behavior: contain; }
.gs-row { border: 1px solid var(--line); border-radius: var(--r-card); padding: 10px 12px; background: var(--card-hover); }
.gs-name { display: flex; align-items: baseline; gap: 8px; margin-bottom: 8px; }
.gs-name b { font-size: 14px; }
.gs-name span { font-size: 11.5px; }
.gs-fields { display: flex; gap: 8px; align-items: center; }
.gs-num { width: 104px; flex: none; }
.gs-label { flex: 1; min-width: 0; }
</style>
