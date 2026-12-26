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

---

## 阶段二：导入真实 2020—2026 年中央一号文件、四引擎升级与农经科研能力增强（2026-12-26）

### 1. 真实需求与目标
- 将原 3 份示例短文本迁移备份至 `data/demo_mock/`；从权威公开政务来源采集 **2020—2026 年共 7 份真实中央一号文件完整全文**（UTF-8 编码），存入 `data/sample_policies/2020_中央一号文件.txt` ~ `2026_中央一号文件.txt` 并严格核查字数与正文完整性（严禁编造正文）；
- 扩展 AI 引擎为 **DeepSeek / Gemini / OpenAI (GPT) / 离线规则兜底** 四种模式（OpenAI 默认 `https://api.openai.com/v1`、`gpt-4o-mini`，优先读取 `.env` 中的 `OPENAI_API_KEY`），侧边栏新增折叠项“高级设置：自定义 Base URL”；
- 优化长文本公文条款切分、提供“快速精选模式”与“全量深度模式”、新增实时进度条（`st.progress`）、本地缓存复用（`data/cache/`）与“重新强制编码”按钮；增强 API Key `.strip()` 清洗以及 `401` 鉴权失败/余额不足立即熔断机制；
- 升级农经实证科研价值：新增**每万字词频密度**（`*_per_10k`，消除篇幅偏差），在 Tab 4 明确标注编码引擎来源与生成时间，并新增可直接运行的 **Stata `.do` 实证示例代码**预览与一键下载。

### 2. 设计与实现方案
- **真实 7 年中央一号文件采集与质量核查**：
  - 将原示例文本迁移至 `data/demo_mock/`；
  - 通过检索中国政府网（`gov.cn`）、生态环境部（`mee.gov.cn`）与共产党员网（`12371.cn`）权威公开页面，编写 HTML 正文提取与清洗脚本抓取 2020—2026 年全部 7 份官方全文，逐篇核验字符数、首尾正文与编号条款结构：
    - `2020_中央一号文件.txt`（9,512 字，32 条实质条款，来源 `mee.gov.cn`）
    - `2021_中央一号文件.txt`（11,170 字，34 条实质条款，来源 `gov.cn`）
    - `2022_中央一号文件.txt`（9,934 字，37 条实质条款，来源 `gov.cn`）
    - `2023_中央一号文件.txt`（9,129 字，36 条实质条款，来源 `gov.cn`）
    - `2024_中央一号文件.txt`（7,830 字，30 条实质条款，来源 `gov.cn`）
    - `2025_中央一号文件.txt`（7,672 字，32 条实质条款，来源 `mee.gov.cn`）
    - `2026_中央一号文件.txt`（7,649 字，28 条实质条款，来源 `12371.cn`）
- **公文条款智能切分与编码引擎增强**：
  - `src/text_processor.py`：重构 `split_clauses()`，优先按公文自然段与 `（一）` 等标准条目标号提取完整政策条目，自动过滤发文标题、日期行、电头、纯一级章节标题及号召性结语；新增 `select_core_clauses()` 支持快速精选模式全文章节均匀抽样（7 份共 56 条；全量深度模式共 229 条）；
  - `src/llm_coder.py`：扩展 `ENGINE_CONFIGS` 加入 `OpenAI (GPT)`；新增 `resolve_base_url()` 支持自定义 Base URL；实现 `build_cache_key()`、`load_cached_coding_result()` 与 `save_coding_result_to_cache()` 持久化至 `data/cache/`（已在 `.gitignore` 中忽略 `data/cache/*.json`）；新增 `classify_fatal_api_error()` 对 HTTP 401/402/404 与余额不足立刻中止后续批次并给出中文排查指引；
  - `src/quant_analyzer.py` & `src/visualizer.py`：新增六大维度 `*_per_10k`（每万字词频密度）并默认展示于 Tab 2 趋势折线图；新增 `generate_stata_do_script()` 自动生成含 `import delimited`、`tsset year`、中文 `label variable`、`summarize` 与 `twoway connected` 趋势图的 `.do` 脚本；
  - `app.py` & `.env.example`：升级侧边栏四引擎与自定义 Base URL 折叠栏，Tab 3 加入编码模式切换、进度条、缓存复用提示与“重新强制编码”按钮，Tab 4 加入面板元数据溯源条与四合一导出（`.xlsx` / `.csv` / `.do` / `.md`）。

