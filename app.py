"""AgriPolicy Miner —— 涉农政策文本挖掘与量化分析系统（可自定义维度与多理论框架科研版）。"""

from __future__ import annotations

import html
import io
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.llm_coder import (
    ENGINE_CONFIGS,
    build_cache_key,
    code_policy_clauses,
    get_default_custom_framework_df,
    get_preset_framework,
    has_env_api_key,
    load_cached_coding_result,
    parse_custom_framework_from_editor_df,
    prepare_clause_records,
    resolve_base_url,
    save_coding_result_to_cache,
)
from src.quant_analyzer import (
    analyze_dimensions_by_year,
    build_variable_dictionary,
    compute_word_frequencies,
    dimensions_to_editor_df,
    ensure_dimension_words_loaded,
    generate_markdown_report,
    generate_stata_do_script,
    get_all_dimension_keywords,
    get_default_dimensions,
    get_top_keywords_df,
    merge_tool_shares_into_panel,
    parse_dimensions_from_editor_df,
)
from src.text_processor import (
    load_sample_documents,
    load_stopwords,
    process_document,
    read_text_from_bytes,
    retokenize_documents,
)
from src.visualizer import (
    generate_wordcloud_figure,
    plot_dimension_trends,
    plot_policy_tool_distribution,
    plot_top_keywords,
)

