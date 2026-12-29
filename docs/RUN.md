# 考研助手 · 运行手册

## 容器化部署（推荐，一键）

### 服务器首次部署

```bash
# 服务器上（需已配置 GitHub 私钥）
cd /data && git clone git@github.com:996Code/kaoyan-copilot.git kaoyan-copilot/src
cd kaoyan-copilot/src

# 写 backend/.env（数据库指向现成 PG 容器；按实际改账号密码/地址）
cat > backend/.env <<'EOF'
DATABASE_URL=postgresql+psycopg://llm:<pass>@postgres:5432/kaoyan
AUTH_USERNAME=admin
AUTH_PASSWORD=<你的密码>
EXAM_DATE=2026-12-19
WORDS_PER_DAY=50
EOF

# 一键部署（容器加入 PG 所在的 docker 网络，挂载原卷切片）
HOST_ASSETS_DIR=/data/kaoyan-copilot/data/assets \
NETWORK=llm-modeler_default PORT=28080 bash deploy.sh
```

### 日常更新

```bash
cd /data/kaoyan-copilot/src && git pull && \
HOST_ASSETS_DIR=/data/kaoyan-copilot/data/assets NETWORK=llm-modeler_default PORT=28080 bash deploy.sh
```

部署流程：构建镜像 → 导入数据库初始化 SQL（幂等）→ 停掉旧容器 → 启动新容器 → 健康检查 → 软考四科管线 → 拉配图。
数据库连接读 backend/.env（localhost 自动转 host.docker.internal；容器网络内直接写容器名）。

### 子路径反代（nginx /kaoyan/ 前缀）

系统原生支持部署子路径：backend/.env 加 `APP_PREFIX=/kaoyan`，部署时传 `APP_PREFIX=/kaoyan VITE_BASE=/kaoyan/`，
nginx 99 端口 conf 增加（保留前缀透传 + SSE 支持）：

```nginx
location ^~ /kaoyan/ {
    proxy_pass http://127.0.0.1:28080/kaoyan/;
    proxy_set_header Host $http_host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_buffering off;
    proxy_read_timeout 300s;
    proxy_http_version 1.1;
    proxy_set_header Connection '';
}
```

线上：https://code.996code.top:99/kaoyan/ 。注意部署时 APP_PREFIX/VITE_BASE 必须成对传（deploy.sh 会把空 APP_PREFIX 注入容器覆盖镜像默认值）。
真题数据**不再需要手动迁移**：四个考试域的题库/卷子/考点/词汇已固化为 `backend/data-sql/` 下按域/表/分片拆开的明文 INSERT（随 git 走），`deploy.sh` 启动站点前自动灌库（见下文「数据库初始化 SQL」）。空库从 clone 到可答题约 10 秒，不用 `pg_dump`、也不依赖 `data/raw`。

### 服务器 PG 归一（2026-11-09）

服务器只有一个 PG：容器 `postgres`（pgvector/pgvector:pg16，双网络 base_996_network + llm-modeler_default，端口 5432，数据卷 /data/postgres/data）。承载全部库：new_api / accounting_assistant / sub2api / llm_modeler / kaoyan。角色：postgres（new-api 等）、llm（llm_modeler + kaoyan，密码见 llm-modeler 原配置）。旧的 postgres:15-alpine 与 llm-modeler-postgres 已删除（备份 dump 在 /data/postgres-migration-backup/）。

数据库连接优先级：环境变量 `DATABASE_URL` > `backend/.env` 的 `DATABASE_URL`（线上 PG 配这里）> 兜底 `host.docker.internal:5432`。`.env` 里写 `localhost` 会自动转换为 `host.docker.internal`（容器内 localhost 指向容器自身）。

```bash
PORT=3000 ./deploy.sh                 # 换宿主机端口
DATABASE_URL=postgres://... ./deploy.sh  # 临时覆盖数据库
docker logs -f kaoyan-copilot         # 看日志
```

说明：`data/assets`（原卷切片/图表）不入镜像，部署脚本检测到目录会自动只读挂载进容器。

## 本地启动（开发模式）

```bash
# 1. 后端（同时服务 API 与前端构建产物；--host 0.0.0.0 支持局域网访问）
cd backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# 2. 打开 http://localhost:8000 （局域网 http://<本机IP>:8000）
#    多用户：页面自行注册账号；初始管理员 admin/kaoyan2026（.env 的 AUTH_USERNAME/AUTH_PASSWORD）
```

## 系统管理（仅 admin 可见）

登录 admin 账号后顶栏出现「系统管理」：

- **用户管理**：每用户的模考场次/作答数/正确率/待巩固错题/记忆卡/已学词/最近活跃；重置密码；删除用户（**级联清理其全部个人数据**，题库等公共数据不动，管理员账号不可删）
- **LLM 配置**：接口地址 / API Key（打码显示，留空不改）/ 模型名，保存后**立即生效无需重启**，附带「测试连接」；AI 讲解与主观题批改共用此配置，讲解结果按题缓存多用户共享
- **系统统计**：用户/试卷/题目/词汇/模考/作答/记忆卡/AI 缓存总量

## 开发模式（改前端代码时）

```bash
# 后端
cd backend && .venv/bin/uvicorn app.main:app --port 8000 --reload

# 前端热更新（另开终端，自动代理 /api 与 /paper-assets 到 8000）
cd frontend && npm run dev
# 访问 http://localhost:5173
```

## 重建数据（幂等）

