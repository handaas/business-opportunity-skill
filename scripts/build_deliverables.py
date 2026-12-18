#!/usr/bin/env python3
"""V3 Step 2 — Compile data.json (+ optional ai_insights.json) into mode-specific final V3 deliverables.

Mode-specific final deliverable matrix (`DELIVERABLE_MATRIX`) for `business-opportunity-skill`:
  - `batch_leads`               : Word (.docx) + data.json ONLY (ZERO .html, .xlsx, .md, .pdf, .pptx)
                                  Chart HTML/SVG is rendered strictly in memory solely to rasterize
                                  2x Retina PNG figures into the Word deliverable (`docx_images >= 2`).
  - `enterprise` / `default`    : HTML看板 (.html) + Word (.docx) + Excel (.xlsx) + data.json
                                  (ZERO .md, .pdf, .pptx)

Stale retired files in `output_dir` are purged on compile. CLI `--pdf` is accepted as a harmless
compatibility no-op. Automatically executes `verify_gate.py` at completion.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import pathlib
import re
import runpy
import sys
from typing import Any, Dict, List, Mapping, Optional

from common import json_dumps, print_json
from v2_visual_kit import (
    enhance_flagship_html,
    sanitize_scope_copy,
)
from verify_gate import verify_directory


repair_fusion_caliber = runpy.run_path(str(pathlib.Path(__file__).with_name("fusion_evidence.py")))["repair_fusion_caliber"]

DELIVERABLE_MATRIX: Dict[str, Dict[str, bool]] = {
    "batch_leads": {"emit_html": False, "emit_docx": True, "emit_xlsx": False, "emit_md": False, "emit_pdf": False},
    "enterprise": {"emit_html": True, "emit_docx": True, "emit_xlsx": True, "emit_md": False, "emit_pdf": False},
    "single": {"emit_html": True, "emit_docx": True, "emit_xlsx": True, "emit_md": False, "emit_pdf": False},
    "default": {"emit_html": True, "emit_docx": True, "emit_xlsx": True, "emit_md": False, "emit_pdf": False},
}

_ALL_DELIV_EXTS = ("*.html", "*.htm", "*.xlsx", "*.docx", "*.md", "*.pdf", "*.pptx")


def resolve_scenario_mode(payload: Mapping[str, Any]) -> str:
    ds = payload.get("data_source") or {}
    core = payload.get("core_analysis") or {}
    raw = str(ds.get("scenario_mode") or core.get("scenario_mode") or ds.get("mode") or "").strip().lower()
    if raw in ("batch_leads", "batch"):
        return "batch_leads"
    if isinstance(core.get("batch_leads"), Mapping) and core["batch_leads"].get("ranked_accounts"):
        return "batch_leads"
    if raw in ("enterprise", "single", "default"):
        return "enterprise"
    return "enterprise"


def get_deliverable_spec(mode: str) -> Dict[str, bool]:
    key = str(mode or "enterprise").strip().lower()
    return dict(DELIVERABLE_MATRIX.get(key, DELIVERABLE_MATRIX["enterprise"]))


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", str(name or "").strip()).strip("_")
    return (cleaned or "企业分析")[:40]


def _purge_stale_outputs(out_dir: pathlib.Path, keep_paths: set[pathlib.Path]) -> None:
    resolved_keep = {p.resolve() for p in keep_paths}
    for legacy_name in ("report.html", "report.md"):
        leg = out_dir / legacy_name
        if leg.is_file():
            leg.unlink()
    for pat in _ALL_DELIV_EXTS:
        for fp in out_dir.glob(pat):
            if fp.is_file() and fp.resolve() not in resolved_keep:
                fp.unlink()


def _merge_ai_insights(payload: Dict[str, Any], insights: Mapping[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(payload)
    if isinstance(insights, Mapping) and isinstance(insights.get("data_insights"), list) and insights.get("data_insights"):
        out["data_insights"] = list(insights["data_insights"])
        out["data_insights_source"] = "ai_override"
    ds = out.setdefault("data_source", {})
    exec_hl = insights.get("executive_highlights")
    if isinstance(exec_hl, list) and exec_hl:
        out["executive_highlights"] = [dict(c) for c in exec_hl if isinstance(c, Mapping) and c.get("body")][:4]
    if isinstance(insights.get("executive_summary"), list) and insights["executive_summary"]:
        out["executive_summary"] = [str(x) for x in insights["executive_summary"] if str(x).strip()]
    if isinstance(insights.get("insights"), list) and insights["insights"]:
        out["insights"] = [dict(x) for x in insights["insights"] if isinstance(x, Mapping)]
    if insights.get("summary"):
        out["summary"] = str(insights["summary"])
    ds["ai_insights_applied"] = True
    ds["ai_insights_at"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    return out


_REPORT_COPY_FIELDS = {
    "abstract", "banner", "caliber", "data_insights", "executive_highlights",
    "executive_summary", "insights", "metrics", "risk_dual_track", "sections",
    "summary", "synthesized_conclusions", "title", "verdict",
}
_REPORT_COPY_MODELS = ('batch_leads', 'bizopp_crm', 'bizopp_forensics', 'batch_priority_matrix', 'batch_signal_comparison', 'batch_risk_credit_gate', 'batch_planned_catalog')
_PREVIOUS_REPORT_WORDING = {
    "建议按共振强度优先安排大客户销售切入，注意区分买方采购与供方中标角色": "联系客户前先核实其在项目中是采购方还是中标方，再确认采购计划",
    "时间轴归集 ": "按日期整理了 ",
    "个关键窗口事件": "项业务活动",
    "拟建项目与买方招标已与供应方历史中标严格分离，直接锁定真实采购侧预算节点": "的拟建项目、采购招标和历史中标记录分别列示",
    "母体直接检出拟建项目": "目标企业有拟建项目记录",
    "母体的拟建项目": "目标企业的拟建项目",
    "失信/限高/在列经营异常等一票否决项统计": "核对失信、限制高消费和仍在经营异常名录内的记录",
    "信用双轨核查显示：全部 ": "公开信用记录核查了 ",
    " 家均无当前失信/限高/经营异常红线": " 家客户，已查记录未见当前失信、限制高消费或经营异常",
    "全部无失信/限高红线": "已查记录未见当前失信或限制高消费",
    "无失信/限高红线": "已查记录未见当前失信或限制高消费",
    "近12月无新增执行及红线风险": "已查记录未见近12个月新增执行或当前重大信用风险",
    "历史执行均已过窗口不扣分": "较早执行记录单列，未计入本次扣分",
    "历史陈案不扣分": "较早记录不计入本次扣分",
    "历史记录不扣分": "较早记录不计入本次扣分",
    "可快速推进商务签约": "可安排业务沟通，签约前复核信用状态及授信条件",
    "对信用通畅主体加快商务推进节奏": "对已查记录未见近期执行的企业可安排业务沟通，签约前仍需复核信用及授信条件",
    "（信用最优）": "",
    "同步引入「当前存续/近12月新增 vs 12个月前历史已结」信用双轨闸门，严防盲目跟进伪商机，同时避免历史陈案误杀优质客户": "分列当前存续及近12个月新增的风险与此前历史记录，供签约前核查",
    "同步引入「当前存续/近12月新增 vs 12个月前历史已结」信用风险核查及评分调整，严防盲目跟进伪商机，同时避免历史陈案误杀优质客户": "分列当前存续及近12个月新增的风险与此前历史记录，供签约前核查",
    "基于公开多域线索与当前/历史风险双轨核查整理，不虚构成单概率或未披露预算": "汇总公开的采购、经营和信用记录",
    "招聘、云资产、融资与榜单用于交叉识别业务活跃窗口与切入点，不凭空推算采购预算或赢单率": "招聘、云资产、融资和榜单可辅助判断企业活动情况；预算与采购时间需向企业核实",
    "四维增长信号量化评分均源自公开记录并透明披露子项权重，叠加当前/近12月与历史风险双轨信用闸门防止伪商机误判。": "评分以公开记录为依据。四项经营指标分别计分，再按当前存续和近12个月风险调整；历史记录单列。",
    "开展七域商机事实整理，严格分离买方拟建/招标与供方历史中标，并同步完成当前存续/近12月与历史风险双轨信用核查": "整理七类公开商机线索，分列采购方的拟建与招标、供应方的历史中标，以及信用风险",
    "严格引入「当前存续/近12月新增 vs 12个月前历史已结」信用风险核查及评分调整": "按当前存续及近12个月新增的重大风险调整信用评分",
    "由离线图表引擎高清渲染，覆盖商机结构、活跃趋势及当前/历史信用双轨对比。": "图表汇总项目、采购和信用记录，并按时间比较。",
    "多域信号共振 · 拟建与采招分列 · 当前vs历史风险双轨防伪信用核查": "项目拟建、招标采购与信用风险",
    "全部跟进动作均基于实采拟建、招采、扩招、上云与双轨信用信号自动生成。": "跟进建议参考拟建项目、采购、招聘、云服务及信用记录。",
    "综合四维增长信号与信用双轨修正得分，明确资源投入梯度与定制切入剧本。": "按四类经营指标计分，再根据公开信用记录调整得分和跟进安排。",
    "将实采业务信号与防伪信用边界映射为可落地的拜访切入视角与合规防线。": "列出已查到的项目和采购线索，以及接洽或签约前需要核查的信用事项。",
    "红线即阻断降级、近12月执行做审慎扣分核查、历史陈案0扣分不误杀": "当前重大信用风险会降低跟进优先级，近12个月新增执行记录参与扣分，较早记录仅供参考",
    "防伪商机信用双轨对标（近12月风险项 vs 12月前历史记录）": "近12个月风险与此前信用记录对比",
    "防伪商机信用双轨核查（当前存续/近12月 vs 历史已结）": "信用核查（当前存续及近12个月风险、历史记录）",
    "防伪信用风险时效分层（近12月新增 vs 12个月前历史）": "近12个月新增风险与此前信用记录",
    "三段式推进大客户前置卡位，避免等到公开挂网再被动陪标。": "先核实项目是否已立项，再联系采购和技术负责人，询问供应商资格和预计招标时间。",
    "确保销售资源精准投向高确定性、低回款风险的真实商机": "作为安排客户跟进和签约前核查的参考",
    "多客户 B2B 商机优先级排序与防伪信用销售剧本": "多客户商机排序与信用核查报告",
    "多客户商机优先级矩阵（P0 / P1 / P2）": "各企业评分与跟进安排",
    "多客户 B2B 商机优先级排序与防伪信用剧本": "多客户商机排序与信用核查报告",
    "买方备案/拟建前置项目线索（优先切入窗口）": "采购方已备案或拟建的项目",
    "叠加重点子公司技改拟建形成明确前置切入抓手": "并列示重点子公司的拟建技改项目",
    "多客户商机优先级矩阵（P0/P1/P2）": "各企业评分与跟进安排",
    "当前/近12月风险双轨闸门综合量化排序": "当前存续及近12个月信用风险调整后排序",
    "按信用双轨闸门差异化设置授信前核查动作": "根据各客户的信用风险安排授信前核查",
    "单企业七域商机深挖与防伪信用双轨核查": "企业商机线索与信用风险",
    "高转化、低回款风险的真实商业切入窗口": "值得进一步核实的采购需求与信用风险",
    "B2B 商机洞察与防伪信用研判报告": "商机分析与信用核查报告",
    "信用清洁（当前与历史双轨无异常）": "当前和历史公开记录中均未发现信用异常",
    "优先集中售前与大客户销售资源攻坚": "建议优先联系",
    "多信号共振矩阵与活跃窗口时间线": "商机线索与时间分布",
    "多域共振（4/4 信号域命中）": "四类经营活动均有公开记录",
    "跨主体高优拟建项目前置卡位清单": "各企业优先核查的拟建项目",
    "多域商机事实与信用双轨核查整理": "商机线索与信用风险分析",
    "多客户 CRM 销售行动剧本": "各企业跟进计划",
    "暂无公开共振信号（0/4）": "四类经营活动均未查到公开记录",
    "近12月/历史风险双轨数据": "近期信用风险及历史记录",
    "高优先级前置技术切入窗口": "可在招标前核实技术要求",
    "防伪商机信用双轨闸门分化": "各客户信用风险与评分调整",
    "红线阻断（伪商机预警）": "存在重大信用风险，建议暂缓",
    "防伪商机信用双轨闸门": "信用风险核查及评分调整",
    "防伪商机信用双轨核查": "信用风险核查",
    "防伪商机信用双轨核验": "信用风险核验",
    "云域名 / 红线阻断": "云域名与重大信用风险",
    "条拟建项目为前置抓手": "条拟建项目的立项和采购进度",
    "P2 常规/风控前置": "常规跟进或暂缓",
    "P2 暂缓/风控前置": "暂缓，先核查信用风险",
    "活跃子公司前置切入": "子公司近期项目跟进",
    "拟建项目为前置抓手": "优先核实拟建项目的立项进度",
    "当前与历史双轨清洁": "当前和历史公开记录中均未发现信用异常",
    "报告基于公开记录对": "本报告对",
    "防伪信用双轨闸门": "信用风险核查及评分调整",
    "防伪商机信用核验": "信用风险核验",
    "防伪信用双轨核验": "信用风险核验",
    "防伪信用双轨核查": "信用风险核查",
    "防伪信用双轨结论": "信用核查结论",
    "防伪信用双轨评估": "信用风险评估",
    "防伪信用双轨台账": "信用风险台账",
    "防伪信用红线阻断": "因重大信用风险暂缓的客户",
    "多域扩张信号共振": "多类经营活动线索",
    "定制商务切入剧本": "客户跟进建议",
    "母体拟建前置切入": "母公司拟建项目",
    "防伪商机信用复核": "信用风险复核",
    "防伪信用双轨研判": "信用核查结论",
    "信用司法双轨风险": "司法与信用风险",
    "多信号共振矩阵": "商机线索对照",
    "P0 优先攻坚": "优先跟进",
    "P1 重点跟进": "重点跟进",
    "P2 常规培育": "常规跟进",
    "信用双轨闸门": "信用风险核查及评分调整",
    "信用双轨修正": "信用评分调整",
    "多域信号共振": "多类经营活动线索",
    "核心切入剧本": "重点跟进建议",
    "拟建前置卡位": "拟建项目招标准备",
    "信用双轨剧本": "信用核查及跟进建议",
    "首选攻坚榜首": "综合得分最高的客户",
    "首推切入：以": "可先核查",
    "红线阻断项": "重大信用风险事项",
    "切入剧本": "跟进建议",
    "跟进轨道": "跟进事项",
    "资本势能": "融资与公开榜单",
    "首推攻坚": "建议优先跟进",
    "优先攻坚": "优先跟进",
}


def _refresh_report_copy(text: str) -> str:
    for before, after in _PREVIOUS_REPORT_WORDING.items():
        text = text.replace(before, after)
    if any(code in text for code in ("P0 ", "P1 ", "P2 ")):
        labels = {"P0": "优先跟进", "P1": "重点跟进", "P2": "常规跟进或暂缓"}
        text = re.sub(r"\b(P[012]) (?=\d+ 家)", lambda match: labels[match[1]] + " ", text)
    return text


def _scrub_user_copy(obj: Any, *, key: str = "", report_copy: bool = False) -> Any:
    if key in (
        "mcp_server", "mcp_servers", "server", "server_name", "server_dir",
        "tool", "tools", "analysis_mode", "keywordType", "schema_version",
        "report_type", "domain", "kind", "path", "url", "scenario_mode",
        "priority", "priority_tier", "severity",
    ):
        return obj
    if key == "products" and isinstance(obj, list):
        return [_scrub_user_copy(x, report_copy=report_copy) for x in obj]
    if isinstance(obj, str):
        text = _refresh_report_copy(obj) if report_copy or key == "关键记录" else obj
        return sanitize_scope_copy(text)
    if isinstance(obj, list):
        return [_scrub_user_copy(x, report_copy=report_copy) for x in obj]
    if isinstance(obj, dict):
        return {
            k: _scrub_user_copy(
                v,
                key=str(k),
                report_copy=(
                    (not key and k in _REPORT_COPY_FIELDS)
                    or (key == "core_analysis" and k in _REPORT_COPY_MODELS + ("sections",))
                    or report_copy
                ),
            )
            for k, v in obj.items()
        }
    return obj


def _clean_v2_bundle(payload: Mapping[str, Any]) -> Dict[str, Any]:
    out = _scrub_user_copy(copy.deepcopy(dict(payload)))
    out["schema_version"] = "v3"
    ds = out.setdefault("data_source", {})
    ds.pop("semantic_review", None)
    for k in ("abstract", "summary"):
        if out.get(k):
            out[k] = sanitize_scope_copy(out[k])
    if isinstance(out.get("executive_summary"), list):
        out["executive_summary"] = [sanitize_scope_copy(x) for x in out["executive_summary"]]
    if isinstance(out.get("caliber"), dict) and out["caliber"].get("limit"):
        out["caliber"]["limit"] = sanitize_scope_copy(out["caliber"]["limit"])
    return out


def compile_deliverables(
    payload: Mapping[str, Any],
    output_dir: pathlib.Path,
    *,
    ai_insights: Optional[Mapping[str, Any]] = None,
    emit_pdf: bool = False,
) -> Dict[str, Any]:
    _ = emit_pdf  # V3 compatibility no-op: standalone .pdf is retired
    _ndg_dir = str(pathlib.Path(__file__).resolve().parent)
    if _ndg_dir not in sys.path:
        sys.path.insert(0, _ndg_dir)
    from no_data_guard import abort_if_no_data as _abort_if_no_data
    _abort_if_no_data(payload, domain_slug="business-opportunity-skill", domain_label="B2B商机信号洞察")

    out_dir = pathlib.Path(output_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    _purge_stale_outputs(out_dir, set())

    bundle = _clean_v2_bundle(payload)
    repair_fusion_caliber(bundle)
    if isinstance(ai_insights, Mapping) and ai_insights:
        bundle = _merge_ai_insights(bundle, _scrub_user_copy(ai_insights))

    from report_evidence import enrich_report
    enrich_report(bundle, "business-opportunity")

    if bundle.get("data_insights_source") != "ai_override":
        from data_insights_engine import build_data_insights as _build_di
        bundle["data_insights"] = _build_di(bundle)

    scen_mode = resolve_scenario_mode(bundle)
    spec = get_deliverable_spec(scen_mode)
    bundle.setdefault("data_source", {})["scenario_mode"] = scen_mode
    bundle.setdefault("core_analysis", {})["scenario_mode"] = scen_mode

    import compose_fusion_report as _domain_entry
    raw_delivs = list(_domain_entry.generate_deliverables(bundle, out_dir) or [])

    deliverables: List[Dict[str, str]] = []
    keep_paths: set[pathlib.Path] = set()
    for item in raw_delivs:
        p = pathlib.Path(str(item.get("path") or ""))
        sfx = p.suffix.lower()
        if sfx == ".html":
            if not spec["emit_html"]:
                continue
            if p.is_file():
                raw_html = p.read_text(encoding="utf-8")
                p.write_text(enhance_flagship_html(raw_html, bundle), encoding="utf-8")
                deliverables.append(dict(item))
                keep_paths.add(p)
        elif sfx == ".docx":
            if spec["emit_docx"] and p.is_file():
                deliverables.append(dict(item))
                keep_paths.add(p)
        elif sfx == ".xlsx":
            if spec["emit_xlsx"] and p.is_file():
                deliverables.append(dict(item))
                keep_paths.add(p)

    # Final purge guarantee: strictly enforce mode matrix on disk (ZERO .html/.xlsx on batch_leads; ZERO .md/.pdf always)
    _purge_stale_outputs(out_dir, keep_paths)

    data_path = out_dir / "data.json"
    deliverables.append({"kind": "data_json", "title": "结构化分析数据包", "path": str(data_path)})
    bundle["deliverables"] = deliverables
    data_path.write_text(json_dumps(bundle, pretty=True), encoding="utf-8")

    from report_layout_flow import apply_institutional_docx_flow as _apply_docx_flow
    for _dx_p in out_dir.glob("*.docx"):
        if _dx_p.is_file() and not _dx_p.name.startswith("~$"):
            _apply_docx_flow(_dx_p, bundle)

    from workbook_metric_sheet import add_workbook_metrics
    add_workbook_metrics(deliverables, bundle, sanitize_scope_copy=sanitize_scope_copy)

    from html_report_style import apply_html_style
    apply_html_style(deliverables, bundle)

    from workbook_style import style_deliverables
    style_deliverables(deliverables, bundle)

    gate = verify_directory(out_dir)
    return {
        "ok": gate["ok"],
        "scenario_mode": scen_mode,
        "output_dir": str(out_dir),
        "ai_insights_applied": bool((bundle.get("data_source") or {}).get("ai_insights_applied")),
        "deliverables": deliverables,
        "verify_gate": gate,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="V3 Step 2: Compile data.json (+ optional ai_insights.json) into mode-specific V3 deliverables."
    )
    parser.add_argument("--input", required=True, help="Input data.json path")
    parser.add_argument("--insights", help="Optional ai_insights.json from host AI agent")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    parser.add_argument("--pdf", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    payload = json.loads(pathlib.Path(args.input).expanduser().resolve().read_text(encoding="utf-8"))
    ai_ins = json.loads(pathlib.Path(args.insights).expanduser().resolve().read_text(encoding="utf-8")) if args.insights else None
    res = compile_deliverables(payload, pathlib.Path(args.output_dir), ai_insights=ai_ins, emit_pdf=args.pdf)
    print_json(res)
    if not res["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
