"""数据库初始化 SQL 导出/导入脚本的回归测试（只测纯函数，不连库）。

锁住几个曾经踩过的坑：
  1. JSONB 列的标量字符串必须 JSON 编码（'D' 会让 Postgres 报 Token "D" is invalid）
  2. ON CONFLICT 必须紧跟 VALUES 列表，不能被行尾 ; 截断成独立语句
  3. 读 SQL 文件必须保留裸 CR（universal newlines 会把题干里的 \\r\\n 吞成 \\n）
  4. 分片预算按 UTF-8 字节算（StringIO.tell() 是字符数，中文会让文件超预算 2~3 倍）
  5. 导入顺序 = 名字排序（目录序号 + 文件序号 + 分片序号都要能按字符串排对）
"""

import datetime
import importlib.util
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"_sql_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- 导出：字面量

def test_jsonb_scalar_string_is_json_encoded():
    m = _load("export_data_sql")
    # 字符串 "D" 是 JSONB 里的字符串标量 → 必须写成 '"D"'::jsonb
    assert m.lit("D", is_json=True) == "'\"D\"'::jsonb"
    assert m.lit(["A", "C"], is_json=True) == "'[\"A\", \"C\"]'::jsonb"
    assert m.lit({"k": "v"}, is_json=True) == "'{\"k\": \"v\"}'::jsonb"
    assert m.lit(None, is_json=True) == "NULL"
    assert m.lit(True, is_json=True) == "'true'::jsonb"
    # SQL 里的单引号照常双写
    assert m.lit("it's", is_json=True) == "'\"it''s\"'::jsonb"
    # 非 JSONB 列：普通字符串不加 ::jsonb
    assert m.lit("D") == "'D'"
    assert m.lit("it's") == "'it''s'"


def test_lit_scalar_types_and_timezone():
    m = _load("export_data_sql")
    assert m.lit(True) == "true"
    assert m.lit(False) == "false"
    assert m.lit(Decimal("2.0")) == "2.0"      # Numeric 列从库里读出来是 Decimal
    assert m.lit(0.5) == "0.5"
    assert m.lit(7) == "7"
    # timestamptz：统一写成 UTC，不受导出机器时区影响
    cst = datetime.timezone(datetime.timedelta(hours=8))
    assert m.lit(datetime.datetime(2026, 11, 6, 12, 0, tzinfo=cst)) == "'2026-11-06T04:00:00+00:00'"
    # 题干里的 Windows 换行必须原样保留
    assert m.lit("a\r\nb\rc") == "'a\r\nb\rc'"


# ---------------------------------------------------------------- 导出：语句与分片

def test_table_statements_shape(monkeypatch):
    """每条语句：INSERT … VALUES (…),(…)\nON CONFLICT DO NOTHING;  末尾 setval。"""
    m = _load("export_data_sql")
    monkeypatch.setattr(m, "MAX_ROWS_PER_STMT", 1)

    def row(i):
        return SimpleNamespace(id=i, code=f"c{i}", name=f"n{i}", track="kaoyan",
                               created_at=None, updated_at=None)

    monkeypatch.setattr(m, "table_rows", lambda s, t, tr: [row(1), row(2)])
    stmts, tail, n = m.table_statements(None, "subjects", None)

    assert n == 2 and len(stmts) == 2
    for s in stmts:
        assert s.startswith("INSERT INTO subjects (id, code, name, track, created_at, updated_at) VALUES\n  (")
        assert s.endswith(")\nON CONFLICT DO NOTHING;\n")
        # 曾经的 bug：最后一行以 ; 结尾，ON CONFLICT 变成独立语句 → syntax error at or near "ON"
        assert ";\nON CONFLICT" not in s
    # 显式写 id 不会推进 SERIAL，必须 setval 到 MAX(id)
    assert tail == ("SELECT setval(pg_get_serial_sequence('subjects', 'id'), "
                    "(SELECT MAX(id) FROM subjects));\n")


def test_empty_table_emits_nothing(monkeypatch):
    m = _load("export_data_sql")
    monkeypatch.setattr(m, "table_rows", lambda s, t, tr: [])
    assert m.table_statements(None, "subjects", None) == ([], "", 0)
    assert m.split_parts("subjects", [], "") == []


def test_split_parts_budget_counts_utf8_bytes_not_chars(monkeypatch):
    """预算是字节：1M 个中文字符 = 3MB，2 条这样的语句必须切成 2 个文件。"""
    m = _load("export_data_sql")
    monkeypatch.setattr(m, "MAX_PART_BYTES", 2 << 20)
    stmt = "INSERT INTO t VALUES ('" + "中" * 1_000_000 + "');\n"   # ≈3MB 字节 / 1M 字符
    assert len(m.split_parts("t", [stmt, stmt], "")) == 2
    # 小语句凑在一起；tail 只跟在最后一个分片
    small = "INSERT INTO t VALUES (1);\n"
    parts = m.split_parts("t", [small, small, small], "SELECT 1;\n")
    assert len(parts) == 1 and parts[0].endswith("\nSELECT 1;\n")


