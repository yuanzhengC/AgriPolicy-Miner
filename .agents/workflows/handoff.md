---
description: 一键执行课程项目交接检查、日志追加、HANDOFF 更新、Git 提交并生成新对话接棒提示词
---

# `/handoff` 一键交接工作流

当用户输入 `/handoff` 或明确表示“准备交接”时，AI 助手必须严格按以下顺序执行交接流程：

## 步骤 1：安全红线检查
1. 运行 `git status --short` 与 `git ls-files .env`，确认 `.env` 未被 Git 追踪且无真实 API Key 写入受追踪文件。
2. 如发现 `.env` 被误追踪，立即执行 `git rm --cached .env` 并提醒用户检查 `.gitignore`。

## 步骤 2：追加开发交互日志
1. 回顾本轮实际完成的任务、文件改动、遇到的真实报错及修复过程（严禁编造）。
2. 将本轮记录以标准 Markdown 二级标题格式**追加**到 `docs/ai_interaction_log.md` 末尾。

## 步骤 3：覆写更新 `docs/HANDOFF.md`
1. 覆写更新 `docs/HANDOFF.md`，严格将全文控制在 **150 行以内**，确保新对话可快速读取。
2. 必须包含以下章节：
   - 项目简介与当前阶段进度；
   - 本地环境与一键启动命令；
   - 核心目录与模块清单；
   - 已知问题与注意事项；
   - 下一步待办事项（TODO）。

## 步骤 4：规范 Git 提交
1. 再次确认无敏感信息后，执行 `git add -A` 与语义化 `git commit -m "<type>: <简明中文摘要>"`。
2. 如日志中需要补充最新 commit hash，可在提交前先写明摘要或提交后核对 `git log -1 --oneline`。

## 步骤 5：输出“接棒提示词”
在回复末尾提供一个可直接复制粘贴到新对话的代码块，模板如下：

```text
请先读取 docs/HANDOFF.md 恢复 AgriPolicy Miner 项目的上下文，并遵守 .agents/rules/assignment-tracker.md 中的记录与安全规范。了解当前进度后，我们继续推进下一步任务：[填写具体下一步任务]。
```
