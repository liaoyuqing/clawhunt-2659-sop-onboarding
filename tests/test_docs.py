"""文档交付的契约测试。

运行：pytest -q tests/test_docs.py
不用 pytest 也能跑：python -m unittest discover -s tests -t . -v

覆盖三类断言：
  A. 结构断言（AC1 / AC2）：例外情形 >= 5 且每种有步骤与责任人；指标恰为 4 且每个有分子分母
  B. 内容断言：订单明确要求的 5 种例外情形、4 个指标名称都在表里
  C. 虚构自证（AC3）：代号白名单 + 真实公司名 / 手机号 / 身份证形态不得命中
以及反向用例：故意改错文档时校验脚本必须变红。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "evidence", "tests", ".pytest_cache"}


def scan_files(*suffixes: str):
    for p in sorted(ROOT.rglob("*")):
        if p.is_file() and p.suffix in suffixes and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS):
            yield p
sys.path.insert(0, str(ROOT / "tools"))

import check_metrics as cm  # noqa: E402  被测模块

EXC_PATH = ROOT / "docs" / "sop-exceptions.md"
MET_PATH = ROOT / "docs" / "sop-metrics.md"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def tables(text: str) -> list[dict[str, str]]:
    out = []
    for blk in cm.table_blocks(text):
        out.extend(cm.parse_table(blk))
    return out


def exception_rows() -> list[dict[str, str]]:
    text = read(EXC_PATH)
    for blk in cm.table_blocks(text):
        head = blk.splitlines()[0]
        if "例外情形" in head and "主责岗位" in head:
            return cm.parse_table(blk)
    return []


def step_rows() -> dict[str, str]:
    for blk in cm.table_blocks(read(EXC_PATH)):
        if "处理步骤" in blk.splitlines()[0]:
            return {r["编号"]: r["处理步骤（按顺序）"] for r in cm.parse_table(blk)}
    return {}


def metric_rows() -> list[dict[str, str]]:
    for blk in cm.table_blocks(read(MET_PATH)):
        head = blk.splitlines()[0]
        if "指标名称" in head and "分子" in head:
            return cm.parse_table(blk)
    return []


# ---------------------------------------------------------------- AC1
def test_ac1_exception_count_at_least_five():
    rows = exception_rows()
    assert len(rows) >= 5, f"例外情形只有 {len(rows)} 种"


def test_ac1_every_exception_has_three_or_more_steps():
    steps = step_rows()
    for r in exception_rows():
        code = r["编号"]
        assert code in steps, f"{code} 没有处理步骤"
        n = len(re.findall(r"[①-⑥]", steps[code]))
        assert n >= 3, f"{code} 只有 {n} 个处理步骤"


def test_ac1_every_exception_has_owner_role():
    for r in exception_rows():
        assert r.get("主责岗位"), f"{r['编号']} 缺主责岗位"
        assert r.get("协助岗位"), f"{r['编号']} 缺协助岗位"
        assert r.get("超时升级（升级对象 / 触发条件）"), f"{r['编号']} 缺超时升级"


def test_ac1_owner_is_a_position_not_a_person():
    roles = set()
    for blk in cm.table_blocks(read(ROOT / "docs" / "sop-main.md")):
        if blk.splitlines()[0].strip().startswith("| 岗位"):
            roles = {r["岗位"] for r in cm.parse_table(blk)}
    assert roles, "岗责表缺失"
    for r in exception_rows():
        assert r["主责岗位"] in roles, f"{r['编号']} 的主责岗位不在岗责表内"


@pytest.mark.parametrize(
    "scenario",
    ["联系人中途更换", "企业延迟入驻", "资料不全", "拒绝能力卡共建", "联系不上"],
)
def test_ac1_required_scenario_present(scenario: str):
    names = " ".join(r["例外情形"] for r in exception_rows())
    assert scenario in names, f"缺少订单要求的例外情形：{scenario}"


# ---------------------------------------------------------------- AC2
def test_ac2_exactly_four_metrics():
    assert len(metric_rows()) == 4


def test_ac2_metric_names_match_requirement():
    names = sorted(r["指标名称"] for r in metric_rows())
    assert names == sorted(cm.REQUIRED_METRICS)


def test_ac2_every_metric_has_numerator_and_denominator():
    for r in metric_rows():
        assert len(r["分子"]) >= 6, f"{r['指标编号']} 分子为空"
        assert len(r["分母"]) >= 6, f"{r['指标编号']} 分母为空"
        assert r["分子"] != r["分母"], f"{r['指标编号']} 分子分母相同"


def test_ac2_every_metric_has_timepoint_and_exclusions():
    for r in metric_rows():
        assert r["取数时点"], f"{r['指标编号']} 缺取数时点"
        assert r["排除项"], f"{r['指标编号']} 缺排除项"
        assert r["计算方法"], f"{r['指标编号']} 缺计算方法"


def test_ac2_sample_recomputes_to_documented_values():
    fx = json.loads(read(ROOT / "samples" / "sample-2026-11.json"))
    den = fx["new_members"] - len(fx["exited"]) - sum(len(m) - 1 for m in fx["merged"])
    assert den == 37
    assert cm.pct(29, den) == "78.4"
    assert cm.pct(fx["first_recommendations"]["interested"] - 5, fx["first_recommendations"]["total"] - 5) == "39.6"
    assert cm.pct(fx["activity"]["signed_in"], den) == "64.9"
    assert cm.pct(fx["survey"]["score4_5"], fx["survey"]["returned"]) == "83.9"


# ---------------------------------------------------------------- AC3
CODENAME_OK = [
    "示例企业甲",
    "示例企业丙-旧",
    "站点甲",
    "业务员 A",
    "业务员B",
]
CODENAME_BAD = [
    "示例企业一号",
    "示例某某科技有限公司",
    "站点一",
    "业务员张三",
    "华兴实业",
]


@pytest.mark.parametrize("token", CODENAME_OK)
def test_ac3_codename_whitelist_accepts_valid(token: str):
    assert cm.CODENAME_RE.match(token), f"合法代号被误判：{token}"


@pytest.mark.parametrize("token", CODENAME_BAD)
def test_ac3_codename_whitelist_rejects_invalid(token: str):
    assert not cm.CODENAME_RE.match(token), f"非法名称被放过：{token}"


def test_ac3_repo_docs_contain_no_real_company_name():
    suffix = "|".join(cm.CORP_SUFFIXES)
    pat = re.compile(r"[\u4e00-\u9fa5A-Za-z]{2,12}(" + suffix + ")")
    for p in scan_files(".md", ".json"):
        body = cm._strip_md(read(p))
        hits = pat.findall(body)
        assert not hits, f"{p.relative_to(ROOT)} 出现公司名形态：{hits[:3]}"


def test_ac3_repo_docs_contain_no_personal_contact():
    for p in scan_files(".md"):
        body = read(p)
        assert not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", body), f"{p.name} 含手机号"
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", body), f"{p.name} 含邮箱"


def test_ac3_all_member_names_are_codenames():
    # 用与校验脚本同一套代号正则扫描，避免把「示例企业丙并到…」这类句子截成半截
    token = r"(示例企业|示例园区|站点|业务员)[\s\-]*[A-Z" + cm.ORDINALS + r"]{1,2}(-[" + cm.SUFFIX_TOKENS + r"]{1,2})?"
    names = set()
    for p in scan_files(".md"):
        names |= {m.group(0) for m in re.finditer(token, read(p))}
    for n in names:
        trimmed = n.rstrip("…等/")
        # 「示例企业」作为泛称（后接「甲/乙/…」列表或「一律称」）允许单独出现
        if trimmed == "示例企业":
            continue
        assert cm.CODENAME_RE.match(trimmed), f"非代号写法：{n}"


# ---------------------------------------------------------------- 正向：校验脚本整体
def run_checker(root_dir: Path) -> subprocess.CompletedProcess:
    # 子进程显式要求 utf-8 输出：中文 Windows 默认 cp936，父进程按 utf-8 解码会失败
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_metrics.py"), "--root", str(root_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def test_checker_passes_on_repo():
    proc = run_checker(ROOT)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip().splitlines()[-1].startswith("OK exceptions=6")


# ---------------------------------------------------------------- 反向：改错必须变红
@pytest.fixture()
def broken(tmp_path: Path) -> Path:
    for name in ("docs", "samples"):
        shutil.copytree(ROOT / name, tmp_path / name)
    return tmp_path


def test_negative_missing_owner_turns_red(broken: Path):
    p = broken / "docs" / "sop-exceptions.md"
    text = read(p).replace("| E2 | 企业延迟入驻 | 合同约定入驻日已过或书面提出延期 | 会员经理 | 运营 |",
                           "| E2 | 企业延迟入驻 | 合同约定入驻日已过或书面提出延期 |  | 运营 |")
    p.write_text(text, encoding="utf-8")
    proc = run_checker(broken)
    assert proc.returncode == 1
    assert "owner missing: E2" in proc.stdout


def test_negative_wrong_denominator_turns_red(broken: Path):
    fx = broken / "samples" / "sample-2026-11.json"
    data = json.loads(read(fx))
    data["capability_cards"]["confirmed"] = 37  # 分母改成「已开卡会员数」会造成 100%
    fx.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    proc = run_checker(broken)
    assert proc.returncode == 1
    assert "sample mismatch: M1" in proc.stdout


def test_negative_metric_without_numerator_turns_red(broken: Path):
    p = broken / "docs" / "sop-metrics.md"
    text = read(p).replace(
        "| 首月活动参与率 | 入会 30 天内至少**签到** 1 次活动的会员数 |",
        "| 首月活动参与率 |  |",
    )
    p.write_text(text, encoding="utf-8")
    proc = run_checker(broken)
    assert proc.returncode == 1
    assert "numer/denom empty: M3" in proc.stdout


def test_negative_real_company_name_turns_red(broken: Path):
    p = broken / "docs" / "sop-exceptions.md"
    p.write_text(read(p) + "\n\n附：示例企业甲（虚构）联络人。\n", encoding="utf-8")
    # 真实公司名形态：拼接避免本测试文件自身被扫到
    fake = "华兴" + "实业" + "有限" + "公司"
    (broken / "docs" / "extra.md").write_text("合作方：" + fake + "，代号示例企业甲。", encoding="utf-8")
    proc = run_checker(broken)
    assert proc.returncode == 1
    assert "real name hit" in proc.stdout


def test_negative_too_few_exceptions_turns_red(broken: Path):
    p = broken / "docs" / "sop-exceptions.md"
    lines = read(p).splitlines()
    keep, dropped = [], 0
    for line in lines:
        if line.startswith("| E") and dropped < 2 and line.startswith(("| E5", "| E6")):
            dropped += 1
            continue
        keep.append(line)
    p.write_text("\n".join(keep), encoding="utf-8")
    proc = run_checker(broken)
    assert proc.returncode == 1
    assert "exceptions=4 < 5" in proc.stdout
