# AgriPolicy Miner AI 辅助开发交互日志

> 本文件用于如实记录《AI 在经济管理研究中的应用》课程结课项目 **AgriPolicy Miner** 的全周期人机协同开发过程，包括真实需求、设计方案、实际报错与修复过程及 Git 提交摘要。

---

## 阶段一：环境检查、工程规范建立与可运行 MVP 搭建（2026-12-25）

### 1. 真实需求与目标
- 检查本地 `python`（3.9+）与 `git` 运行环境；
- 初始化 Git 仓库与 `.gitignore`，建立作业自动记录规则 `.agents/rules/assignment-tracker.md`、一键交接工作流 `.agents/workflows/handoff.md`、日志与交接文档及 `docs/screenshots/` 目录；
- 编写农经专属双 Skills：`.agents/skills/agri-policy-coding/SKILL.md`（Rothwell & Zegveld 政策工具三分法）与 `.agents/skills/econ-report-writer/SKILL.md`（农经学术分析报告撰写规范）；
- 搭建 **AgriPolicy Miner** 可运行 MVP：内置农经词典与停用词表、3 份示例涉农政策（2022–2024）、文本处理/量化分析/LLM 编码（DeepSeek + Gemini OpenAI 兼容端点 + 离线规则兜底）/可视化四大模块及四标签页 Streamlit 主界面；
- 创建 `.venv`、安装依赖、完成首次启动验证并提交 Git。

### 2. 设计与实现方案
- **环境核验**：终端确认系统已安装 `Python 3.14.9` 与 `Git 2.56.0`，满足前置条件。
- **工程与安全规范**：配置 `.gitignore` 严格忽略 `.venv/`、`__pycache__/`、`.env`、`*.pyc`、`.DS_Store`；`.env.example` 仅保留占位符；`app.py` 侧边栏 API Key 密码框不回显 `.env` 明文。
- **核心模块设计**：
  - `data/dicts/`：`agri_dict.txt` 收录 100+ 农经专业词汇，`stopwords.txt` 收录中文及公文高频虚词；
  - `data/sample_policies/`：构建 2022–2024 三份涉农示例政策文本，体现从粮食稳产保供向农业新质生产力与智慧农业演化的梯度特征；
  - `src/text_processor.py`：支持 `.txt`/`.docx`/`.pdf` 解析、文件名 4 位年份正则提取、`jieba` 自定义词典高权重加载及条款切分；文本文件读写显式指定 `encoding="utf-8"`；
  - `src/quant_analyzer.py`：实现六大农经核心维度年度词频与关注度占比测算、Stata 友好面板构建及 Markdown 学术报告生成；
  - `src/llm_coder.py`：统一通过 `openai` SDK 兼容调用 DeepSeek（`https://api.deepseek.com` / `deepseek-chat`）与 Gemini（`https://generativelanguage.googleapis.com/v1beta/openai/` / `gemini-2.5-flash`），内置离线规则兜底与 API/JSON 容错；
  - `src/visualizer.py`：基于 `plotly` 绘制维度趋势图、高频词横向条形图与政策工具堆叠柱状图；词云模块自动检测 Windows/macOS/Linux 常见中文字体（本机命中 `C:\windows\Fonts\msyh.ttc`），缺字体时优雅提示不崩溃；
  - `app.py`：构建侧边栏引擎配置与批量导入控件，主界面 4 个标签页覆盖预处理、可视化、AI 政策工具编码与 `.xlsx` / `.csv`（`utf-8-sig`）/ `.md` 一键导出。

### 3. 实际报错与修复过程
- **依赖安装验证**：在 `Python 3.14.9` 环境下创建 `.venv` 并安装 `requirements.txt` 全部 12 项依赖（含 `streamlit 1.69.0`、`pandas 3.1.2`、`wordcloud 1.9.6`、`jieba 0.42.1` 等），一次安装成功，未出现编译失败。
- **真实告警捕获与修复**：使用 `streamlit.testing.v1.AppTest` 对 `app.py` 执行端到端交互测试（加载示例数据 -> 触发离线政策工具编码 -> 验证导出组件）时，虽无运行异常，但终端真实捕获到 15 条 `Streamlit 1.69.0` 弃用告警：
  `Please replace use_container_width with width. For use_container_width=True, use width='stretch'.`
  - **根因**：当前安装的 `streamlit 1.69.0` 已逐步弃用 `use_container_width=True` 参数；
  - **修复**：通过 `inspect.signature` 核验 `button`、`dataframe`、`plotly_chart`、`pyplot`、`download_button` 五个接口均原生支持 `width="stretch"`，将 `app.py` 中全部 15 处 `use_container_width=True` 统一替换为 `width="stretch"`，并将 `requirements.txt` 中 `streamlit` 最低版本调整为 `>=1.50.0`；
  - **复测结果**：重新运行 `AppTest` 与 `streamlit run app.py --server.headless true --server.port 8501`，实现 0 异常、0 弃用告警，服务正常监听 `http://localhost:8501`。

### 4. Git Commit 摘要
- Commit Message: `feat: 初始化 AgriPolicy Miner 工程规范、农经技能与阶段一可运行 MVP`
- 主要变更：新增 `.gitignore`、`.env.example`、`requirements.txt`、`.agents/` 规则/工作流/双 Skills、`data/` 词典与示例政策、`src/` 四大核心模块、`app.py` 及 `docs/` 日志与交接文档。
