# 数据库初始化 SQL

由 `backend/scripts/export_data_sql.py` 从本地 `kaoyan` 库导出，**全部明文 INSERT**（不是 pg_dump），随 git 走。

## 导入

```bash
cd backend
DATABASE_URL=postgresql+psycopg://user:pass@host:5432/kaoyan \
  .venv/bin/python -I scripts/import_data_sql.py            # 全部；空库 ~10 秒
DATABASE_URL=... .venv/bin/python -I scripts/import_data_sql.py --only kaoyan   # 只导某些域
```

`deploy.sh` 在启动站点前自动跑一次（`SKIP_DATA_SQL=1` 跳过）。
**目标库不是空库时不要直接导全部**（SQL 带显式 id）：先比对 id 空间，用 `scripts/select_data_sql.py` 挑零冲突的部分再导，
并在该服务器的 `backend/.env` 写 `SKIP_DATA_SQL=1`——见 docs/RUN.md「已有库怎么灌」。

## 布局与顺序

**目录名 / 文件名前的序号就是导入顺序**（按名字排序即可）：`schema.sql` → `0_shared/` → 各域目录。
共享表先于各域（题目引用模块）；域内按外键依赖：题组 → 题目 → 考点 → 卷 → 分区 → 挂题 → 题目↔考点。
单表超过 ~8MB 自动分片（`20_questions.p01.sql …`），只在 INSERT 语句边界切。

| 目录 | 表 | 行数 | 文件数 | 体积 |
|---|---|---:|---:|---:|
| 0_shared | subjects | 14 | 1 | 0.0 MB |
| 0_shared | modules | 125 | 1 | 0.0 MB |
| 0_shared | words | 5,530 | 1 | 4.0 MB |
| 0_shared | knowledge_cards | 134 | 1 | 0.0 MB |
| 1_kaoyan | question_groups | 251 | 1 | 0.4 MB |
| 1_kaoyan | questions | 1,905 | 1 | 4.8 MB |
| 1_kaoyan | knowledge_points | 87 | 1 | 0.1 MB |
| 1_kaoyan | papers | 40 | 1 | 0.0 MB |
| 1_kaoyan | paper_sections | 186 | 1 | 0.0 MB |
| 1_kaoyan | paper_questions | 1,905 | 1 | 0.2 MB |
| 1_kaoyan | question_knowledge_point | 60 | 1 | 0.0 MB |
| 2_gaoxiang | question_groups | 575 | 1 | 0.6 MB |
| 2_gaoxiang | questions | 10,966 | 3 | 17.4 MB |
| 2_gaoxiang | knowledge_points | 630 | 1 | 0.3 MB |
| 2_gaoxiang | papers | 309 | 1 | 0.0 MB |
| 2_gaoxiang | paper_sections | 309 | 1 | 0.1 MB |
| 2_gaoxiang | paper_questions | 8,753 | 1 | 1.0 MB |
| 2_gaoxiang | question_knowledge_point | 3,468 | 1 | 0.1 MB |
| 3_chuji | question_groups | 325 | 1 | 0.5 MB |
| 3_chuji | questions | 7,383 | 2 | 10.6 MB |
| 3_chuji | knowledge_points | 1,050 | 1 | 0.2 MB |
| 3_chuji | papers | 56 | 1 | 0.0 MB |
| 3_chuji | paper_sections | 56 | 1 | 0.0 MB |
| 3_chuji | paper_questions | 2,302 | 1 | 0.3 MB |
| 3_chuji | question_knowledge_point | 10,420 | 1 | 0.2 MB |
| 4_gongkao | question_groups | 5,083 | 6 | 41.7 MB |
| 4_gongkao | questions | 54,555 | 17 | 137.3 MB |
| 4_gongkao | knowledge_points | 12,084 | 1 | 2.4 MB |
| 4_gongkao | papers | 1,670 | 1 | 0.3 MB |
| 4_gongkao | paper_sections | 4,610 | 1 | 1.0 MB |
| 4_gongkao | paper_questions | 89,855 | 2 | 9.8 MB |
| 4_gongkao | question_knowledge_point | 60,744 | 1 | 1.1 MB |

## 特性

* **幂等**：`ON CONFLICT DO NOTHING` → 重复导入不报错、不覆盖已有数据；带 id 的表在最后一个分片 `setval` 到 MAX(id)。
* **整次导入一个事务**：任何文件失败整体回滚，不留半截数据。
* **不含敏感与个人数据**：`users`（口令哈希）、`system_settings`（含 `llm_api_key`）、用户私有表（作答 / 错题 / 复习卡 / 模考记录 / 目标 / 收藏 / AI 缓存）一律不导出。
* 导入后后端启动会自动 `ensure_schema()`（补列）+ 播种考点内容；管理员账号由 `AUTH_USERNAME/AUTH_PASSWORD` 建，LLM 配置在系统管理页填。

## 重新导出

```bash
cd backend && .venv/bin/python -I scripts/export_data_sql.py   # ~10 秒，整目录重写（含清理旧分片）
git add backend/data-sql && git commit -m '数据：重出初始化 SQL' && git push
```

文件里不含导出日期 → 数据没变的文件重导后字节不变，git 不会有无谓 diff。
