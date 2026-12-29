<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NConfigProvider, NMessageProvider, NDialogProvider,
  zhCN, dateZhCN, NTag,
} from 'naive-ui'
import { bindGlobalToast, clearToken, api } from './api'
import ToastBinder from './components/ToastBinder.vue'
import AppIcon from './components/AppIcon.vue'
import Lightbox from './components/Lightbox.vue'
import GoalSetupModal from './components/GoalSetupModal.vue'
import { TRACKS, brandTitle, configVersion, currentTrack, getTrack, setTrack, trackCfg } from './track.js'
import { buildThemeOverrides } from './theme.js'
import { calendarDaysLeft } from './examdate.js'

const route = useRoute()
const router = useRouter()

/** 当前考试体系（响应式单例，切体系后各视图自动跟随） */
const track = computed(() => currentTrack.value)

/**
 * 距考试天数：**读服务端配置**（域配置 → 后台可改的考试日期），不再写死日期。
 * 写死 2026-12-19 的后果：管理员改了考研考试日 → 首页 hero 显示新天数、
 * 顶栏胶囊显示旧天数，同屏两个数字打架；别的域开启倒计时开关时更会显示考研的日期。
 */
const daysLeft = computed(() => {
  void configVersion.value // 服务端配置覆盖后重算
  const iso = trackCfg(track.value).exam_date
  // 按日历天数算（与首页日历/服务端同口径）；≤0（当天/已过/未配置）不显示胶囊
  const d = calendarDaysLeft(iso)
  return d != null && d > 0 ? d : 0
})
/** 功能开关（后端 tracks 配置的镜像）：新增考试域只改 track.js，不动各视图 */
const caps = computed(() => {
  void configVersion.value // 服务端配置覆盖后重算
  const cfg = trackCfg(track.value)
  return {
    vocab: !!cfg.features?.vocab,
    calendar: !!cfg.features?.calendar,
    exam_countdown: !!cfg.features?.exam_countdown,
    writingTemplates: !!cfg.features?.writing_templates,
    knowledgeCards: !!cfg.features?.knowledge_cards,
    aiPaperGen: !!cfg.features?.ai_paper_gen,
    goalProbability: !!cfg.features?.goal_probability,
    kpMastery: !!cfg.features?.kp_mastery,
  }
})
/** 头像菜单里的「切换到下一个考试域」 */
const nextTracks = computed(() => Object.keys(TRACKS).filter((k) => k !== track.value))
function switchTrack(to) {
  const next = to || nextTracks.value[0]
  if (!next) return
  setTrack(next)   // currentTrack 变化 → 各视图 watchTrack 重载，不用整页刷新
  avatarMenuOpen.value = false
  // 考试中的卷子属于原体系 → 回首页；其余页面原地重载（各视图自己 watchTrack）
  if (route.path.startsWith('/exam/') || route.path.startsWith('/report/')) router.push('/')
}

const inExam = computed(() => route.path.startsWith('/exam/'))
const isLogin = computed(() => route.path === '/login')
const PAGE_TITLES = [
  ['/review', '复习中心'], ['/vocab', '背单词'], ['/practice', '练习'],
  ['/wrongbook', '错题本'], ['/knowledge', '知识'], ['/writing', '写作模板'],
  ['/admin', '系统管理'], ['/papers', '真题模考'], ['/goal', '备考目标'],
  ['/history', '模考记录'], ['/report', '成绩报告'],
]
const pageTitle = computed(() => {
  void route.fullPath
  const hit = PAGE_TITLES.find(([p]) => route.path.startsWith(p))
  return hit ? hit[1] : ''
})

/* 浏览器标签页标题跟随当前考试域（切到软考/会计/公考后不再写着「40 天冲刺」）。
 * 标题 = 站点名 · 页面名（页面名为空时只留站点名）。 */
