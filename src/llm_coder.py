"""基于 OpenAI 兼容协议对接 DeepSeek / Gemini / OpenAI (GPT) 与离线规则兜底的涉农政策工具编码模块。

第二阶段增强：
- 新增 OpenAI (GPT) 引擎（默认 gpt-4o-mini）与自定义 Base URL 支持；
- 支持快速精选模式与全量深度模式条款抽取；
- 内置 data/cache/ 本地 JSON 缓存复用，避免重复调用扣费；
- 支持实时进度回调（st.progress）与 401/余额不足快速失败拦截。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

from src.text_processor import BASE_DIR, select_core_clauses

CACHE_DIR = BASE_DIR / "data" / "cache"

# 支持的模型引擎配置（均统一走 OpenAI 兼容 SDK）
ENGINE_CONFIGS: Dict[str, Dict[str, Optional[str]]] = {
    "DeepSeek": {
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
        "env_key": "DEEPSEEK_API_KEY",
    },
    "Gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "default_model": "gemini-2.5-flash",
        "env_key": "GEMINI_API_KEY",
    },
    "OpenAI (GPT)": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "env_key": "OPENAI_API_KEY",
    },
    "离线规则兜底": {
        "base_url": None,
        "default_model": "offline-rule-v1",
        "env_key": None,
    },
}

VALID_TOOL_TYPES = ("供给型", "需求型", "环境型")

SYSTEM_PROMPT = """你是一位资深的中国农业经济管理学者与公共政策文本分析专家。
请严格依据 Rothwell & Zegveld (1985) 政策工具三分法，对给定的中国涉农政策条款逐条进行标准化分类编码：

1. 供给型（直接提供资金、技术、人才、基础设施、公共服务与生产要素的推力）：
   如高标准农田建设、农田水利、种业振兴与生物育种攻关、农机研发、数字乡村与智慧农业基建、农业社会化服务/托管、高素质农民培育、科技小院、财政专项投入等。
2. 需求型（通过拉动市场需求、稳定价格与收益预期、开拓流通与消费市场的拉力）：
   如最低收购价、生产者补贴与稻谷补贴、政策性农业保险与“保险+期货”、农村电商与直播助农、产销对接、区域公用品牌、消费帮扶、农产品冷链流通与乡村消费拓展等。
3. 环境型（通过法律法规、制度改革、红线管制、考核督查、税收与普惠金融引导的间接治理环境）：
   如耕地保护与18亿亩红线、党政同责考核、占补平衡、第二轮土地承包延包与三权分置、土地流转规范、生态保护补偿、农业面源污染治理与双碳约束、乡村治理体系、乡村振兴普惠金融引导等。

判定原则：
- 每条条款必须归入唯一主类别，且 tool_type 只能是 "供给型"、"需求型"、"环境型" 三者之一。
- 严格忠实原文，使用规范的农经学术术语。
- 必须且仅返回合法 JSON，禁止输出 Markdown 代码块标记外的任何额外说明文字。

