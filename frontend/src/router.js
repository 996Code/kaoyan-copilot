import { createRouter, createWebHashHistory } from 'vue-router'
import { getToken } from './api'
import { has, syncTrack } from './track.js'
import LoginView from './views/LoginView.vue'
import HomeView from './views/HomeView.vue'
import PapersView from './views/PapersView.vue'
import ExamView from './views/ExamView.vue'
import ReportView from './views/ReportView.vue'
import PracticeView from './views/PracticeView.vue'
import WrongbookView from './views/WrongbookView.vue'
import ReviewView from './views/ReviewView.vue'
import VocabView from './views/VocabView.vue'
import AdminView from './views/AdminView.vue'
import HistoryView from './views/HistoryView.vue'
import KnowledgeView from './views/KnowledgeView.vue'
import WritingView from './views/WritingView.vue'
import GoalView from './views/GoalView.vue'

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', component: LoginView },
    { path: '/', component: HomeView },
    { path: '/papers', component: PapersView, props: true },
    { path: '/papers/:subject', component: PapersView, props: true },
    { path: '/exam/:paperId', component: ExamView, props: true },
    { path: '/report/:examId', component: ReportView, props: true },
    { path: '/practice', component: PracticeView },
    { path: '/wrongbook', component: WrongbookView },
    { path: '/review', component: ReviewView },
    { path: '/vocab', component: VocabView },
    { path: '/admin', component: AdminView },
    { path: '/history', component: HistoryView },
    { path: '/knowledge', component: KnowledgeView },
    { path: '/writing', component: WritingView },
    { path: '/goal', component: GoalView },
  ],
})

router.beforeEach((to) => {
  if (to.path !== '/login' && !getToken()) return '/login'
  // 路由变化时把存储里的考试体系拉回响应式单例（多标签页 / 手动改值都能跟上）
  syncTrack()
  // 域专属页：写作模板只属于考研域，背单词只属于考研域。
  // 其他域直接深链访问时回首页，避免看到不属于当前考试体系的内容。
  if (to.path === '/writing' && !has('writing_templates')) return '/'
  if (to.path === '/vocab' && !has('vocab')) return '/'
})
