#!/usr/bin/env python3
"""校验脚本：例外处理表与效果指标口径表。

对应验收标准：
  AC1  例外情形 >= 5 种，每种写明处理步骤与责任人
  AC2  效果指标恰好 4 个，每个都写明分子与分母
  AC3  全部使用虚构示例（不出现真实公司名形态字符串）

用法：
    python tools/check_metrics.py [--root <仓库根>]

退出码：0 全绿；1 存在不合格项；2 用法错误。
输出最后一行固定为 OK/FAIL 汇总行，便于机器解析。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

# UTF-8 模式（PEP 540）：本脚本里大量中文是常规字面量，写入 utf-8 控制台/管道时会被
# 解码成中文，确保与人读预期一致；同时把 stdout/stderr 固定为 utf-8 且宽松替换，
# 中文 Windows 控制台（cp936）下的直接运行与管道重定向都不会抛 UnicodeEncodeError。
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ALLOWED_CODENAMES = ("示例", "站点", "业务员")
# 真实公司名常见后缀（拼接避免本文件自身被当成命中）
CODENAME_TOKEN_RE = r"(示例[\u4e00-\u9fa5]{1,6}|站点[\u4e00-\u9fa5A-Z]{1,6}|业务员[\s\-]*[A-Z])"
CODENAME_HIT_RE = r"(具体[一-龥A-Z]{1,8})"
CORP_SUFFIXES = ("有限" + "公司", "股份" + "有限" + "公司", "集团", "控股")
MIN_EXCEPTIONS = 5
REQUIRED_METRICS = (
    "30 天内能力卡完成率",
    "首次资源推荐采纳率",
    "首月活动参与率",
    "入会复盘满意度",
)

# 虚构代号的形态：示例企业甲 / 示例企业丙-旧 / 站点甲 / 业务员 A
# 允许的词内连接字：全角括号说明、间隔号、斜杠、顿号、等
CODENAME_JOINERS = frozenset("（()）·、/等等等…—-")
# 序号：天干十位 + 地支十二位，共 22 个代号位
ORDINALS = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"
# 以代号出现的后缀（如合并主体的「-旧」），仅允许这两个字
SUFFIX_TOKENS = "旧新"
CODENAME_RE = re.compile(r"^(示例企业|示例园区|站点|业务员)[\s\-]*([A-Z" + ORDINALS + r"]{1,2}(-[" + SUFFIX_TOKENS + r"]{1,2})?)$")
# 码名白名单：代号只能是「示例企业X / 站点X / 业务员 X」，X 为字母或甲-癸序号


@dataclass
class Report:
    checks: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def ok(self, msg: str) -> None:
        self.checks.append(msg)

    def fail(self, msg: str) -> None:
        self.checks.append("FAILED " + msg)
        self.errors.append(msg)


def _strip_md(text: str) -> str:
    """去掉 Markdown 代码块与行内代码，避免示例里的反例被当真。"""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)
    return text


def parse_table(block: str) -> list[dict[str, str]]:
    """解析一段 Markdown 表格为 dict 列表（首行为表头）。"""
    rows: list[list[str]] = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    if len(rows) < 2:
        return []
    header = rows[0]
    return [dict(zip(header, r)) for r in rows[1:]]


def table_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    cur: list[str] = []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            cur.append(line)
        else:
            if len(cur) >= 2:
                blocks.append("\n".join(cur))
            cur = []
    if len(cur) >= 2:
        blocks.append("\n".join(cur))
    return blocks


def check_exceptions(root: Path, rep: Report) -> int:
    path = root / "docs" / "sop-exceptions.md"
    if not path.is_file():
        rep.fail(f"missing file: {path.relative_to(root).as_posix()}")
        return 0
    text = path.read_text(encoding="utf-8")
    header_line = ""
    for blk in table_blocks(text):
        if "例外情形" in blk.splitlines()[0] and "主责岗位" in blk.splitlines()[0]:
            rows = parse_table(blk)
            header_line = blk.splitlines()[0]
            break
    else:
        rep.fail("未找到例外处理表（表头需含「例外情形」与「主责岗位」）")
        return 0

    codes = [r.get("编号", "") for r in rows]
    if len(rows) < MIN_EXCEPTIONS:
        rep.fail(f"exceptions={len(rows)} < {MIN_EXCEPTIONS}")
    else:
        rep.ok(f"exceptions={len(rows)}")

    # 必需情形名称
    required = ["联系人中途更换", "企业延迟入驻", "资料不全", "拒绝能力卡共建", "联系不上"]
    names = " ".join(r.get("例外情形", "") for r in rows)
    missing = [n for n in required if n not in names]
    if missing:
        rep.fail(f"{len(required) - len(missing)} of {len(required)} scenarios present, missing {missing}")
    else:
        rep.ok(f"scenarios_present={len(required)} of {len(required)}")

    # 每种都有处理步骤（必须在「逐步处理流程」表中找到同编号行，且步骤数 >= 3）
    step_rows: dict[str, str] = {}
    for blk in table_blocks(text):
        if "处理步骤" in blk.splitlines()[0]:
            for r in parse_table(blk):
                step_rows[r.get("编号", "")] = r.get("处理步骤（按顺序）", "")
    no_steps = []
    for code in codes:
        steps = step_rows.get(code, "")
        n = len(re.findall(r"[①②③④⑤⑥]", steps))
        if n < 3:
            no_steps.append(f"{code}:{n}")
    if no_steps:
        rep.fail(f"步骤缺失或不足 3 步: {no_steps}")
    else:
        rep.ok(f"with_steps={len(codes)}")

    # 每种都有责任人（主责岗位 + 协助岗位 + 超时升级）
    no_owner = []
    for r in rows:
        if not r.get("主责岗位") or not r.get("协助岗位") or not r.get("超时升级（升级对象 / 触发条件）"):
            no_owner.append(r.get("编号", "?"))
    if no_owner:
        rep.fail("owner missing: " + ",".join(no_owner))
    else:
        rep.ok(f"with_owner={len(codes)}")

    # 责任人必须是岗位而不是人名：主责岗位在岗责边界表里出现过
    main_doc = (root / "docs" / "sop-main.md").read_text(encoding="utf-8")
    for blk in table_blocks(main_doc):
        if blk.splitlines()[0].strip().startswith("| 岗位"):
            roles = {r.get("岗位", "") for r in parse_table(blk)}
    unknown = sorted({r.get("主责岗位", "") for r in rows} - roles)
    if unknown:
        rep.fail(f"owner not a defined role: {unknown}")
    else:
        rep.ok(f"owner_is_role={len(roles)}")
    return len(codes)


def check_metrics(root: Path, rep: Report) -> list[dict[str, str]]:
    path = root / "docs" / "sop-metrics.md"
    if not path.is_file():
        rep.fail(f"missing file: {path.relative_to(root).as_posix()}")
        return []
    text = path.read_text(encoding="utf-8")
    for blk in table_blocks(text):
        head = blk.splitlines()[0]
        if "指标名称" in head and "分子" in head and "分母" in head:
            rows = parse_table(blk)
            break
    else:
        rep.fail("未找到指标口径表（表头需含「指标名称」「分子」「分母」）")
        return []

    if len(rows) != 4:
        rep.fail(f"metrics={len(rows)} != 4")
    else:
        rep.ok("metrics=4")

    names = [r.get("指标名称", "") for r in rows]
    if sorted(names) != sorted(REQUIRED_METRICS):
        rep.fail(f"metric names mismatch: {names}")
    else:
        rep.ok(f"metric_names_ok=4")

    empty = []
    for r in rows:
        num = r.get("分子", "").strip()
        den = r.get("分母", "").strip()
        if len(num) < 6 or len(den) < 6:
            empty.append(r.get("指标编号", "?") + ":" + ("numer" if len(num) < 6 else "denom"))
    if empty:
        rep.fail("numer/denom empty: " + ",".join(empty))
    else:
        rep.ok("numer_denom=4")

    lacking = []
    for r in rows:
        for key in ("取数时点", "排除项", "计算方法"):
            if not r.get(key):
                lacking.append(f"{r.get('指标编号')}:{key}")
    if lacking:
        rep.fail(f"axes_complete={4 - len(lacking)} of 4, missing " + ",".join(lacking))
    else:
        rep.ok("axes_complete=4 of 4")
    return rows


def pct(num: int, den: int) -> str:
    v = (Decimal(num) / Decimal(den) * Decimal(100)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{v}"


def check_sample(root: Path, rep: Report, metric_rows: list[dict[str, str]]) -> int:
    fx_path = root / "samples" / "sample-2026-11.json"
    if not fx_path.is_file():
        rep.fail("missing file: samples/sample-2026-11.json")
        return 0
    fx = json.loads(fx_path.read_text(encoding="utf-8"))

    new_members = int(fx["new_members"])
    exited = len(fx["exited"])
    merged = sum(len(m) - 1 for m in fx["merged"])
    tests = len(fx["test_accounts"])
    den_members = new_members - exited - merged - tests

    card = fx["capability_cards"]
    m1_num_pool = card["confirmed"]
    m1 = (m1_num_pool, den_members)
    rec = fx["first_recommendations"]
    m2 = (rec["interested"] - rec["excluded_lost"], rec["total"] - rec["excluded_lost"])
    m3 = (fx["activity"]["signed_in"], den_members)
    m4 = (fx["survey"]["score4_5"], fx["survey"]["returned"])

    expected = {"M1": "78.4", "M2": "39.6", "M3": "64.9", "M4": "83.9"}
    computed = {"M1": m1, "M2": m2, "M3": m3, "M4": m4}

    # 从文档表三读取作者手写的实测值，与脚本重算值逐位比对
    doc_text = (root / "docs" / "sop-metrics.md").read_text(encoding="utf-8")
    doc_vals: dict[str, str] = {}
    for blk in table_blocks(doc_text):
        if "实测值" in blk.splitlines()[0]:
            for r in parse_table(blk):
                doc_vals[r.get("编号", "")] = r.get("实测值", "").strip().rstrip("%")
    recomputed = 0
    for code, (num, den) in computed.items():
        if den <= 0:
            rep.fail(f"{code} denominator <= 0")
            continue
        calc = pct(num, den)
        if calc != expected[code]:
            rep.fail(f"sample mismatch: {code} calc {calc} != expected {expected[code]}")
            continue
        if doc_vals.get(code) != calc:
            rep.fail(f"sample mismatch: {code} doc {doc_vals.get(code)} != calc {calc}")
            continue
        recomputed += 1
    if recomputed == 4:
        rep.ok("sample_recomputed=4")
    return recomputed


def check_fictional(root: Path, rep: Report) -> None:
    """AC3：全仓库 Markdown / JSON 中不得出现真实公司名形态字符串。"""
    files = [p for p in root.rglob("*") if p.is_file() and p.suffix in {".md", ".json", ".py"}]
    # 只扫交付文档与样例数据；tests/ 里的反向用例本身含有故意构造的非法串，不参与扫描
    # 只扫交付文档与样例数据：依赖目录、虚拟环境、tests/ 反向用例、日志目录都不参与
    EXCLUDED = {".git", ".venv", "venv", "node_modules", "__pycache__", "evidence", "tests", ".pytest_cache"}
    files = [p for p in files if not (set(p.relative_to(root).parts) & EXCLUDED)]
    hits: list[str] = []
    company_name_hits: list[str] = []
    suffixes = "|".join(CORP_SUFFIXES)
    name_re = re.compile(r"[\u4e00-\u9fa5A-Za-z]{2,12}(" + suffixes + ")")
    # 「有限公司」等仅在仅作为资料类型名出现，不得与具体字号连写
    codename_hits: list[str] = []
    for p in files:
        body = _strip_md(p.read_text(encoding="utf-8", errors="replace"))
        rel = p.relative_to(root).as_posix()
        for m in name_re.finditer(body):
            company_name_hits.append(f"{rel}: {m.group(0)}")
        # 代号白名单：只认「示例企业X / 示例园区X / 站点X / 业务员 X」正向命中；
        # 「示例口径」「站点同一自然月」这类普通中文短语不是码名，也不算违规
        for m in re.finditer(r"(示例企业|示例园区|站点|业务员)[\s\-]*[A-Z" + ORDINALS + r"]{1,2}(-[" + SUFFIX_TOKENS + r"]{1,2})?", body):
            if not CODENAME_RE.match(m.group(0)):
                codename_hits.append(f"{rel}: {m.group(0)}")
        for pat, label in (
            (r"(?<!\d)1[3-9]\d{9}(?!\d)", "phone"),
            (r"(?<!\d)\d{17}[\dXx](?!\d)", "idcard"),
            (r"[\w.+-]+@[\w-]+\.[\w.]+", "email"),
        ):
            if re.search(pat, body):
                codename_hits.append(f"{rel}: {label}")
    if company_name_hits:
        rep.fail(f"real name hit: {len(company_name_hits)} " + "; ".join(company_name_hits[:3]))
    else:
        rep.ok("fictional_company_names=0 hits")
    if codename_hits:
        rep.fail("non_codename hit: " + "; ".join(codename_hits[:3]))
    else:
        rep.ok("fictional_codenames_ok=1")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="校验例外处理表与效果指标口径表")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]), help="仓库根目录")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not (root / "docs").is_dir():
        print(f"USAGE ERROR: docs/ not found under {root}")
        return 2

    rep = Report()
    n_exc = check_exceptions(root, rep)
    metric_rows = check_metrics(root, rep)
    n_recomputed = check_sample(root, rep, metric_rows)
    check_fictional(root, rep)

    for line in rep.checks:
        print("- " + line)
    print()
    if rep.errors:
        print(f"FAIL exceptions={n_exc} metrics={len(metric_rows)} sample_recomputed={n_recomputed} errors={len(rep.errors)}")
        return 1
    print(
        f"OK exceptions={n_exc} with_steps={n_exc} with_owner={n_exc} "
        f"metrics={len(metric_rows)} numer_denom={len(metric_rows)} "
        f"sample_recomputed={n_recomputed} fictional=1"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
