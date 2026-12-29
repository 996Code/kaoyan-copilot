<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { NButton, NInput } from 'naive-ui'
import { api, setToken } from '../api'
import AppIcon from '../components/AppIcon.vue'
import { CATEGORIES, TRACKS, configVersion, getTrack, setTrack, tracksInCategory } from '../track.js'
import { heroDays } from '../examdate.js'

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const mode = ref('login') // login | register
// 考试类别：先选大类（研究生 / 专业技术 / 财税 / 公考），再选具体考试体系（手风琴）
const track = ref(getTrack())
// 展开的大类；默认只展开当前域所属大类（老用户进来不用多点一次，也不至于一屏铺满）
const openCat = ref('')
const pickerOpen = ref(false)

const grouped = computed(() =>
  CATEGORIES.map((c) => ({ ...c, tracks: tracksInCategory(c.key) }))
)
const currentTrack = computed(() => TRACKS[track.value] || null)
const currentCat = computed(() =>
  CATEGORIES.find((c) => c.key === currentTrack.value?.category) || null
)
/* 考研域有大数字倒计时（天数按生效考试日算）；其余考试体系没有「冲刺天数」这回事 */
const isKaoyan = computed(() => track.value === 'kaoyan')
/* 倒计时读服务端配置的考试日期（与 App.vue 同一口径，不写死日期） */
const daysLeft = computed(() => {
  void configVersion.value
  const iso = TRACKS[track.value]?.exam_date
  if (!iso) return null
  // 带符号：>0 剩余天数 / 0 考试当天 / <0 已过。**不要把 ≤0 压成 0**——
  // 旧写法 `daysLeft || 40` 会把「考试已过/当天」当成「没配置」回落成写死的 40 天。
  return Math.ceil((new Date(`${iso}T09:00:00+08:00`).getTime() - Date.now()) / 86400000)
})
/* hero 大数字：>0 显示天数，0 = 今天考试，<0 / 未配置 → null（回落到体系名） */
const heroNum = computed(() => (isKaoyan.value ? heroDays(daysLeft.value) : null))

function togglePicker() {
  pickerOpen.value = !pickerOpen.value
  // 展开浮层时默认展开当前选中体系所在的大类
  if (pickerOpen.value) openCat.value = currentTrack.value?.category || ''
}

function pickTrack(key) {
  track.value = key
  setTrack(key)
  // 选中某个体系 → 收起浮层（浮层不撑高页面，选中态用圆点标在类目上）
  pickerOpen.value = false
  openCat.value = ''
}
function toggleCat(key) {
  openCat.value = openCat.value === key ? '' : key
}
function catExpanded(c) {
  return openCat.value === c.key
}
/** 该大类里有当前选中的考试体系 → 类目行显示蓝点 */
function isCurrentCat(c) {
  return c.tracks.some((t) => t.key === track.value)
}

/* 点击空白处收起浮层（浮层浮在用户名/密码之上，不收起会挡住输入） */
function onDocClick(e) {
  if (!e.target.closest?.('.track-picker')) {
    pickerOpen.value = false
    openCat.value = ''
  }
}
onMounted(() => document.addEventListener('click', onDocClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocClick))

