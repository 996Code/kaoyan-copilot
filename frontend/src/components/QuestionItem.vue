<script setup>
import { computed } from 'vue'
import RichText from './RichText.vue'
import AppIcon from './AppIcon.vue'

const props = defineProps({
  q: { type: Object, required: true },
  modelValue: { default: null }, // 字母或文本
  mode: { type: String, default: 'take' }, // take | review
  result: { type: Object, default: null }, // {your_answer, is_correct}
  sharedOptions: { type: Object, default: null }, // 新题型共享选项 {A:text}
  retapSubmit: { type: Boolean, default: false }, // 练习模式：选中行再点一次=提交
  showFav: { type: Boolean, default: false }, // 是否显示收藏星标（练习/错题/报告）
  favorited: { type: Boolean, default: false },
  structured: { type: Object, default: null }, // 离线预生成结构化解析 {core,trap,options}
})
const emit = defineEmits(['update:modelValue', 'confirm', 'toggle-fav'])

const options = computed(() => {
  if (props.q.options && props.q.options.length) return props.q.options
  if (props.sharedOptions) {
    return Object.entries(props.sharedOptions).map(([key, text]) => ({ key, text: String(text) }))
  }
  return []
})

const isChoice = computed(() => props.q.qtype === 'single_choice')

function pick(key) {
  if (props.mode !== 'take' || !isChoice.value) return
  // 练习：选中项再点一次 → 提交；点其他项 → 换选。模考保持原 toggle（可取消作答）
  if (props.retapSubmit && props.modelValue === key) {
    emit('confirm')
    return
  }
  emit('update:modelValue', props.retapSubmit ? key : (props.modelValue === key ? null : key))
}

function optClass(o) {
  if (props.mode !== 'review' || !props.result) return props.modelValue === o.key ? 'selected' : ''
  const your = props.result.your_answer
  const correct = props.result.correct_answer
  if (o.key === correct) return 'correct'
  if (o.key === your && your !== correct) return 'wrong'
  return ''
}
const wordCount = computed(() =>
  props.modelValue ? String(props.modelValue).replace(/\s/g, '').length : 0
)
</script>

<template>
  <div class="qitem">
    <div class="stem-wrap">
      <span class="qnum">{{ q.number }}.</span>
      <RichText :text="q.stem" />
      <button v-if="showFav" type="button" class="fav-btn" :class="{ on: favorited }"
        :title="favorited ? '取消收藏' : '收藏本题'" :aria-pressed="favorited"
        @click.stop="emit('toggle-fav')">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8"
          stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-2.9-5.4 2.9 1.1-6L3.2 9.4l6.1-.8L12 3z" />
        </svg>
      </button>
    </div>

    <div v-if="isChoice" class="opts">
      <div v-for="o in options" :key="o.key" class="opt-row" :class="optClass(o)" @click="pick(o.key)">
        <span class="opt-key">{{ o.key }}</span>
        <RichText :text="o.text" style="flex:1" />
        <button v-if="retapSubmit && mode === 'take' && modelValue === o.key" type="button"
          class="opt-submit" aria-label="提交答案" title="提交答案"
          @click.stop="pick(o.key)">
          <AppIcon name="check" :size="16" />
        </button>
      </div>
    </div>

    <div v-else class="subjective">
      <textarea v-if="mode === 'take'" class="essay" placeholder="在此作答…"
        :value="modelValue || ''"
        @input="emit('update:modelValue', $event.target.value)"></textarea>
      <div v-else class="essay readonly-essay">{{ modelValue || '（未作答）' }}</div>
      <div class="muted" style="text-align:right; font-size:12px; margin-top:4px">
        {{ wordCount }} 字
      </div>
    </div>

    <!-- 离线预生成结构化解析：考点 / 易错 / 选项逐项（review 态由各视图随题目带入） -->
    <div v-if="mode === 'review' && structured" class="structured">
      <span v-if="structured.core" class="sa-core">核心考点：{{ structured.core }}</span>
      <div v-if="structured.trap" class="sa-trap">易错点：{{ structured.trap }}</div>
      <div v-if="structured.options" class="sa-opts">
        <div v-for="(t, k) in structured.options" :key="k" class="sa-opt">
          <b>{{ k }}</b><span>{{ t }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.qitem { font-size: 15px; }
.stem-wrap { display: flex; gap: 8px; margin-bottom: 8px; align-items: baseline; }
.qnum { font-weight: 700; flex: none; }
/* 收藏星标：题干行右侧，顺手标记 */
.fav-btn { flex: none; margin-left: auto; align-self: center; width: 30px; height: 30px;
  border: none; background: transparent; color: var(--t3); cursor: pointer;
  display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; }
.fav-btn:hover { background: var(--line-soft); color: var(--warn); }
.fav-btn.on { color: var(--warn); }
.fav-btn.on svg { fill: currentColor; }
/* 结构化解析块 */
.structured { margin-top: 10px; display: grid; gap: 6px; }
.sa-core { display: inline-block; align-self: flex-start; max-width: 100%; padding: 3px 10px;
  border-radius: 99px; background: var(--blue-bg); color: var(--blue-deep); font-size: 12.5px; font-weight: 600; }
.sa-trap { padding: 6px 10px; border-radius: 8px; background: var(--warn-bg); color: var(--warn-ink);
  font-size: 13px; line-height: 1.6; }
.sa-opts { display: grid; gap: 4px; }
.sa-opt { display: flex; gap: 8px; font-size: 13px; color: var(--t2); line-height: 1.6; }
.sa-opt b { flex: none; color: var(--t1); }
.subjective { margin-top: 6px; }
.readonly-essay { white-space: pre-wrap; background: rgba(128,128,128,.05); border: 1px dashed #d5d9e4; border-radius: 10px; padding: 12px 14px; min-height: 60px; }
/* 选中行上的提交按钮：再点一次即提交，不另占一行 */
.opt-submit { flex: none; width: 30px; height: 30px; border-radius: 50%; border: none;
  background: var(--blue); color: #fff; display: inline-flex; align-items: center; justify-content: center;
  cursor: pointer; margin-left: 6px; box-shadow: 0 1px 4px rgba(22,119,255,.35);
  animation: opt-pop .16s ease; }
@keyframes opt-pop { from { transform: scale(.5); opacity: 0 } to { transform: scale(1); opacity: 1 } }
</style>
