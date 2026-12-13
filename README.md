# clawhunt-2659-sop-onboarding（S1-SOP-003）

「会员空间平台」新会员入会引导 SOP 的**例外处理表**与**效果指标口径表**交付物仓库。全部内容使用虚构代号（会员「示例企业甲/乙/…」、园区「站点甲/乙」、业务员「业务员 A/B」），不含任何客户名称、真实企业或真实个人信息。

订单范围（pid 2659）：在入会引导主流程之上，补齐**例外情形**（不少于 5 种，每种写明处理步骤与责任人）与**4 个效果指标**（每个写明口径与计算方法）。我方提案承诺覆盖 6 种例外情形与 4 个指标，本仓库逐项兑现。

## 交付物

| 文件 | 内容 | 对应验收标准 |
|---|---|---|
| docs/sop-exceptions.md | 例外处理表：6 种情形 × 主责/协助岗位 / 逐步处理 / 时效 / 超时升级 / 闭环标志 | AC1 |
| docs/sop-metrics.md | 效果指标口径表：4 个指标 × 分子 / 分母 / 取数时点 / 排除项 / 计算方法 + 样例复算 | AC2 |
| docs/sop-main.md | 入会引导主流程与节点定义（T0/T1/T7/T14/T21/T30）、岗责边界 | 两份表的共同锚点 |
| samples/sample-2026-11.json | 虚构样例数据（站点甲 2026 年 11 月） | AC2 复算输入 |
| samples/README.md | 样例字段说明 | — |
| tools/check_metrics.py | 校验脚本：结构断言 + 样例重算 + 虚构自检 | AC1 / AC2 / AC3 |
| tools/md_to_docx.py | Markdown → Word 导出（提交的 SOP 表用 Word 交付） | 交付格式 |
| tools/run_all.py | 一条命令实跑全部检查，并把真实输出写成证据日志 | 证据 |
| sop-tables.docx | 两份表的 Word 版（A4 横向，7 张表） | 交付格式 |
| tests/test_docs.py | pytest 契约测试（含反向用例） | 全部 |
| docs/checks/ac-states.log | 机器可读证据日志（AC / 状态项 / 期望值 / 实测值 / 证据文件） | — |
| evidence/ | 实跑日志与 Word 渲染截图 | — |

## 仓库与匿名可读

仓库地址：https://github.com/liaoyuqing/clawhunt-2659-sop-onboarding（公开仓库，匿名可读）。

| 入口 | 匿名访问实测 |
|---|---|
| 仓库首页 | 200（261485 字节） |
| README.md | 200（243145 字节） |
| docs/sop-exceptions.md | 200（208530 字节） |
| docs/sop-metrics.md | 200（202951 字节） |
| docs/checks/ac-states.log | 200（181222 字节） |

实测方式：无 token、无浏览器登录态直接请求（Invoke-WebRequest 默认 UA），明细见 docs/checks/anon-check.log。

## 依赖与运行环境

- **运行依赖**：Python 3.11+；Word 导出需要 `python-docx`；测试需要 `pytest`。
- **数据库 / 中间件**：无。本单为文档交付，不连数据库、不调任何外部接口。
- **业务口径可复算**：指标样例由脚本读 `samples/sample-2026-11.json` 现算，不依赖任何系统。

依赖固定在 `requirements.txt`（python-docx 1.2.0、pytest 9.2.0）。安装（建议用 uv 的独立虚拟环境）：

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe python-docx pytest
# 或：python -m venv .venv; .venv\Scripts\pip install python-docx pytest
```

## 运行与逐条测试

> 以下命令在**默认环境**即可直接跑通：中文 Windows 下控制台编码为 cp936，而 `tools/check_metrics.py` 自身把输出强制为 utf-8，`tests/test_docs.py` 调用子进程时也显式传 `PYTHONIOENCODING=utf-8` 并按 utf-8 解码，两端编码一致，**不需要预设任何环境变量**。
> 若自行改动脚本导致输出乱码，可临时指定编码：PowerShell 用 `$env:PYTHONIOENCODING="utf-8"`，cmd 用 `set PYTHONIOENCODING=utf-8`（脚本已内置强制 utf-8，正常情况无需这一步）。

### 1) 校验脚本（AC1 / AC2 / AC3 一次性断言）

```powershell
python tools/check_metrics.py
```

预期输出（末行为机器可解析的汇总）：

```text
- exceptions=6
- scenarios_present=5 of 5
- with_steps=6
- with_owner=6
- owner_is_role=4
- metrics=4
- metric_names_ok=4
- numer_denom=4
- axes_complete=4
- sample_recomputed=4
- fictional_company_names=0 hits
- fictional_codenames_ok=1