async function submit() {
  if (!username.value || !password.value) return
  loading.value = true
  error.value = ''
  try {
    const data = await api(`/api/auth/${mode.value}`, {
      method: 'POST',
      body: { username: username.value.trim(), password: password.value },
    })
    setToken(data.token)
    setTrack(track.value)
    localStorage.setItem('kaoyan_username', data.username)
    localStorage.setItem('kaoyan_is_admin', data.is_admin ? '1' : '0')
    // 登录后引导设目标分与目标院校（一次性标记，首页判定该域是否已自定义过目标）
    localStorage.setItem('kaoyan_goal_prompt', '1')
    location.hash = '#/'
    location.reload() // 让导航/看板按所选类别重建
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-wrap">
    <div class="login-left">
      <div class="slogan">
        <!-- 大数字跟着所选考试体系走：考研域是距考试天数，其余域显示体系名 -->
        <div class="big-num" v-if="heroNum > 0">{{ heroNum }}<span>天</span></div>
        <div class="big-num brand-num" v-else>{{ heroNum === 0 ? '今天考试' : (currentTrack?.short || '备考') }}</div>
        <h1>过线，就够了</h1>
        <p>考研 · 软考高项 · 会计职称 · 公务员 —— 真题模考 · FSRS 记忆复习 · AI 讲解批改</p>
      </div>
      <div class="features">
        <div class="feat"><AppIcon name="exam" /><div>真题模考</div></div>
        <div class="feat"><AppIcon name="review" /><div>记忆复习</div></div>
        <div class="feat"><AppIcon name="spark" /><div>AI 辅学</div></div>
      </div>
    </div>

    <div class="login-card">
      <div class="login-head">
        <div class="logo">考</div>
        <h2>备考助手</h2>
      </div>

      <!-- 考试类别：大类 → 具体考试体系（弹出层展开，展开不撑高页面） -->
      <label class="field-label">考试类别</label>
      <div class="track-picker" @click.stop>
        <button type="button" class="tp-trigger" :aria-expanded="pickerOpen" @click="togglePicker">
          <span class="tp-cat">{{ currentCat?.name || '考试类别' }}</span>
          <span class="tp-track">{{ currentTrack?.name || '' }}</span>
          <span class="tp-desc">{{ currentTrack?.desc || '' }}</span>
          <span class="tp-caret" :class="{ open: pickerOpen }">▾</span>
        </button>
        <div v-show="pickerOpen" class="tp-panel" role="radiogroup" aria-label="考试类别">
          <div v-for="c in grouped" :key="c.key" class="cat-block">
            <button type="button" class="cat-head" :class="{ open: catExpanded(c), cur: isCurrentCat(c) }"
              :aria-expanded="catExpanded(c)" @click="toggleCat(c.key)">
              <span class="cat-dot" v-if="isCurrentCat(c)"></span>
              <span class="cat-name">{{ c.name }}</span>
              <span class="cat-desc">{{ c.desc }}</span>
              <span class="cat-caret" :class="{ open: catExpanded(c) }">▾</span>
            </button>
            <div v-show="catExpanded(c)" class="cat-body">
              <button v-for="t in c.tracks" :key="t.key" type="button" class="track-card"
                :class="{ on: track === t.key }" :aria-pressed="track === t.key" @click="pickTrack(t.key)">
                <b>{{ t.name }}</b><span>{{ t.desc }}</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      <label class="field-label" for="login-username">用户名</label>
      <n-input v-model:value="username" :input-props="{ id: 'login-username', autocomplete: 'username' }" placeholder="用户名" size="large" @keyup.enter="submit" />
      <label class="field-label" for="login-password">密码</label>
      <n-input v-model:value="password" :input-props="{ id: 'login-password', autocomplete: mode === 'login' ? 'current-password' : 'new-password' }" type="password" show-password-on="click"
        placeholder="密码" size="large" @keyup.enter="submit" />
      <div v-if="error" class="error">{{ error }}</div>
      <n-button type="primary" block size="large" style="margin-top:14px" :loading="loading" @click="submit">
        {{ mode === 'login' ? '进入' : '注册并进入' }}
      </n-button>
      <div class="switch-mode">
        <span v-if="mode === 'login'">
          没有账号？<a @click="mode = 'register'">注册一个</a>
        </span>
        <span v-else>
          已有账号？<a @click="mode = 'login'">直接登录</a>
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* 考试类别选择器：折叠成一行触发器，展开时浮层浮出——页面高度不随展开变化 */
.track-picker { position: relative; margin-bottom: 12px; }
.tp-trigger {
  width: 100%; display: flex; align-items: center; gap: 8px; text-align: left;
  padding: 9px 12px; border: 1px solid var(--line); border-radius: 10px;
  background: var(--card); cursor: pointer; min-height: 42px;
  transition: border-color .15s, background .15s;
}
.tp-trigger:hover { border-color: var(--blue-line); background: var(--card-hover); }
.tp-cat { font-size: 13.5px; font-weight: 700; color: var(--t1); flex: none; }
.tp-track { font-size: 12px; color: var(--blue); font-weight: 600; flex: none; }
.tp-desc { font-size: 11.5px; color: var(--t3); flex: 1; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tp-caret { font-size: 12px; color: var(--t3); transition: transform .18s ease; flex: none; }
.tp-caret.open { transform: rotate(180deg); }
.tp-panel {
  position: absolute; left: 0; right: 0; top: calc(100% + 6px); z-index: 40;
  background: var(--card); border: 1px solid var(--line); border-radius: 10px;
  box-shadow: var(--shadow-pop); padding: 8px; display: grid; gap: 6px;
  max-height: 300px; overflow-y: auto;
}
.cat-block { border: 1px solid var(--line); border-radius: 10px; background: var(--card); overflow: hidden; }
.cat-head {
  width: 100%; display: flex; align-items: baseline; gap: 8px; text-align: left;
  padding: 10px 12px; border: none; background: transparent; cursor: pointer; min-height: 40px;
}
.cat-head:hover { background: var(--card-hover); }
.cat-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--blue); flex: none; align-self: center; }
.cat-name { font-size: 14px; font-weight: 700; color: var(--t1); flex: none; }
.cat-desc { font-size: 11.5px; color: var(--t3); flex: 1; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cat-caret { font-size: 12px; color: var(--t3); transition: transform .18s ease; flex: none; }
.cat-caret.open { transform: rotate(180deg); }
.cat-body { display: grid; gap: 6px; padding: 0 10px 10px; }
.track-card { display: grid; gap: 2px; padding: 10px 12px; border: 1px solid var(--line);
  border-radius: 10px; background: var(--card); cursor: pointer; text-align: left;
  transition: border-color .15s, background .15s; }
.track-card b { font-size: 13.5px; color: var(--t1); }
.track-card span { font-size: 11.5px; color: var(--t3); }
.track-card.on { border-color: var(--blue); background: var(--blue-bg); }
.track-card.on b { color: var(--blue-deep); }
.login-wrap {
  min-height: 100vh; display: flex; align-items: center; justify-content: center; gap: 72px;
  background: var(--bg);
  padding: 24px;
}
.login-left { max-width: 460px; }
.big-num { font-size: 72px; font-weight: 800; line-height: 1; color: var(--blue); }
.big-num span { font-size: 24px; margin-left: 6px; color: var(--t3); font-weight: 600; }
/* 非考研域：显示体系短名而不是天数（字号调小，四个字也放得下） */
.brand-num { font-size: 46px; letter-spacing: 1px; }
.field-label { display: block; font-size: 14px; color: var(--t2); margin: 14px 0 6px; }
.slogan h1 { margin: 10px 0 8px; font-size: 30px; }
.slogan p { margin: 0; color: var(--t3); font-size: 14.5px; }
.features { display: flex; gap: 14px; margin-top: 34px; }
.feat {
  flex: 1; background: rgba(255,255,255,.75); backdrop-filter: blur(6px);
  border: 1px solid rgba(47,111,237,.14); border-radius: 14px; padding: 14px;
  font-size: 12.5px; color: var(--t2); line-height: 1.65;
}
.feat b { font-size: 22px; display: block; margin-bottom: 6px; }
.login-card { width: min(360px, calc(100vw - 36px)); border-radius: 18px;
  box-shadow: 0 16px 48px rgba(30,41,80,.12); background: #fff; padding: 30px 28px;
  border: 1px solid var(--line-soft); }
.login-head { text-align: center; margin-bottom: 18px; }
.logo { width: 48px; height: 48px; margin: 0 auto 8px; border-radius: 14px; background: var(--blue);
  color: #fff; font-size: 24px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
h2 { margin: 4px 0; }
.error { color: var(--bad); font-size: 13px; margin-top: 10px; text-align: center; }
.switch-mode { text-align: center; margin-top: 14px; font-size: 13px; color: var(--t3); }
.switch-mode a { color: var(--blue); cursor: pointer; }

@media (max-width: 860px) {
  /* 移动端：登录卡在上首屏直达，品牌介绍收为页脚 */
  .login-wrap { min-height: 100dvh; flex-direction: column; gap: 24px; padding: 24px 16px; justify-content: flex-start; }
  .login-card { order: 0; padding: 24px; width: min(380px, 100%); border-radius: 8px; box-shadow: none; }
  .login-left { order: 1; max-width: 380px; text-align: center; }
  .big-num, .features, .slogan h1 { display: none; }
  .slogan p { font-size: 12px; line-height: 1.7; }
  .features { flex-direction: row; gap: 8px; margin-top: 14px; }
  .feat { flex: 1; flex-direction: column; text-align: center; padding: 10px 6px; font-size: 11px; gap: 4px; }
  .feat b { margin: 0; font-size: 18px; }
  /* 选择器：触摸目标加高 */
  .tp-trigger { min-height: 46px; padding: 12px; }
  .tp-panel { max-height: 52vh; }
  .cat-head { min-height: 46px; padding: 12px; }
  .cat-body { padding: 0 10px 10px; }
  .track-card { padding: 12px; }
}
</style>
