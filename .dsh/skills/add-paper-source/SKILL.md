---
name: add-paper-source
description: 为 Material Paper Radar 新增或调整 RSS/Atom 文献信源时使用，覆盖配置字段、优先级规则、离线验证和文档同步。
---

# 新增文献信源

## 何时使用

- 用户要求新增、启用、停用或调整一个**标准 RSS/Atom** 期刊信源。
- 不是给 arXiv 抓取逻辑或非 RSS API 加功能；那些需要改 Python，另做设计、测试与确认。

## 先读

- [AGENTS.md](../../../AGENTS.md)：修改边界与测试/隐私要求。
- [docs/architecture.md](../../../docs/architecture.md) 的"关键业务规则"和"扩展指引"。
- [docs/data_schema.md](../../../docs/data_schema.md) 的 `Paper`、`SourceConfig`、`config/sources.json`。

## 修改边界

- 标准 RSS/Atom 信源**只改 `config/sources.json`**，不要改 `sources.py` / `fetch_arxiv.py`。
- 不把信源名称、URL、期刊列表硬编码进代码；不把真实 Key/Token 放进配置或日志；RSS URL 中如有私有凭据，先停下来问用户。
- 不改 `reports/`、知识库或其他信源配置；不为了"顺手清理"重排整个 sources.json。
- 加完必须运行离线测试；不要用真实 `main.py` 做验证（会消耗 API 并写运行数据）。

## 步骤

1. **读现状**：确认 `git status` 干净；读取 `config/sources.json` 和 `docs/data_schema.md`。当前 `sources` 是 `{"sources": [...]}`，14 个启用源。
2. **确认信源可用**：优先使用出版社/期刊官方 RSS/Atom URL；检查 URL 是 http(s)、非重复 `source_name`/`rss_url`。不要凭印象编造 RSS 地址。
3. **选择 category 与 priority**（必须用中文全角字符串完全匹配）：
   - `Level 2：综述层`（现有值 20、21）；`Level 3：Acta层`（30、31、32）；`Level 4：专业领域层`（40–52）；`Level 5：预印本层`（90）。
   - `priority` 在同一层级内唯一、**数值越小越优先**；不要打破已有的层级顺序。
   - 新信源一般放在同层级末尾；不确定层级时先问用户。
4. **追加一个 JSON 对象**，字段齐全（`load_sources` 只保留 `source_name` 与 `rss_url` 都非空的项）：

   ```json
   {
     "source_name": "期刊显示名",
     "publisher": "出版社",
     "rss_url": "https://官方地址",
     "homepage": "https://期刊主页",
     "category": "Level 4：专业领域层",
     "priority": 53,
     "enabled": true
   }
   ```

   `enabled` 必须是 JSON boolean（`true`/`false`），不要写成字符串 `"false"`——`bool("false")` 为真。
5. **验证 JSON 可解析**：

   ```powershell
   .\.venv\Scripts\python.exe -c "import json; d=json.loads(open('config/sources.json', encoding='utf-8-sig').read()); print(len(d['sources']), 'sources')"
   ```

6. **离线测试**（必须）：

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_sources.py" -v
   ```

   `test_source_loading` 当前断言至少 14 个源且包含若干固定名称；只增源一般不需要改断言。若新增行为/格式/去重规则，需补 mock `requests.get` 的测试。禁止在单元测试中访问真实网络。

7. **可选的真实 RSS 冒烟检查**（仅在用户允许联网、或任务明确要求时）：用 `.venv` Python 调用 `sources.fetch_rss_source(SourceConfig(...), max_results=1, timeout=20)`，只打印数量、标题片段、异常信息；不要把完整配置/日志中的潜在令牌输出。若源返回空或解析失败，不要把它当作成功启用，先报告。
8. **同步文档**：更新 `README.md` 中源数量/描述；若字段或语义变化，更新 `docs/data_schema.md`；若影响架构约束，更新 `docs/architecture.md`；在 `CHANGELOG.md` 的 `[未发布]` 记录。无 schema 变化时可只更新 README 的数量与 CHANGELOG。
9. **回归与提交**：按 `.dsh/skills/regression-test/SKILL.md` 跑完整测试；检查 `git diff` 只包含预期 sources/文档；提交信息示例 `feat: 新增 <期刊名> RSS 信源`。

## 检查清单

- [ ] 只改了 `config/sources.json`（以及必要的测试/文档），没有改抓取代码。
- [ ] `source_name`、`rss_url` 唯一；JSON 可解析；`enabled` 是布尔值。
- [ ] category 精确、priority 同层唯一且顺序合理。
- [ ] `test_sources.py` 与完整基线测试通过；没有真实网络/Key。
- [ ] README/CHANGELOG 已同步；没有提交 `.env`、缓存、日志。
- [ ] 如源不可用，已如实告知用户而不是静默加入。
