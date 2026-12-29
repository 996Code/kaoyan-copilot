# 数据库初始化 SQL

由 `backend/scripts/export_data_sql.py` 从本地 `kaoyan` 库导出（2026-12-29）。
每个数据文件都有明文 `.sql` 与压缩 `.sql.gz` 两份；**仓库只跟踪 `.sql.gz`**（明文可 `gunzip -k` 还原或随时重新导出）。

## 导入

```bash
# 容器内 / 本地（backend 目录）：自动按顺序读 .sql，没有则读 .sql.gz
python -I scripts/import_data_sql.py            # 读 backend/data-sql/
python -I scripts/import_data_sql.py --dir /path # 指定目录
```

`deploy.sh` 在启动站点前会自动跑一次（`SKIP_DATA_SQL=1` 可跳过）。

## 导入顺序（import_data_sql.py 已内置）

1. `schema.sql` — 建表 + 索引（从模型生成；已有库可跳过）
2. `data_shared.sql` — 科目 / 模块 / 词汇 / 知识卡
3. `data_kaoyan.sql` / `data_gaoxiang.sql` / `data_chuji.sql` / `data_gongkao.sql` — 四个考试域

## 特性

* **幂等**：`ON CONFLICT DO NOTHING` → 重复导入不报错、不覆盖已有数据；序列会 `setval` 到 MAX(id)。
* **外键安全**：域内按 question_groups → questions → knowledge_points → papers → paper_sections → paper_questions → question_knowledge_point 顺序写入。
* **按域拆分**：只导入需要的域就只跑那一个文件。
* **保留 id**：题目/卷的 id 是外键引用目标，原样保留。
* **不含敏感与个人数据**：`users`（口令哈希）、`system_settings`（含 `llm_api_key`）、以及用户私有表（作答 / 错题 / 复习卡 / 模考记录 / 备考目标 / 收藏 / AI 缓存）一律不导出。

## 导入后

* 后端启动时会自动 `ensure_schema()`（补列）+ 播种考点种子与考点讲解内容。
* 管理员账号与 LLM 配置请在「系统管理」页面设置（不随数据导入）。

## 重新导出

```bash
cd backend && .venv/bin/python -I scripts/export_data_sql.py
```

## 与 pg_dump 的区别

| | `pg_dump --data-only` | 本目录的 SQL |
|---|---|---|
| 格式 | COPY 段 + \x 十六进制转义 | 纯 INSERT，可读可 diff |
| 敏感数据 | 全导（含 llm_api_key 与口令哈希） | 一律排除 |
| 幂等 | 否（重复导会冲突） | 是（ON CONFLICT DO NOTHING） |
| 拆域 | 难 | 一个域一个文件 |
