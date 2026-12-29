import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import { installMermaid } from './mermaid'
import { loadTrackConfig } from './track.js'
import './styles/tokens.css'
import './style.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')

// 考试域配置以服务端为准（本地镜像是兜底）：科目、目标分、考试日期、功能开关。
// 拉完再同步路由守卫里的域判断（深链 /writing、/vocab 在别的域要回首页）。
loadTrackConfig().then(() => {
  router.replace(router.currentRoute.value.fullPath).catch(() => {})
})

// 结构图（题面里的 ```mermaid 围栏块）渲染：全局盯 DOM，懒加载 mermaid
installMermaid()

// PWA Service Worker（子路径部署时 scope 自动限定在 base 下）
if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
  const swUrl = (import.meta.env.BASE_URL || '/') + 'sw.js'
  navigator.serviceWorker.register(swUrl).catch(() => {})
}