```bash
cd backend
.venv/bin/python -I scripts/create_tables.py        # 建缺失表（不动已有数据）
.venv/bin/python -I scripts/reset_tables.py         # ⚠️ 清空重建全部表
.venv/bin/python -I scripts/import_english2.py      # 英二 17 套（增量单套：传参如 2026-2）
.venv/bin/python -I scripts/import_guanzong.py      # 管综 18 套
.venv/bin/python -I scripts/import_vocab.py         # 词汇 5530
.venv/bin/python -I scripts/import_gaoxiang.py      # 软考高项（ruankao 题库→综合知识/案例/论文三块卷；--reset 重导）
.venv/bin/python -I scripts/import_cnitpm_docx.py --docx ../data/raw/cnitpm/2018a.docx --term "2018年上半年"   # 信管网 DOCX 补缺题（2018上/下、2019上已导）
.venv/bin/python -I scripts/import_awesome_md.py --md "../data/raw/awesome-ruankao/真题/信息系统项目管理师/2024年上半年/综合知识.md" --term "2024年上半年"   # awesome md 合集补卷（2024 合集 75 题已导）      # 软考高项（ruankao 题库→18 真题卷/3686 选择/445 案例/64 论文/129 考点；--reset 重导）
.venv/bin/python -I scripts/apply_answer_verdict.py # 答案裁决修正（26 处）
.venv/bin/python -I scripts/verify_data.py          # 数据对账校验
.venv/bin/python -I scripts/crosscheck_gz_answers.py# 管综答案交叉校验
.venv/bin/python -I scripts/fix_en2_2026_dup.py     # 清理历史重复导入的英二题目（幂等）
.venv/bin/python -I scripts/migrate_timezone.py     # 库会话时区设为 Asia/Shanghai（新环境必跑）
.venv/bin/python -I scripts/backfill_structured_analysis.py --limit 200   # 离线预生成结构化解析（核心考点/易错点/选项逐项），幂等可续跑，只处理缺失题；全量约 1889 题建议 nohup 挂后台分批跑
```

软考域与高项的重建入口另见「软考四科数据管线」与「高项客观卷」两节；
`verify_gaoxiang_papers.py` 是高项卷面体检（案例分值合计 / 论文满分 / 孤儿作答记录）。

注意：`reset_tables.py` 后需按顺序重跑全部导入；日常只跑 `verify_data.py` 即可。
**不想逐个跑导入脚本**：直接灌 `backend/data-sql/`（见下一节），10 秒得到与本地完全一致的四个域数据。

> 注意：`data/raw`（真题快照）与 `data/assets`（原卷切片/图表）不进 git 仓库。clone 后若要**重新导入/改题**，需自备真题数据放入 `data/raw/` 再按上方「重建数据」执行；若只是**部署站点**，用 `backend/data-sql/` 即可（不依赖 `data/raw`，assets 另见「配图素材」）。

## 数据库初始化 SQL（四个考试域的数据基线）

题库/卷子/考点/词汇/知识卡固化为**可读的 INSERT 语句**（不是 `pg_dump` 的 COPY 段），放在 `backend/data-sql/`，按「域目录 → 表文件 → ~8 MB 分片」三级拆开，全部明文入库（约 235 MB、58 个文件；git 自己会压缩，pack 体积与 .gz 相当，但文件可读、可 grep、可 diff）：

```
backend/data-sql/
  schema.sql                      建表 + 索引（从 SQLAlchemy 模型生成，与代码同源）
  0_shared/                       科目 / 模块 / 词汇 / 知识卡（跨域共享）
    10_subjects.sql  20_modules.sql  30_words.sql  40_knowledge_cards.sql
  1_kaoyan/  2_gaoxiang/  3_chuji/  4_gongkao/     四个考试域，一域一目录，目录内同一套文件名：
    10_question_groups.sql        题组（含材料）      公考 41.7 MB → 6 片
    20_questions.sql              题目                公考 137 MB → 17 片（20_questions.p01.sql … p17）
    30_knowledge_points.sql       考点
    40_papers.sql                 卷
    50_paper_sections.sql         分区
    60_paper_questions.sql        卷内挂题
    70_question_knowledge_point.sql  题目↔考点
  README.md                       布局 + 每表行数/文件数/体积
```

| 域 | 题目 | 卷 | 考点 |
|---|---|---|---|
| 考研 | 1,905 | 40 | 87 |
| 软考高项 | 10,966 | 309 | 630 |
| 会计职称 | 7,383 | 56 | 1,050 |
| 公务员 | 54,555 | 1,670 | 12,084 |

设计口径：