def test_split_never_cuts_inside_a_statement(monkeypatch):
    """单条语句超过预算也不拆（只能在语句边界切）。"""
    m = _load("export_data_sql")
    monkeypatch.setattr(m, "MAX_PART_BYTES", 50)
    big = "INSERT INTO t VALUES ('" + "x" * 100 + "');\n"   # 每条 ~120B，各自都超预算
    parts = m.split_parts("t", [big, big, big], "")
    assert len(parts) == 3 and all(p == big for p in parts)


def test_kp_parent_before_child_ordering():
    """父 id 恒小于子 id → 保持 id 序；否则退回拓扑序，保证父先于子。"""
    m = _load("export_data_sql")
    kp = lambda i, p: SimpleNamespace(id=i, parent_id=p)  # noqa: E731
    rows = [kp(1, None), kp(2, 1), kp(3, 2), kp(4, None)]
    assert [k.id for k in m._order_kps(rows)] == [1, 2, 3, 4]
    # 历史数据：子的 id 比父小
    rows = [kp(1, 5), kp(2, 1), kp(5, None), kp(6, 5)]
    out = [k.id for k in m._order_kps(rows)]
    assert out.index(5) < out.index(1) < out.index(2) and out.index(5) < out.index(6)


def test_write_table_names_parts_zero_padded(monkeypatch, tmp_path):
    """单文件 NN_table.sql；多分片 NN_table.pNN.sql（两位补零 → 按名字排序即分片顺序）。"""
    m = _load("export_data_sql")
    monkeypatch.setattr(m, "MAX_PART_BYTES", 1 << 10)
    one = ["INSERT INTO a VALUES (1);\n"]
    header = m.PART_HEADER.format(table="a", part="")
    # 返回的是字节数（文件头含中文，字符数会偏小）
    assert m.write_table(tmp_path, 10, "a", one, "") == (1, len(header.encode()) + len(one[0].encode()))
    assert [p.name for p in tmp_path.iterdir()] == ["10_a.sql"]

    for p in tmp_path.iterdir():
        p.unlink()
    big = ["INSERT INTO b VALUES ('" + "x" * 600 + "');\n"] * 12   # 每条 ~620B → 12 片
    n, _ = m.write_table(tmp_path, 20, "b", big, "SELECT 1;\n")
    names = sorted(p.name for p in tmp_path.iterdir())   # iterdir 是文件系统顺序，要显式排
    assert n == 12 and names[0] == "20_b.p01.sql" and names[-1] == "20_b.p12.sql"
    last = (tmp_path / "20_b.p12.sql").read_text(encoding="utf-8")
    assert last.endswith("\nSELECT 1;\n") and "SELECT 1" not in (tmp_path / "20_b.p01.sql").read_text(encoding="utf-8")


