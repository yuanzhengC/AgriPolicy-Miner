# 架构顾问 AI（规划与决策层）真实交互记录

> **双 AI 协同平台与模型配置说明**
> - **规划决策层（架构顾问 AI）**：**Google AI Studio（Gemini Neon 模型）**，负责农经选题论证、学术理论校准、架构排雷审查与提示词工程设计；
> - **工程执行层（编码与部署 Agent）**：**Google Antigravity（反重力，底层同样使用 Gemini Neon 模型）**，负责代码实现、Skills/Rules/Workflows 落地、端到端调试、内置浏览器实机核验与 GitHub/云端部署；
> - **系统内置线上分析引擎**：支持 **DeepSeek**、**Gemini**、**OpenAI (GPT)**、**其他 OpenAI 兼容模型（自定义 Base URL）** 及 **离线规则兜底** 五种模式。

## 轮次 1：专业背景结合与项目选题论证
- **我的需求**：说明自己是农业经济管理专业、平时使用反重力（Google Antigravity，底层 Gemini Neon 模型），但尚未确定结课作业方向，请求 Google AI Studio（Gemini Neon 模型）结合农经专业痛点推荐选题。
- **AI 建议与决策**：对比“农户调研数据清洗与三线表助手”“涉农政策文本挖掘与量化分析工具”“农产品价格波动追踪 Agent”三个方案的农经贴合度与实现风险后，我选定了**方案二（AgriPolicy Miner）**，并明确自己持有 DeepSeek 与 Gemini API Key（不确定本地 Python 环境）。

## 轮次 2：工程化自动留痕、跨对话交接机制与指令核查整合
- **我的需求**：
  1. 提出能否让反重力（Google Antigravity）按作业要求自动保存开发过程记录以便直接提交；
  2. 敏锐指出单次对话上下文长度有限，询问是否需要建立跨对话交接机制；
  3. 发现前期分次给出的提示词容易混乱，要求将所有指令合并为唯一一份完整指令，并提前核查是否存在错误或隐患。
- **AI 协同方案**：Google AI Studio（Gemini Neon）设计了 `.agents/rules/assignment-tracker.md`（自动记录规则）与 `.agents/workflows/handoff.md`（`/handoff` 跨对话交接工作流 + `docs/HANDOFF.md`），并在核查后提前规避了 4 个典型开发陷阱（Windows CSV `utf-8-sig` 防乱码、`openpyxl` 导出依赖、中文词云字体自动检测防方框、统一采用 `openai` SDK 避免多模型 SDK 冲突），交由 Google Antigravity 一次性工程落地。

## 轮次 3：MVP 验收、DeepSeek 401 报错排查与实证数据联动核验
- **我的反馈与质疑**：
  1. 跑通首个网页版后，调用 DeepSeek 时触发 `AuthenticationError: 401`（程序自动回退为离线规则兜底未崩溃）；在排查引导下定位到是粘贴 API Key 时漏掉了前缀 `sk-`，补全后立即调用成功；
  2. 随后主动追问关键的数据一致性问题：“用 DeepSeek 重新编码后，最后一栏实证面板导出里的数据会不会同步更新成这一次的结果？”
- **验证结果**：经对照 Tab 3 与 Tab 4 数值核验，确认 `st.session_state` 实时联动生效，中文词云与折线图显示正常，进入第二阶段真实数据升级。

## 轮次 4：自主节奏控制与多模型引擎扩展
- **我的决策与需求**：观察反重力（Google Antigravity）当前对话上下文余量充足，自主决定暂不切换对话窗口；同时提出“仅支持 DeepSeek 和 Gemini 引擎太少”，要求新增 **OpenAI (GPT)** 引擎，并与真实 2020—2026 年近 7 年中央一号文件、计量经济学“每万字词频密度”及自动生成 Stata `.do` 代码合并推进。

## 轮次 5：学术严谨性质疑与“自定义研究平台”重构（核心创新转折）
- **我的学术质疑**：验收第二阶段后，我提出两个核心科研问题：“主题演化中的六大维度是怎么来的、是否可靠、我能否自己指定研究方向？AI 编码的供给型/需求型/环境型三大类是怎么来的、能否由研究者自己设置？”
- **AI 解答与重构方案**：Google AI Studio（Gemini Neon）明确了六大维度为农经宏观政策通用基线，三类政策工具源自经典的 **Rothwell & Zegveld (1981)** 理论框架；随后采纳我的建议，打破固定预设局限，由 Google Antigravity 将系统升级为支持 **用户自由增删主题维度与关键词**、并内置 **Rothwell & Zegveld 三分法 / McDonnell & Elmore (1987) 四分法 / 完全自定义分类框架** 的可扩展农经科研平台，且在底层实现缓存键哈希隔离与 Stata 动态变量标签同步。

## 轮次 6：界面美学打磨、折线图交互精准优化与访问方式思考
- **我的反馈与需求**：
  1. 提出界面和图表需要进一步美化，同时询问“如果直接提交 `localhost` 链接老师能不能打开”；
  2. 美化后实测折线图时，发现鼠标悬停会一次性弹出该年份所有折点的数据，且顺序混乱、底部显示不全，精准提出“最好鼠标放在哪个点上，就只显示那个点的信息”。
- **解决结果**：明确本地 `localhost` 外部无法访问，规划通过 GitHub + Streamlit Community Cloud 生成公网在线体验地址；同时将折线图 `hovermode` 由 `"x unified"` 改为 `"closest"` 并优化 `hovertemplate`，彻底解决信息遮挡与裁切问题。

## 轮次 7：公网部署、全模型生态兼容与多用户并发隐私隔离
- **我的思考与追问**：
  1. 创建 GitHub 仓库部署公网前，考虑到其他用户可能不使用 DeepSeek/Gemini/GPT，提出扩展通用接入方案——据此新增第 5 项 **“其他 OpenAI 兼容模型（自定义 Base URL）”**，全面兼容通义千问、Kimi、智谱 GLM、硅基流动及本地 Ollama；
  2. 公网网址 `https://agripolicy-miner-kpsvbfd5dwqncssdvgkzcd.streamlit.app/` 上线后，主动追问“公网网址是否支持多人同时访问、操作会不会互相影响”——据此核实 Streamlit 会话隔离机制，并补充云端休眠提示与“用户私有上传文件不写公共磁盘缓存”的并发隐私保护方案。
