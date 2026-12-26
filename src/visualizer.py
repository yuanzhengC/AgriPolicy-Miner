"""涉农政策量化可视化模块（Plotly 动态主题/多框架图表 + 跨平台中文字体自适应词云）。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from wordcloud import WordCloud

matplotlib.use("Agg")

# 农经与公共政策主题学术配色池（支持多达 12 个自定义维度或类别无重复配色）
ACADEMIC_PALETTE = [
    "#1B6B4A",  # 深农绿
    "#2563EB",  # 科技蓝
    "#D97706",  # 丰收琥珀
    "#7C3AED",  # 育种紫
    "#C2410C",  # 乡村暖橙
    "#0D9488",  # 生态青绿
    "#DC2626",  # 政策红
    "#4F46E5",  # 靛蓝
    "#65A30D",  # 禾苗绿
    "#0284C7",  # 水利蓝
    "#9333EA",  # 紫罗兰
    "#B45309",  # 麦穗褐
]

# 经典政策工具类别固定语义配色（自定义类别自动从 ACADEMIC_PALETTE 顺延配色）
TOOL_COLOR_MAP = {
    "供给型": "#1B6B4A",
    "需求型": "#D97706",
    "环境型": "#2563EB",
    "命令规制型": "#DC2626",
    "经济激励型": "#D97706",
    "能力建设型": "#1B6B4A",
    "系统变革型": "#7C3AED",
}


def find_chinese_font() -> Optional[str]:
    """自动检测 Windows / macOS / Linux 常见中文字体路径，找不到时返回 None。"""
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    candidate_paths: List[Path] = [
        windir / "Fonts" / "msyh.ttc",
        windir / "Fonts" / "msyh.ttf",
        windir / "Fonts" / "msyhbd.ttc",
        windir / "Fonts" / "simhei.ttf",
        windir / "Fonts" / "simsun.ttc",
        windir / "Fonts" / "STZHONGS.TTF",
        windir / "Fonts" / "Deng.ttf",
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/System/Library/Fonts/STHeiti Light.ttc"),
        Path("/Library/Fonts/Songti.ttc"),
        Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
        Path("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"),
    ]

    for font_path in candidate_paths:
        if font_path.exists() and font_path.is_file():
            return str(font_path)
    return None


def plot_dimension_trends(
    dim_long_df: pd.DataFrame,
    metric_col: str = "每万字词频密度",
) -> go.Figure:
    """动态绘制当前启用主题维度的年度演化交互式折线图。"""
    if dim_long_df.empty:
        fig = go.Figure()
        fig.update_layout(title="暂无维度演化数据")
        return fig

    ordered_df = dim_long_df.sort_values(["年份数值", "维度"])
    dim_count = ordered_df["维度"].nunique()

    hover_cols: Dict[str, Any] = {"词频": True}
    for col in ("每万字词频密度", "关注度占比(%)", "维度内部占比(%)", "六维内部占比(%)"):
        if col in ordered_df.columns:
            hover_cols[col] = ":.2f"

    fig = px.line(
        ordered_df,
        x="年份",
        y=metric_col,
        color="维度",
        markers=True,
        color_discrete_sequence=ACADEMIC_PALETTE,
        hover_data=hover_cols,
        title=f"主题维度年度演化趋势（共 {dim_count} 个维度｜指标：{metric_col}）",
    )
    fig.update_traces(line=dict(width=2.8), marker=dict(size=8))
    fig.update_layout(
        template="plotly_white",
        xaxis_title="政策年份",
        yaxis_title=metric_col,
        legend_title_text="研究主题维度",
        hovermode="x unified",
        margin=dict(l=40, r=20, t=55, b=40),
        height=450,
    )
    return fig


def plot_top_keywords(top_words_df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    """绘制涉农高频核心词横向条形图。"""
    if top_words_df.empty:
        fig = go.Figure()
        fig.update_layout(title="暂无高频词数据")
        return fig

    plot_df = top_words_df.head(top_n).sort_values("词频", ascending=True)
    fig = px.bar(
        plot_df,
        x="词频",
        y="关键词",
        orientation="h",
        text="词频",
        color="词频",
        color_continuous_scale=["#A7F3D0", "#1B6B4A"],
        hover_data={"占比(%)": ":.2f"},
        title=f"涉农政策高频核心词排行（Top {len(plot_df)}）",
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(
        template="plotly_white",
        xaxis_title="词频（次）",
        yaxis_title="",
        coloraxis_showscale=False,
        margin=dict(l=20, r=40, t=55, b=35),
        height=max(420, len(plot_df) * 24 + 90),
    )
    return fig


def plot_policy_tool_distribution(
    coded_df: pd.DataFrame,
    framework_name: str = "政策工具编码框架",
    category_order: Optional[List[str]] = None,
) -> go.Figure:
    """动态绘制任意政策工具理论框架（三分法/四分法/自定义框架）的年度占比堆叠柱状图。"""
    if coded_df.empty:
        fig = go.Figure()
        fig.update_layout(title="暂无政策工具编码数据")
        return fig

    temp = coded_df.copy()
    temp["年份标签"] = temp["年份"].astype(str)
    grouped = (
        temp.groupby(["年份标签", "工具大类"])
        .size()
        .reset_index(name="条款数")
    )
    totals = grouped.groupby("年份标签")["条款数"].transform("sum")
    grouped["占比(%)"] = (grouped["条款数"] / totals * 100).round(2)

    year_order = sorted(grouped["年份标签"].unique())
    observed_cats = list(grouped["工具大类"].dropna().unique())
    if category_order:
        tool_order = list(dict.fromkeys(list(category_order) + observed_cats))
    else:
        tool_order = observed_cats

    # 为所有类别动态分配语义配色（预设类别用固定色，自定义类别从学术色盘顺延）
    dynamic_color_map: Dict[str, str] = {}
    palette_idx = 0
    for cat in tool_order:
        if cat in TOOL_COLOR_MAP:
            dynamic_color_map[cat] = TOOL_COLOR_MAP[cat]
        else:
            dynamic_color_map[cat] = ACADEMIC_PALETTE[palette_idx % len(ACADEMIC_PALETTE)]
            palette_idx += 1

    fig = px.bar(
        grouped,
        x="年份标签",
        y="占比(%)",
        color="工具大类",
        barmode="stack",
        text=grouped["占比(%)"].map(lambda v: f"{v:.1f}%" if v >= 6 else ""),
        category_orders={"年份标签": year_order, "工具大类": tool_order},
        color_discrete_map=dynamic_color_map,
        hover_data={"条款数": True, "占比(%)": ":.2f"},
        title=f"{framework_name} 年度结构占比（%）",
    )
    fig.update_traces(textposition="inside", insidetextanchor="middle")
    fig.update_layout(
        template="plotly_white",
        xaxis_title="政策年份",
        yaxis_title="工具占比（%）",
        yaxis=dict(range=[0, 102]),
        legend_title_text="政策工具类别",
        margin=dict(l=40, r=20, t=55, b=40),
        height=430,
    )
    return fig


def generate_wordcloud_figure(
    word_freq: Dict[str, int],
    max_words: int = 80,
) -> Tuple[Optional[plt.Figure], Optional[str], Optional[str]]:
    """生成中文政策词云图，自动检测系统中文字体并在缺失字体时优雅提示不崩溃。"""
    if not word_freq:
        return None, None, "当前筛选范围内没有可用于生成词云的有效词汇。"

    font_path = find_chinese_font()
    if not font_path:
        return (
            None,
            None,
            "未在当前操作系统中检测到常见中文字体（如微软雅黑 msyh.ttc、黑体 simhei.ttf 或苹方 PingFang.ttc），"
            "已自动跳过词云渲染以避免中文乱码或程序报错。您仍可正常使用上方的高频词排行图与维度趋势图。",
        )

    try:
        wc = WordCloud(
            font_path=font_path,
            width=1000,
            height=520,
            background_color="white",
            max_words=max_words,
            colormap="viridis",
            prefer_horizontal=0.85,
            margin=4,
            random_state=42,
        )
        wc.generate_from_frequencies(word_freq)

        fig, ax = plt.subplots(figsize=(10, 5.2), dpi=140)
        ax.imshow(wc, interpolation="bilinear")
        ax.axis("off")
        fig.tight_layout(pad=0.2)
        return fig, font_path, None
    except Exception as exc:
        return (
            None,
            font_path,
            f"生成词云时遇到渲染异常（{type(exc).__name__}: {exc}），已安全跳过词云展示。",
        )