* **序号即导入顺序**：目录名/文件名前的两位数字决定顺序，按名字排序就能导（分片 `pNN` 两位补零，`p02` 排在 `p10` 前）。共享表先于各域（题目引用模块）；域内按外键依赖 `question_groups → questions → knowledge_points → papers → paper_sections → paper_questions → question_knowledge_point`。四个域互相独立。
* **分片只在 INSERT 语句边界切**：单条 INSERT ≤ 200 行且约 ≤ 1 MB，所以单个文件 ≤ ~8.4 MB。
* **幂等**：每条 INSERT 以 `ON CONFLICT DO NOTHING` 收尾（不带冲突目标，主键或任何唯一键撞上都跳过），重复导入不报错、不覆盖已有数据；带 id 的表在**最后一个分片**末尾 `setval` 到 `MAX(id)`，之后新建题目/卷子不会主键冲突。
* **考点自引用外键**：`knowledge_points.parent_id` 的父 id 恒小于子 id（SERIAL 插入顺序），按 id 排序即父先于子，分片后跨文件也不撞外键；导出时校验，万一不成立自动退回拓扑序。
* **JSONB 列**按模型类型识别并 JSON 编码——标量字符串 `answer='D'` 必须写成 `'"D"'::jsonb`，否则 Postgres 会把 `D` 当 JSON 解析报错。
* **确定性输出**：文件里不写导出日期等易变信息 → 数据没变的文件重导后**字节不变**，git 不产生无谓 diff（已实测两次导出 md5 全等）。
* **不含敏感与个人数据**：`users`（口令哈希）、`system_settings`（含 `llm_api_key`）、作答/错题/复习卡/模考记录/目标/收藏/AI 缓存一律不导出。管理员账号由 `AUTH_USERNAME/AUTH_PASSWORD` 建，LLM 配置在系统管理页填。
* `.dockerignore` 排除整个目录（构建上下文不带 235 MB）；`deploy.sh` 用只读挂载喂给一次性容器。

导入（任意机器，只要能连到目标库）：

```bash
cd backend
DATABASE_URL=postgresql+psycopg://user:pass@host:5432/kaoyan \
  .venv/bin/python -I scripts/import_data_sql.py              # 全部：schema + 共享 + 四域（空库 ~10 秒）
DATABASE_URL=... .venv/bin/python -I scripts/import_data_sql.py --only kaoyan   # 只导某些域
```

`deploy.sh` 在**构建镜像之后、停旧容器之前**自动跑一次（一次性容器 + 只读挂载 `backend/data-sql`），所以导入失败不影响正在跑的站点；`SKIP_DATA_SQL=1` 跳过。**整次导入放在一个事务里**（每个文件一条 Query 消息，不开 autocommit，最后统一 commit）：任何文件失败 → 整体回滚，连建表都回滚，库保持导入前的样子，不会留半截数据（已用坏文件演练验证）。

**改了数据之后要重出 SQL**（服务器以 git 里的文件为准）：

```bash
cd backend && .venv/bin/python -I scripts/export_data_sql.py   # ~7 秒；整目录重写并清掉旧分片
git add backend/data-sql && git commit -m "数据：重出初始化 SQL" && git push
```

导出前会清掉 `schema.sql`/`README.md`/序号目录再重写——分片数变少时残留的旧分片会被导进去，所以不能只覆盖不清理。

对拍口径（审计脚本放 /tmp，勿入库）：逐表 `md5(string_agg(md5(to_jsonb(x)::text), '' ORDER BY pk))` 比 live 库与导入库。
注意要用 `to_jsonb(x)::text` 而不是 `x::text`——线上库有些列是后来 `ALTER TABLE` 补的，物理列序与模型不同，`x::text` 会误报；`to_jsonb` 的键按字母序，与列序无关。
另外读 SQL 文件必须 `newline=""`：Python 文本模式默认做 universal newlines，会把题干里的 `\r\n` 吞成 `\n`（服务端本身保留裸 CR）。
分片预算要按 **UTF-8 字节**算：`StringIO.tell()` 返回的是字符数，中文 3 字节/字，按它比预算会让文件超 2~3 倍。

**软考四科管线与 SQL 的关系**：SQL 是四域的**基线快照**；`import_soft_exams.py --pipeline` 仍在其后照跑（幂等，~30 秒），保证分析师/架构师/网规师/规管师四科以 fixtures 为最新口径。两者都幂等，顺序无关。

### 已有库怎么灌（目标库不是空库时）

初始化 SQL 带显式 id，前提是**目标库为空、或 id 空间与导出库一致**。从旧版本升级、或服务器上已有由管线建好的域时，先比对再导，不要直接导全部：

1. **比对 id 空间**：拉目标库各表 id（subjects / modules / questions / groups / papers / sections / paper_questions / knowledge_points），与 `data-sql/` 解析出的本地 id 逐表比：重叠 id 是否指向同一实体（模块比 code、卷比 year+name），哪些表零重叠。
2. **零重叠的域直接导；目标库已有的科目/域跳过**：`scripts/select_data_sql.py --skip-subjects <本地科目id,逗号分隔> --domains <域>` 组装子集目录（排除这些科目**及其模块**——模块外键指向它们，不排除会整次导入失败；同 code 的科目硬灌还会重复），再 `import_data_sql.py --dir <子集目录>`。
3. 导入器会先 `ensure_schema()` 补列（老结构库也能导）。这类服务器的 `backend/.env` 要写 **`SKIP_DATA_SQL=1`**，否则每次 `deploy.sh` 自动灌库都会撞 id 报警（事务回滚、无害，但每次都刷警告）。
4. **序列不随事务回滚**：导入回滚后文件里的 `setval(…, MAX(id))` 仍生效（不往回拨，无害），之后管线 `nextval` 拿到的 id 会接着走——比对区间时要把这点算进去（本次就是因此让管线建出来的软考四科落在 15–18，反而与本地 4–14 零冲突）。
5. 改动前先 `pg_dump` 一个恢复点；灌完做完整性检查：重复模块 code、同科目同年同名卷、分区模块与卷科目不一致（跨域串挂）、题目引用不存在的模块/题组、挂题引用不存在的题——全部应为 0。