### 3. 实际报错与修复过程
- **采集源多站点容错**：抓取 2021 年文件时新华网旧链接返回 `HTTP 404`、法院网页面正文解析为 0 字，脚本自动顺延至中国政府网 `gov.cn` 官方页成功抓取（11,170 字）；抓取 2026 年文件时部分地方站与部委页面采用动态渲染或导航页（0 字或仅 1,113 字），脚本自动回退至共产党员网（`12371.cn`）权威全文页成功抓取（7,649 字，27 条完整编号条目）。
- **验证脚本运行环境排查**：
  1. 在 scratch 目录直接执行 `verify_phase2.py` 时触发 `ModuleNotFoundError: No module named 'src'`，系脚本位于项目目录外导致 `sys.path[0]` 非项目根目录，设置 `$env:PYTHONPATH='.'` 后解决；
  2. `AppTest.from_file("app.py")` 报 `FileNotFoundError`，系 Streamlit 相对路径按调用脚本所在目录解析所致，改为传入 `app.py` 绝对路径后复测全部通过（0 异常、0 告警，4 个引擎切换、7 份文件加载、缓存命中及 4 项下载按钮均验证正常）。

### 4. Git Commit 摘要
- Commit Message: `feat: 接入 2020-2026 真实中央一号文件，新增 GPT 引擎、本地缓存与 Stata .do 实证导出`
- 主要变更：迁移示例文本至 `data/demo_mock/`；新增 7 份 2020–2026 年中央一号文件全文；更新 `.env.example`、`.gitignore`、`src/text_processor.py`、`src/llm_coder.py`、`src/quant_analyzer.py`、`src/visualizer.py`、`app.py` 及交接/日志文档。

---

## 阶段二·科研平台化升级：解除预设框架限制，支持自定义主题维度与多理论编码框架（2026-12-26）

### 1. 真实需求与目标
- **科研反思驱动**：原系统写死了 6 大农经核心维度与 Rothwell & Zegveld 三分法，难以满足农业经济管理研究者围绕特定论文选题（如“农业碳排放”“农村土地流转”“产业链不同环节”或采用 McDonnell & Elmore 四分法）开展差异化实证分析的需求；
- **Tab 2 升级**：保留 6 大农经核心维度作为默认预设，在顶部新增可折叠的 `st.data_editor` 自定义主题维度配置面板，支持增删改维度名称、可选 Stata 前缀与中英文逗号分隔关键词，提供“应用自定义维度”与“恢复默认 6 大农经维度”按钮，全站图表、密度表、导出面板与 Stata `.do` 完全动态联动；
- **Tab 3 升级**：新增“政策编码理论框架”选择器，内置 **Rothwell & Zegveld 三分法（默认）**、**McDonnell & Elmore 四分法** 与 **自定义编码框架**（`st.data_editor` 自由增删类别与判定标准/关键词），动态拼装大模型 Prompt、动态生成堆叠图与学术解读，并强制要求缓存键纳入框架结构哈希、离线兜底模式不报 `KeyError`、Tab 4 动态适配当前类别列；
- **规范与留痕**：同步更新 `.agents/skills/agri-policy-coding/SKILL.md`，重启验证无报错后记录日志并提交 Git。

### 2. 设计与实现方案
- **动态主题维度与词典重分词联动**：
  - `src/text_processor.py` 新增 `retokenize_documents()`，当用户应用自定义维度时，自动将新关键词注册进 `jieba` 并重新分词，确保 Tab 1、Tab 2 词云/折线图与 Tab 4 面板严格同口径；
  - `src/quant_analyzer.py` 全面解除 6 维度与 3 工具硬编码：新增 `dimensions_to_editor_df()`、`parse_dimensions_from_editor_df()`（自动清理并生成唯一合法 Stata ASCII 前缀如 `dim_5`）、`build_variable_dictionary()`；重构 `analyze_dimensions_by_year()`、`merge_tool_shares_into_panel()`、`generate_stata_do_script()` 与 `generate_markdown_report()`，完全依据当前启用维度与编码框架类别动态生成列、标签、趋势图命令与学术报告。