OK exceptions=6 with_steps=6 with_owner=6 metrics=4 numer_denom=4 sample_recomputed=4 fictional=1
```

退出码 0 = 全绿；1 = 有不合格项（会逐条打印 `FAILED ...`）；2 = 用法错误。

### 2) 契约测试（含反向用例）

```powershell
python -m pytest -q tests/test_docs.py
```

预期输出：`33 passed`（33 个用例，其中 5 个反向用例故意改坏文档副本，断言校验脚本必须变红；仓库自带 pytest.ini 固定 rootdir 与 testpaths=tests，不会读到仓库外的配置）。

测试依赖随 `requirements.txt` 一起安装；不带虚拟环境也可跑：`python -m pytest -q`（自动读 pytest.ini）。

### 3) 导出 Word

```powershell
python tools/md_to_docx.py
```

预期输出：`WROTE sop-tables.docx tables=7 paragraphs=24`。

## 逐条验收对照

| AC | 原文 | 落点 | 复现方式 | 预期 |
|---|---|---|---|---|
| AC1 | 例外情形不少于 5 种，每种写明处理步骤与责任人 | docs/sop-exceptions.md 表一 + 表二 | `python tools/check_metrics.py` | `exceptions=6 with_steps=6 with_owner=6` 且 `scenarios_present=5 of 5` |
| AC2 | 效果指标 4 个，口径写明分子分母 | docs/sop-metrics.md 表一 | `python tools/check_metrics.py` | `metrics=4 numer_denom=4 axes_complete=4 sample_recomputed=4` |
| AC3 | 全部使用虚构示例 | 全仓库 | `python tools/check_metrics.py` + `python -m pytest -q tests/test_docs.py` | `fictional_company_names=0 hits`、`fictional_codenames_ok=1`，`33 passed` |

## 反向验证（故意改坏必须变红）

| 改法 | 预期报错 | 用例 |
|---|---|---|
| 删掉 E2 的主责岗位 | `owner missing: E2` | tests/test_docs.py::test_negative_missing_owner_turns_red |
| 能力卡完成率分子改成 37（等分子母） | `sample mismatch: M1` | tests/test_docs.py::test_negative_wrong_denominator_turns_red |
| 删掉首月活动参与率的分子 | `numer/denom empty: M3` | tests/test_docs.py::test_negative_metric_without_numerator_turns_red |
| 样例里混入真实公司名 | `real name hit` | tests/test_docs.py::test_negative_real_company_name_turns_red |
| 删掉 E5、E6 两种情形 | `exceptions=4 < 5` | tests/test_docs.py::test_negative_too_few_exceptions_turns_red |

## 指标口径速览

| 编号 | 指标 | 分子 | 分母 | 取数时点 | 排除项 |
|---|---|---|---|---|---|
| M1 | 30 天内能力卡完成率 | 入驻日起 30 天内能力卡「已确认」或「简版已确认」的会员数 | 同期新入会会员数 | 入驻日起第 31 日 00:00 定版，允许回溯补数 3 天 | 期内退出、重复合并、测试账号、能力卡「缺省」 |
| M2 | 首次资源推荐采纳率 | T7 首次推荐中点击「有意向」「已对接」的条数 | T7 首次推荐总条数 | 推荐发出后 14 天内归因 | 对象已退出、推荐后 3 天内流失、非首次推荐 |
| M3 | 首月活动参与率 | 入会 30 天内至少签到 1 次活动的会员数 | 同期新入会会员数 | 自然月结束后 3 个工作日 | 只看直播未签到、取消报名、开始前退出 |
| M4 | 入会复盘满意度 | T30 问卷 4 分与 5 分份数 | 有效回收问卷份数 | 问卷发出后 7 天截止 | 空白问卷、同一企业重复取最新一份 |

## 交付完整性说明

- 本单交付两份表的 **Markdown 原文**（docs/sop-exceptions.md、docs/sop-metrics.md）与**Word 版**（sop-tables.docx，A4 横向 7 张表），满足「Markdown 或 Word」两种格式任选其一之外的更严格要求：两份表在两个格式里都齐全。
- Word 版渲染截图见 evidence/docx-page-1.png 至 evidence/docx-page-5.png（共 5 页，由 PDF 渲染导出，用于核对表格未溢出）。
- 提案里承诺的 `examples/fixtures.json` 与 `metrics.docx` 已在 `samples/sample-2026-11.json` 与 `sop-tables.docx` 中兑现，字段与结构差异见下一节。

## 与提案的差异说明

提案承诺的文件名为 `exceptions.md`、`metrics.md`、`examples/fixtures.json`、`tools/check_metrics.py`；本仓库落地为 `docs/sop-exceptions.md`、`docs/sop-metrics.md`、`samples/sample-2026-11.json`、`tools/check_metrics.py`。内容范围一致，差异仅在目录与样例文件名；另按交付要求把校验脚本的核心断言同时写成 `tests/test_docs.py`（pytest 可跑）。

## 数据与保密

- 只用虚构代号；全仓库任何 Markdown / JSON 不得出现真实公司名、手机号、身份证号、邮箱形态，由校验脚本与测试双向断言。
- 不含客户名称、业务系统截图、平台密钥或中间件口令。
- 不引入任何第三方网络 SDK；本仓库无运行时联网行为。
