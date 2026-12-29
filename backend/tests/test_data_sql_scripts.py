"""数据库初始化 SQL 导出/导入脚本的回归测试（只测纯函数，不连库）。

锁住三个曾经踩过的坑：
  1. JSONB 列的标量字符串必须 JSON 编码（'D' 会让 Postgres 报 Token "D" is invalid）
  2. ON CONFLICT 必须紧跟 VALUES 列表，不能被行尾 ; 截断成独立语句
  3. 读 SQL 文件必须保留裸 CR（universal newlines 会把题干里的 \\r\\n 吞成 \\n）
"""

import datetime
import gzip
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


# ---------------------------------------------------------------- 导出：语句形状

def test_render_table_on_conflict_follows_values_and_advances_sequence(monkeypatch):
    m = _load("export_data_sql")
    monkeypatch.setattr(m, "BATCH", 1)  # 强制每个批次只有一行 → 每行一条 INSERT

    def row(i):
        return SimpleNamespace(id=i, code=f"c{i}", name=f"n{i}", track="kaoyan",
                               created_at=None, updated_at=None)

    monkeypatch.setattr(m, "table_rows", lambda s, t, tr: [row(1), row(2)])
    text, n = m.render_table(None, "subjects", None)

    assert n == 2
    assert text.count("INSERT INTO subjects (") == 2
    assert text.count("ON CONFLICT DO NOTHING;") == 2
    # 曾经的 bug：最后一行以 ; 结尾，ON CONFLICT 变成独立语句 → syntax error at or near "ON"
    assert ";\nON CONFLICT" not in text
    # 显式写 id 不会推进 SERIAL，必须 setval 到 MAX(id)
    assert ("SELECT setval(pg_get_serial_sequence('subjects', 'id'), "
            "(SELECT MAX(id) FROM subjects));") in text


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
    # 自引用外键的表必须整表一条语句
    assert "knowledge_points" in m.SINGLE_BATCH


def test_read_sql_prefers_plain_and_preserves_cr(tmp_path):
    m = _load("import_data_sql")
    plain, gz = tmp_path / "x.sql", tmp_path / "y.sql"
    body = "INSERT INTO t VALUES ('a\r\nb');"
    plain.write_bytes(body.encode("utf-8"))
    assert m.read_sql(tmp_path / "x") == body
    assert "\r\n" in m.read_sql(tmp_path / "x")       # 默认文本模式会把它吞成 \n
    with gzip.open(tmp_path / "y.sql.gz", "wb") as f:
        f.write(body.encode("utf-8"))
    assert m.read_sql(gz) == body
    # 明文优先于 .gz
    with gzip.open(tmp_path / "x.sql.gz", "wb") as f:
        f.write("gzip".encode("utf-8"))
    assert m.read_sql(tmp_path / "x") == body
    assert m.read_sql(tmp_path / "nope") is None