st.set_page_config(
    page_title="AgriPolicy Miner · 涉农政策文本挖掘与量化分析系统",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 农经学术顶刊风格精炼 CSS（仅美化视觉层级与卡片质感，不破坏任何交互组件）
st.markdown(
    """
    <style>
    /* 页面整体留白与清晰排版 */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.6rem;
        max-width: 1360px;
    }

    /* 顶部高级学术 Hero Banner */
    .hero-banner {
        background: linear-gradient(135deg, #1A432E 0%, #2E6F40 58%, #3C8050 100%);
        color: #FFFFFF;
        padding: 1.65rem 2rem;
        border-radius: 14px;
        margin-bottom: 1.4rem;
        box-shadow: 0 8px 24px rgba(26, 67, 46, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.12);
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 1.9rem;
        font-weight: 750;
        letter-spacing: 0.4px;
        line-height: 1.25;
        color: #FFFFFF;
    }
    .hero-subtitle {
        margin: 0.42rem 0 0.95rem 0;
        font-size: 1.02rem;
        color: rgba(255, 255, 255, 0.92);
        font-weight: 400;
        letter-spacing: 0.3px;
    }
    .hero-badges {
        display: flex;
        flex-wrap: wrap;
        gap: 0.55rem;
    }
    .hero-badge {
        display: inline-block;
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.28);
        color: #F4FAF5;
        padding: 0.24rem 0.72rem;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 500;
        backdrop-filter: blur(4px);
    }

    /* KPI 指标卡片化：纯白圆角 + 柔和阴影 + 左侧森绿装饰条 */
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E3EAE4;
        border-left: 4px solid #2E6F40;
        border-radius: 10px;
        padding: 0.95rem 1.15rem;
        box-shadow: 0 2px 10px rgba(31, 45, 36, 0.05);
        transition: box-shadow 0.2s ease, transform 0.2s ease;
    }
    div[data-testid="stMetric"]:hover {
        box-shadow: 0 5px 16px rgba(46, 111, 64, 0.10);
    }
    div[data-testid="stMetricLabel"] {
        color: #4D6153 !important;
        font-size: 0.88rem !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetricValue"] {
        color: #1F2D24 !important;
        font-weight: 700 !important;
    }

    /* 导航标签栏（Tabs）立体清爽选中态 */
    div[data-baseweb="tab-list"] {
        gap: 0.5rem;
        background-color: #EBF1EC;
        padding: 0.38rem 0.45rem;
        border-radius: 12px;
        margin-bottom: 1.2rem;
        border: 1px solid #DCE6DE;
    }
    button[data-baseweb="tab"] {
        border-radius: 8px !important;
        padding: 0.55rem 1.15rem !important;
        font-weight: 600 !important;
        font-size: 0.94rem !important;
        color: #3E5345 !important;
        background-color: transparent !important;
        border: none !important;
        transition: all 0.18s ease;
    }
    button[data-baseweb="tab"]:hover {
        color: #1F2D24 !important;
        background-color: rgba(255, 255, 255, 0.55) !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: #2E6F40 !important;
        box-shadow: 0 2px 8px rgba(31, 45, 36, 0.08) !important;
        border-bottom: 2.5px solid #2E6F40 !important;
    }
    div[data-baseweb="tab-highlight"] {
        display: none !important;
    }

    /* 侧边栏层级与清晰分区 */
    section[data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #E3EAE4;
    }
    section[data-testid="stSidebar"] h2 {
        font-size: 1.12rem !important;
        color: #1F2D24 !important;
        padding-bottom: 0.35rem;
        border-bottom: 2px solid #E6EFE8;
        margin-bottom: 0.7rem !important;
    }
    section[data-testid="stSidebar"] h3 {
        font-size: 0.96rem !important;
        color: #2E6F40 !important;
        font-weight: 700 !important;
        margin-top: 0.55rem !important;
        margin-bottom: 0.45rem !important;
    }

    /* 学术解读卡片与实证元数据溯源栏 */
    .academic-card {
        background-color: #FFFFFF;
        border: 1px solid #DCE8DF;
        border-left: 4px solid #2E6F40;
        padding: 1.15rem 1.35rem;
        border-radius: 10px;
        line-height: 1.82;
        color: #1F2D24;
        box-shadow: 0 2px 10px rgba(31, 45, 36, 0.04);
    }
    .meta-strip {
        background-color: #FFFFFF;
        border: 1px solid #D9E5DC;
        border-left: 4px solid #3B7A9E;
        padding: 0.85rem 1.15rem;
        border-radius: 10px;
        margin-bottom: 1rem;
        font-size: 0.92rem;
        line-height: 1.75;
        box-shadow: 0 2px 8px rgba(31, 45, 36, 0.04);
    }

    /* 图表纯白期刊卡片容器质感 */
    div[data-testid="stPlotlyChart"], div[data-testid="stPyplotGlobalUse"] {
        background-color: #FFFFFF;
        border: 1px solid #E3EAE4;
        border-radius: 12px;
        padding: 0.55rem 0.65rem;
        box-shadow: 0 2px 10px rgba(31, 45, 36, 0.04);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_session_state() -> None:
    defaults: Dict[str, Any] = {
        "documents": [],
        "auto_loaded_once": False,
        "is_builtin_corpus": False,
        "data_source_label": "尚未加载数据",
        "coding_result": None,
        "coding_cache_key": None,
        "selected_engine": "离线规则兜底",
        "model_name_input": ENGINE_CONFIGS["离线规则兜底"]["default_model"],
        "custom_base_url": "",
        "active_dimensions": get_default_dimensions(),
        "dim_editor_version": 0,
        "custom_fw_name": "自定义涉农政策编码框架",
        "custom_fw_df": get_default_custom_framework_df(),
        "custom_fw_version": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _sync_default_model() -> None:
    engine = st.session_state["selected_engine"]
    st.session_state["model_name_input"] = ENGINE_CONFIGS[engine]["default_model"] or ""
    st.session_state["custom_base_url"] = ""


def _build_excel_bytes(
    panel_df: pd.DataFrame,
    dim_long_df: pd.DataFrame,
    top_words_df: pd.DataFrame,
    var_dict_df: pd.DataFrame,
    coded_df: Optional[pd.DataFrame],
) -> bytes:
    """生成多工作表 Excel 文件字节流（动态适配当前维度与编码框架）。"""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        panel_df.to_excel(writer, sheet_name="Stata实证面板", index=False)
        dim_long_df.to_excel(writer, sheet_name="主题维度年度演化", index=False)
        top_words_df.to_excel(writer, sheet_name="高频涉农词表", index=False)
        var_dict_df.to_excel(writer, sheet_name="变量定义说明", index=False)
        if coded_df is not None and not coded_df.empty:
            coded_df.to_excel(writer, sheet_name="AI政策工具编码明细", index=False)
    return output.getvalue()


def _render_academic_summary_html(summary_text: str) -> str:
    """将学术解读中的 Markdown 加粗与段落换行安全转为 HTML，避免在 div 卡片内出现原始 ** 星号。"""
    escaped = html.escape((summary_text or "").strip())
    bolded = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return bolded.replace("\n\n", "<br/><br/>").replace("\n", "<br/>")


def _render_dynamic_metric_grid(metrics: List[tuple[str, str, Optional[str]]]) -> None:
    """按每行最多 4 列自适应渲染任意数量类别的指标卡片。"""
    if not metrics:
        return
    per_row = min(4, len(metrics))
    for i in range(0, len(metrics), per_row):
        row_items = metrics[i : i + per_row]
        cols = st.columns(len(row_items))
        for col, (label, val, delta) in zip(cols, row_items):
            if delta is not None:
                col.metric(label, val, delta)
            else:
                col.metric(label, val)


def main() -> None:
    _init_session_state()
    active_dimensions: Dict[str, Dict[str, Any]] = st.session_state["active_dimensions"]
    ensure_dimension_words_loaded(active_dimensions)

    # 首次打开自动加载内置 2020–2026 年中央一号文件全文，便于云端演示开箱即看
    if not st.session_state["auto_loaded_once"] and not st.session_state["documents"]:
        st.session_state["auto_loaded_once"] = True
        default_docs = load_sample_documents(
            extra_dict_words=get_all_dimension_keywords(active_dimensions)
        )
        if default_docs:
            st.session_state["documents"] = default_docs
            st.session_state["is_builtin_corpus"] = True
            years_loaded = [d["year"] for d in default_docs if d.get("year") is not None]
            span_txt = f"{min(years_loaded)}–{max(years_loaded)}" if years_loaded else ""
            st.session_state["data_source_label"] = f"内置真实中央一号文件（{span_txt}，共 {len(default_docs)} 份）"

    # 顶部高级学术横幅（Hero Banner）
    st.markdown(
        """
        <div class="hero-banner">
            <h1>🌾 AgriPolicy Miner</h1>
            <div class="hero-subtitle">涉农政策文本挖掘与实证量化分析平台 · 面向农业经济管理学术研究</div>
            <div class="hero-badges">
                <span class="hero-badge">📜 2020–2026 中央一号文件全文库</span>
                <span class="hero-badge">🛠️ 自定义主题维度与每万字密度</span>
                <span class="hero-badge">🧭 多理论政策工具编码（三分法 / 四分法 / 自定义）</span>
                <span class="hero-badge">📊 Stata 面板与 .do 脚本直出</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ==================== 左侧边栏 ====================
    with st.sidebar:
        st.header("⚙️ 模型与数据源配置")

        st.subheader("1. AI 编码引擎")
        engine = st.selectbox(
            "选择分析引擎",
            options=[
                "DeepSeek",
                "Gemini",
                "OpenAI (GPT)",
                "其他 OpenAI 兼容模型（自定义）",
                "离线规则兜底",
            ],
            key="selected_engine",
            on_change=_sync_default_model,
            help="DeepSeek、Gemini、OpenAI (GPT) 及任意 OpenAI 兼容平台均统一走 OpenAI SDK；不填 API Key 时可用离线规则兜底模式直接演示。",
        )

        is_offline = engine == "离线规则兜底"
        is_custom_openai = engine == "其他 OpenAI 兼容模型（自定义）"
        api_key_input = ""
        custom_base_url = ""

        if is_custom_openai:
            custom_base_url = st.text_input(
                "Base URL（接口地址）",
                key="custom_base_url",
                placeholder="如：https://dashscope.aliyuncs.com/compatible-mode/v1",
                help="填写任意兼容 OpenAI Chat Completions 协议的接口地址（自动去除首尾空白）。",
            ).strip()
            model_name = st.text_input(
                "模型名称（Model）",
                key="model_name_input",
                placeholder="如：qwen-plus / moonshot-v1-8k / glm-4-flash / qwen2.5:7b",
                help="请填写对应平台提供的模型 ID。",
            ).strip()
            raw_key = st.text_input(
                "API Key",
                type="password",
                value="",
                placeholder="请输入对应平台 API Key（本地 Ollama 填 ollama 即可）",
                help="仅在本次会话内存中使用，绝不落盘或提交到 Git。",
            )
            api_key_input = raw_key.strip()
            st.caption(
                "💡 通义千问、Kimi、智谱 GLM、硅基流动、本地 Ollama 等 OpenAI 协议平台均兼容；"
                "本地 Ollama 接口通常为 `http://localhost:11434/v1`，API Key 填 `ollama` 即可。"
            )
            if not custom_base_url or not model_name:
                st.warning("请填写上方 Base URL 与模型名称后再执行在线编码。")
        elif not is_offline:
            model_name = st.text_input(
                "模型名称（可自定义修改）",
                key="model_name_input",
                help="DeepSeek 默认 deepseek-chat；Gemini 默认 gemini-2.5-flash；OpenAI 默认 gpt-4o-mini（可改为 gpt-4o、gpt-4.1 等）。",
            ).strip()
            env_detected = has_env_api_key(engine)
            raw_key = st.text_input(
                f"{engine} API Key",
                type="password",
                value="",
                placeholder="留空则自动读取本地 .env 环境变量" if env_detected else "请输入 API Key（自动去首尾空格，不落盘）",
                help="系统优先读取 .env 中的密钥但绝不回显明文；在此填写将临时覆盖本次会话并自动清理首尾空格。",
            )
            api_key_input = raw_key.strip()

            if env_detected and not api_key_input:
                st.success(f"已检测到本地 .env 中的 {engine} 密钥（安全隐藏不回显）。")
            elif api_key_input:
                st.info("将使用本次临时输入的 API Key 进行调用（已自动去除首尾空白）。")
            else:
                st.warning(f"未检测到 {engine} 密钥。运行时若未填写将自动降级为离线规则兜底模式。")

            with st.expander("高级设置：自定义 Base URL"):
                default_url = ENGINE_CONFIGS[engine]["base_url"] or ""
                custom_base_url = st.text_input(
                    "自定义 OpenAI 兼容接口地址（留空使用官方默认）",
                    key="custom_base_url",
                    placeholder=default_url,
                    help="可填写中转代理、校园网关或任意兼容 OpenAI Chat Completions 协议的第三方 Base URL。",
                ).strip()
                effective_url = resolve_base_url(engine, custom_base_url) or default_url
                st.caption(f"当前生效接口：`{effective_url}`")
        else:
            model_name = st.text_input(
                "模型名称",
                key="model_name_input",
                disabled=True,
            ).strip()
            st.info("当前为【离线规则兜底模式】，无需 API Key 即可对任意理论框架或自定义框架演示编码。")

        st.divider()
        st.subheader("2. 政策文本导入")

        uploaded_files = st.file_uploader(
            "批量上传涉农政策文件",
            type=["txt", "docx", "pdf"],
            accept_multiple_files=True,
            help="建议文件名包含 4 位年份（如 2026_中央一号文件.txt），系统将自动提取年份。",
        )

        load_sample_clicked = st.button("📂 加载内置一号文件", width="stretch", type="primary")
        clear_clicked = st.button("🗑️ 清空当前数据", width="stretch")

        if clear_clicked:
            st.session_state["documents"] = []
            st.session_state["is_builtin_corpus"] = False
            st.session_state["coding_result"] = None
            st.session_state["coding_cache_key"] = None
            st.session_state["data_source_label"] = "尚未加载数据"
            st.rerun()

        if load_sample_clicked:
            sample_docs = load_sample_documents(
                extra_dict_words=get_all_dimension_keywords(active_dimensions)
            )
            if sample_docs:
                st.session_state["documents"] = sample_docs
                st.session_state["is_builtin_corpus"] = True
                st.session_state["coding_result"] = None
                st.session_state["coding_cache_key"] = None
                years_loaded = [d["year"] for d in sample_docs if d.get("year") is not None]
                span_txt = f"{min(years_loaded)}–{max(years_loaded)}" if years_loaded else ""
                st.session_state["data_source_label"] = f"内置真实中央一号文件（{span_txt}，共 {len(sample_docs)} 份）"
                st.success(f"已加载 {len(sample_docs)} 份内置政策全文！")
            else:
                st.error("未在 data/sample_policies/ 目录找到政策文件。")

        if uploaded_files:
            stopwords = load_stopwords()
            parsed_docs: List[Dict[str, Any]] = []
            errors: List[str] = []
            for uf in uploaded_files:
                try:
                    raw_text = read_text_from_bytes(uf.name, uf.getvalue())
                    parsed_docs.append(process_document(uf.name, raw_text, stopwords=stopwords))
                except Exception as exc:
                    errors.append(f"{uf.name}: {exc}")
            if parsed_docs:
                parsed_docs.sort(key=lambda d: (d["year"] is None, d["year"] or 9999, d["filename"]))
                new_sig = [(d["filename"], d["char_count"]) for d in parsed_docs]
                old_sig = [(d["filename"], d["char_count"]) for d in st.session_state["documents"]]
                if new_sig != old_sig or st.session_state.get("is_builtin_corpus", False):
                    st.session_state["coding_result"] = None
                    st.session_state["coding_cache_key"] = None
                st.session_state["documents"] = parsed_docs
                st.session_state["is_builtin_corpus"] = False
                st.session_state["data_source_label"] = f"用户上传政策（{len(parsed_docs)} 份 · 独立会话隐私模式）"
            for err in errors:
                st.error(f"文件解析失败 — {err}")

        st.divider()
        st.caption(f"当前数据源：{st.session_state['data_source_label']}")
        st.caption(f"当前主题维度数：{len(active_dimensions)} 个")
        st.caption("🔒 隐私隔离：仅内置中央一号文件读写公共缓存 `data/cache/`；用户私有上传文档与 API Key 仅存于各自会话内存，绝不落盘。")

    # ==================== 主区域 ====================
    docs: List[Dict[str, Any]] = st.session_state["documents"]

    if not docs:
        st.info("👈 请先在左侧边栏点击 **「📂 加载内置一号文件」** 一键载入 2020—2026 年共 7 份真实中央一号文件全文，或批量上传自定义政策文件（支持 `.txt` / `.docx` / `.pdf`）。")
        with st.expander(f"查看当前启用的主题维度预设（共 {len(active_dimensions)} 个，加载数据后可在 Tab 2 自由增删编辑）", expanded=True):
            dim_preview = pd.DataFrame(
                [
                    {
                        "研究主题维度": dim_name,
                        "Stata 变量前缀": meta["code"],
                        "代表性关键词（节选）": "、".join(meta["keywords"][:10]),
                    }
                    for dim_name, meta in active_dimensions.items()
                ]
            )
            st.dataframe(dim_preview, width="stretch", hide_index=True)
        return

    # 动态计算当前启用维度的面板与长表
    panel_df, dim_long_df = analyze_dimensions_by_year(docs, dimensions=active_dimensions)
    top_words_all_df = get_top_keywords_df(docs, top_n=50)

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📄 数据概览与预处理",
            "📈 主题演化与可视化",
            "🤖 AI 政策工具编码",
            "📊 实证面板导出",
        ]
    )

    valid_years = sorted({d["year"] for d in docs if d.get("year") is not None})
    year_span = (
        f"{valid_years[0]}–{valid_years[-1]}"
        if len(valid_years) >= 2
        else (str(valid_years[0]) if len(valid_years) == 1 else "未识别")
    )

    # ---------- Tab 1: 数据概览与预处理 ----------
    with tab1:
        total_chars = sum(d["char_count"] for d in docs)
        total_tokens = sum(d["token_count"] for d in docs)
        total_clauses = sum(d["clause_count"] for d in docs)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("政策文件数", f"{len(docs)} 份")
        c2.metric("覆盖年份", year_span)
        c3.metric("总字符数（去空白）", f"{total_chars:,} 字")
        c4.metric("有效分词 / 实质条款", f"{total_tokens:,} / {total_clauses}")

        st.subheader("已加载政策文件清单")
        meta_df = pd.DataFrame(
            [
                {
                    "文件名": d["filename"],
                    "提取年份": d["year"] if d["year"] is not None else "未识别",
                    "字符数": d["char_count"],
                    "有效分词数": d["token_count"],
                    "实质公文条款数": d["clause_count"],
                    "高频词预览（Top 8）": " / ".join(
                        w for w, _ in compute_word_frequencies([d]).most_common(8)
                    ),
                }
                for d in docs
            ]
        )
        st.dataframe(meta_df, width="stretch", hide_index=True)

        st.subheader("单文档分词与公文条款智能切分预览")
        selected_filename = st.selectbox(
            "选择要查看预处理效果的政策文件",
            options=[d["filename"] for d in docs],
        )
        selected_doc = next(d for d in docs if d["filename"] == selected_filename)

        prev_col1, prev_col2 = st.columns([1, 1])
        with prev_col1:
            st.markdown("**清洗后分词预览（前 80 个有效词）**")
            st.code(" / ".join(selected_doc["tokens"][:80]), language=None, wrap_lines=True)
        with prev_col2:
            st.markdown(f"**智能提取的公文实质条款（共 {selected_doc['clause_count']} 条，展示前 5 条）**")
            for i, cl in enumerate(selected_doc["clauses"][:5], start=1):
                preview_cl = cl if len(cl) <= 130 else cl[:130] + "…"
                st.markdown(f"{i}. {preview_cl}")

    # ---------- Tab 2: 主题演化与可视化（支持自定义维度） ----------
    with tab2:
        with st.expander(
            f"🛠️ 自定义主题维度配置（当前启用 {len(active_dimensions)} 个维度｜支持自由增删研究方向与关键词）",
            expanded=False,
        ):
            st.caption(
                "你可以直接双击单元格编辑现有维度，或在表格底部点击 `+` 新增任意研究方向（如“农业碳排放”“土地流转”“农业保险”等）。"
                "关键词支持中文或英文逗号分隔；“Stata变量前缀”留空时将自动生成合法英文变量名。"
            )
            dim_editor_key = f"dim_data_editor_{st.session_state['dim_editor_version']}"
            edited_dim_df = st.data_editor(
                dimensions_to_editor_df(active_dimensions),
                num_rows="dynamic",
                width="stretch",
                hide_index=True,
                key=dim_editor_key,
                column_config={
                    "维度名称": st.column_config.TextColumn("维度名称", width="medium", required=True),
                    "Stata变量前缀": st.column_config.TextColumn(
                        "Stata变量前缀（可选）",
                        width="small",
                        help="建议使用英文下划线格式（如 agri_carbon），留空自动生成 dim_1 等。",
                    ),
                    "关键词（中/英文逗号分隔）": st.column_config.TextColumn(
                        "关键词（中/英文逗号分隔）",
                        width="large",
                        required=True,
                    ),
                },
            )

            dim_btn1, dim_btn2, _ = st.columns([1.2, 1.4, 2.4])
            apply_dims_clicked = dim_btn1.button("✅ 应用自定义维度", type="primary", width="stretch")
            reset_dims_clicked = dim_btn2.button("↩️ 恢复默认 6 大农经维度", width="stretch")

            if apply_dims_clicked:
                parsed_dims, parse_warns = parse_dimensions_from_editor_df(edited_dim_df)
                for w in parse_warns:
                    st.warning(w)
                if not parsed_dims:
                    st.error("未能解析出任何有效维度，请确保至少有一行同时填写了维度名称与关键词。")
                else:
                    st.session_state["active_dimensions"] = parsed_dims
                    st.session_state["dim_editor_version"] += 1
                    # 将新增自定义关键词注入 jieba 并重新分词，确保全站指标与词云严格同步
                    st.session_state["documents"] = retokenize_documents(
                        docs,
                        extra_dict_words=get_all_dimension_keywords(parsed_dims),
                    )
                    st.success(f"已应用自定义主题维度（共 {len(parsed_dims)} 个），图表与导出面板已同步更新！")
                    st.rerun()

            if reset_dims_clicked:
                default_dims = get_default_dimensions()
                st.session_state["active_dimensions"] = default_dims
                st.session_state["dim_editor_version"] += 1
                st.session_state["documents"] = retokenize_documents(
                    docs,
                    extra_dict_words=get_all_dimension_keywords(default_dims),
                )
                st.success("已恢复默认 6 大农经核心维度！")
                st.rerun()

        st.subheader(f"主题维度年度演化趋势（当前启用 {len(active_dimensions)} 个维度）")
        metric_choice = st.radio(
            "选择纵轴量化指标",
            options=["每万字词频密度", "关注度占比(%)", "词频", "维度内部占比(%)"],
            horizontal=True,
            help="“每万字词频密度”= 维度词频 / 当年总字符数 × 10000，可消除不同年份文件篇幅差异，更符合计量实证规范。",
        )
        fig_trend = plot_dimension_trends(dim_long_df, metric_col=metric_choice)
        st.plotly_chart(fig_trend, width="stretch")

        with st.expander("📋 查看各年度主题维度每万字词频密度明细表"):
            if not dim_long_df.empty:
                pivot_density = (
                    dim_long_df.pivot_table(
                        index="年份",
                        columns="维度",
                        values="每万字词频密度",
                        aggfunc="sum",
                        fill_value=0.0,
                    )
                    .reset_index()
                )
                st.dataframe(pivot_density, width="stretch", hide_index=True)

        st.divider()
        vis_col1, vis_col2 = st.columns([1.05, 1])

        with vis_col1:
            st.subheader("高频涉农核心词排行")
            top_n = st.slider("展示高频词数量", min_value=10, max_value=35, value=20, step=5)
            fig_bar = plot_top_keywords(top_words_all_df, top_n=top_n)
            st.plotly_chart(fig_bar, width="stretch")

        with vis_col2:
            st.subheader("涉农政策中文词云")
            year_options = ["全部年份"] + [str(y) for y in valid_years]
            wc_year_choice = st.selectbox("选择词云统计范围", options=year_options)
            target_year = None if wc_year_choice == "全部年份" else int(wc_year_choice)
            wc_freq = dict(compute_word_frequencies(docs, year=target_year))

            wc_fig, font_used, wc_warn = generate_wordcloud_figure(wc_freq, max_words=80)
            if wc_warn:
                st.warning(wc_warn)
            if wc_fig is not None:
                st.pyplot(wc_fig, width="stretch")
                plt.close(wc_fig)
                st.caption(f"自动检测中文字体：`{font_used}`")

    # ---------- Tab 3: AI 政策工具编码（多理论框架 + 自定义框架） ----------
    with tab3:
        st.subheader("🧭 政策编码理论框架与 AI 条款分类")

        fw_option = st.selectbox(
            "选择政策编码理论框架",
            options=[
                "Rothwell & Zegveld 政策工具三分法（默认）",
                "McDonnell & Elmore 政策工具四分法",
                "自定义编码框架",
            ],
            help="可一键切换经典公共政策工具理论模板，或选择“自定义编码框架”自由定义任意分析类别与判定标准。",
        )

        active_framework: Optional[Dict[str, Any]] = None
        fw_validation_warnings: List[str] = []

        if fw_option.startswith("Rothwell & Zegveld"):
            active_framework = get_preset_framework("Rothwell & Zegveld 政策工具三分法")
            st.info(f"**理论说明**：{active_framework['description']}")
            with st.expander("查看本框架各类别判定标准与参考关键词"):
                fw_ref_df = pd.DataFrame(
                    [
                        {
                            "类别名称": c["name"],
                            "Stata 列前缀": c["code"],
                            "判定标准与学术说明": c["description"],
                            "代表关键词（节选）": "、".join(c["keywords"][:10]),
                        }
                        for c in active_framework["categories"]
                    ]
                )
                st.dataframe(fw_ref_df, width="stretch", hide_index=True)

        elif fw_option.startswith("McDonnell & Elmore"):
            active_framework = get_preset_framework("McDonnell & Elmore 政策工具四分法")
            st.info(f"**理论说明**：{active_framework['description']}")
            with st.expander("查看本框架各类别判定标准与参考关键词", expanded=True):
                fw_ref_df = pd.DataFrame(
                    [
                        {
                            "类别名称": c["name"],
                            "Stata 列前缀": c["code"],
                            "判定标准与学术说明": c["description"],
                            "代表关键词（节选）": "、".join(c["keywords"][:10]),
                        }
                        for c in active_framework["categories"]
                    ]
                )
                st.dataframe(fw_ref_df, width="stretch", hide_index=True)

        else:
            st.markdown(
                "请在下方自定义你的政策编码框架名称与类别清单（支持自由增删行）。大模型将严格依据你定义的类别名称与判定标准执行编码；"
                "离线规则兜底模式也会自动提取你填写的关键词与说明短语进行匹配。"
            )
            cf_col1, cf_col2 = st.columns([2.2, 1])
            with cf_col1:
                custom_fw_name = st.text_input(
                    "自定义框架名称（将写入导出报告与 Stata 脚本注释）",
                    key="custom_fw_name",
                )
            with cf_col2:
                st.write("")
                st.write("")
                if st.button("↩️ 恢复自定义示例模板", width="stretch"):
                    st.session_state["custom_fw_df"] = get_default_custom_framework_df()
                    st.session_state["custom_fw_name"] = "自定义涉农政策编码框架"
                    st.session_state["custom_fw_version"] += 1
                    st.rerun()

            edited_fw_df = st.data_editor(
                st.session_state["custom_fw_df"],
                num_rows="dynamic",
                width="stretch",
                hide_index=True,
                key=f"custom_fw_editor_{st.session_state['custom_fw_version']}",
                column_config={
                    "类别名称": st.column_config.TextColumn("类别名称", width="small", required=True),
                    "判定标准与学术说明": st.column_config.TextColumn("判定标准与学术说明", width="large"),
                    "代表关键词（中/英文逗号分隔）": st.column_config.TextColumn(
                        "代表关键词（中/英文逗号分隔，供大模型参考及离线兜底匹配）",
                        width="large",
                    ),
                },
            )
            active_framework, fw_validation_warnings = parse_custom_framework_from_editor_df(
                edited_fw_df,
                custom_name=custom_fw_name,
            )
            for w in fw_validation_warnings:
                st.warning(w)

        st.divider()

        scope_col1, scope_col2 = st.columns([1.3, 1])
        with scope_col1:
            scope_choice = st.radio(
                "选择编码范围模式",
                options=[
                    "快速精选模式（每份文件均匀抽取核心条款，省时省费，适合演示）",
                    "全量深度模式（逐段全量编码，适合正式论文实证）",
                ],
                horizontal=False,
            )
        coding_mode = "fast" if scope_choice.startswith("快速精选") else "full"

        with scope_col2:
            if coding_mode == "fast":
                max_clauses_per_doc = st.slider(
                    "每份文件精选核心条款数",
                    min_value=4,
                    max_value=16,
                    value=8,
                    step=2,
                    help="系统将按全文章节位置均匀抽样代表性编号条款，确保覆盖前中后各部分。",
                )
            else:
                max_clauses_per_doc = 9999
                st.info("全量深度模式将对全部实质性公文条款进行分批完整编码。")

        clause_records = prepare_clause_records(
            docs,
            mode=coding_mode,
            max_clauses_per_doc=max_clauses_per_doc,
        )

        if active_framework is None:
            st.error("当前自定义编码框架缺少足够的有效类别（至少需要 2 个），请完善上方表格后再开始编码。")
        else:
            allow_disk_cache = bool(st.session_state.get("is_builtin_corpus", False))
            cache_key = build_cache_key(
                docs=docs,
                engine=engine,
                model_name=model_name,
                custom_base_url=custom_base_url,
                mode=coding_mode,
                max_clauses_per_doc=max_clauses_per_doc,
                framework=active_framework,
            )
            # 并发隐私保护：仅内置公共中央一号文件读写磁盘 data/cache/，用户私有上传文件严格隔离在各自 session_state 内存中
            cached_hit = load_cached_coding_result(cache_key) if allow_disk_cache else None

            if not allow_disk_cache:
                st.caption("🔒 当前为用户私有上传文档，编码结果仅缓存在当前浏览器独立会话内存中（不写入公共磁盘缓存），保障公网多用户并发隐私隔离。")

            # 若用户切换了编码理论框架，自动切换为对应缓存或清空旧框架结果，杜绝跨框架错位显示
            current_res = st.session_state.get("coding_result")
            if current_res is not None and current_res.get("framework_hash") != active_framework["framework_hash"]:
                if cached_hit is not None:
                    st.session_state["coding_result"] = cached_hit
                    st.session_state["coding_cache_key"] = cache_key
                else:
                    st.session_state["coding_result"] = None
                    st.session_state["coding_cache_key"] = None
            elif current_res is None and cached_hit is not None and st.session_state.get("coding_cache_key") != cache_key:
                st.session_state["coding_result"] = cached_hit
                st.session_state["coding_cache_key"] = cache_key

            btn_c1, btn_c2, btn_c3 = st.columns([1.4, 1.1, 1.5])
            run_coding = btn_c1.button(
                f"🚀 开始政策工具编码（共 {len(clause_records)} 条）",
                type="primary",
                width="stretch",
            )
            force_recoding = btn_c2.button(
                "🔄 重新强制编码",
                width="stretch",
                help="忽略缓存，重新调用当前模型执行编码。",
            )
            with btn_c3:
                if cached_hit is not None:
                    st.caption(
                        f"💾 已命中【{active_framework['name']}】内置语料缓存（{cached_hit.get('generated_at', '')}），点击“开始编码”将秒级复用。"
                    )
                else:
                    st.caption(f"当前框架：**{active_framework['name']}** ｜ 引擎：**{engine}** (`{model_name}`)")

            if run_coding or force_recoding:
                if run_coding and not force_recoding and cached_hit is not None:
                    st.session_state["coding_result"] = cached_hit
                    st.session_state["coding_cache_key"] = cache_key
                    st.success(f"✅ 已复用【{active_framework['name']}】内置语料缓存（原生成时间：{cached_hit.get('generated_at', '')}），未重复扣费！")
                else:
                    progress_bar = st.progress(0.0)
                    status_box = st.empty()

                    def _on_progress(done_batches: int, total_batches: int, msg: str) -> None:
                        ratio = min(1.0, max(0.0, done_batches / max(1, total_batches)))
                        progress_bar.progress(ratio)
                        status_box.info(msg)

                    res = code_policy_clauses(
                        clause_records=clause_records,
                        engine=engine,
                        model_name=model_name,
                        api_key=api_key_input,
                        custom_base_url=custom_base_url,
                        framework=active_framework,
                        coding_mode=coding_mode,
                        progress_callback=_on_progress,
                    )
                    progress_bar.progress(1.0)
                    if not res.get("aborted"):
                        if allow_disk_cache:
                            saved_path = save_coding_result_to_cache(cache_key, res)
                            res["cache_file"] = saved_path
                            status_box.success(
                                f"已按【{active_framework['name']}】完成 {len(res['df'])} 条条款编码，并写入内置语料缓存。"
                            )
                        else:
                            status_box.success(
                                f"已按【{active_framework['name']}】完成 {len(res['df'])} 条私有文档条款编码（仅存于当前独立会话内存，不写入公共磁盘）。"
                            )
                    else:
                        status_box.empty()

                    st.session_state["coding_result"] = res
                    st.session_state["coding_cache_key"] = cache_key

            coding_result = st.session_state.get("coding_result")
            if coding_result is None:
                st.info(
                    f"点击上方按钮即可按【{active_framework['name']}】执行政策工具编码"
                    "（未配置 API Key 时可直接用“离线规则兜底”模式演示）。"
                )
            else:
                if coding_result.get("fatal_error"):
                    st.error(coding_result["fatal_error"])
                else:
                    if coding_result.get("from_cache"):
                        st.success(
                            f"💾 当前展示结果来自本地缓存（框架：`{coding_result.get('framework_name', '')}`｜"
                            f"引擎：`{coding_result.get('engine_used', '')}`｜生成时间：`{coding_result.get('generated_at', '')}`）。"
                        )
                    if coding_result.get("warning"):
                        st.warning(coding_result["warning"])

                    res_df: pd.DataFrame = coding_result["df"]
                    res_cats = coding_result.get("framework_categories") or [
                        {"name": c["name"], "code": c["code"]} for c in active_framework["categories"]
                    ]
                    cat_names = [c["name"] for c in res_cats]
                    total_n = len(res_df)
                    counts = res_df["工具大类"].value_counts() if not res_df.empty else {}

                    metric_items: List[tuple[str, str, Optional[str]]] = [("已编码条款总数", f"{total_n} 条", None)]
                    for tool_label in cat_names:
                        cnt = int(counts.get(tool_label, 0)) if total_n > 0 else 0
                        pct = cnt / total_n * 100 if total_n > 0 else 0.0
                        metric_items.append((tool_label, f"{cnt} 条", f"{pct:.1f}%"))
                    _render_dynamic_metric_grid(metric_items)

                    fig_tool = plot_policy_tool_distribution(
                        res_df,
                        framework_name=coding_result.get("framework_name", active_framework["name"]),
                        category_order=cat_names,
                    )
                    st.plotly_chart(fig_tool, width="stretch")

                    st.subheader("AI 农经学术解读")
                    summary_html = _render_academic_summary_html(coding_result["academic_summary"])
                    st.markdown(
                        f'<div class="academic-card">{summary_html}</div>',
                        unsafe_allow_html=True,
                    )

                    st.subheader("逐条政策工具编码明细表")
                    filter_key = f"tool_filter_{coding_result.get('framework_hash', 'default')}"
                    filter_tool = st.multiselect(
                        "按当前框架类别筛选",
                        options=cat_names,
                        default=cat_names,
                        key=filter_key,
                    )
                    filtered_df = res_df[res_df["工具大类"].isin(filter_tool)] if not res_df.empty else res_df
                    st.dataframe(filtered_df, width="stretch", hide_index=True)

    # ==================== 汇总最新动态状态供 Tab 4 导出 ====================
    active_coding = st.session_state.get("coding_result")
    has_valid_coding = bool(active_coding and not active_coding.get("aborted") and not active_coding["df"].empty)
    coded_df = active_coding["df"] if has_valid_coding else None
    coded_fw_name = active_coding.get("framework_name") if has_valid_coding else None
    coded_fw_cats = active_coding.get("framework_categories") if has_valid_coding else None

    export_panel_df = merge_tool_shares_into_panel(
        panel_df,
        coded_df,
        framework_categories=coded_fw_cats,
    )
    dynamic_var_dict_df = pd.DataFrame(
        build_variable_dictionary(active_dimensions, coded_fw_cats if has_valid_coding else None)
    )
    panel_engine_label = (
        active_coding.get("engine_used", "未知引擎")
        if has_valid_coding
        else "尚未执行 AI 政策工具编码（仅含主题维度指标）"
    )
    panel_fw_label = coded_fw_name or "尚未执行政策工具编码"
    panel_generated_at = (
        active_coding.get("generated_at")
        if has_valid_coding and active_coding.get("generated_at")
        else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    # ---------- Tab 4: 实证面板导出（完全动态联动） ----------
    with tab4:
        st.subheader("Stata 实证面板数据预览（动态适配当前主题维度与编码框架）")
        st.markdown(
            f"""
            <div class="meta-strip">
                <strong>🔎 当前实证面板元数据溯源</strong><br/>
                <strong>启用主题维度：</strong><code>共 {len(active_dimensions)} 个（{'、'.join(active_dimensions.keys())}）</code> &nbsp;|&nbsp;
                <strong>编码理论框架：</strong><code>{panel_fw_label}</code><br/>
                <strong>编码引擎来源：</strong><code>{panel_engine_label}</code> &nbsp;|&nbsp;
                <strong>生成时间：</strong><code>{panel_generated_at}</code> &nbsp;|&nbsp;
                <strong>样本跨度：</strong><code>{year_span}</code>（{len(docs)} 份文件）
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            "下表按年度动态汇总了文本总字数、有效分词数，以及当前启用的全部主题维度词频（`*_freq`）、**每万字词频密度**（`*_per_10k`）与关注度占比（`*_attn_pct`）；"
            "完成「AI 政策工具编码」后，当前选定/自定义理论框架的各类别条款数与占比将自动并入面板。"
        )
        st.dataframe(export_panel_df, width="stretch", hide_index=True)

        stata_do_code = generate_stata_do_script(
            panel_df=export_panel_df,
            dimensions=active_dimensions,
            framework_name=panel_fw_label,
            framework_categories=coded_fw_cats if has_valid_coding else None,
            engine_label=panel_engine_label,
            generated_at=panel_generated_at,
            csv_filename="agripolicy_panel.csv",
        )

        with st.expander("📋 查看当前面板动态变量定义说明表"):
            st.dataframe(dynamic_var_dict_df, width="stretch", hide_index=True)

        with st.expander("📈 预览可直接运行的 Stata 实证代码（agripolicy_analysis.do）", expanded=True):
            st.code(stata_do_code, language="stata")

        st.subheader("一键导出研究数据、Stata 脚本与学术报告")
        excel_bytes = _build_excel_bytes(
            export_panel_df,
            dim_long_df,
            top_words_all_df,
            dynamic_var_dict_df,
            coded_df,
        )
        # Windows Excel 防乱码：显式使用 utf-8-sig
        csv_bytes = export_panel_df.to_csv(index=False).encode("utf-8-sig")
        md_report = generate_markdown_report(
            docs=docs,
            panel_df=export_panel_df,
            dim_long_df=dim_long_df,
            top_words_df=top_words_all_df,
            dimensions=active_dimensions,
            framework_name=panel_fw_label,
            framework_categories=coded_fw_cats if has_valid_coding else None,
            coded_df=coded_df,
            academic_summary=active_coding["academic_summary"] if has_valid_coding else None,
            coding_engine=panel_engine_label if has_valid_coding else None,
            generated_at=panel_generated_at,
        )
        md_bytes = md_report.encode("utf-8")
        do_bytes = stata_do_code.encode("utf-8")

        dl1, dl2, dl3, dl4 = st.columns(4)
        dl1.download_button(
            label="📥 下载 Excel (.xlsx)",
            data=excel_bytes,
            file_name="agripolicy_analysis_pack.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        dl2.download_button(
            label="📥 下载面板 (.csv, UTF-8-SIG)",
            data=csv_bytes,
            file_name="agripolicy_panel.csv",
            mime="text/csv",
            width="stretch",
        )
        dl3.download_button(
            label="📥 下载 Stata 脚本 (.do)",
            data=do_bytes,
            file_name="agripolicy_analysis.do",
            mime="text/plain",
            width="stretch",
        )
        dl4.download_button(
            label="📥 下载学术报告 (.md)",
            data=md_bytes,
            file_name="agripolicy_academic_report.md",
            mime="text/markdown",
            width="stretch",
        )

        with st.expander("在线预览 Markdown 学术分析报告"):
            st.markdown(md_report)


if __name__ == "__main__":
    main()
