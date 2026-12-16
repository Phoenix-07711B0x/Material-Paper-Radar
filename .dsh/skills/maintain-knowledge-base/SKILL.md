---
name: maintain-knowledge-base
description: 维护或审核 Material Paper Radar 的 stable、术语定义、frontier、pending 知识库时使用，强调备份、结构校验、双份同步与回滚。
---

# 知识库维护

## 何时使用

- 用户明确要求新增/修订教材术语、补充别名、审核 frontier/pending 术语或治理知识库数据质量时。
- 不适用于自动把 pending 升级 stable、批量重写历史报告或重算 count；这些属于需要单独批准的数据修复任务。

## 先读

- [AGENTS.md](../../../AGENTS.md) 的"数据与隐私规则"与"修改边界"。
- [docs/data_schema.md](../../../docs/data_schema.md) 第 3 节（各 JSON 的字段/现状）与第 6 节（已知不一致）。
- [docs/architecture.md](../../../docs/architecture.md) 的"知识库与术语增强"。

## 当前数据关系（审计基线 2026-12-16）

| 文件 | 当前规模 | 读/写 | 要点 |
|---|---:|---|---|
| `config/stable_knowledge.json` | 160 节点 | 代码只读 | 11 字段；`nodes` 包装；渲染主来源；有 `grain growth` 别名碰撞、悬空 child `晶粒细化` |
| `config/term_definitions_sjtu.json` | 139 条 | 代码读 | 顶层直接 term→对象；与 stable 的 139 项当前逐项一致；stable 另有 21 节点 |
| `config/frontier_knowledge.json` | 1 条示例 | 渲染时 upsert 写 | 只有 `FRONTIER_SEEDS` 3 个种子可进入；status `pending_review`；示例数据仍在 |
| `config/pending_terms.json` | 156 条 | 渲染时 upsert 写 | status `pending_definition`；count 目前非幂等（每渲染一次 +1），不得当作唯一论文数 |
| `config/knowledge_tree_sjtu.json` | 10 章/26 节点 | 无代码读取 | 教材大纲参考；与 `ALLOWED_CHAPTERS` 是不同体系 |
| `config/unknown_terms.json` | `{"terms":{}}` | 仅 term_stats 读 | 遗留；`record_unknown_terms` 无调用 |

## 硬性边界

1. **先备份再改**。在仓库外（如 `%TEMP%\mpr-kb-backup-<时间戳>\`）复制所有将修改的 `config/*.json`，记录文件 hash；绝不把备份提交进 Git。
2. **不自动升级/删除**：pending → stable 必须人工审核；不得为了减少 pending 数量自动合并/删除；同义变体先去重方案需用户确认。
3. **不手改生成计数**：`pending.count` / `frontier.count` 当前会随渲染累加，属已确认代码缺陷（P0-2 待修）。除用户批准的专项数据修复外，不要手动重算/改 count；也不要在普通词条维护中顺手批量"修数"。
4. **双份同步**：stable 与 term_definitions 重叠的 139 个术语，别名/定义/章节/importance 等改动要同步到两份；只改一份会造成漂移。新增 stable 专属节点/子树时先确认它是否应在 term_definitions 中。
5. **不编造定义**：定义、背诵说明、来源必须来自用户/教材/可核验来源；不确定写 `needs_review`/说明或留给用户，不杜撰。
6. **保留格式**：这两个大 JSON 是 `utf-8-sig` + `indent=2` + `ensure_ascii=False`；不要用会全文件重排/改换行/去 BOM 的工具。优先用可审查的小脚本只改目标 term。
7. **不动历史**：不批量改写 `reports/`、index、seen 来"配合"知识库，除非另有单独批准的数据修复方案。

## 维护流程

1. **确定范围**：列出要修改的具体 term/字段与理由；如为批量清洗（>少量词条），先交只读审计与方案，获用户明确批准。
2. **备份**（示例）：

   ```powershell
   $backup = Join-Path $env:TEMP ("mpr-kb-backup-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
   New-Item -ItemType Directory -Force -Path $backup | Out-Null
   Copy-Item config\*.json $backup
   Get-FileHash config\*.json -Algorithm SHA256 | Out-File (Join-Path $backup "hash-before.txt")
   ```

3. **读取目标与关联项**：确认 stable 节点是否存在、term_definitions 是否也有、别名/子节点/关联是否引用到不存在的名字。
4. **做最小修改**：只动必要字段。新增别名时检查：大小写不敏感归一后是否与现有别名/名称冲突；英文 alias 的连字符/空格变体；是否需同时写入 stable 与 term_definitions；需要时增加 `test_term_enhancer.py` 的映射回归用例。
5. **结构校验（全部 config JSON）**：

   ```powershell
   .\.venv\Scripts\python.exe -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8-sig')) for p in pathlib.Path('config').glob('*.json')]; print('JSON OK')"
   ```

   另做只读完整性检查（不写回）：别名大小写归一后是否碰撞；`children`/`priorities` 引用是否缺失；pending 是否有大小写/词序重复变体；各层 status 是否合法；计数是否异常。当前没有正式校验脚本；临时脚本放 `%TEMP%`，若用户要求落库再新增测试/脚本。

6. **回归测试**（必须，见 `.dsh/skills/regression-test/SKILL.md`）：

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   ```

   若改动了别名，补一条映射断言；不要仅凭"JSON 能解析"就交付。

7. **核对结果**：报告改动 term 数、字段、before/after 结构差异（不是只给整文件 diff）；确认 tests `OK`。更新 `docs/data_schema.md` 的"当前数量/现状"（若数量/结构改变）与 `CHANGELOG.md`。
8. **提交与回滚**：提交信息示例 `docs(knowledge): 补充 Hall-Petch 别名` 或 `fix(knowledge): 修正 ...`；只提交目标 JSON + 测试/文档，不带备份。失败时用备份恢复，并在交付中说明回滚。

## 不可做的事

- 不把 `pending_terms.json` 的术语一次性自动迁到 `stable_knowledge.json`。
- 不在没有用户批准时删除示例 `frontier_knowledge.json`、修改 `FRONTIER_SEEDS` 或重构 `term_enhancer.py`。
- 不直接把外部/模型生成的术语解释当成已审核教材定义。
- 不手工修改 `reports/` 或 `.gitignore` 来隐藏误写文件。
