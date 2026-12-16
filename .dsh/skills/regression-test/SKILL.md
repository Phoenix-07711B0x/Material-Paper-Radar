---
name: regression-test
description: 对 Material Paper Radar 的任何代码、配置、知识库或文档修改执行回归测试时使用，包含按改动域选测试、离线隔离与交付检查。
---

# 回归测试工作流

## 何时使用

- 任何代码/配置/数据修改后、提交前。
- 修复 bug 时先写能复现的最小测试（失败），修复后转绿。
- 用户要求"跑一下测试/确认没回归"。

## 前提与底线

- 使用 `.venv\Scripts\python.exe`（当前 Python 3.11.9），测试框架为标准库 `unittest`；**不需要也不假设已安装 pytest/coverage**。
- 测试必须离线：mock `requests.get` 与 OpenAI client；不得读取真实 `.env` Key、访问 arXiv/RSS/DeepSeek 或消耗配额。
- 测试不得写真实的 `config/`、`reports/`、`logs/`；用 `tempfile.TemporaryDirectory()` 并 patch 路径常量（如 `term_enhancer.PENDING_FILE`、`FRONTIER_FILE`、`main.REPORT_DIR` 等，视测试点而定）。
- 不以真实运行 `main.py` / `run.bat` 作为单元测试或"验证"。
- 测试通过后必须仍能 `git status --short` 只见预期改动。

## 命令

```powershell
# 完整基线（当前为 13 个测试；新增测试后数量可增加）
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# 只跑一个文件（改动范围窄时先快跑）
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_sources.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_term_enhancer.py" -v
```

预期基线输出结尾：`Ran 13 tests ... OK`。任何 failure/error 都不得忽略；当前 `exit code 0` 才是通过（PowerShell 中 stderr 有 unittest 输出是正常的，要以退出码和最终 OK 为准）。

## 按改动域选测试（最低要求）

| 改动区域 | 至少验证 | 关键回归点 |
|---|---|---|
| `fetch_arxiv.py` / `sources.py` | `tests/test_sources.py`；新增 mock 用例 | RSS 成功解析、单源失败降级、DOI/标题去重、优先级、arXiv 兼容、`extract_doi` |
| `analyzer.py` | **新增**假 client 测试（现有套件没有） | Pydantic 归一化、score/score_breakdown 边界、未知章节降级、key_terms 最大 5、JSON 解析失败/fallback、来源字段不得被模型覆盖、prompt 内容 |
| `report.py` / `term_enhancer.py` | **新增**临时目录测试（现有套件没有） | `render_report` 关键标题/空值兜底/顺序、别名匹配、stable 渲染、pending/frontier upsert 幂等、渲染不写真实 config |
| `main.py` | **新增** mock fetch/analyze + 临时目录测试 | `filter_new_papers`、seen 读写、fallback 不入 seen、index 追加、写入顺序/失败回滚（修 P1 时） |
| `config/*.json`、知识库 | 全 JSON 解析 + 完整性检查 + `test_term_enhancer.py` | 别名碰撞/悬空引用/大小写或词序重复变体、BOM/缩进、旧数据兼容 |
| 仅文档 / AGENTS / skills | 核对引用字段、命令、路径与实际代码一致；跑完整基线 | 链接可达、命令可复制、无密钥/无本机绝对路径 |

**现有覆盖结论（审计 2026-12-16）**：13 个测试通过；但 `report.py` 渲染/写盘、`main.main` 编排、`screen_papers` / `analyze_one_paper` / `analyze_papers`、`render_unified_knowledge_sections` / `upsert_pending_term` / `upsert_frontier_term` 等关键路径没有被执行。不能因为 13 个测试绿就认为行为安全。

## 工作步骤

1. 开始前记录 `git status --short --branch` 与 `git diff --stat`。
2. 按上表先跑相关测试；若新增行为/修复，先补测试并确认修复前失败（记录失败输出/最小复现）。
3. 修复后重跑相关测试，再跑**完整** unittest。
4. 数据敏感改动（JSON/报告）额外检查：`git diff --stat` 仅显示目标文件；`git status --short` 不含 `.env`、日志、缓存、未预期 `config/`/`reports/` 变更。必要时用 `git diff -- config reports` 逐段人工核对。
5. 失败时保留原始错误、最小复现与运行命令；不要为了变绿而删除/跳过断言。如测试污染了真实数据，立即用备份恢复并如实报告。
6. 交付摘要写明：改了哪些文件；跑了什么命令；通过/失败/跳过数量；哪些行为没有测试覆盖；是否还有已知风险。

## 测试隔离小抄

- 假 OpenAI client：提供 `.chat.completions.create(...)` 返回带 `choices[0].message.content` 的对象，内容是可控 JSON 文本；不要调用 `make_client()`。
- 假 HTTP：`unittest.mock.patch("sources.requests.get", ...)` / `patch("fetch_arxiv.requests.get", ...)`，返回有 `.text` 与 `.raise_for_status()` 的对象（可参考 `FakeResponse`）。
- 术语/知识库写：先 `tempfile.TemporaryDirectory()`，在 `try/finally` 中替换并恢复 `term_enhancer.PENDING_FILE`、`FRONTIER_FILE`、`STABLE_FILE` 等常量；测试结束确认原文件未改。
- report/main 写：patch `main.REPORT_DIR` / 对应 `write_report` 的 `reports_dir` 为 temp 路径；不要直接调用真实的 `write_report(..., reports)`。
- 不要打印/断言真实 Key 的值；只可检查"占位符被拒绝/缺失时抛错"等行为（用临时环境变量/占位符）。