- **多理论框架与防跨框架缓存污染**：
  - `src/llm_coder.py` 内置 `PRESET_FRAMEWORKS`（Rothwell & Zegveld 三分法、McDonnell & Elmore 四分法）及 `parse_custom_framework_from_editor_df()` 自定义解析器；
  - 新增 `compute_framework_hash()` 对框架名 + 类别名 + 判定标准 + 关键词计算 SHA-256 指纹并注入 `build_cache_key()`，彻底隔离不同框架与编辑后框架的本地缓存；
  - 新增 `build_system_prompt(framework)` 动态约束 LLM 输出合法类别；重构离线规则兜底引擎 `_extract_terms_from_category()` + `_offline_classify_single_dynamic()`，自动从类别关键词与学术说明提取特征词并兜底，彻底杜绝四分法或自定义框架下的 `KeyError`；
  - `src/visualizer.py` 新增 12 色学术色盘 `ACADEMIC_PALETTE`，`plot_dimension_trends()` 与 `plot_policy_tool_distribution()` 均自适应任意数量维度与理论类别。
- **界面与 Skill 同步**：
  - `app.py` 在 Tab 2 新增自定义维度 `st.data_editor`，在 Tab 3 新增三模式框架选择器、自适应多行 KPI 网格、带 `framework_hash` 键控的多选筛选器（防止切换框架触发 Streamlit 筛选默认值冲突），在 Tab 4 顶部展示完整维度与理论框架元数据溯源并联动四合一导出；
  - 更新 `.agents/skills/agri-policy-coding/SKILL.md`，补充 McDonnell & Elmore 四分法与自定义框架编码规范及缓存隔离原则。

### 3. 实际报错与修复过程
- **自动化全面验证**：编写端到端测试脚本覆盖“删减默认维度 + 新增‘农业碳排放与双碳’与无前缀‘农村土地制度改革’维度”、“三套框架动态 Prompt 与离线兜底（含自定义框架某类别关键词留空边界条件）”、“三套框架缓存键互不冲突校验”、“动态 Stata `.do` 变量标签核验”及 `Streamlit AppTest` 连续切换三套框架执行编码。
- **本轮未发生运行报错**：全部模块校验与 `AppTest` 一次性通过（0 异常、0 告警），服务在 `http://localhost:8501` 正常重启。

### 4. Git Commit 摘要
- Commit Message: `feat: 支持自定义主题维度与多套政策编码理论框架（三分法/四分法/自定义），全链路动态联动导出`
- 主要变更：更新 `src/text_processor.py`、`src/quant_analyzer.py`、`src/llm_coder.py`、`src/visualizer.py`、`app.py`、`.agents/skills/agri-policy-coding/SKILL.md` 及交接/日志文档。

---

## 阶段二·农经学术顶刊风格 UI/图表全面美化与一键启动脚本（2026-12-26）

### 1. 真实需求与目标
- 创建 `.streamlit/config.toml` 配置统一农经学术森绿护眼主题（`#2E6F40` / `#F6F8F6` / `#FFFFFF` / `#1F2D24`）；
- 在 `app.py` 注入精致且不破坏交互的自定义 CSS：升级深绿渐变 Hero Banner（含主标题、中文学术副标题与 4 枚核心特性徽章）、纯白圆角阴影 + 左侧森绿装饰条 KPI 指标卡片、立体清爽 Tabs 导航栏与层次分明的侧边栏；
- 将 `src/visualizer.py` 全面升级为 Nature / 经管顶刊级图表：统一低饱和学术色盘、折线图顶部横排图例 + 浅水平虚线网格 + `x unified` 悬浮提示、堆叠柱状图色块居中百分比标签、森绿渐变高频词横向条形图、以及 `1600×900` 高分辨率农经绿金色系中文词云；
- 在项目根目录提供 `run_app.bat`（Windows）与 `run_app.sh`（macOS/Linux）一键启动脚本方便课程验收；
- 重启验证全部 4 个标签页与图表渲染无错位、无报错后归档提交。

### 2. 设计与实现方案
- **主题与界面美化**：
  - 新增 `.streamlit/config.toml` 定义全局农经森绿与浅米灰白主题；
  - 更新 `app.py` 注入卡片化 `stMetric`、立体 Tabs 选中态、侧边栏标题层次与图表白底卡片边框，并重构 Hero Banner（含 4 枚磨砂徽章）。
