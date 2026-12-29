import assert from 'node:assert/strict'
import test from 'node:test'

// vue 的 runtime-dom 在加载时探测 document —— 先加载 vue（此时 document 未定义），
// 再补最小 DOM 桩给 track.js / memory.js 用。
await import('vue')

const store = new Map()
globalThis.document = { cookie: '' }
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
}

const { currentTrack, getTrack, setTrack, syncTrack, trackCfg, has, paperShortTitle, brandTitle, configVersion, TRACKS } =
  await import('./track.js')
const { remember, recall } = await import('./memory.js')

/** 读一个键（不存在返回 null，语义同 localStorage.getItem） */
const read = (k) => (store.has(k) ? store.get(k) : null)

test('setTrack updates the reactive track singleton', () => {
  setTrack('gongkao')
  assert.equal(getTrack(), 'gongkao')
  assert.equal(currentTrack.value, 'gongkao')
  assert.equal(trackCfg().name, '公务员考试')
  setTrack('kaoyan')
  assert.equal(currentTrack.value, 'kaoyan')
})

test('memory keys are namespaced by exam domain', () => {
  setTrack('kaoyan')
  remember('pf_session', { idx: 3 })
  setTrack('gongkao')
  remember('pf_session', { idx: 9 })
  assert.deepEqual(recall('pf_session'), { idx: 9 })
  assert.ok(store.has('ky_mem_kaoyan_pf_session'))
  assert.ok(store.has('ky_mem_gongkao_pf_session'))
  // 切回考研，取回的是考研自己的那份
  setTrack('kaoyan')
  assert.deepEqual(recall('pf_session'), { idx: 3 })
})

test('legacy unscoped keys migrate into the kaoyan namespace only', () => {
  store.clear()
  setTrack('kaoyan')
  store.set('ky_mem_pf_state', JSON.stringify({ subject: 'gz199' }))
  assert.deepEqual(recall('pf_state'), { subject: 'gz199' })
  // 已迁移：旧键清掉，新键落到 kaoyan 命名空间
  assert.equal(read('ky_mem_pf_state'), null)
  assert.equal(read('ky_mem_kaoyan_pf_state'), JSON.stringify({ subject: 'gz199' }))
  // 其他域不继承这批历史数据
  setTrack('chuji')
  assert.equal(recall('pf_state', null), null)
})

test('a domain-scoped value wins over the legacy key', () => {
  store.clear()
  setTrack('kaoyan')
  remember('pf_state', { subject: 'en2' })
  store.set('ky_mem_pf_state', JSON.stringify({ subject: 'gz199' }))
  assert.deepEqual(recall('pf_state'), { subject: 'en2' })
  // 旧键被消费后清掉
  assert.equal(read('ky_mem_pf_state'), null)
})

test('syncTrack pulls an externally changed domain back into the singleton', () => {
  setTrack('kaoyan')
  // 模拟另一个标签页改了 localStorage（cookie 未写）
  store.set('kaoyan_track', 'chuji')
  document.cookie = ''
  assert.equal(syncTrack(), 'chuji')
  assert.equal(currentTrack.value, 'chuji')
  setTrack('kaoyan')
})

test('feature switches follow the domain', () => {
  setTrack('kaoyan')
  assert.equal(has('vocab'), true)
  assert.equal(has('ai_paper_gen'), true)
  setTrack('gaoxiang')
  assert.equal(has('vocab'), false)
  assert.equal(has('ai_paper_gen'), false)
  assert.equal(has('kp_mastery'), true)
  setTrack('kaoyan')
})

test('paperShortTitle labels real papers as 真题 and mock papers by name', () => {
  // 真题：年份开头 → 「年份 + 科目 + 真题」
  assert.equal(
    paperShortTitle({ name: '2024年上半年 案例分析', year: 2024, subject_code: 'gaoxiang', source: 'ruankao' }),
    '2024 高项真题'
  )
  // 模拟/练习卷：没有年份前缀 → 用卷名，**不能**标成「真题」
  assert.equal(
    paperShortTitle({ name: '案例分析模拟题', year: 2026, subject_code: 'gaoxiang', source: 'ruankao' }),
    '案例分析模拟题'
  )
  assert.equal(
    paperShortTitle({ name: '案例分析章节练习', year: 2026, subject_code: 'gaoxiang', source: 'ruankao' }),
    '案例分析章节练习'
  )
  // AI 卷
  assert.equal(paperShortTitle({ name: 'whatever', year: 2026, subject_code: 'gz199', source: 'ai' }), 'AI 模拟卷')
})

test('brandTitle：考研标签页不再写死「40 天冲刺」（天数由倒计时按考试日算，标签页不报假数）', () => {
  assert.equal(brandTitle('kaoyan'), '考研助手 · 冲刺')
  assert.equal(brandTitle('gaoxiang'), '备考助手 · 软考高级资格')
  assert.equal(brandTitle('chuji'), '备考助手 · 会计职称')
  assert.equal(brandTitle('gongkao'), '备考助手 · 公务员考试')
})

test('trackCfg 让 computed 自动订阅「服务端配置已覆盖」：configVersion 一变就重算', async () => {
  // 首帧拿到的是离线兜底；/api/tracks 回来覆盖 hero 后，依赖 trackCfg 的 computed 必须跟着刷新
  // （移动端首页 hero 曾停在兜底的「考研备考」，服务端其实下发了「距 2028 考研初试」）
  const { computed } = await import('vue')
  const hero = computed(() => trackCfg('kaoyan').hero)
  assert.equal(hero.value, '考研备考')
  TRACKS.kaoyan.hero = '距 2028 考研初试'
  configVersion.value += 1
  assert.equal(hero.value, '距 2028 考研初试')
  TRACKS.kaoyan.hero = '考研备考' // 复原，别影响其它用例
  configVersion.value += 1
})