**2026-12-29 服务器迁移记录**（192.168.3.110，main `d1416d6` → `848095b`）：服务器库原只有考研 + 高项（管线建，questions ≤ 9167）。
比对结论：**会计 / 公考所有表零重叠** → `select_data_sql.py --skip-subjects 3,11,12,13,14 --domains chuji,gongkao` 灌入（6 秒）；**考研跳过**（服务器 1,893 题与本地同源，本地多出的只是 AI 模拟卷，且其 paper id 90–93 在服务器上是高项卷）；**高项 / 软考四科交给管线重建**。
注意：管线在服务器上建出的软考四科是 **subjects 15–18 / modules 154–207 / KPs 13,400+**，与本地（11–14 / 50–153 / 266+）**永久不同**——以后往这台服务器重导必须继续排除它们，或改成带 id 重映射的合并导入。
终态：14 科目 / 74,232 题 / 2,046 卷；用户数据原样（3 用户 / 19 模考 / 118 错题 / 99 作答）；完整性检查全 0；API 出题验证通过（行测 126、初级会计 55、分析师 75、英二 48）。
恢复点 `/data/kaoyan-copilot/db-snapshots/kaoyan-20261229-215648.sql.gz`；本次用的脚本与日志在 `/data/kaoyan-copilot/ky_*.sh|py`、`update-20261229-*.log`。

## 软考四科（分析师/架构师/网规师/规管师）数据管线

四科的数据是**一条有序管线**产出的，不是单个脚本 —— 少跑一步，服务器上的数据
就与本地差一截（口径不同 / 图挂不上 / 多空没归属）。管线入口：

```bash
cd backend
.venv/bin/python -I scripts/import_soft_exams.py --pipeline                # 完整重建（幂等，~30 秒）
.venv/bin/python -I scripts/import_soft_exams.py --pipeline --only analyst  # 只跑一科
```

管线 12 步（`app/core/soft_pipeline.py`）：原始导入 → 案例卷重建 → 论文清洗 →
一题多空归属（上游标记 / fixtures / DB 归组 / 人工裁决）→ 长材料抽题组 →
转录附件归位 → 同卷去重 → 卷内重排 → 噪声清洗 → rubric 回填 → 配图本地化。

**数据源**：`scripts/fixtures/ruankao_{analyst,architect,network,planner}.json`
（随 git 走，含真题 + 客观模拟卷）；本地有 `data/raw/ruankao/data/` 时优先用本地
（更新版本）。服务器上没有 `data/raw` → 自动用 fixture → **部署全自动**。

`deploy.sh` 已在容器启动后自动跑一次该管线（`SKIP_DATA_PIPELINE=1` 可跳过）。

**固化产物**（改数据后需重出）：

```bash
.venv/bin/python -I scripts/export_soft_exam_fixtures.py   # 题库 → fixtures/ruankao_*.json
.venv/bin/python -I scripts/export_soft_rubrics.py         # 逐题采分点 → fixtures/soft_rubrics.json
```

**人工裁决表**：`scripts/fixtures/soft_multiblank_verdicts.json`
（自动规则判不出/判出冲突的一题多空归属；口径见 `app/core/soft_multiblank_verdict.py`）。

表结构（schema 2）有两种值：

| 形态 | 含义 |
|------|------|
| **整数** | 只定空位归属：`0` = 本题答第 1 个空，其余空显示「（不作答）」 |
| **对象** | `{blank, stem, options, answer, evidence, reason}` —— 除空位归属外，还修正**题面 / 选项组 / 答案** |

对象形态是给「**选项与答案对不上**」那类题准备的（如架构师 2024 下半年第 1 题：
原卷两个空、给两组选项（答案 B、D），上游题库只存了第二空那组选项却配了第一空的答案字母 B
→ 学生按题目理解选「机密性」被判错，选 B 也不对）。这类题自动规则全都判不出来
（题面被上游洗掉了「选项（第N空）」尾标），只能按**原卷**人工核定，
并把选项组 + 答案 + 题面一起修正。

当前规模：**1106 条**（6 条整数 + 1100 条对象；对象里 558 条带题面、577 条带答案、
116 条带选项组、636 条带证据来源、48 条带空位归属）。落库入口是管线第 6b 步
（`apply_verdicts()`，幂等 —— 跑第二遍 0 改动）。

**空位口径（两套，别混用）**：软考裁决表用 `◻`（待答的空）与 `⊘`（同一道原题里
**别的空**、本题不作答）**区分**；「（ ）」= 本题要答的空，「（不作答）」= 兄弟空。
前端只在题面含「（不作答）」时才把唯一的「（ ）」高亮并补一句说明
（`frontend/src/noask.js`）—— 数据层不改写，因为「唯一的（ ）+ 其余（不作答）」
正是多空脚本的**幂等判据**，改了脚本就会重算。

### 软考卷成员同步

导入客观卷时只在**卷不存在**的那一次挂题 → 卷建好后题库变了（补题 / 删题 /
重复题被收敛）卷里不会跟着变。实测踩过：网规 2013 下半年少第 9 题、
2023 下半年少第 64 题 —— 这两道不是重复题，而是**同一道大题的两个空位**
（题面与答案都不同），被旧的同卷去重脚本当成冗余副本摘成了孤儿题。

```bash
.venv/bin/python -I scripts/sync_soft_paper_membership.py            # 审计
.venv/bin/python -I scripts/sync_soft_paper_membership.py --apply    # 落库
```