- **学术期刊级图表升级（`src/visualizer.py`）**：
  - 定义 `ACADEMIC_PALETTE`（深森绿 `#2E6F40`、青灰蓝 `#3B7A9E`、大地金 `#D4A03E`、陶土橙 `#C86D51`、靛青 `#5C6BC0`、松石绿 `#4DB6AC` 等）与配套 `TOOL_COLOR_MAP`；
  - 折线图与堆叠柱状图均采用纯白底色、顶部横排无遮挡图例、浅虚线水平网格与中文学术字体栈；堆叠柱状图色块内居中标注白色百分比（`42.5%`）；高频词条形图采用森绿渐变并在柱子右侧标注词频；
  - 词云升级至 `1600×900`（`dpi=180`），自定义 `_agri_green_gold_color_func()` 呈现沉稳优雅的农经绿金色系。
- **一键启动脚本**：新增 `run_app.bat`（自动 `chcp 65001`、校验 `.venv`、激活并启动 `streamlit run app.py`）与 `run_app.sh`。

### 3. 实际报错与视觉核验修复过程
- **自动化验证**：重启 Streamlit 服务后执行 `verify_custom_frameworks.py`（含 `AppTest`），0 运行报错、0 告警。
- **内置浏览器实机 4 标签页视觉核验发现并修复了 3 处真实排版瑕疵**：
  1. **侧边栏按钮截断**：原双列 `st.columns(2)` 过窄导致「📂 加载内置一号文件」文字被省略号截断；修复为通栏上下排布按钮，完整显示按钮文本；
  2. **Tab 1 分词预览横向溢出**：`st.code` 默认单行展示前 80 个词导致横向裁切；修复为显式开启 `wrap_lines=True` 自动换行；
  3. **Tab 3 学术解读卡片显示原始 `**` 星号**：CommonMark 不解析原生 HTML `<div>` 块内部的 Markdown 加粗语法；新增 `_render_academic_summary_html()` 先做 `html.escape()` 再将 `**...**` 安全转为 `<strong>...</strong>` 与 `<br/>`，复测 `AppTest` 全部通过（0 异常、0 告警）。

### 4. Git Commit 摘要
- Commit Message: `style: 升级农经学术顶刊风格 UI 与高分辨率图表，新增一键启动脚本并修复 3 处视觉细节`
- 主要变更：新增 `.streamlit/config.toml`、`run_app.bat`、`run_app.sh`；更新 `src/visualizer.py`、`app.py`、`docs/ai_interaction_log.md` 与 `docs/HANDOFF.md`。

---

## 阶段二·可视化交互微调：年度趋势折线图精准单点 Tooltip 优化（2026-12-26）

### 1. 真实需求与目标
- 将 `src/visualizer.py` 中年度趋势折线图的 `hovermode` 从 `"x unified"` 改为 `"closest"`，避免多条曲线悬浮框堆叠过长，实现悬停于哪个数据点即精准展示该点信息；
- 为每条折线配置简洁美观的 `hovertemplate`（展示维度名称、年份、具体数值及单位，末尾加 `<extra></extra>` 消除多余副标题框），并将折点 `marker.size` 调整为 `8`；
- 重启验证后记录日志、更新交接文档并提交 Git。

### 2. 设计与实现方案
- 修改 `src/visualizer.py` 中的 `plot_dimension_trends()`：
  - 将 `hovermode` 设为 `"closest"`；
  - 按纵轴指标自动匹配展示单位（`每万字词频密度` → `次/万字`，`关注度占比(%)` / `维度内部占比(%)` → `%`，`词频` → `次`），通过 `hovertemplate="<b>%{fullData.name}</b><br>年份：%{x}<br>{metric_col}：{val_fmt}<extra></extra>"` 精准渲染单点提示并隐藏默认副标题框；
  - 将折点标记设为 `marker=dict(size=8, line=dict(width=1.5, color="#FFFFFF"))`。

### 3. 实际报错与修复过程
- 针对 4 种纵轴指标逐一校验生成图的 `hovermode`、`marker.size` 与 `hovertemplate` 均符合预期，重启 `streamlit run app.py` 监听 `http://localhost:8501` 正常；本轮未发生运行报错。

### 4. Git Commit 摘要
- Commit Message: `style: 优化年度趋势折线图单点精准悬浮提示与数据点大小`
- 主要变更：更新 `src/visualizer.py`、`docs/ai_interaction_log.md` 与 `docs/HANDOFF.md`。

---

