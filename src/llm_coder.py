"""基于 OpenAI 兼容协议对接 DeepSeek / Gemini 与离线规则兜底的涉农政策工具编码模块。"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

# 支持的模型引擎配置（统一走 OpenAI 兼容 SDK）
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
   如高标准农田建设、农田水利、种业振兴与生物育种攻关、农机研发、数字乡村与智慧农业基建、农业社会化服务/托管、高素质农民培育、科技小院等。
2. 需求型（通过拉动市场需求、稳定价格与收益预期、开拓流通与消费市场的拉力）：
   如最低收购价、生产者补贴与稻谷补贴、政策性农业保险与“保险+期货”、农村电商与直播助农、产销对接、区域公用品牌、消费帮扶、农产品冷链流通与市场开拓等。
3. 环境型（通过法律法规、制度改革、红线管制、考核督查、税收与普惠金融引导的间接治理环境）：
   如耕地保护与18亿亩红线、党政同责考核、占补平衡、第二轮土地承包延包与三权分置、土地流转规范、生态保护补偿、农业面源污染治理与碳达峰碳中和约束、乡村振兴普惠金融引导等。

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
        ("农田水利", 2.5, "农田水利设施投入"),
        ("种业振兴", 3.0, "种业科技要素供给"),
        ("生物育种", 2.8, "农业前沿科技攻关"),
        ("基因编辑", 2.6, "农业前沿科技攻关"),
        ("分子育种", 2.6, "农业前沿科技攻关"),
        ("关键核心技术", 2.8, "农业科技研发攻关"),
        ("农业新质生产力", 2.8, "农业科技创新供给"),
        ("农机", 2.2, "农机装备要素供给"),
        ("智慧农业", 2.5, "数字基础设施供给"),
        ("数字农田", 2.5, "数字基础设施供给"),
        ("智慧牧场", 2.4, "数字基础设施供给"),
        ("植物工厂", 2.4, "现代设施农业建设"),
        ("现代设施农业", 2.5, "现代设施农业建设"),
        ("物联网", 2.0, "信息要素供给"),
        ("大数据", 2.0, "信息要素供给"),
        ("人工智能", 2.2, "前沿技术供给"),
        ("北斗导航", 2.2, "智慧装备供给"),
        ("无人机植保", 2.2, "智慧农机服务"),
        ("社会化服务", 2.6, "农业公共服务供给"),
        ("生产托管", 2.6, "农业生产托管服务"),
        ("代耕代种", 2.4, "农业生产托管服务"),
        ("科技小院", 2.4, "基层农技推广与人才培育"),
        ("科技特派员", 2.4, "基层农技推广与人才培育"),
        ("农技推广", 2.4, "基层农技推广服务"),
        ("高素质农民", 2.5, "农村人力资本培育"),
        ("盐碱地综合利用", 2.3, "耕地资源开发供给"),
        ("黑土地保护", 2.2, "耕地质量提升工程"),
        ("单产提升", 2.3, "良田良种良法集成供给"),
        ("粮食产能", 2.2, "粮食综合产能建设"),
        ("以工代赈", 2.0, "农村公共工程投入"),
        ("数字乡村", 2.0, "乡村数字基建供给"),
    ],
    "需求型": [
        ("最低收购价", 3.5, "农产品价格托底支持"),
        ("生产者补贴", 3.2, "直接补贴与收益保障"),
        ("稻谷补贴", 3.2, "直接补贴与收益保障"),
        ("购置与应用补贴", 2.8, "农机购置需求补贴"),
        ("农业保险", 3.0, "政策性农业保险保障"),
        ("完全成本保险", 3.2, "农业收益风险保障"),
        ("种植收入保险", 3.2, "农业收益风险保障"),
        ("保险加期货", 3.0, "金融衍生品价格风险对冲"),
        ("农村电商", 2.8, "农产品网络市场开拓"),
        ("数商兴农", 2.8, "数字商贸产销对接"),
        ("直播带货", 2.8, "新业态消费拉动"),
        ("产销对接", 3.0, "农产品产销渠道畅通"),
        ("区域公用品牌", 2.8, "农产品品牌需求拉动"),
        ("地理标志农产品", 2.6, "优质农产品品牌建设"),
        ("消费帮扶", 3.0, "定向消费需求帮扶"),
        ("消费需求", 3.0, "乡村消费市场拓展"),
        ("冷链物流", 2.3, "农产品流通体系拉动"),
        ("农村物流", 2.2, "农产品流通渠道建设"),
        ("乡村旅游", 2.5, "乡村文旅消费拉动"),
        ("休闲农业", 2.5, "乡村休闲消费拓展"),
        ("农民增收", 2.0, "收入预期与消费培育"),
        ("收益预期", 2.5, "市场收益预期稳定"),
        ("保供稳价", 2.6, "市场供需与价格调控"),
        ("出村进城", 2.6, "农产品上行市场开拓"),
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
        ("产权交易", 2.8, "农村要素市场制度建设"),
        ("普惠金融", 3.0, "涉农金融政策环境引导"),
        ("乡村振兴金融", 3.0, "涉农金融政策环境引导"),
        ("利益补偿机制", 3.0, "主产区制度性利益协调"),
        ("生态保护补偿", 3.0, "生态制度补偿机制"),
        ("面源污染", 2.8, "生态环境治理规制"),
        ("化肥农药减量", 2.6, "绿色生产标准约束"),
        ("碳达峰", 3.0, "双碳战略与低碳规制"),
        ("碳中和", 3.0, "双碳战略与低碳规制"),
        ("农业碳汇", 2.8, "低碳核算与生态制度"),
        ("十年禁渔", 3.0, "生态保护法规管制"),
        ("人居环境", 2.4, "乡村治理与环境改善"),
        ("数字治理", 2.6, "乡村治理数字化规范"),
        ("动态监测", 2.5, "防返贫监测治理机制"),
        ("利益联结", 2.6, "联农带农制度安排"),
        ("新型农业经营主体", 2.0, "经营体系制度培育"),
        ("适度规模经营", 2.2, "农业经营制度引导"),
        ("区块链溯源", 2.4, "农产品质量监管环境"),
        ("认证体系", 2.5, "质量标准与认证制度"),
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
    """优先使用界面输入密钥，为空时回退读取 .env / 系统环境变量。"""
    if user_input_key and not _is_placeholder_key(user_input_key):
        return user_input_key.strip()
    load_dotenv(override=False)
    cfg = ENGINE_CONFIGS.get(engine)
    if not cfg or not cfg.get("env_key"):
        return ""
    env_val = os.getenv(cfg["env_key"] or "", "")
    return "" if _is_placeholder_key(env_val) else env_val.strip()


def prepare_clause_records(
    docs: List[Dict[str, Any]],
    max_clauses_per_doc: int = 12,
) -> List[Dict[str, Any]]:
    """从已解析文档列表提取待编码条款记录（含年份与来源文件名）。"""
    records: List[Dict[str, Any]] = []
    cid = 1
    for doc in docs:
        clauses = doc.get("clauses", [])[:max_clauses_per_doc]
        for clause in clauses:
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
        # 兜底启发式判定
        if any(w in clause for w in ("补贴", "收购", "市场", "品牌", "销售", "消费", "保险")):
            return "需求型", "市场激励与收益保障", 0.65, "条款侧重市场补贴、价格或流通需求端引导，归入需求型政策工具。"
        if any(w in clause for w in ("制度", "改革", "严格", "规范", "监督", "考核", "金融", "生态")):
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
        "环境型": f"条款聚焦“{'、'.join(top_keywords)}”，通过制度改革、红线管制或金融生态引导营造发展环境。",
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
        f"其中，供给型工具密集投向高标准农田、种业振兴、智慧农业与农业社会化服务等生产能力短板；"
        f"环境型工具通过耕地保护党政同责、土地延包与绿色低碳规制夯实制度底座；"
        f"相对而言，**{weakest}政策工具**占比偏低。从农业经济管理视角看，后续政策优化宜在保持要素供给与制度约束定力的基础上，"
        f"进一步强化价格保险、产销对接与农产品品牌培育等市场化拉动工具，提升政策组合的结构均衡性与小农户增收实效。"
    )


def offline_code_clauses(clause_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """无需 API Key 的离线规则兜底编码模式。"""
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
    return {
        "df": df,
        "academic_summary": _build_offline_academic_summary(df),
        "engine_used": "离线规则兜底 (offline-rule-v1)",
        "fallback_used": False,
        "warning": None,
    }


def _extract_json_payload(raw_content: str) -> Dict[str, Any]:
    """从大模型返回文本中容错提取合法 JSON 对象。"""
    cleaned = (raw_content or "").strip()
    # 剥离 ```json ... ``` 围栏
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # 兜底截取最外层大括号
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


def code_policy_clauses(
    clause_records: List[Dict[str, Any]],
    engine: str = "离线规则兜底",
    model_name: Optional[str] = None,
    api_key: str = "",
    batch_size: int = 12,
) -> Dict[str, Any]:
    """统一执行政策工具编码：支持 DeepSeek / Gemini（OpenAI 兼容协议）与离线兜底容错。"""
    if not clause_records:
        return {
            "df": pd.DataFrame(
                columns=["条款编号", "年份", "来源文件", "政策条款", "工具大类", "子工具", "置信度", "编码依据"]
            ),
            "academic_summary": "暂无可编码的政策条款，请先加载政策文本。",
            "engine_used": engine,
            "fallback_used": False,
            "warning": "未检测到有效政策条款。",
        }

    if engine == "离线规则兜底" or engine not in ENGINE_CONFIGS:
        return offline_code_clauses(clause_records)

    cfg = ENGINE_CONFIGS[engine]
    resolved_key = resolve_api_key(engine, api_key)
    chosen_model = (model_name or cfg["default_model"] or "").strip()

    if not resolved_key:
        offline_res = offline_code_clauses(clause_records)
        offline_res["fallback_used"] = True
        offline_res["warning"] = (
            f"未检测到 {engine} 的有效 API Key（既未在侧边栏填写，也未在 .env 中配置 {cfg['env_key']}），"
            "已自动降级为【离线规则兜底模式】完成编码演示。"
        )
        return offline_res

    client = OpenAI(
        api_key=resolved_key,
        base_url=cfg["base_url"],
        timeout=60.0,
    )

    all_rows: List[Dict[str, Any]] = []
    summaries: List[str] = []
    warnings: List[str] = []
    fallback_used = False

    for start_idx in range(0, len(clause_records), batch_size):
        batch = clause_records[start_idx : start_idx + batch_size]
        prompt_lines = [
            f"请对以下 {len(batch)} 条涉农政策条款按 Rothwell & Zegveld 三分法编码并输出严格 JSON："
        ]
        for rec in batch:
            yr_str = f"{rec['year']}年" if rec["year"] is not None else "未知年份"
            prompt_lines.append(f"[{rec['clause_id']}] ({yr_str}·{rec['source_file']}) {rec['clause']}")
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
            fallback_used = True
            err_msg = f"{type(exc).__name__}: {str(exc)[:180]}"
            warnings.append(
                f"第 {start_idx // batch_size + 1} 批调用 {engine} ({chosen_model}) 失败（{err_msg}），"
                "该批次已自动回退为离线规则兜底编码。"
            )
            batch_offline = offline_code_clauses(batch)["df"]
            all_rows.extend(batch_offline.to_dict(orient="records"))

    final_df = pd.DataFrame(all_rows)
    if summaries:
        academic_summary = "\n\n".join(summaries)
    else:
        academic_summary = _build_offline_academic_summary(final_df)

    engine_label = f"{engine} ({chosen_model})"
    if fallback_used:
        engine_label += " [含离线兜底]"

    return {
        "df": final_df,
        "academic_summary": academic_summary,
        "engine_used": engine_label,
        "fallback_used": fallback_used,
        "warning": "；".join(warnings) if warnings else None,
    }
