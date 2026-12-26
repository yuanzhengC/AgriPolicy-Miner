# AgriPolicy Miner 项目交接文档（HANDOFF）

> 最后更新：2026-12-26 ｜ 当前阶段：**阶段二全部完成（7 年真实一号文件 + 动态维度/多框架 + 农经顶刊级 UI/图表 + 一键启动脚本）**

## 1. 项目简介与当前进度
**AgriPolicy Miner** 是面向农业经济管理专业的涉农政策文本挖掘与实证量化分析平台（《AI 在经济管理研究中的应用》课程结课项目）。

已完成事项：
- [x] **阶段一**：环境核验（`Python 3.14.9`、`Git 2.56.0`）、工程规范、`/handoff` 工作流与基础 MVP
- [x] **阶段二·真实语料与四引擎**：内置 **2020—2026 年共 7 份真实中央一号文件全文**（原示例备份于 `data/demo_mock/`）；支持 **DeepSeek / Gemini / OpenAI (GPT) / 离线规则兜底** + 自定义 Base URL、公文编号条款智能切分、进度条、本地缓存与 `401`/余额不足快速熔断
- [x] **阶段二·动态维度与多理论框架**：Tab 2 支持 `st.data_editor` 自定义研究维度与关键词（自动重分词联动全站与 Stata `.do`）；Tab 3 支持 **Rothwell & Zegveld 三分法 / McDonnell & Elmore 四分法 / 自定义编码框架**，含框架哈希缓存隔离与零 `KeyError` 离线兜底
- [x] **阶段二·顶刊级 UI 与一键验收脚本**：配置 `.streamlit/config.toml` 农经森绿学术主题、Hero Banner、卡片化 KPI、立体 Tabs、低饱和 Nature/经管顶刊色盘图表与 `1600×900` 绿金词云；新增 `run_app.bat` / `run_app.sh` 一键启动脚本；通过实机 4 标签页视觉核验并修复侧边栏按钮截断、分词预览换行与学术解读加粗渲染 3 处细节

## 2. 本地环境与一键启动方式
- **Windows 一键启动**：直接双击项目根目录的 `run_app.bat`
- **macOS / Linux 一键启动**：在终端执行 `bash run_app.sh`
- **命令行启动**：在项目根目录 PowerShell 执行 `.\.venv\Scripts\streamlit.exe run app.py`
- 默认访问地址：`http://localhost:8501`
- 大模型密钥：复制 `.env.example` 为 `.env` 填入 `DEEPSEEK_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY`（`.env` 与 `data/cache/*.json` 均已被 `.gitignore` 忽略），或在侧边栏临时输入。

## 3. 核心目录结构
- `.streamlit/config.toml`：农经森绿学术主题配置（`#2E6F40` / `#F6F8F6`）
- `run_app.bat` / `run_app.sh`：跨平台一键启动脚本（供课程演示与老师验收）
- `app.py`：四标签页动态科研界面（顶刊级卡片 CSS + 动态维度/框架联动 + Stata `.do` 导出）
- `src/text_processor.py`：`.txt`/`.docx`/`.pdf` 解析、年份提取、公文条款切分与 `retokenize_documents()` 动态重分词
- `src/quant_analyzer.py`：动态维度每万字词频密度/占比、动态变量字典、Stata 面板与 `.do` 脚本及 Markdown 报告生成
- `src/llm_coder.py`：三模式理论框架（三分法/四分法/自定义）、动态 Prompt、框架哈希缓存隔离、四引擎与动态离线兜底
- `src/visualizer.py`：低饱和学术色盘 Plotly 图表（顶部横排图例、单点精准 `closest` 悬浮提示、堆叠图居中百分比）+ `1600×900` 绿金高分辨率词云
- `data/sample_policies/`：2020—2026 年 7 份真实中央一号文件全文（`data/demo_mock/` 备份示例；`data/cache/` 本地缓存）

## 4. 已知问题与注意事项
- **Streamlit 1.69.0 兼容**：全项目统一使用 `width="stretch"`；Tab 3 类别筛选器按 `framework_hash` 键控，防止切换框架报错。
- **编码缓存隔离**：修改编码理论框架或类别定义会自动变更缓存键哈希，不会误读旧缓存；`data/cache/*.json` 已被 Git 忽略。

## 5. 下一步待办事项（TODO）
1. 使用真实 API Key（DeepSeek / Gemini / OpenAI）分别以三分法与四分法跑通 2020–2026 年中央一号文件编码并对比一致性；
2. 截取美化后的 4 个核心页面与顶刊图表高清截图保存至 `docs/screenshots/`；
3. 编写面向课程提交与复现的完整 `README.md`，并结合导出的 `.csv` / `.do` / `.md` 完成结课论文。