watch(
  [pageTitle, track],
  () => {
    const brand = brandTitle(track.value)
    document.title = pageTitle.value ? `${brand} · ${pageTitle.value}` : brand
  },
  { immediate: true },
)
// localStorage 非响应式：借路由变化触发重算（登录/退出必然改变路由）
const isLoggedIn = computed(() => {
  void route.fullPath
  return !!localStorage.getItem('kaoyan_token')
})
const username = computed(() => {
  void route.fullPath
  return localStorage.getItem('kaoyan_username') || ''
})
const isAdmin = computed(() => {
  void route.fullPath
  return localStorage.getItem('kaoyan_is_admin') === '1'
})
function logout() {
  clearToken()
  localStorage.removeItem('kaoyan_username')
  localStorage.removeItem('kaoyan_is_admin')
  avatarMenuOpen.value = false
  router.push('/login')
}

/* 右上角头像下拉菜单（系统管理 / 退出登录）：点空白处收起 */
const avatarMenuOpen = ref(false)

/* ---- 移动端「更多」面板 ----
 * 底部 Tab 栏只有 6~7 个位置，装不下真题模考 / 备考目标 / 模考记录 / 系统管理。
 * 移动端顶栏把导航收起来后，这些页面只能靠首页卡片或头像菜单进，
 * 属于「找不到入口」——加一个「更多」入口把它们收进一张底部抽屉。 */
const moreOpen = ref(false)
const MORE_ITEMS = [
  { to: '/papers', label: '真题模考', icon: 'exam' },
  { to: '/goal', label: '备考目标', icon: 'target' },
  { to: '/history', label: '模考记录', icon: 'trend' },
  { to: '/writing', label: '写作模板', icon: 'ai', cap: 'writingTemplates' },
  { to: '/admin', label: '系统管理', icon: 'flag', adminOnly: true },
]
const moreItems = computed(() => MORE_ITEMS.filter((m) => {
  if (m.adminOnly && !isAdmin.value) return false
  if (m.cap && !caps.value[m.cap]) return false
  return true
}))
const moreActive = computed(() => moreItems.value.some((m) => route.path.startsWith(m.to)))
function goMore(to) {
  moreOpen.value = false
  router.push(to)
}
watch(() => route.fullPath, () => { moreOpen.value = false })

/* ---- 登录后引导：设目标分 + 目标院校 ----
 * 登录成功时置位一次性标记，首页加载完发现该域还没有自定义目标 → 弹设定框。 */
const GOAL_PROMPT_KEY = 'kaoyan_goal_prompt'
const goalPrompt = ref(false)
const goalRows = ref([])

/* naive-ui 主题覆盖：颜色 / 圆角 / 阴影全部取自 tokens.css，
 * 让弹窗、卡片、对话框、toast 与页面共用同一套设计语言（见 theme.js）。 */
const themeOverrides = ref(buildThemeOverrides())

onMounted(() => {
  document.addEventListener('click', () => { avatarMenuOpen.value = false })
  if (localStorage.getItem(GOAL_PROMPT_KEY) === '1') {
    localStorage.removeItem(GOAL_PROMPT_KEY)  // 一次性：刷新不再打扰
    loadGoalPrompt()
  }
})

async function loadGoalPrompt() {
  try {
    const tk = getTrack()
    const d = await api('/api/goals?track=' + tk)
    const rows = d.goals || []
    goalRows.value = rows
    // 该域没有科目 / 都已自定义过目标 → 不打扰
    if (!rows.length || rows.every((r) => r.customized)) return
    goalPrompt.value = true
  } catch { /* 静默：拉不到就不弹 */ }
}
function onGoalSaved() {
  goalPrompt.value = false
}
function goAvatarAdmin() {
  avatarMenuOpen.value = false
  router.push('/admin')
}

</script>