口径：孤儿题若（题干指纹 + 选项文字集合 + 答案文字）与卷里已有的题**完全一致**
→ 是真重复，**不挂**；否则**挂进卷**补齐；最后按原卷题号重排 `sort`（1..N 无空洞）。

## 公考多选题：少选计分口径

客观题判分只有一个入口（`app/core/grading_objective.py`），少选给多少分由
题目 `raw.partial_credit` 决定，三档：

| 值 | 含义 | 得分 |
|---|---|---|
| `false` / `"none"` | 少选不得分 | 0 |
| `"proportional"` | 少选按比例得分 | 选中的正确项数 ÷ 正确项总数 |
| `true` / `"half"` / 缺省 | 少选给一半分（历史默认） | ½ |

**口径不能猜**：公考行测的不定项选择题，各卷卷面说明写得很清楚 ——
上海/北京/湖南卷「多选、少选或错选均不得分」，天津选调卷「少选按比例得分」。
不落到题目上 = 学生按官方规则作答却被判错（成绩对不上真题答案）。

```bash
.venv/bin/python -I scripts/fix_gongkao_multi_choice_grading.py            # 审计
.venv/bin/python -I scripts/fix_gongkao_multi_choice_grading.py --apply    # 落库
```

脚本按「源卷卷面说明 → 官方模块 → 题号区间 → 每道题」判定，口径写进
`raw.partial_credit`（附 `raw.partial_credit_source` 留痕来源卷）。
实测行测 785 道多选题：**657 道不得分**（上海/北京/湖南等卷）、
**45 道按比例**（天津 2016/2017/2018 选调）、83 道源卷未写明细则（保持历史口径，待人工核）。
`import_gongkao.py` 也按同一规则在导入时写入，重导不会冲掉已定口径。

> 会计职称域（初级/中级）官方细则（「每选对一个正确选项得 0.5 分」）**尚未取到官方原文**
> → 暂按历史默认（一半分）走，取到原文后再改口径。

## 高项客观卷：重建 / 裁决 / 去重的口径

高项「综合知识」卷是**多源合并**的产物（ruankao 题库 / 信管网 docx / 老师扫描件 OCR /
awesome md / extra fixture）→ 同一道题在不同源里各存一份，落进卷里就成了
「题面一字不差、答案不同」的两道题（学生无论选哪个都有一道是错的）。
所有者脚本：`backend/scripts/rebuild_gaoxiang_objective_papers.py`（幂等，带 `--dry`）。

### 答案裁决表（schema 3）

`backend/scripts/fixtures/gaoxiang_answer_verdicts.json`，**35 条**。
每条形如 `{answer, answer_text, fingerprint, reason, source, question_id, upstream_answer, anchor}`：

* **生效键是 `fingerprint`（题干归一化指纹）**，`期次|题号` 只作**兜底与留痕**。
  原因：题号在重建时是**重新分配**的（`_pick_number` 取簇内众数 + 撞号顺延），
  上游聚类一变「期次|题号」就指向另一道题 —— **实测 35 条裁决里 23 条键漂移**。
  题干指纹稳定（题干文字不变就不变）→ 用它匹配。
* 匹配时**必须再按期次限定**：模拟卷（章节练习）里可能有题面一字不差的题
  （实测 2020 下半年「软件测试」那题在「章节练习」里也有），不能误改。
* 裁决**优先于任何来源的答案**；命中后清掉 `answer_disputed` 标记。
* 落库脚本：`backend/scripts/apply_gaoxiang_verdicts_by_fp.py`（按指纹 + 期次）。

### 兄弟题判据（`_is_sibling`）为什么必须收紧

上游把「一道大题的两个空」拆成两条 Question 时，两条**各只留一个空**，
另一个空的答案被**写死在题干里**：

    #13「…评估和改进一个过程是提高（ ）的一种手段。」            答案 A（产品质量）
    #14「…评估和改进一个过程是提高产品质量的一种手段，并据此成为提高（ ）的一种方法。」答案 B（使用质量）

判「兄弟题」要同时满足：同卷 + 骨架相似 ≥0.90 + **答案文本不同** + 选项组能一一对应
+ **一方答案的文字出现在另一方题干里**（`_answer_written_in_stem`，真兄弟才有这个特征）。

**最后那条是保险**：少了它，「同一道题的两个来源副本」也会被判成兄弟题 →
两份都留在卷里。收紧前实测误判 **8 组**（干系人管理 / 软件测试 / 变更初审 /
企业战略 / 信息系统规划的工具 / 系统规划 / 规划沟通 / 控制范围）。

空数相同的情况另有一条判据 `_blank_roles_swapped()`：两条的「（ ）」与「（不作答）」
**正好对调**才是兄弟（2021 上半年 46/47），角色相同 = 副本。

### 卷内同题副本清理

```bash
.venv/bin/python -I scripts/dedupe_gaoxiang_same_question_dups.py   # 逐字相同（选项文字集合一致）
.venv/bin/python -I scripts/dedupe_gaoxiang_near_dup_questions.py   # 选项有 OCR 噪声差异的近副本
```

第二条的判据（保守，只删有把握的）：

1. 同一份卷 + 题干归一指纹相同（**区分空位角色**「（ ）」↔「（不作答）」）；
2. 两份的选项**语义一一对应** —— 用 rebuild 的 `_opt_map()`（专治 OCR 噪声：
   截短、读错字、全半角、标点差异），逐字比不出来的用它比；