输出 JSON 格式严格如下：
{
  "items": [
    {
      "clause_id": 1,
      "tool_type": "供给型",
      "sub_tool": "4到12字具体子工具名称",
      "confidence": 0.90,
      "reason": "20到60字简明编码依据"
    }
  ],
  "academic_summary": "180到320字农经学术风格综合解读，概括三类政策工具的配比特征与政策逻辑"
}
"""

# 离线规则兜底词典：(关键词, 权重, 子工具名称)
_OFFLINE_RULES: Dict[str, List[Tuple[str, float, str]]] = {
    "供给型": [
        ("高标准农田", 3.0, "农田基础设施建设"),
        ("农田水利", 2.6, "农田水利设施投入"),
        ("灌区", 2.3, "农田水利设施投入"),
        ("种业振兴", 3.0, "种业科技要素供给"),
        ("生物育种", 2.8, "农业前沿科技攻关"),
        ("基因编辑", 2.6, "农业前沿科技攻关"),
        ("分子育种", 2.6, "农业前沿科技攻关"),
        ("关键核心技术", 2.8, "农业科技研发攻关"),
        ("农业新质生产力", 2.8, "农业科技创新供给"),
        ("农业科技", 2.5, "农业科技创新供给"),
        ("农机", 2.3, "农机装备要素供给"),
        ("智慧农业", 2.5, "数字基础设施供给"),
        ("数字农田", 2.5, "数字基础设施供给"),
        ("智慧牧场", 2.4, "数字基础设施供给"),
        ("植物工厂", 2.4, "现代设施农业建设"),
        ("设施农业", 2.5, "现代设施农业建设"),
        ("物联网", 2.0, "信息要素供给"),
        ("大数据", 2.0, "信息要素供给"),
        ("人工智能", 2.2, "前沿技术供给"),
        ("北斗导航", 2.2, "智慧装备供给"),
        ("无人机", 2.2, "智慧农机服务"),
        ("社会化服务", 2.6, "农业公共服务供给"),
        ("生产托管", 2.6, "农业生产托管服务"),
        ("代耕代种", 2.4, "农业生产托管服务"),
        ("科技小院", 2.4, "基层农技推广与人才培育"),
        ("科技特派员", 2.4, "基层农技推广与人才培育"),
        ("农技推广", 2.4, "基层农技推广服务"),
        ("高素质农民", 2.5, "农村人力资本培育"),
        ("乡村人才", 2.4, "乡村人力资本供给"),
        ("盐碱地", 2.3, "耕地资源开发供给"),
        ("黑土地", 2.3, "耕地质量提升工程"),
        ("单产提升", 2.4, "良田良种良法集成供给"),
        ("粮食产能", 2.3, "粮食综合产能建设"),
        ("以工代赈", 2.2, "农村公共工程投入"),
        ("数字乡村", 2.2, "乡村数字基建供给"),
        ("基础设施", 2.3, "农村公共基础设施供给"),
        ("公共服务", 2.3, "县域公共服务供给"),
        ("教育", 2.0, "农村教育公共服务"),
        ("医疗卫生", 2.2, "农村医疗公共服务"),
        ("财政投入", 2.4, "财政资金要素供给"),
        ("防灾减灾", 2.4, "农业防灾设施供给"),
    ],
    "需求型": [
        ("最低收购价", 3.5, "农产品价格托底支持"),
        ("生产者补贴", 3.2, "直接补贴与收益保障"),
        ("稻谷补贴", 3.2, "直接补贴与收益保障"),
        ("购置与应用补贴", 2.8, "农机购置需求补贴"),
        ("农业保险", 3.0, "政策性农业保险保障"),
        ("完全成本保险", 3.2, "农业收益风险保障"),
        ("种植收入保险", 3.2, "农业收益风险保障"),
        ("保险+期货", 3.0, "金融衍生品价格风险对冲"),
        ("保险加期货", 3.0, "金融衍生品价格风险对冲"),
        ("农村电商", 2.8, "农产品网络市场开拓"),
        ("数商兴农", 2.8, "数字商贸产销对接"),
        ("直播带货", 2.8, "新业态消费拉动"),
        ("产销对接", 3.0, "农产品产销渠道畅通"),
        ("区域公用品牌", 2.8, "农产品品牌需求拉动"),
        ("地理标志", 2.6, "优质农产品品牌建设"),
        ("消费帮扶", 3.0, "定向消费需求帮扶"),
        ("乡村消费", 3.2, "乡村消费市场拓展"),
        ("消费需求", 3.0, "乡村消费市场拓展"),
        ("冷链物流", 2.4, "农产品流通体系拉动"),
        ("农村物流", 2.3, "农产品流通渠道建设"),
        ("乡村旅游", 2.6, "乡村文旅消费拉动"),
        ("休闲农业", 2.6, "乡村休闲消费拓展"),
        ("农文旅", 2.8, "农文旅融合消费拉动"),
        ("农产品贸易", 2.8, "农产品进出口贸易调控"),
        ("收益预期", 2.5, "市场收益预期稳定"),
        ("保供稳价", 2.6, "市场供需与价格调控"),
        ("出村进城", 2.6, "农产品上行市场开拓"),
        ("农民增收", 2.2, "增收激励与消费培育"),
        ("务工就业", 2.4, "农村劳动力就业促收"),
    ],
    "环境型": [
        ("党政同责", 3.4, "行政考核与责任约束"),
        ("耕地红线", 3.4, "资源红线与用途管制"),
        ("耕地保护", 2.8, "耕地用途管制制度"),
        ("非农化", 3.2, "法规管制与执法约束"),
        ("非粮化", 3.2, "法规管制与执法约束"),
        ("占补平衡", 3.0, "耕地制度性平衡约束"),
        ("永久基本农田", 2.8, "土地空间用途管制"),
        ("第二轮土地承包", 3.4, "农村土地产权制度改革"),
        ("延长三十年", 3.4, "农村土地承包制度稳定"),
        ("三权分置", 3.4, "农地产权制度完善"),
        ("土地流转", 2.8, "要素市场制度规范"),
        ("宅基地", 3.0, "农村土地制度改革"),
        ("产权交易", 2.8, "农村要素市场制度建设"),
        ("普惠金融", 3.0, "涉农金融政策环境引导"),
        ("金融服务", 2.6, "涉农金融政策环境引导"),
        ("投融资机制", 2.8, "乡村振兴投融资体制"),
        ("利益补偿", 3.0, "主产区制度性利益协调"),
        ("生态保护", 2.8, "生态制度与保护规制"),
        ("面源污染", 2.8, "生态环境治理规制"),
        ("化肥农药减量", 2.6, "绿色生产标准约束"),
        ("碳达峰", 3.0, "双碳战略与低碳规制"),
        ("碳中和", 3.0, "双碳战略与低碳规制"),
        ("农业碳汇", 2.8, "低碳核算与生态制度"),
        ("十年禁渔", 3.0, "生态保护法规管制"),
        ("人居环境", 2.4, "乡村治理与环境改善"),
        ("乡村治理", 3.0, "基层乡村治理体系建设"),
        ("基层党组织", 3.0, "党建引领与组织保障"),
        ("五级书记", 3.2, "行政责任制考核约束"),
        ("移风易俗", 2.8, "文明乡风与治理规范"),
        ("平安乡村", 2.8, "农村法治与安全监管"),
        ("防止返贫", 2.6, "常态化防返贫监测机制"),
        ("常态化帮扶", 2.6, "防返贫监测治理机制"),
        ("监测帮扶", 2.6, "防返贫监测治理机制"),
        ("利益联结", 2.6, "联农带农制度安排"),
        ("形式主义", 3.0, "工作作风与减负规范"),
    ],
}


def _is_placeholder_key(val: Optional[str]) -> bool:
    if not val:
        return True
    cleaned = val.strip()
    if not cleaned:
        return True
    lowered = cleaned.lower()
    return lowered.startswith("your_") or "placeholder" in lowered or cleaned in {"sk-xxx", "xxx"}


def has_env_api_key(engine: str) -> bool:
    """检查 .env 或系统环境变量中是否已配置有效密钥（不返回密钥明文）。"""
    load_dotenv(override=False)
    cfg = ENGINE_CONFIGS.get(engine)
    if not cfg or not cfg.get("env_key"):
        return False
    val = os.getenv(cfg["env_key"] or "")
    return not _is_placeholder_key(val)


def resolve_api_key(engine: str, user_input_key: str = "") -> str:
    """自动 strip 界面输入密钥；为空时回退读取 .env / 系统环境变量。"""
    cleaned_user = (user_input_key or "").strip()
    if cleaned_user and not _is_placeholder_key(cleaned_user):
        return cleaned_user
    load_dotenv(override=False)
    cfg = ENGINE_CONFIGS.get(engine)
    if not cfg or not cfg.get("env_key"):
        return ""
    env_val = (os.getenv(cfg["env_key"] or "", "") or "").strip()
    return "" if _is_placeholder_key(env_val) else env_val


def resolve_base_url(engine: str, custom_base_url: str = "") -> Optional[str]:
    """解析最终生效的 Base URL（优先使用高级设置中填写的自定义地址）。"""
    cleaned_custom = (custom_base_url or "").strip()
    if cleaned_custom:
        return cleaned_custom.rstrip("/")
    cfg = ENGINE_CONFIGS.get(engine)
    return cfg["base_url"] if cfg else None


def prepare_clause_records(
    docs: List[Dict[str, Any]],
    mode: str = "fast",
    max_clauses_per_doc: int = 8,
) -> List[Dict[str, Any]]:
    """按编码模式提取待编码政策条款。

    mode:
      - "fast": 快速精选模式（每份文件均匀抽取 max_clauses_per_doc 条核心条款）
      - "full": 全量深度模式（逐段全量编码）
    """
    records: List[Dict[str, Any]] = []
    cid = 1
    for doc in docs:
        all_clauses = doc.get("clauses", [])
        chosen = (
            list(all_clauses)
            if mode == "full"
            else select_core_clauses(all_clauses, max_count=max_clauses_per_doc)
        )
        for clause in chosen:
            records.append(
                {
                    "clause_id": cid,
                    "year": doc.get("year"),
                    "source_file": doc.get("filename", ""),
                    "clause": clause,
                }
            )
            cid += 1
    return records


def build_cache_key(
    docs: List[Dict[str, Any]],
    engine: str,
    model_name: str,
    custom_base_url: str,
    mode: str,
    max_clauses_per_doc: int,
) -> str:
    """根据文档内容指纹、引擎、模型名、Base URL 与编码范围生成确定性缓存键。"""
    doc_sig = [
        {
            "filename": d.get("filename", ""),
            "char_count": d.get("char_count", 0),
            "content_hash": d.get("content_hash", ""),
        }
        for d in sorted(docs, key=lambda x: x.get("filename", ""))
    ]
    payload = {
        "docs": doc_sig,
        "engine": engine,
        "model": (model_name or "").strip(),
        "base_url": resolve_base_url(engine, custom_base_url) or "",
        "mode": mode,
        "max_clauses": max_clauses_per_doc if mode == "fast" else "all",
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    safe_engine = re.sub(r"[^a-zA-Z0-9]+", "_", engine).strip("_").lower() or "engine"
    return f"{safe_engine}_{mode}_{digest[:16]}"


def load_cached_coding_result(cache_key: str) -> Optional[Dict[str, Any]]:
    """尝试从 data/cache/ 读取已完成的本地编码缓存。"""
    cache_file = CACHE_DIR / f"{cache_key}.json"
    if not cache_file.exists():
        return None
    try:
        with cache_file.open("r", encoding="utf-8") as f:
            data = json.load(f)
        records = data.get("records", [])
        if not isinstance(records, list) or not records:
            return None
        return {
            "df": pd.DataFrame(records),
            "academic_summary": data.get("academic_summary", ""),
            "engine_used": data.get("engine_used", ""),
            "generated_at": data.get("generated_at", ""),
            "coding_mode": data.get("coding_mode", "fast"),
            "fallback_used": bool(data.get("fallback_used", False)),
            "warning": data.get("warning"),
            "fatal_error": None,
            "aborted": False,
            "from_cache": True,
            "cache_file": str(cache_file),
        }
    except Exception:
        return None


def save_coding_result_to_cache(cache_key: str, result: Dict[str, Any]) -> Optional[str]:
    """将成功完成的编码结果以 UTF-8 JSON 持久化到 data/cache/。"""
    if result.get("aborted") or result.get("fatal_error"):
        return None
    df: pd.DataFrame = result.get("df", pd.DataFrame())
    if df.empty:
        return None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{cache_key}.json"
    payload = {
        "cache_key": cache_key,
        "engine_used": result.get("engine_used", ""),
        "generated_at": result.get("generated_at", ""),
        "coding_mode": result.get("coding_mode", "fast"),
        "fallback_used": bool(result.get("fallback_used", False)),
        "warning": result.get("warning"),
        "academic_summary": result.get("academic_summary", ""),
        "records": df.to_dict(orient="records"),
    }
    with cache_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return str(cache_file)


def _offline_classify_single(clause: str) -> Tuple[str, str, float, str]:
    """对单条涉农政策条款进行离线规则分类。"""
    scores: Dict[str, float] = {"供给型": 0.0, "需求型": 0.0, "环境型": 0.0}
    matched_hits: Dict[str, List[Tuple[str, float, str]]] = {
        "供给型": [],
        "需求型": [],
        "环境型": [],
    }

    for tool_type, rules in _OFFLINE_RULES.items():
        for kw, weight, sub_tool in rules:
            if kw in clause:
                scores[tool_type] += weight
                matched_hits[tool_type].append((kw, weight, sub_tool))

    best_tool = max(scores.items(), key=lambda x: x[1])[0]
    best_score = scores[best_tool]
    total_score = sum(scores.values())

    if best_score <= 0:
        if any(w in clause for w in ("补贴", "收购", "市场", "品牌", "销售", "消费", "保险", "贸易")):
            return "需求型", "市场激励与收益保障", 0.65, "条款侧重市场补贴、价格或流通需求端引导，归入需求型政策工具。"
        if any(w in clause for w in ("制度", "改革", "严格", "规范", "监督", "考核", "金融", "治理", "法治")):
            return "环境型", "制度规范与治理环境", 0.65, "条款强调制度约束、规范治理或金融生态引导，归入环境型政策工具。"
        return "供给型", "基础要素与公共服务供给", 0.62, "条款以政府直接投入、项目建设或要素能力提升为主，归入供给型政策工具。"

    hits_sorted = sorted(matched_hits[best_tool], key=lambda x: x[1], reverse=True)
    top_keywords = [h[0] for h in hits_sorted[:3]]
    sub_tool = hits_sorted[0][2]
    dominance = best_score / total_score if total_score > 0 else 0.7
    confidence = round(min(0.95, 0.68 + 0.25 * dominance), 2)

    reason_templates = {
        "供给型": f"条款聚焦“{'、'.join(top_keywords)}”，体现政府直接投入生产要素、技术或公共服务的供给推力。",
        "需求型": f"条款聚焦“{'、'.join(top_keywords)}”，通过价格支持、风险保障或市场流通拉动涉农需求。",
        "环境型": f"条款聚焦“{'、'.join(top_keywords)}”，通过制度改革、红线管制或基层治理引导营造发展环境。",
    }
    return best_tool, sub_tool, confidence, reason_templates[best_tool]


def _build_offline_academic_summary(df: pd.DataFrame) -> str:
    """根据实际编码结果生成农经学术风格解读。"""
    if df.empty:
        return "当前样本暂无可编码政策条款。"
    total = len(df)
    counts = df["工具大类"].value_counts()
    sup_n = int(counts.get("供给型", 0))
    dem_n = int(counts.get("需求型", 0))
    env_n = int(counts.get("环境型", 0))
    sup_p = sup_n / total * 100
    dem_p = dem_n / total * 100
    env_p = env_n / total * 100

    dominant = max(
        [("供给型", sup_p), ("需求型", dem_p), ("环境型", env_p)],
        key=lambda x: x[1],
    )[0]
    weakest = min(
        [("供给型", sup_p), ("需求型", dem_p), ("环境型", env_p)],
        key=lambda x: x[1],
    )[0]

    return (
        f"基于 Rothwell & Zegveld 政策工具三分法对 {total} 条核心涉农政策条款的量化编码结果显示，"
        f"供给型、环境型与需求型政策工具分别占比 **{sup_p:.1f}%**（{sup_n}条）、**{env_p:.1f}%**（{env_n}条）与"
        f"**{dem_p:.1f}%**（{dem_n}条），整体呈现以**{dominant}政策工具**为主导、多类工具协同发力的配置格局。"
        f"其中，供给型工具密集投向高标准农田、种业振兴、现代设施农业与农村公共服务短板；"
        f"环境型工具通过耕地保护党政同责、农村土地改革与乡村治理夯实制度底座；"
        f"相对而言，**{weakest}政策工具**占比偏低。从农业经济管理视角看，后续政策优化宜在保持要素供给与制度约束定力的基础上，"
        f"进一步强化价格保险、产销对接、乡村消费新场景与区域公用品牌培育等市场拉动工具，提升政策组合的结构均衡性与小农户增收实效。"
    )


def offline_code_clauses(
    clause_records: List[Dict[str, Any]],
    coding_mode: str = "fast",
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """无需 API Key 的离线规则兜底编码模式。"""
    if progress_callback:
        progress_callback(0, 1, f"正在使用离线规则引擎编码 {len(clause_records)} 条政策条款...")
    rows: List[Dict[str, Any]] = []
    for rec in clause_records:
        tool_type, sub_tool, conf, reason = _offline_classify_single(rec["clause"])
        rows.append(
            {
                "条款编号": rec["clause_id"],
                "年份": rec["year"] if rec["year"] is not None else "未识别",
                "来源文件": rec["source_file"],
                "政策条款": rec["clause"],
                "工具大类": tool_type,
                "子工具": sub_tool,
                "置信度": conf,
                "编码依据": reason,
            }
        )
    df = pd.DataFrame(rows)
    if progress_callback:
        progress_callback(1, 1, f"离线规则编码完成（共 {len(df)} 条）。")
    return {
        "df": df,
        "academic_summary": _build_offline_academic_summary(df),
        "engine_used": "离线规则兜底 (offline-rule-v1)",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "coding_mode": coding_mode,
        "fallback_used": False,
        "warning": None,
        "fatal_error": None,
        "aborted": False,
        "from_cache": False,
    }


def _extract_json_payload(raw_content: str) -> Dict[str, Any]:
    """从大模型返回文本中容错提取合法 JSON 对象。"""
    cleaned = (raw_content or "").strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _normalize_tool_type(raw_label: str) -> str:
    """将模型输出的工具类别标准化为三大类之一。"""
    text = (raw_label or "").strip()
    for valid in VALID_TOOL_TYPES:
        if valid in text:
            return valid
    lowered = text.lower()
    if "supply" in lowered:
        return "供给型"
    if "demand" in lowered:
        return "需求型"
    if "env" in lowered:
        return "环境型"
    return "供给型"


def classify_fatal_api_error(exc: Exception, engine: str, model_name: str, base_url: str) -> Optional[str]:
    """识别 401 鉴权失败、402/余额不足或模型配置错误，命中时立即停止后续批次并输出中文排查指引。"""
    status_code = getattr(exc, "status_code", None)
    raw_msg = str(exc)
    lowered = raw_msg.lower()
    exc_name = type(exc).__name__.lower()

    # 1. 401 鉴权失败
    if (
        status_code == 401
        or "authenticationerror" in exc_name
        or "401" in lowered
        or "invalid_api_key" in lowered
        or "incorrect api key" in lowered
        or "unauthorized" in lowered
        or "api key not valid" in lowered
    ):
        return (
            f"鉴权失败（HTTP 401，已立即终止后续批次以避免重复报错）。\n"
            f"排查建议：\n"
            f"1. 检查 API Key 是否复制完整（例如 DeepSeek / OpenAI 密钥是否漏掉了开头的 `sk-`）；\n"
            f"2. 确认当前所选引擎（{engine}）及接口地址（`{base_url}`）与该 API Key 所属平台一致；\n"
            f"3. 确认密钥未过期、未被禁用，或先切换为【离线规则兜底】模式继续体验。"
        )

    # 2. 余额不足 / 欠费 / 额度耗尽
    if (
        status_code == 402
        or "insufficient balance" in lowered
        or "insufficient_quota" in lowered
        or "exceeded your current quota" in lowered
        or "arrearage" in lowered
        or "billing" in lowered
        or "余额不足" in raw_msg
        or "credit balance is too low" in lowered
    ):
        return (
            f"账户余额不足或 API 额度已用尽（已立即终止后续批次）。\n"
            f"排查建议：\n"
            f"1. 前往 {engine} 开放平台控制台检查账户余额、账单状态或免费额度；\n"
            f"2. 充值或更换可用账号后重试，或先切换为【离线规则兜底】模式演示。"
        )

    # 3. 模型名称不存在 / 404 接口错误
    if (
        status_code == 404
        or "model_not_found" in lowered
        or "does not exist" in lowered
    ):
        return (
            f"接口或模型不存在（HTTP 404，已立即终止后续批次）。\n"
            f"排查建议：请检查侧边栏模型名称 `{model_name}` 与接口地址 `{base_url}` 是否拼写正确且当前账号有权限调用。"
        )

    return None


def code_policy_clauses(
    clause_records: List[Dict[str, Any]],
    engine: str = "离线规则兜底",
    model_name: Optional[str] = None,
    api_key: str = "",
    custom_base_url: str = "",
    coding_mode: str = "fast",
    batch_size: int = 12,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """统一执行政策工具编码：支持 DeepSeek / Gemini / OpenAI (GPT) / 自定义 Base URL 与离线兜底。"""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not clause_records:
        return {
            "df": pd.DataFrame(
                columns=["条款编号", "年份", "来源文件", "政策条款", "工具大类", "子工具", "置信度", "编码依据"]
            ),
            "academic_summary": "暂无可编码的政策条款，请先加载政策文本。",
            "engine_used": engine,
            "generated_at": now_str,
            "coding_mode": coding_mode,
            "fallback_used": False,
            "warning": "未检测到有效政策条款。",
            "fatal_error": None,
            "aborted": False,
            "from_cache": False,
        }

    if engine == "离线规则兜底" or engine not in ENGINE_CONFIGS:
        return offline_code_clauses(
            clause_records,
            coding_mode=coding_mode,
            progress_callback=progress_callback,
        )

    cfg = ENGINE_CONFIGS[engine]
    resolved_key = resolve_api_key(engine, api_key)
    chosen_model = (model_name or cfg["default_model"] or "").strip()
    effective_base_url = resolve_base_url(engine, custom_base_url) or ""

    if not resolved_key:
        offline_res = offline_code_clauses(
            clause_records,
            coding_mode=coding_mode,
            progress_callback=progress_callback,
        )
        offline_res["fallback_used"] = True
        offline_res["warning"] = (
            f"未检测到 {engine} 的有效 API Key（既未在侧边栏填写，也未在 .env 中配置 {cfg['env_key']}），"
            "已自动降级为【离线规则兜底模式】完成编码演示。"
        )
        return offline_res

    client = OpenAI(
        api_key=resolved_key,
        base_url=effective_base_url,
        timeout=75.0,
    )

    batches = [
        clause_records[i : i + batch_size]
        for i in range(0, len(clause_records), batch_size)
    ]
    total_batches = len(batches)

    all_rows: List[Dict[str, Any]] = []
    summaries: List[str] = []
    warnings: List[str] = []
    fallback_used = False

    for batch_idx, batch in enumerate(batches, start=1):
        if progress_callback:
            progress_callback(
                batch_idx - 1,
                total_batches,
                f"正在调用 {engine} ({chosen_model}) 处理第 {batch_idx}/{total_batches} 批（本批 {len(batch)} 条）...",
            )

        prompt_lines = [
            f"请对以下 {len(batch)} 条涉农政策条款按 Rothwell & Zegveld 三分法编码并输出严格 JSON："
        ]
        for rec in batch:
            yr_str = f"{rec['year']}年" if rec["year"] is not None else "未知年份"
            # 控制单条送入长度，防止极端超长段撑爆单批上下文
            clause_excerpt = rec["clause"][:450]
            prompt_lines.append(f"[{rec['clause_id']}] ({yr_str}·{rec['source_file']}) {clause_excerpt}")
        user_prompt = "\n".join(prompt_lines)

        try:
            response = client.chat.completions.create(
                model=chosen_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
            )
            content = response.choices[0].message.content or ""
            payload = _extract_json_payload(content)
            items = payload.get("items", [])
            if not isinstance(items, list) or not items:
                raise ValueError("模型返回的 JSON 缺少有效的 items 列表。")

            item_by_id = {
                int(it.get("clause_id")): it
                for it in items
                if str(it.get("clause_id", "")).isdigit()
            }

            for idx, rec in enumerate(batch):
                matched = item_by_id.get(rec["clause_id"])
                if matched is None and idx < len(items):
                    matched = items[idx]

                if matched is not None:
                    tool_type = _normalize_tool_type(str(matched.get("tool_type", "")))
                    sub_tool = str(matched.get("sub_tool", "政策子工具")).strip() or "政策子工具"
                    try:
                        conf = round(max(0.0, min(1.0, float(matched.get("confidence", 0.85)))), 2)
                    except (TypeError, ValueError):
                        conf = 0.85
                    reason = str(matched.get("reason", "模型依据条款核心作用机制判定。")).strip()
                else:
                    tool_type, sub_tool, conf, reason = _offline_classify_single(rec["clause"])
                    fallback_used = True

                all_rows.append(
                    {
                        "条款编号": rec["clause_id"],
                        "年份": rec["year"] if rec["year"] is not None else "未识别",
                        "来源文件": rec["source_file"],
                        "政策条款": rec["clause"],
                        "工具大类": tool_type,
                        "子工具": sub_tool,
                        "置信度": conf,
                        "编码依据": reason,
                    }
                )

            batch_summary = str(payload.get("academic_summary", "")).strip()
            if batch_summary:
                summaries.append(batch_summary)

        except Exception as exc:
            # 遇到 401 鉴权失败 / 余额不足 / 模型不存在时，立刻熔断停止后续批次
            fatal_msg = classify_fatal_api_error(exc, engine, chosen_model, effective_base_url)
            if fatal_msg:
                if progress_callback:
                    progress_callback(total_batches, total_batches, "检测到鉴权或额度异常，已立即中止后续请求。")
                return {
                    "df": pd.DataFrame(all_rows),
                    "academic_summary": "",
                    "engine_used": f"{engine} ({chosen_model})",
                    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "coding_mode": coding_mode,
                    "fallback_used": False,
                    "warning": None,
                    "fatal_error": fatal_msg,
                    "aborted": True,
                    "from_cache": False,
                }

            # 非致命异常（如单批超时或 JSON 解析偶发错误）：仅回退当前批次
            fallback_used = True
            err_msg = f"{type(exc).__name__}: {str(exc)[:160]}"
            warnings.append(
                f"第 {batch_idx}/{total_batches} 批调用 {engine} ({chosen_model}) 失败（{err_msg}），该批次已自动回退为离线规则兜底编码。"
            )
            batch_offline = offline_code_clauses(batch, coding_mode=coding_mode)["df"]
            all_rows.extend(batch_offline.to_dict(orient="records"))

    if progress_callback:
        progress_callback(total_batches, total_batches, f"全部 {total_batches} 批编码完成！")

    final_df = pd.DataFrame(all_rows)
    if summaries:
        # 多批解读时去重并合并为简洁综合评述
        academic_summary = "\n\n".join(summaries[:3])
    else:
        academic_summary = _build_offline_academic_summary(final_df)

    engine_label = f"{engine} ({chosen_model})"
    if custom_base_url.strip():
        engine_label += " [自定义端点]"
    if fallback_used:
        engine_label += " [部分离线兜底]"

    return {
        "df": final_df,
        "academic_summary": academic_summary,
        "engine_used": engine_label,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "coding_mode": coding_mode,
        "fallback_used": fallback_used,
        "warning": "；".join(warnings) if warnings else None,
        "fatal_error": None,
        "aborted": False,
        "from_cache": False,
    }