<template>
  <n-config-provider :locale="zhCN" :date-locale="dateZhCN"
    style="min-height:100vh"
    :theme-overrides="themeOverrides">
    <n-message-provider>
      <ToastBinder />
      <n-dialog-provider>
        <div class="shell" :class="{ 'in-exam': inExam }">
          <header v-if="!inExam && !isLogin" class="topbar">
            <div class="topbar-inner">
              <div class="brand">
                <span class="logo">考</span>
              </div>
              <span class="bar-title">{{ pageTitle }}</span>
              <nav class="nav">
                <router-link to="/">首页</router-link>
                <router-link to="/review">复习</router-link>
                <router-link v-if="caps.vocab" to="/vocab">背单词</router-link>
                <router-link to="/practice">练习</router-link>
                <router-link to="/papers">真题模考</router-link>
                <router-link to="/wrongbook">错题本</router-link>
                <router-link to="/knowledge">知识</router-link>
                <router-link to="/goal">目标</router-link>
                <router-link v-if="isAdmin" to="/admin">系统管理</router-link>
              </nav>
              <div class="right">
                <div v-if="daysLeft && caps.exam_countdown" class="exam-chip" :title="`距初试 ${daysLeft} 天`"
                  :aria-label="`距初试 ${daysLeft} 天`">距初试 <b>{{ daysLeft }}</b> 天</div>
                <div v-if="isLoggedIn && username" class="username avatar-wrap">
                  <button class="avatar-btn" :aria-expanded="avatarMenuOpen" aria-label="账号菜单"
                    @click.stop="avatarMenuOpen = !avatarMenuOpen">
                    <span class="avatar">{{ username[0].toUpperCase() }}</span>
                    <span class="u-name">{{ username }}</span>
                  </button>
                  <!-- 头像下拉：账号名 / 系统管理（admin）/ 退出登录 -->
                  <div v-if="avatarMenuOpen" class="avatar-menu">
                    <div class="av-user">
                      <span class="avatar">{{ username[0].toUpperCase() }}</span>{{ username }}
                    </div>
                    <button v-for="t in nextTracks" :key="t" class="av-item" @click="switchTrack(t)" title="切换考试类别">
                      <AppIcon name="practice" :size="16" />切到{{ TRACKS[t].short }}
                    </button>
                    <button v-if="isAdmin" class="av-item" @click="goAvatarAdmin()">
                      <AppIcon name="ai" :size="16" />系统管理
                    </button>
                    <button class="av-item av-logout" @click="logout()">
                      <AppIcon name="wrong" :size="16" />退出登录
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </header>
          <router-view />
        </div>

        <!-- 全局点击放大（SVG 图形 / 图表图片） -->
        <Lightbox />

        <!-- 登录后引导：设目标分 + 目标院校 -->
        <GoalSetupModal
          v-model:show="goalPrompt"
          :track="track"
          :goals="goalRows"
          @saved="onGoalSaved"
        />

        <!-- 移动端底部 Tab 栏 -->
        <nav v-if="!inExam && !isLogin" class="tabbar">
          <router-link to="/"><AppIcon name="home" :size="22" />首页</router-link>
          <router-link to="/review"><AppIcon name="review" :size="22" />复习</router-link>
          <router-link v-if="caps.vocab" to="/vocab"><AppIcon name="vocab" :size="22" />单词</router-link>
          <router-link to="/practice"><AppIcon name="practice" :size="22" />练习</router-link>
          <router-link to="/wrongbook"><AppIcon name="wrong" :size="22" />错题</router-link>
          <router-link to="/knowledge"><AppIcon name="spark" :size="22" />知识</router-link>
          <button class="more-btn" :class="{ on: moreOpen || moreActive }" @click.stop="moreOpen = !moreOpen">
            <AppIcon name="more" :size="22" />更多
          </button>
        </nav>

        <!-- 移动端「更多」面板：底部 Tab 栏放不下的页面（真题模考 / 备考目标 / 模考记录 / 系统管理） -->
        <div v-if="!inExam && !isLogin && moreOpen" class="more-mask" @click="moreOpen = false"></div>
        <div v-if="!inExam && !isLogin && moreOpen" class="more-sheet">
          <div class="more-h"><b>更多</b><button class="more-close" @click="moreOpen = false">✕</button></div>
          <button v-for="m in moreItems" :key="m.to" class="more-item" @click="goMore(m.to)">
            <AppIcon :name="m.icon" :size="18" />
            <span>{{ m.label }}</span>
            <span class="more-go">›</span>
          </button>
        </div>

      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>