## 阶段三·Streamlit Community Cloud 云端部署适配、安全审查与 GitHub 推送（2026-12-26）

### 1. 真实需求与目标
- 适配 Streamlit Community Cloud（Linux 云端环境）：新增 `packages.txt`（写入 `fonts-wqy-zenhei`）、增强 `src/visualizer.py` 递归扫描 `/usr/share/fonts/` 中文字体、核查 `requirements.txt` 无 Windows 专属依赖；
- 修改 `app.py` 使页面首次打开时默认自动加载 2020—2026 年 7 份中央一号文件全文，实现公网演示“开箱即看”；
- 检查 `data/cache/` 并更新 `.gitignore` 放行不含密钥的 `data/cache/*.json`，便于后续将安全编码缓存随仓库同步至云端免 Key 展示；
- 执行全仓严格安全扫描（排查 `sk-`、`AIza`、`ghp_` 等敏感凭证）、编写完整 `README.md`、切换默认分支为 `main`、关联 `https://github.com/yuanzhengC/AgriPolicy-Miner.git` 并尝试推送。

### 2. 设计与实现方案
- **云端 Linux 字体与依赖适配**：
  - 新增根目录 `packages.txt` 写入 `fonts-wqy-zenhei`；
  - 更新 `src/visualizer.py` 的 `find_chinese_font()`：在既有路径基础上增加 Linux `wqy-zenhei`/`NotoSansCJK` 常见路径及 `/usr/share/fonts`、`/usr/local/share/fonts` 递归扫描兜底；
  - 核查 `requirements.txt` 全部 12 项依赖均为跨平台标准库，无 `pywin32` 等 Windows 专属包。
- **公网开箱即看与缓存放行**：
  - 更新 `app.py`，通过 `st.session_state["auto_loaded_once"]` 控制首次打开自动加载 `data/sample_policies/` 7 份真实文件（且不影响点击“清空当前数据”后的清空行为）；
  - 检查 `data/cache/` 当前仅含 `.gitkeep`（无历史遗留 JSON），已从 `.gitignore` 移除 `data/cache/*.json` 以便后续提交安全的 DeepSeek 编码缓存用于云端免 Key 演示。
- **全仓安全扫描与 README**：
  - 全仓正则扫描 34 个非忽略文件，确认 `sk-`、`AIza`、`ghp_`、`Bearer` 等敏感凭证命中数为 **0**；通过 `git check-ignore -v` 逐一验证 `.env`、`.venv/`、`__pycache__/`、`*.pyc` 均被正确忽略；
  - 编写完整项目 `README.md`（含核心功能、一键启动方式、目录结构、公网演示链接占位与 Streamlit Cloud 部署步骤）。

### 3. 实际报错与修复过程
- 自动化安全扫描与 `Streamlit AppTest` 首次自动加载验证一次性通过（初始渲染即自动呈现 `7 份`、`2020–2026`、`62,896 字`、`16,864 / 229` 及 4 个导出按钮，0 异常、0 告警）。
- Git 远程推送状态详见提交后终端反馈（如遇身份认证拦截，将由用户完成 GitHub 授权后推送）。

### 4. Git Commit 摘要
- Commit Message: `chore: prepare for Streamlit Cloud deployment`
- 主要变更：新增 `packages.txt`、`README.md`；更新 `.gitignore`、`src/visualizer.py`、`app.py`、`docs/ai_interaction_log.md` 与 `docs/HANDOFF.md`。

---

## 阶段三·全平台模型兼容升级：侧边栏新增第 5 项“其他 OpenAI 兼容模型（自定义）”（2026-12-26）

### 1. 真实需求与目标
- 将左侧边栏模型引擎从 4 种升级为 5 种：保留 `DeepSeek`、`Gemini`、`OpenAI (GPT)`、`离线规则兜底`，新增第 5 项 **`其他 OpenAI 兼容模型（自定义）`**；
- 选中第 5 项时直接（非折叠地）显示 `Base URL（接口地址）`、`模型名称（Model）` 与 `API Key` 三个输入框，并附带简洁的常见兼容平台提示（通义千问、Kimi、智谱 GLM、硅基流动、本地 Ollama，且提示本地 Ollama 的 API Key 填 `ollama` 即可）；
- 确保 `src/llm_coder.py` 对自定义 Base URL（自动去首尾空格及末尾斜杠）与自定义模型名完全兼容，且本地缓存键正常区分不同自定义模型；
- 同步更新 `README.md`、追加日志、提交并推送至 GitHub `main` 分支。