def test_clean_only_removes_generated_paths(tmp_path):
    """重导前清理：删 schema/README/序号目录；不碰别的文件（尤其不是本脚本生成的东西）。"""
    m = _load("export_data_sql")
    (tmp_path / "0_shared").mkdir()
    (tmp_path / "0_shared" / "10_subjects.sql").write_text("x")
    (tmp_path / "4_gongkao").mkdir()
    (tmp_path / "notes").mkdir()
    (tmp_path / "schema.sql").write_text("x")
    (tmp_path / "README.md").write_text("x")
    (tmp_path / "keep.sql").write_text("x")
    m._clean(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["keep.sql", "notes"]


def test_domain_table_order_respects_foreign_keys():
    """题组必须先于题目（questions.group_id → question_groups.id）；挂接表最后。"""
    m = _load("export_data_sql")
    order = list(m.DOMAIN_TABLES)
    assert order.index("question_groups") < order.index("questions")
    assert order.index("questions") < order.index("paper_questions")
    assert order.index("paper_sections") < order.index("paper_questions")
    assert order.index("papers") < order.index("paper_sections")
    assert order.index("questions") < order.index("question_knowledge_point")
    assert order.index("knowledge_points") < order.index("question_knowledge_point")
    # 目录序号：共享表最先，四域在后
    dirs = [d for d, _ in m.DOMAIN_DIRS]
    assert m.SHARED_DIR < min(dirs) and dirs == sorted(dirs)


# ---------------------------------------------------------------- 导入

def test_read_sql_preserves_cr(tmp_path):
    m = _load("import_data_sql")
    body = "INSERT INTO t VALUES ('a\r\nb');"
    f = tmp_path / "x.sql"
    f.write_bytes(body.encode("utf-8"))
    assert m.read_sql(f) == body and "\r\n" in m.read_sql(f)   # 默认文本模式会把它吞成 \n


def test_import_order_is_name_sort_and_only_keeps_shared(tmp_path):
    m = _load("import_data_sql")
    for d, files in {
        "4_gongkao": ["70_question_knowledge_point.sql", "20_questions.p02.sql", "20_questions.p10.sql",
                      "20_questions.p01.sql", "10_question_groups.sql"],
        "0_shared": ["30_words.sql", "10_subjects.sql"],
        "1_kaoyan": ["10_question_groups.sql", "20_questions.sql"],
    }.items():
        (tmp_path / d).mkdir()
        for f in files:
            (tmp_path / d / f).write_text("")
    (tmp_path / "schema.sql").write_text("")

    only_kaoyan = [p.name for p in m.iter_dirs(tmp_path, {"kaoyan"})]
    assert only_kaoyan == ["0_shared", "1_kaoyan"]                    # 共享表始终保留
    everything = [p.name for p in m.iter_dirs(tmp_path, set())]
    assert everything == ["0_shared", "1_kaoyan", "4_gongkao"]
    # 分片两位补零：p02 排在 p10 前面
    gk = sorted(p.name for p in (tmp_path / "4_gongkao").glob("*.sql"))
    assert gk == ["10_question_groups.sql", "20_questions.p01.sql", "20_questions.p02.sql",
                  "20_questions.p10.sql", "70_question_knowledge_point.sql"]


# ---------------------------------------------------------------- 选择性导入（已有库 id 空间不同时）

def _load_select():
    return _load("select_data_sql")


def test_select_filter_rows_drops_skipped_subjects_and_fixes_comma():
    m = _load_select()
    subjects = (
        "-- h\nINSERT INTO subjects (id, code) VALUES\n"
        "  (1, 'en2'),\n  (3, 'gaoxiang'),\n  (11, 'analyst'),\n  (12, 'architect'),\n  (4, 'xingce');\n"
        "ON CONFLICT DO NOTHING;\n"
    )
    out, dropped = m.filter_rows(subjects, {3, 11, 12}, is_subject_file=True)
    assert dropped == 3 and "(3, 'gaoxiang')" not in out and "(11, 'analyst')" not in out
    assert out.endswith("  (1, 'en2'),\n  (4, 'xingce');\nON CONFLICT DO NOTHING;\n")   # 末行逗号修好

    modules = (
        "INSERT INTO modules (id, subject_id, code) VALUES\n"
        "  (1, 1, 'cloze'),\n  (8, 3, 'gx_c01'),\n  (11, 11, 'a_c01'),\n  (50, 4, 'gw_verbal'),\n"
    )
    out, dropped = m.filter_rows(modules, {3, 11}, is_subject_file=False)
    assert dropped == 2 and "(8, 3," not in out and "(11, 11," not in out
    # 真实文件里 VALUES 末行是 ")"（分号在下一行 ON CONFLICT DO NOTHING;），过滤只负责去掉多余逗号
    assert out.endswith("  (1, 1, 'cloze'),\n  (50, 4, 'gw_verbal')\n")
    # 末行正好是被去掉的 → 退到上一行修逗号
    out, _ = m.filter_rows(modules + "  (60, 3, 'gx_x')\n", {3}, is_subject_file=False)
    assert out.endswith("  (11, 11, 'a_c01'),\n  (50, 4, 'gw_verbal')\n")   # 11 没在排除集里，保留


def test_select_builds_subset_dir(tmp_path):
    m = _load_select()
    src = tmp_path / "src"
    (src / "0_shared").mkdir(parents=True)
    (src / "schema.sql").write_text("-- s\n")
    (src / "0_shared" / "10_subjects.sql").write_text(
        "INSERT INTO subjects (id, code) VALUES\n  (1, 'en2'),\n  (3, 'gaoxiang'),\n  (4, 'xingce');\nON CONFLICT DO NOTHING;\n")
    (src / "0_shared" / "20_modules.sql").write_text(
        "INSERT INTO modules (id, subject_id, code) VALUES\n  (1, 1, 'cloze'),\n  (8, 3, 'gx_c01'),\n  (50, 4, 'gw_verbal');\nON CONFLICT DO NOTHING;\n")
    (src / "0_shared" / "30_words.sql").write_text("-- words\n")
    for d in ("3_chuji", "4_gongkao"):
        (src / d).mkdir()
        (src / d / "20_questions.sql").write_text("-- q\n")
        (src / d / "20_questions.p02.sql").write_text("-- q2\n")
    (src / "notes").mkdir()                     # 非序号目录：忽略
    (src / "notes" / "x.sql").write_text("x")

    out = tmp_path / "sel"
    stats = m.select(src, out, skip_subjects={3}, domains={"gongkao"})

    assert sorted(p.name for p in out.iterdir()) == ["0_shared", "4_gongkao", "schema.sql"]
    assert sorted(p.name for p in (out / "0_shared").iterdir()) == ["10_subjects.sql", "20_modules.sql"]  # words 不带
    assert stats["0_shared/10_subjects.sql"] == 1 and stats["0_shared/20_modules.sql"] == 1
    assert stats["4_gongkao"] == 2 and "3_chuji" not in stats
    assert "(3, 'gaoxiang')" not in (out / "0_shared" / "10_subjects.sql").read_text()
    text = (out / "0_shared" / "10_subjects.sql").read_text()
    assert "(4, 'xingce');" in text and "(3, 'gaoxiang')" not in text
