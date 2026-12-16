# 版本管理约定

## 仓库与分支

- 正式仓库：<https://github.com/Phoenix-07711B0x/Material-Paper-Radar>，默认分支 `main`。
- 本地 `origin` 指向上述仓库，`main` 跟踪 `origin/main`。
- `main` 始终保持可运行、可回退；每个发布版本在 `main` 上打附注标签。
- 新功能、修复使用短期分支：`feature/<主题>`、`fix/<主题>`、`docs/<主题>`，自测后合并回 `main`。小改动可直接提交到 `main`。

## 纳入与排除的内容

- 纳入：源码、测试、`config/` 知识库、`docs/` 项目文档、最新日报 `reports/daily_report.md`、索引 `reports/index.csv`、示例报告 `reports/examples/` 与 `reports/sample_term_enhanced_report.md`。
- 不纳入：`.env` 等本地密钥（仅提交 `.env.example` 模板）、`.venv/`、`__pycache__/` 等缓存、`logs/`、`.uploads/`。
- `AI_AUDIT_HANDOFF.md` 含本机路径，仅保留在本地，不提交。
- 历史运行报告（`reports/*_analysis.json`、`reports/*_daily_report.md`）与运行状态 `reports/seen_papers.json` 由 `.gitignore` 排除，仅保留在本地；如需公开示例，放入 `reports/examples/`。
- 仅本机使用的文件可写入 `.git/info/exclude`，不会随仓库发布。

## 提交约定

- 提交信息推荐 Conventional Commits：`feat:` 新功能、`fix:` 修复、`docs:` 文档、`refactor:` 重构、`test:` 测试、`chore:` 维护。
- 每次提交只做一件事；提交前查看 `git status` 与 `git diff --cached`。
- 提交前运行测试：

  ```powershell
  .\.venv\Scripts\python.exe -m unittest discover -s tests -v
  ```

- 严禁把 `.env` 或真实 API Key 写入任何受版本控制的文件。

## 版本号与发布流程

- 版本号遵循 SemVer：`MAJOR.MINOR.PATCH`。0.x 阶段：新功能升 MINOR，修复升 PATCH，破坏性变更在 CHANGELOG 中注明。
- 发布步骤：
  1. 确认测试通过、工作区干净。
  2. 更新 `CHANGELOG.md`：将「未发布」内容移入新版本并写明日期。
  3. 提交并打附注标签：`git tag -a vX.Y.Z -m "vX.Y.Z <说明>"`。
  4. 推送：`git push origin main` 与 `git push origin vX.Y.Z`（或 `git push origin main --tags`）。
- 常用检查：`git log --oneline --decorate`、`git tag -n`、`git status --short --branch`。

## 版本记录

- `v0.1.0`（2026-08-12）：首个公开发布基线，对应提交 `76a33f7`（v0.1 初始提交 + 示例报告）。