3. **空位角色不是互换** —— 互换的是「同一道大题的两个空」（合法，必须都留）；
4. 答案按**选项文字**比（不同源的同一道题选项顺序可能不同 → 字母不能直接比）：
   语义相同 → 纯冗余，删较差的那份；语义不同 → **真冲突**，不自动删只报告；
5. 留哪份：题干/选项**更完整**的（噪声少、选项总字数长），同分则留**题号更小**的。

实测：39 组学生看得见的重复 → 删 34 道（近副本）；另有 5 组选项**确实不同**
（模板共用题干的不同题，如「网络逻辑结构设计的内容不包括（ ）」三科各配不同选项）→ 全部保留。

### 题号口径（重要）

高项客观卷的 `Question.number` 是**重建时重新分配**的题号（簇内众数 + 撞号顺延），
**不是原卷题号**。三个上游的号含义各不相同：

| 来源 | 号的含义 |
|------|----------|
| `data/raw/awesome-ruankao/真题/信息系统项目管理师/**/*.md` | **原卷题号**（头部声明批次） |
| `data/raw/cnitpm/*.docx`（信管网整理） | **原卷题号** |
| `itpm.json` 的 `questionNo` | 题库**内部序号** |
| cnitpm docx 解析出的 `no` | 文档内**序号** |

两个权威源（awesome md / cnitpm docx）互不冲突（实测同题同号 0 冲突），但**对不上库内的题**：
2025 上半年第 2 批次的原卷 75 题里有 **21 道压根不在库里**（上游截断丢的，见下）。
强行改号会产生 **43 处同号冲突** + **89 处定不下来的**（`scripts/fix_gaoxiang_paper_numbers.py`
审计输出）→ 净效果更差。

**结论：不改号，保留重建口径**（卷内序号 `pos` 才是学生看到的「第 N 题」，
前端优先用 `pos`，见 `frontend/src/components/QuestionItem.vue`）。
真要按原卷号对齐，先补齐上游丢的题（见下），再改。

### 已知缺口

* **上游截断丢题**：重建按「每卷 75 题」截断，超出的簇被挤出卷面。
  实测 **13 张卷**有截断，合计丢 **163 簇**，其中 **113 簇由 itpm 真题支撑**；
  最严重的是 2017 下半年（丢 26 簇 / itpm 真题 23）与 2025 上半年第 2 批次（丢 23 / 17）。
  按 awesome md 与库内指纹对拍：2025 上半年第 2 批次原卷 75 题有 **21 题**在库里找不到，
  2021 下半年 **32 题**、2024 上半年第 1 批次 **4 题**同样对不上。
  补齐需要把上游题库补全后重跑 rebuild。
* **多空未归一化**：现库软考域 69 道客观题是「两个空都待答」（◻◻），
  其中 **50 道入卷可见**；但 **68 道选项本身就是组合值**（一个选项同时填两个空，
  如「产品文档 管理文档」）→ 那是**一道题两个空**，合法，不该拆。
  真正需要归一化的只有 1 道（规管 2018 上半年第 8 题，「下图 teach( ) 是（ ）」），
  外加 8 道题干里混着原卷题号 / 材料编号的题（已被 `parse_blanks` 排除表格区与题号）。
* **`verify_data.py` 的 15 项 FAIL** 全部来自**写死的旧期望值**（英二 / 管综的题数与
  分区数是扩展前的数字）+ 「analysis 为空 2619」（缺解析的是软考与公考域的客观题，
  客观题本就不带解析）。与本轮改动无关。

## 配图素材（data/assets/）

案例计算题的表格/网络图、公式图选项，原卷里都是**图片**；前端只放行 `/paper-assets/`
与 `data:` 开头（见 `frontend/src/markdown.js`），外链图一律不渲染 → 必须本地化。

素材**不入 git**（`data/assets/` 在 .gitignore），按需拉取：

```bash
cd backend
.venv/bin/python -I scripts/fetch_soft_images.py       # 软考四科（414 张）
.venv/bin/python -I scripts/fetch_gaoxiang_images.py    # 高项（119 张，源在 GitHub raw）
.venv/bin/python -I scripts/fetch_soft_images.py --dry # 只探测不写入
```

* **出口自适应**：代理可用就走代理，否则直连（`app/core/fetch_net.py`）。
  代理地址取 `SOFT_FETCH_PROXY` > `HTTPS_PROXY` > `HTTP_PROXY`；
  都没配时只有本机 7897 端口确实可达才用内置的 Clash 代理。
  服务器上没有 Clash → 自动直连（境内镜像站 rkpass/chaiding/lightsoft/qicoder 直连实测 200）。
* **有效性按内容判，不按体积**（`app/core/image_probe.py`）：只有「压根不是图片」
  （HTML 错误页 / 404 页）才算失败。原先的「< 1200B / 1500B = 占位图 → 丢掉」
  会误伤合法小图 —— 实测高项案例答案里的行内数学符号图只有 18×39（399B），
  soft 域最小的一张是 90×27（568B），被丢掉 → 服务器上落不下来 → 页面裂图。
* **公式图**（原卷的选项就是一张公式图片，来自 qicoder 原卷页）的来源不在
  `ruankao_*.json` fixture 里 —— 单独记在 `scripts/fixtures/soft_image_sources.json`
  （站内文件名 → 上游 URL，21 条），拉图脚本会一并取。
* **文件名口径**：`sha1(规范化 URL)` 前 16 位 + 原扩展名（`app/core/soft_assets.py`）——
  同一张图永远同一个文件名，重建题目时路径不变。
