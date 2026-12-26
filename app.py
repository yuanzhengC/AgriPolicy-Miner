"""AgriPolicy Miner —— 涉农政策文本挖掘与量化分析系统（Streamlit 主界面，第二阶段升级版）。"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, List

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.llm_coder import (
    ENGINE_CONFIGS,
    build_cache_key,
    code_policy_clauses,
    has_env_api_key,
    load_cached_coding_result,
    prepare_clause_records,
    resolve_base_url,
    save_coding_result_to_cache,
)
from src.quant_analyzer import (
    AGRI_DIMENSIONS,
    PANEL_VARIABLE_DICTIONARY,
    analyze_dimensions_by_year,
    compute_word_frequencies,
    ensure_dimension_words_loaded,
    generate_markdown_report,
    generate_stata_do_script,
    get_top_keywords_df,
    merge_tool_shares_into_panel,
)
from src.text_processor import (
    load_sample_documents,
    load_stopwords,
    process_document,
    read_text_from_bytes,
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

# 轻量农经学术风格界面微调
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2.2rem; }
    .hero-banner {
        background: linear-gradient(135deg, #0F4C3A 0%, #1B6B4A 58%, #2E8B57 100%);
        color: #FFFFFF;
        padding: 1.25rem 1.5rem;
        border-radius: 12px;
        margin-bottom: 1.1rem;
    }
    .hero-banner h1 { margin: 0; font-size: 1.65rem; font-weight: 700; letter-spacing: 0.3px; }
    .hero-banner p { margin: 0.35rem 0 0; font-size: 0.95rem; opacity: 0.92; }
    .academic-card {
        background-color: #F6FBF8;
        border-left: 4px solid #1B6B4A;
        padding: 1rem 1.2rem;
        border-radius: 6px;
        line-height: 1.75;
    }
    .meta-strip {
        background-color: #F1F5F9;
        border: 1px solid #CBD5E1;
        padding: 0.7rem 1rem;
        border-radius: 8px;
        margin-bottom: 0.9rem;
        font-size: 0.92rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_session_state() -> None:
    if "documents" not in st.session_state:
        st.session_state["documents"] = []
    if "data_source_label" not in st.session_state:
        st.session_state["data_source_label"] = "尚未加载数据"
    if "coding_result" not in st.session_state:
        st.session_state["coding_result"] = None
    if "coding_cache_key" not in st.session_state:
        st.session_state["coding_cache_key"] = None
    if "selected_engine" not in st.session_state:
        st.session_state["selected_engine"] = "离线规则兜底"
    if "model_name_input" not in st.session_state:
        st.session_state["model_name_input"] = ENGINE_CONFIGS["离线规则兜底"]["default_model"]
    if "custom_base_url" not in st.session_state:
        st.session_state["custom_base_url"] = ""


def _sync_default_model() -> None:
    engine = st.session_state["selected_engine"]
    st.session_state["model_name_input"] = ENGINE_CONFIGS[engine]["default_model"] or ""


def _build_excel_bytes(
    panel_df: pd.DataFrame,
    dim_long_df: pd.DataFrame,
    top_words_df: pd.DataFrame,
    coded_df: pd.DataFrame | None,
) -> bytes:
    """生成多工作表 Excel 文件字节流。"""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        panel_df.to_excel(writer, sheet_name="Stata实证面板", index=False)
        dim_long_df.to_excel(writer, sheet_name="六大维度年度演化", index=False)
        top_words_df.to_excel(writer, sheet_name="高频涉农词表", index=False)
        pd.DataFrame(PANEL_VARIABLE_DICTIONARY).to_excel(writer, sheet_name="变量定义说明", index=False)
        if coded_df is not None and not coded_df.empty:
            coded_df.to_excel(writer, sheet_name="AI政策工具编码明细", index=False)
    return output.getvalue()


def main() -> None:
    _init_session_state()
    ensure_dimension_words_loaded()

    # 顶部标题横幅
    st.markdown(
        """
        <div class="hero-banner">
            <h1>🌾 AgriPolicy Miner · 涉农政策文本挖掘与量化分析系统</h1>
            <p>面向农业经济管理实证研究：2020–2026 中央一号文件全文库 · 每万字词频密度演化 · 多引擎政策工具 AI 编码与本地缓存 · Stata 面板与 .do 脚本一键导出</p>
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
            options=["DeepSeek", "Gemini", "OpenAI (GPT)", "离线规则兜底"],
            key="selected_engine",
            on_change=_sync_default_model,
            help="DeepSeek、Gemini 与 OpenAI (GPT) 统一走 OpenAI 兼容协议；不填 API Key 时可用离线规则兜底模式直接演示。",
        )

        is_offline = engine == "离线规则兜底"
        model_name = st.text_input(
            "模型名称（可自定义修改）",
            key="model_name_input",
            disabled=is_offline,
            help="DeepSeek 默认 deepseek-chat；Gemini 默认 gemini-2.5-flash；OpenAI 默认 gpt-4o-mini（可改为 gpt-4o、gpt-4.1 等）。",
        )

        api_key_input = ""
        custom_base_url = ""
        if not is_offline:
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
            st.info("当前为【离线规则兜底模式】，无需 API Key 即可完整演示政策工具三分法编码与学术解读。")

        st.divider()
        st.subheader("2. 政策文本导入")

        uploaded_files = st.file_uploader(
            "批量上传涉农政策文件",
            type=["txt", "docx", "pdf"],
            accept_multiple_files=True,
            help="建议文件名包含 4 位年份（如 2026_中央一号文件.txt），系统将自动提取年份。",
        )

        col_btn1, col_btn2 = st.columns(2)
        load_sample_clicked = col_btn1.button("📂 加载内置一号文件", width="stretch", type="primary")
        clear_clicked = col_btn2.button("🗑️ 清空数据", width="stretch")

        if clear_clicked:
            st.session_state["documents"] = []
            st.session_state["coding_result"] = None
            st.session_state["coding_cache_key"] = None
            st.session_state["data_source_label"] = "尚未加载数据"
            st.rerun()

        if load_sample_clicked:
            sample_docs = load_sample_documents()
            if sample_docs:
                st.session_state["documents"] = sample_docs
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
                if new_sig != old_sig:
                    st.session_state["coding_result"] = None
                    st.session_state["coding_cache_key"] = None
                st.session_state["documents"] = parsed_docs
                st.session_state["data_source_label"] = f"用户上传政策（{len(parsed_docs)} 份）"
            for err in errors:
                st.error(f"文件解析失败 — {err}")

        st.divider()
        st.caption(f"当前数据源：{st.session_state['data_source_label']}")
        st.caption("数据安全提示：所有本地缓存存于 data/cache/（已被 Git 忽略），绝不落盘你的 API Key。")

    # ==================== 主区域 ====================
    docs: List[Dict[str, Any]] = st.session_state["documents"]

    if not docs:
        st.info("👈 请先在左侧边栏点击 **「📂 加载内置一号文件」** 一键载入 2020—2026 年共 7 份真实中央一号文件全文，或批量上传自定义政策文件（支持 `.txt` / `.docx` / `.pdf`）。")
        with st.expander("查看 AgriPolicy Miner 内置的六大农经研究维度", expanded=True):
            dim_preview = pd.DataFrame(
                [
                    {
                        "农经核心维度": dim_name,
                        "Stata 变量前缀": meta["code"],
                        "代表性关键词（节选）": "、".join(meta["keywords"][:10]),
                    }
                    for dim_name, meta in AGRI_DIMENSIONS.items()
                ]
            )
            st.dataframe(dim_preview, width="stretch", hide_index=True)
        return

    # 预先计算面板与维度统计
    panel_df, dim_long_df = analyze_dimensions_by_year(docs)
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
            st.code(" / ".join(selected_doc["tokens"][:80]), language=None)
        with prev_col2:
            st.markdown(f"**智能提取的公文实质条款（共 {selected_doc['clause_count']} 条，展示前 5 条）**")
            for i, cl in enumerate(selected_doc["clauses"][:5], start=1):
                preview_cl = cl if len(cl) <= 130 else cl[:130] + "…"
                st.markdown(f"{i}. {preview_cl}")

    # ---------- Tab 2: 主题演化与可视化 ----------
    with tab2:
        st.subheader("六大农经核心维度年度演化趋势")
        metric_choice = st.radio(
            "选择纵轴量化指标",
            options=["每万字词频密度", "关注度占比(%)", "词频", "六维内部占比(%)"],
            horizontal=True,
            help="“每万字词频密度”= 维度词频 / 当年总字符数 × 10000，可消除不同年份文件篇幅差异，更符合计量实证规范。",
        )
        fig_trend = plot_dimension_trends(dim_long_df, metric_col=metric_choice)
        st.plotly_chart(fig_trend, width="stretch")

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

    # ---------- Tab 3: AI 政策工具编码 ----------
    with tab3:
        st.subheader("Rothwell & Zegveld 政策工具三分法编码（供给型 / 需求型 / 环境型）")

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
        cache_key = build_cache_key(
            docs=docs,
            engine=engine,
            model_name=model_name,
            custom_base_url=custom_base_url,
            mode=coding_mode,
            max_clauses_per_doc=max_clauses_per_doc,
        )

        # 自动检测当前配置是否命中 data/cache/ 本地缓存（刷新或切换配置后免重复调用扣费）
        cached_hit = load_cached_coding_result(cache_key)
        if (
            cached_hit is not None
            and st.session_state.get("coding_cache_key") != cache_key
            and st.session_state.get("coding_result") is None
        ):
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
            help="忽略 data/cache/ 中的本地缓存，重新调用当前模型执行编码。",
        )
        with btn_c3:
            if cached_hit is not None:
                st.caption(f"💾 本地已有匹配缓存（{cached_hit.get('generated_at', '')}），点击“开始编码”将秒级复用。")
            else:
                st.caption(f"当前引擎：**{engine}** (`{model_name}`)")

        if run_coding or force_recoding:
            if run_coding and not force_recoding and cached_hit is not None:
                st.session_state["coding_result"] = cached_hit
                st.session_state["coding_cache_key"] = cache_key
                st.success(f"✅ 已直接复用本地缓存结果（原生成时间：{cached_hit.get('generated_at', '')}），未重复消耗 API 额度！")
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
                    coding_mode=coding_mode,
                    progress_callback=_on_progress,
                )
                progress_bar.progress(1.0)
                if not res.get("aborted"):
                    saved_path = save_coding_result_to_cache(cache_key, res)
                    res["cache_file"] = saved_path
                    status_box.success(f"编码完成（共 {len(res['df'])} 条），结果已缓存至本地 `data/cache/`。")
                else:
                    status_box.empty()

                st.session_state["coding_result"] = res
                st.session_state["coding_cache_key"] = cache_key

        coding_result = st.session_state.get("coding_result")
        if coding_result is None:
            st.info("点击上方按钮即可启动政策工具三分法编码（未配置 API Key 时可直接用“离线规则兜底”模式演示）。")
        else:
            if coding_result.get("fatal_error"):
                st.error(coding_result["fatal_error"])
            else:
                if coding_result.get("from_cache"):
                    st.success(
                        f"💾 当前展示结果来自本地缓存（引擎：`{coding_result.get('engine_used', '')}`，"
                        f"生成时间：`{coding_result.get('generated_at', '')}`）。如需刷新可点击「🔄 重新强制编码」。"
                    )
                if coding_result.get("warning"):
                    st.warning(coding_result["warning"])

                res_df: pd.DataFrame = coding_result["df"]
                total_n = len(res_df)
                counts = res_df["工具大类"].value_counts() if not res_df.empty else {}

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("已编码条款总数", f"{total_n} 条")
                for col_box, tool_label in zip((m2, m3, m4), ("供给型", "需求型", "环境型")):
                    cnt = int(counts.get(tool_label, 0)) if total_n > 0 else 0
                    pct = cnt / total_n * 100 if total_n > 0 else 0.0
                    col_box.metric(f"{tool_label}工具", f"{cnt} 条", f"{pct:.1f}%")

                fig_tool = plot_policy_tool_distribution(res_df)
                st.plotly_chart(fig_tool, width="stretch")

                st.subheader("AI 农经学术解读")
                st.markdown(
                    f'<div class="academic-card">{coding_result["academic_summary"]}</div>',
                    unsafe_allow_html=True,
                )

                st.subheader("逐条政策工具编码明细表")
                filter_tool = st.multiselect(
                    "按工具大类筛选",
                    options=["供给型", "需求型", "环境型"],
                    default=["供给型", "需求型", "环境型"],
                )
                filtered_df = res_df[res_df["工具大类"].isin(filter_tool)] if not res_df.empty else res_df
                st.dataframe(filtered_df, width="stretch", hide_index=True)

    # 汇总最新编码结果供 Tab 4 导出使用
    active_coding = st.session_state.get("coding_result")
    has_valid_coding = bool(active_coding and not active_coding.get("aborted") and not active_coding["df"].empty)
    coded_df = active_coding["df"] if has_valid_coding else None
    export_panel_df = merge_tool_shares_into_panel(panel_df, coded_df)
    panel_engine_label = (
        active_coding.get("engine_used", "未知引擎")
        if has_valid_coding
        else "尚未执行 AI 政策工具编码（仅含六大农经维度指标）"
    )
    panel_generated_at = (
        active_coding.get("generated_at")
        if has_valid_coding and active_coding.get("generated_at")
        else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    # ---------- Tab 4: 实证面板导出 ----------
    with tab4:
        st.subheader("Stata 实证面板数据预览（含每万字词频密度）")
        st.markdown(
            f"""
            <div class="meta-strip">
                <strong>🔎 当前面板元数据溯源</strong> &nbsp;|&nbsp;
                <strong>编码引擎来源：</strong><code>{panel_engine_label}</code> &nbsp;|&nbsp;
                <strong>生成时间：</strong><code>{panel_generated_at}</code> &nbsp;|&nbsp;
                <strong>样本跨度：</strong><code>{year_span}</code>（{len(docs)} 份文件）
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            "下表按年度汇总了文本总字数、有效分词数以及六大农经核心维度的词频（`*_freq`）、**每万字词频密度**（`*_per_10k`，消除篇幅偏差）"
            "与关注度占比（`*_attn_pct`）；完成「AI 政策工具编码」后，三类工具年度占比将自动并入面板。"
        )
        st.dataframe(export_panel_df, width="stretch", hide_index=True)

        stata_do_code = generate_stata_do_script(
            panel_df=export_panel_df,
            engine_label=panel_engine_label,
            generated_at=panel_generated_at,
            csv_filename="agripolicy_panel.csv",
        )

        with st.expander("📋 查看变量定义说明表"):
            st.dataframe(pd.DataFrame(PANEL_VARIABLE_DICTIONARY), width="stretch", hide_index=True)

        with st.expander("📈 预览可直接运行的 Stata 实证代码（agripolicy_analysis.do）", expanded=True):
            st.code(stata_do_code, language="stata")

        st.subheader("一键导出研究数据、Stata 脚本与学术报告")
        excel_bytes = _build_excel_bytes(export_panel_df, dim_long_df, top_words_all_df, coded_df)
        # Windows Excel 防乱码：显式使用 utf-8-sig
        csv_bytes = export_panel_df.to_csv(index=False).encode("utf-8-sig")
        md_report = generate_markdown_report(
            docs=docs,
            panel_df=export_panel_df,
            dim_long_df=dim_long_df,
            top_words_df=top_words_all_df,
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