### 2. 设计与实现方案
- **`src/llm_coder.py`**：
  - 在 `ENGINE_CONFIGS` 中新增 `其他 OpenAI 兼容模型（自定义）`；
  - `build_cache_key()` 针对自定义兼容模型生成独立 `custom_openai_*` 前缀并将 `engine`、`model`、`base_url` 全部纳入 SHA-256 哈希，确保通义千问、GLM、Ollama 等不同自定义模型缓存互不冲突；
  - `code_policy_clauses()` 对自定义模式下未填写 `Base URL` 或 `模型名称` 做前置校验并输出清晰中文提示；`resolve_api_key()` 正常放行 `ollama` 等非占位符密钥。
- **`app.py` & `README.md`**：
  - 侧边栏下拉选项扩展为 5 种，切换引擎时自动重置 `custom_base_url` 防止跨平台误发请求；选中第 5 项时直接平铺显示 3 个输入框及 `st.caption` 平台参考提示；
  - 同步更新 `README.md` 中的五模式全平台 AI 编码说明。

### 3. 实际报错与修复过程
- 执行自动化测试与 `Streamlit AppTest` 验证：5 项引擎选项齐全、自定义模式 3 个输入框直接可见、`resolve_base_url` 正确清理首尾空白与末尾斜杠、`ollama` 密钥被接受、3 个不同自定义平台/模型生成 3 个互异缓存键、缺少 Base URL/模型名时安全拦截；本轮未发生运行报错。

### 4. Git Commit 摘要
- Commit Message: `feat: 新增“其他 OpenAI 兼容模型（自定义）”第 5 种引擎模式并同步更新 README`
- 主要变更：更新 `src/llm_coder.py`、`app.py`、`README.md`、`docs/ai_interaction_log.md` 与 `docs/HANDOFF.md`。

---

## 阶段三·公网并发隐私隔离、正式演示链接更新与双 AI 记录完善（2026-12-26）

### 1. 真实需求与目标
- 强化公网多用户并发隐私隔离：确保仅对内置 2020—2026 年中央一号文件读写公共磁盘 `data/cache/`，用户自行上传的私有文档仅在各自 `st.session_state` 独立会话内存中缓存，绝不落盘；
- 将正式公网在线网址 `https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/` 写入 `README.md` 顶部（附免费版休眠约 20 秒唤醒提示与多用户并发隐私说明）；
- 在 `.gitignore` 新增忽略 `submission/` 目录，防止含个人学号姓名的最终提交包被误推至公开 GitHub；
- 完善 `docs/architect_ai_log.md`，准确记录规划决策层（Google AI Studio · Gemini Neon 模型）与工程执行层（Google Antigravity · Gemini Neon 模型）的双 AI 协同平台与模型信息，提交并推送至 GitHub。

### 2. 设计与实现方案
- **`app.py` 并发隐私隔离**：引入 `st.session_state["is_builtin_corpus"]` 状态标识；内置 7 份一号文件加载时设为 `True`（允许复用/写入 `data/cache/`），用户上传文件时自动设为 `False`（禁用公共磁盘缓存读写，所有结果与 API Key 严格局限于当前用户会话内存，并给出清晰隐私提示）；
- **`README.md` 与 `.gitignore`**：顶部替换正式公网 URL 与唤醒/并发说明，`.gitignore` 增加 `submission/` 忽略规则；
- **`docs/architect_ai_log.md`**：补充双 AI 协同平台与模型准确信息（Google AI Studio / Gemini Neon + Google Antigravity / Gemini Neon + 五模式内置线上引擎）。

### 3. 实际报错与修复过程
- 执行 `AppTest` 自动化验证及隐私隔离逻辑核查，确认初始自动加载与上传隔离逻辑运行正常（0 异常、0 告警），且 `git check-ignore submission/` 生效；本轮未发生运行报错。

### 4. Git Commit 摘要
- Commit Message: `chore: enforce multi-user cache privacy isolation, update live URL and AI logs`
- 主要变更：更新 `app.py`、`README.md`、`.gitignore`、`docs/architect_ai_log.md`、`docs/ai_interaction_log.md` 与 `docs/HANDOFF.md`。