* `deploy.sh` 已接上这一步（`SKIP_ASSET_FETCH=1` 可跳过）：用**一次性容器**跑
  （主容器的 `/app/data/assets` 是只读挂载，一次性容器挂成可写），
  图落到宿主的 assets 目录，下次部署直接复用（已存在的跳过 → 幂等）。
  高项图源在 GitHub raw，服务器拉不动时从本地把 `data/assets/ruankao/` 同步过去。

### 行内公式图（公考域，量最大的一类）

公考行测/申论的原卷把**行内公式做成了小图片**，并写在句子中间：

    若小张、小李2人中至少有1人签约的概率是
    <img flag="tex" src="…/formula-fd5e1f161d7360e1.png" />
    ，小王签约的概率是 …

这类图有两个坑，页面上一旦处理错，句子就断成两截、学生读不懂：

1. **判成块级图** → 占位符两侧补换行 → 原文那行的换行 + 补的换行 = 空行 →
   markdown-it 切成三段：「…概率是」/「一个不明图形」/「，小王签约的概率是…」。
   口径（`frontend/src/imgslots.js`）：行内图的占位符**不补换行**，并吃掉紧邻的
   软换行（单个 `\n`）→ 公式与前后文字落在**同一个 `<p>`** 里。
2. **判行内图时误伤选项图** → 公考图形推理的选项是「A[图]B[图]C[图]D」，
   图与选项字母紧挨着（没有空白分隔），是 130×116 的**独立选项图**，必须块级。

判定口径（`frontend/src/inlineimg.js`，命中任一即行内）：

* **上游标了 `flag="tex"`** → 行内。实测公考域 28,539 处命中，**全在「公式图」目录**；
  而真正的题目配图（「题目图」目录）一张都没有这个标记 → 不会误判。
* 没有标记时：图两侧紧邻（跳过空白）的字符都是**拉丁字母或数字**，
  且**两侧都有空白**分隔 → 行内（「记作A [图] B」）。
  「A[图]B」（无空白）→ 块级。

块级图保持原样：独占一段、居中、点开可看原始像素（Lightbox 全站接管）。

### 同一套口径覆盖高项案例答案里的行内符号

高项（软考）案例题的**参考答案**里也有夹在句中的符号图，只是上游写的是
markdown 写法、没有 `flag="tex"`：

    1. 问题3因为CV>0，V
    ![](/paper-assets/ruankao/a165fec7638dc5c3d094ed87c2d9596a739e8668.png)
    0，所以成本节约，进度滞后可以采取以下措施…

命中的是上面第二条规则（图两侧是 `V` / `0`，两侧都有空白）→ 判行内，
占位符不补换行 → 整句落在**同一个 `<p>`** 里，行内图 `display:inline-block`、
`vertical-align:baseline`、`max-height:1.5em`（实测 24px，天然 18×39 的符号图
按比例缩到 11×24）。截图证据：`docs/_review/gaoxiang-inline-after.png`
（移动端 390×844，成绩报告页第 3 题）。

## 依赖

- PostgreSQL：Docker 容器 `chatbi-postgres`（localhost:5432，root/root），库 `kaoyan`
- 后端：uv + Python 3.12（backend/.venv），FastAPI + SQLAlchemy
- 前端：Vue3 + Vite + Naive UI + KaTeX（frontend/）

## 已知事项

- 管综 37 题答案标 raw.answer_disputed（一题多卷年份无独立源），报告/练习页有「答案存在版本争议」提示
- 2012/2025 英二大作文图表源仓库缺失
- **LLM 配置存在数据库**（系统管理 → LLM 配置，改动即生效）；.env 不再有 LLM 项。历史迁移：scripts/migrate_admin.py 曾把 .env 的配置搬入库
- **AI 出卷**（真题模考 → AI 模拟卷）：LLM 按真题结构命制新卷（整卷/专项/三档难度），后台任务生成（paper_gen_jobs 表，前端轮询进度，专项卷约 5-10 分钟、整卷约 20-30 分钟）；客观题生成后逐题「独立解答校验」防答案错误，不一致先重生成、复验仍不一致则丢弃；AI 卷 source='ai'，不混入真题列表与专项练习池
- **考点体系**：knowledge_points 表按考研大纲原文细目填充（app/core/bootstrap.py 启动自动灌，管综数学 39/逻辑 18/写作 10 + 英二阅读 17/完形 5/翻译 5/写作 5）；AI 出卷按考点菜单命题并逐题标注考点（报告页题卡显示），「优先补薄弱」开关按用户错题考点分布定向命制；错题本页有「考点掌握」正确率面板；真题暂未标注考点（可后续批量补）
- **交卷自动批改**：主观题（英二翻译/大小作文、管综论效/论说）交卷即后台 LLM 判分，报告页轮询状态，批完显示主观得分与总分（客观+主观）；批改结果入 ai_cache，手动「AI 批改」直接命中缓存不重复调用；批改中断（服务重启）轮询端点会自动重拉（缓存幂等）
- **软考域无解析的客观题**：软考五科 + 公考域共 2619 道客观题没有 `analysis`（客观题本就不带解析，属正常）；`verify_data.py` 里「analysis 为空」那条期望值仍是 0，与其余 14 条一样是**写死的旧期望值**，不是回归。
- 服务器重启后需重新登录（token 存内存，安全优先）
- **容器时区固定 `TZ=Asia/Shanghai`**（Dockerfile ENV）：后端所有「今天」都走 `datetime.now().astimezone()`，镜像默认 UTC 会让每天 0:00–8:00 服务器仍认为是昨天（今日任务日期错、倒计时多一天、首页与登录页两个天数打架、复习到期晚 8 小时）。验证：`docker exec kaoyan-copilot date` 应为 CST；别在 `docker run` 里把 TZ 覆盖掉。