<style scoped>
.shell { min-height: 100vh; background: #f6f7fb; }
.shell.in-exam { background: #fff; }
.dark .shell, .in-exam { background: inherit; }
.topbar { position: sticky; top: 0; z-index: 20; background: var(--card); border-bottom: 1px solid var(--line); }
/* ≥1100px：导航绝对居中于视口（弹性居中会受两侧簇宽不对称影响）；下方留 flex 居中防碰撞 */
@media (min-width: 1100px) {
  .nav { position: absolute; left: 50%; transform: translateX(-50%); }
  .right { margin-left: auto; }
}
.topbar-inner { max-width: 1480px; margin: 0 auto; padding: 0 20px; min-height: 52px; display: flex; align-items: center; gap: 12px; position: relative; }
.brand, .right { flex-shrink: 0; }
.nav { min-width: 0; }
.nav a { white-space: nowrap; }
.u-name { max-width: 90px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.brand { display: flex; align-items: center; gap: 9px; font-weight: 700; font-size: 15px; }
.logo { width: 28px; height: 28px; border-radius: 7px; background: var(--blue); color: #fff; display: flex; align-items: center; justify-content: center; font-size: 14px; }
.nav { display: flex; gap: 2px; flex: 1; justify-content: center; }
.nav a { padding: 8px 9px; border-radius: 6px; color: var(--t2); text-decoration: none; font-size: 14px; }
.nav a.router-link-active { background: var(--blue-bg); color: var(--blue); font-weight: 600; }
.exam-chip { display: flex; align-items: center; gap: 6px; background: var(--blue-bg);
  color: var(--blue-deep); font-weight: 700; border-radius: 6px; padding: 5px 12px; font-size: 13px; }
.exam-chip b { font-size: 17px; font-variant-numeric: tabular-nums; }
.right { display: flex; gap: 6px; align-items: center; }
.username { font-size: 13px; color: var(--t2); display: flex; align-items: center; gap: 7px; }
.avatar { width: 28px; height: 28px; border-radius: 50%; background: linear-gradient(135deg, #3C8DFF, #0E5FD8);
  color: #fff; display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700; }
.tabbar { display: none; }
.bar-title { display: none; }

@media (max-width: 768px) {
  .nav { display: none; }
  /* 移动端顶栏三段式：「距初试 N 天」胶囊(左，替代logo) · 页名(绝对居中) · 头像+用户名(右) */
  .brand { display: none; }
  .exam-chip {
    position: absolute; left: 20px; top: 50%; transform: translateY(-50%);
    padding: 4px 9px; border-radius: 7px; font-size: 12px; gap: 3px; white-space: nowrap;
  }
  .exam-chip b { font-size: 13px; }
  .right .ghost-btn { display: none; }  /* 退出在头像菜单里 */
  .right { margin-left: auto; gap: 10px; }
  .bar-title {
    display: block; position: absolute; left: 50%; transform: translateX(-50%);
    max-width: 50vw; overflow: hidden; text-overflow: ellipsis;
    font-size: 15px; font-weight: 600; color: var(--t1); white-space: nowrap;
  }
  .shell:not(.in-exam) { padding-bottom: calc(58px + env(safe-area-inset-bottom)); }
  .tabbar {
    display: flex; position: fixed; left: 0; right: 0; bottom: 0; z-index: 40;
    background: rgba(255,255,255,.94); backdrop-filter: blur(12px);
    border-top: 1px solid var(--line); padding-bottom: env(safe-area-inset-bottom);
  }
  .tabbar a {
    flex: 1; display: flex; flex-direction: column; align-items: center; gap: 3px;
    padding: 8px 0 6px; font-size: 12px; color: var(--t2); text-decoration: none;
    transition: color .15s;
  }
  .tabbar a.router-link-active { color: var(--blue); font-weight: 600; }
  .tabbar a.router-link-active svg { transform: translateY(-1px); }
  /* 「更多」按钮：与其他 tab 一样是图标+文字，激活时高亮 */
  .more-btn {
    flex: 1; display: flex; flex-direction: column; align-items: center; gap: 3px;
    padding: 8px 0 6px; font-size: 12px; color: var(--t2);
    background: none; border: none; cursor: pointer; font-family: inherit;
  }
  .more-btn.on { color: var(--blue); font-weight: 600; }
  .more-btn.on svg { transform: translateY(-1px); }
}

/* 「更多」抽屉（移动端）：从底部升起的一层，覆盖在 tabbar 之上 */
.more-mask {
  position: fixed; inset: 0 0 calc(58px + env(safe-area-inset-bottom)) 0;
  background: rgba(20, 24, 38, .38);
  z-index: 44; animation: more-fade .18s ease;
}
/* 抽屉停在 tabbar 上沿（不再压住 tabbar）：底部 tab 栏保持可见可点，
 * 抽屉自身不再需要给 tabbar 留 58px 空档，也就不会溢出视口下沿 */
.more-sheet {
  position: fixed; left: 0; right: 0; bottom: calc(58px + env(safe-area-inset-bottom));
  z-index: 45;
  background: var(--card); border-radius: 16px 16px 0 0;
  box-shadow: var(--shadow-pop); padding: 6px 0 10px;
  animation: more-rise .2s ease;
}
.more-h {
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 18px 8px; font-size: 15px;
  border-bottom: 1px solid var(--line-soft);
}
.more-close {
  border: none; background: transparent; cursor: pointer; font-size: 17px;
  color: var(--t3); padding: 4px 6px; border-radius: 8px;
}
.more-close:hover { background: var(--card-hover); }
.more-item {
  display: flex; align-items: center; gap: 11px; width: 100%;
  border: none; background: transparent; cursor: pointer;
  padding: 13px 18px; font-size: 14.5px; color: var(--t1); text-align: left;
  font-family: inherit;
}
.more-item:active { background: var(--card-hover); }
.more-item span:first-of-type { flex: 1; }
.more-go { color: var(--t3); font-size: 17px; }
@keyframes more-fade { from { opacity: 0 } to { opacity: 1 } }
@keyframes more-rise { from { transform: translateY(14px); opacity: .6 } to { transform: none; opacity: 1 } }
.ghost-btn { border: none; background: transparent; cursor: pointer; padding: 6px 10px; border-radius: 8px; font-size: 13px; color: #575e72; }
.ghost-btn:hover { background: rgba(128,128,128,.1); }
.avatar-wrap { position: relative; }
.avatar-btn { display: flex; align-items: center; gap: 7px; border: none; background: transparent;
  cursor: pointer; color: var(--t2); font-size: 13px; padding: 4px; border-radius: 8px; }
.avatar-btn:hover { background: var(--card-hover); }
.avatar-menu {
  position: absolute; right: 0; top: calc(100% + 8px); z-index: 60;
  background: var(--card); border: 1px solid var(--line); border-radius: 10px;
  box-shadow: var(--shadow-pop); min-width: 150px; overflow: hidden;
}
.av-user { display: flex; align-items: center; gap: 8px; padding: 11px 14px;
  font-size: 13.5px; font-weight: 600; color: var(--t1); border-bottom: 1px solid var(--line-soft); }
.av-user .avatar { width: 22px; height: 22px; font-size: 11px; }
.av-item { display: flex; align-items: center; gap: 8px; width: 100%; border: none;
  background: transparent; cursor: pointer; padding: 11px 14px; font-size: 13.5px;
  color: var(--t1); text-align: left; }
.av-item:hover { background: var(--card-hover); }
.av-logout { color: var(--bad); }
</style>
