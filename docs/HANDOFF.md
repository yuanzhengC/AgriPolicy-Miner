# AgriPolicy Miner 项目交接文档（HANDOFF）

> 最后更新：2026-12-26 ｜ 当前阶段：**阶段三全部完成（公网正式上线 + 多用户并发隐私隔离 + 双 AI 留痕完善）**

## 1. 项目简介与当前进度
**AgriPolicy Miner** 是面向农业经济管理专业的涉农政策文本挖掘与实证量化分析平台（《AI 在经济管理研究中的应用》课程结课项目），采用 **Google AI Studio（Gemini Neon）规划决策 + Google Antigravity（Gemini Neon）工程执行** 的双 AI 协同开发范式。

- **公网在线演示**：`https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/`（免费版休眠时点击唤醒约 20 秒恢复）
- **GitHub 仓库**：`https://github.com/yuanzhengC/AgriPolicy-Miner`（`main` 分支）

已完成事项：
- [x] **阶段一**：环境核验（`Python 3.14.9`、`Git 2.56.0`）、工程规范、`/handoff` 工作流与基础 MVP
- [x] **阶段二**：内置 **2020—2026 年共 7 份真实中央一号文件全文**；五模式全平台引擎（DeepSeek / Gemini / OpenAI GPT / 其他 OpenAI 兼容模型自定义 / 离线规则兜底）；Tab 2 自定义主题维度与每万字词频密度；Tab 3 三套编码理论框架（三分法 / 四分法 / 自定义）；农经顶刊级 UI/图表、精准单点折线图 Tooltip 与 `run_app.bat` / `run_app.sh`
- [x] **阶段三**：云端 Linux 字体适配（`packages.txt`）、首次打开自动加载 7 份一号文件、多用户并发缓存隐私隔离（私有上传仅存独立 `session_state` 不落盘）、`README.md` 更新正式公网链接、`.gitignore` 忽略 `submission/`、双 AI 完整留痕（`docs/architect_ai_log.md` + `docs/ai_interaction_log.md`）并推送 GitHub

## 2. 本地与云端启动方式
- **Windows 一键启动**：双击 `run_app.bat`（macOS/Linux 执行 `bash run_app.sh`）
- **命令行启动**：`.\.venv\Scripts\streamlit.exe run app.py`（访问 `http://localhost:8501`）

## 3. 核心目录结构
- `app.py` / `.streamlit/config.toml`：四标签页农经学术风主界面（首次自动载入 7 年一号文件 + 并发隐私隔离）
- `src/`：`text_processor.py`、`quant_analyzer.py`、`llm_coder.py`、`visualizer.py`
- `data/`：`dicts/`、`sample_policies/`（2020–2026 一号文件）、`demo_mock/`、`cache/`
- `docs/`：`HANDOFF.md`、`ai_interaction_log.md`、`architect_ai_log.md`、`screenshots/`
- `.agents/`：`rules/assignment-tracker.md`、`workflows/handoff.md`、`skills/agri-policy-coding/`、`skills/econ-report-writer/`
- `packages.txt` / `requirements.txt` / `run_app.bat` / `run_app.sh` / `README.md` / `.env.example`

## 4. 安全与隐私红线
- `.env`、`.venv/`、`__pycache__/`、`*.pyc`、`.streamlit/secrets.toml` 与 `submission/` 均被 `.gitignore` 严格忽略，绝不提交真实 API Key 或个人隐私提交包至公开 GitHub。
- 公网多人并发访问时，用户私有上传文件仅存于独立会话内存，不写入共享磁盘 `data/cache/`。

## 5. 下一步待办事项（TODO）
1. 自动截取 6 张高清演示图存入 `docs/screenshots/`（含公网在线网址实景）；
2. 运行 `pack_submission.py` 生成最终课程提交文件夹与 5 大板块结课说明文档，完成终检。