## 迁移脚本

> **新表/新列/考点种子已随应用启动自动执行**（app/core/bootstrap.py，幂等）——
> 日常部署只需 `git pull && ./update.sh`，无需手动迁移或灌数据。
> 考点数据本体在代码里（bootstrap.py 内置大纲考点），启动时自动写入数据库。

以下历史迁移脚本仅在极老版本升级时才可能用到：

```bash
.venv/bin/python -I scripts/migrate_users.py       # 用户模块迁移（表加 user_id、存量归属 admin）
.venv/bin/python -I scripts/migrate_admin.py       # 系统管理迁移（is_admin、system_settings、LLM 配置入库）
```

## 自动化测试

```bash
cd backend && .venv/bin/python -m pytest tests -q
# 使用独立的 kaoyan_test 库（自动重建），不碰生产数据
# 覆盖：注册/登录/鉴权、模考全流程（答案不泄露/判分/报告）、双用户数据隔离（错题/复习卡/词汇/看板）、
#       AI 出卷→作答→交卷→自动批改全链路（mock LLM，含校验不一致丢弃路径）
```

## 手机端

PWA 方案：手机浏览器打开 `http://<电脑IP>:8000` →「添加到主屏幕」即可全屏使用（无需应用商店）。
- Service Worker 缓存静态资源（离线可开壳），API 始终走网络
- 模考页移动端：答题卡变底部抽屉（浮钮呼出）、上一题/下一题固定底栏

### 答题卡抽屉的层叠顺序（踩过的坑）

移动端答题卡是**底部抽屉**（`.anscard-pane`，`position: fixed; z-index: 50`），
遮罩是 `.card-backdrop`（`z-index: 49`）。桌面态另有一条规则：

```css
.anscard-pane.open { z-index: 31; }   /* 特指度 0,2,0 */
```

它在**所有视口宽度**都生效 → 把移动端的 50 顶掉 → **抽屉被自己的遮罩盖住**，
格子和「收起 ✕」全点不动（实测报 `covered by .card-backdrop`）。

修法（`frontend/src/views/ExamView.vue` 的 `@media (max-width: 980px)` 块内）：
给移动端的 `.anscard-pane.open` **也**写 `z-index: 50` —— 同一层级、同一视口、
特指度相同，后者在样式表里更靠后 → 生效。改完实测抽屉可点、点格子能跳题。

排查这类「点不动」用 `document.elementFromPoint(x, y)` 看命中的到底是谁，
不要靠猜 CSS。

## 数据快照与对拍（改数据的护栏）

`backend/scripts/snapshot_papers.py` 把「学生看得见的四维」抓成 JSON，
用来证明「这轮改动没有意外伤到别的题」：

| 维度 | 含义 |
|------|------|
| 题干 | 归一化指纹（**区分空位角色**「（ ）」→◻ /「（不作答）」→⊘） |
| 答案 | 答案字母（判分口径） |
| 选项 | 选项**文字集合**（忽略顺序；不同源的同一道题选项顺序可能不同） |
| 题号 | 卷内 `Question.number`（原卷题号）+ `PaperQuestion.sort`（卷内序号） |

```bash
.venv/bin/python -I scripts/snapshot_papers.py --track gaoxiang --out ../data/snapshots/before.json
.venv/bin/python -I scripts/snapshot_papers.py --track gaoxiang --out ../data/snapshots/after.json
.venv/bin/python -I scripts/snapshot_papers.py --diff ../data/snapshots/before.json ../data/snapshots/after.json
```

* `--track gaoxiang` 取的是**该域的全部科目**（软考五科共用 `track='gaoxiang'`）——
  只取第一个科目会漏掉四科。`--subject gaoxiang` 可再收窄到单个科目。
* 快照落在 `data/snapshots/`（**不入 git**，见 .gitignore）——它是本地开发期的对照物，
  不是产品数据。
* 差异里的「卷内序号变了」是**删题后的重排**，属预期；「题面变了 / 选项变了」才是事故。

本轮实测（软考五科全量）：题面变更 **0**、选项变更 **0**、题号变更 **0**；
差异 626 处 = 3 处答案修正（各在「卷内」与「题库」两个维度各记一次）+ 37 道删题
（同样各记一次）+ 546 处卷内重排。
高项科目单独对拍：题面/选项/答案/题号变更均 **0**，差异 522 处 = 68 道删题 + 454 处重排。

## 复习引擎（FSRS）说明

- 一切答题行为自动驱动记忆卡：练习/模考**答错** → 建卡 + Again；**答对** → 已有卡自动推迟（"不间断测试即复习"）
- 单词卡在「背单词」页标记熟悉度（生/模糊/熟 → Hard/Good/Easy）时创建
- 今日看板（首页）全部动态计算：FSRS 到期量、薄弱模块（正确率最低优先）、词汇进度、模考建议（各科最新未考真题）——每天打开即得当天计划
- 考试日期与每日词汇量在 .env：`EXAM_DATE=2026-12-19`、`WORDS_PER_DAY=50`

