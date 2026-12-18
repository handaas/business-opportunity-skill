#!/usr/bin/env python3
"""Generate Multi-Sheet B2B Business-Opportunity, Dual-Track Credit Guard & CRM Workbook (.xlsx)."""
from __future__ import annotations

import math
import pathlib
import unicodedata
from typing import Any, List, Mapping, Sequence

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from bizopp_model import build_bizopp_model, priority_label
from cross_analysis import format_source_ratio
from v2_visual_kit import sanitize_scope_copy


_NAVY_FILL = PatternFill("solid", fgColor="FF0B3768")
_WHITE_FILL = PatternFill("solid", fgColor="FFFFFFFF")
_ZEBRA_FILL = PatternFill("solid", fgColor="FFF8FBFF")
_AMBER_FILL = PatternFill("solid", fgColor="FFFEF3C7")

_HEADER_FONT = Font(name="PingFang SC", size=10, bold=True, color="FFFFFFFF")
_TITLE_FONT = Font(name="PingFang SC", size=13, bold=True, color="FF0B3768")
_SEC_FONT = Font(name="PingFang SC", size=11, bold=True, color="FF0B3768")
_BODY_FONT = Font(name="PingFang SC", size=10, color="FF1E293B")
_BOLD_FONT = Font(name="PingFang SC", size=10, bold=True, color="FF0F172A")
_MUTED_FONT = Font(name="PingFang SC", size=9, color="FF64748B")

_THIN = Side(style="thin", color="FFCBD5E1")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _clean(val: Any) -> Any:
    if isinstance(val, str):
        return sanitize_scope_copy(val)
    return val


def _vw(text: str) -> float:
    return sum(2.05 if unicodedata.east_asian_width(ch) in ("W", "F") else 1.0 for ch in text)


def _lines(text: str, width: float) -> int:
    if not text:
        return 1
    usable = max(8.0, width - 2.5)
    return max(1, sum(max(1, math.ceil((_vw(ln) * 1.08) / usable)) for ln in str(text).split("\n")))


def _banner(ws, max_col: int, title: str, subtitle: str) -> int:
    ws.views.sheetView[0].showGridLines = True
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, _clean(title))
    c1.font = _TITLE_FONT
    c1.alignment = Alignment(vertical="center")
    c2 = ws.cell(2, 1, _clean(subtitle))
    c2.font = _MUTED_FONT
    c2.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 24
    return 4


def _table(
    ws,
    start_row: int,
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    widths: Sequence[float],
    *,
    wrap_cols: set[int] | None = None,
    center_cols: set[int] | None = None,
) -> int:
    wrap_cols = wrap_cols or set()
    center_cols = center_cols or set()
    ws.row_dimensions[start_row].height = 26
    for idx, (h, w) in enumerate(zip(headers, widths), start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w
        c = ws.cell(start_row, idx, _clean(h))
        c.fill = _NAVY_FILL
        c.font = _HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = _BORDER
    if not rows:
        ws.merge_cells(start_row=start_row + 1, start_column=1, end_row=start_row + 1, end_column=len(headers))
        c = ws.cell(start_row + 1, 1, "当前维度未返回公开记录。")
        c.fill = _ZEBRA_FILL
        c.font = _MUTED_FONT
        for idx in range(1, len(headers) + 1):
            ws.cell(start_row + 1, idx).border = _BORDER
        ws.row_dimensions[start_row + 1].height = 24
        return start_row + 3
    cur = start_row + 1
    for r_i, row in enumerate(rows):
        zebra = r_i % 2 == 1
        max_ln = 1
        for c_i, val in enumerate(row, start=1):
            val_clean = _clean(val) if val not in (None, "") else "-"
            cell = ws.cell(cur, c_i, val_clean)
            cell.fill = _ZEBRA_FILL if zebra else _WHITE_FILL
            cell.font = _BOLD_FONT if c_i == 1 else _BODY_FONT
            horiz = "center" if c_i in center_cols else ("right" if isinstance(val_clean, (int, float)) else "left")
            cell.alignment = Alignment(horizontal=horiz, vertical="top" if c_i in wrap_cols else "center", wrap_text=(c_i in wrap_cols))
            cell.border = _BORDER
            if c_i in wrap_cols:
                max_ln = max(max_ln, _lines(str(cell.value), widths[c_i - 1]))
        ws.row_dimensions[cur].height = max(22, min(115, max_ln * 15 + 8))
        cur += 1
    return cur + 1


_FOLLOW_UP_STATUS = {
    "待研判": "待核实",
    "已建档核验": "已建档并核实",
    "商务触达中": "联系中",
    "暂缓跟进": "暂缓跟进",
    "无效线索": "无效线索",
}


_CREDIT_RESULTS = {
    "高风险关注（存在当前存续或近12月实质红线风险）": "发现当前存续或近12个月新增的高风险记录，签约前须核实。",
    "中度关注（存在近12月一般涉诉/公告动态，需核验进展）": "近12个月有一般诉讼或法院公告，需核对进展。",
    "当前清洁 · 仅存历史记录（近12月无新增实质风险，历史风险已过窗口或已移出）": "仅发现较早或已移出的历史记录，近12个月未发现新增重大事项。",
    "低风险清洁（当前及历史公开维度均未见异常或涉诉记录）": "在本次查阅的当前及历史公开记录中未发现相关异常或诉讼。",
}

_FOLLOW_UP_COPY = {
    "工商基础信息中的企业名称和统一社会信用代码已返回": "已查到工商登记名称及统一社会信用代码。",
    "人才扩招与业务条线场景触达": "招聘部门与岗位",
    "信用风险核验（优先核查近12月执行/高危项）": "近12个月的执行和其他高风险记录",
    "拟建项目不等同已发标，须人工确认立项落地周期": "以采购方正式公告确认是否发标，并核实项目时间。",
    "招投标 / 拟建采购信号": "招投标与拟建项目",
    "人才招聘扩张信号": "招聘活动",
    "云资产与数字触点信号": "云服务与域名",
    "资本运作与市场舆情信号": "融资与公开报道",
    "买方拟建+招标双命中": "有拟建和招标记录",
    "买方拟建+招标命中（样例）": "有拟建和招标记录（样例）",
    "已命中（含负面提示）": "有公开记录（包括负面报道）",
    "已命中（样例）": "有公开记录（样例）",
    "已命中": "有公开记录",
    "对接招标/采购部门复盘同类标段中标规格与续采周期，争取进入下一轮邀标短名单": "向采购部门核实以往中标项目的规格、续购时间和参与投标的条件。",
    "未命中": "未查到公开记录",
    "扩招业务线精准触达": "联系招聘相关部门",
    "云与数字基建切入": "核对云服务和基础设施需求",
    "核查该子公司作为独立采购/交付实体的年度框架招标周期与供应商入库门槛": "向子公司确认年度框架招标时间和供应商资格要求。",
    "面向 CIO/信息安全与基础架构团队切入多云治理、安全合规、可观测性或算力成本优化议题": "与信息技术部门核对多云管理、安全、监控及算力成本方面的需求。",
    "评估作为其行业大项目上游核心零部件/软件子系统配套商或生态联合投标伙伴的合作空间": "核对项目的零部件或软件系统配套需求，了解联合投标条件。",

    "信用核验前置后推进切入": "先核对近期信用记录，再决定如何跟进。",
    "多信号活跃 · 需核验近12月执行/高危项": "有多类公开经营记录。建议先核对近12个月的执行及其他高风险事项。",
    "活跃子公司拟建切入": "跟进子公司拟建项目",
    "优先对接项目备案责任部门（基建/研发工程/信息中心），在正式招标前切入技术规格书与方案交流": "联系项目备案责任部门，核实技术规格、采购计划和沟通安排。",
    "围绕子公司技改/扩产拟建项目发起前置技术拜访，同步核实集团采购中心管理权限": "联系子公司项目负责人了解技改或扩产需求，核实集团采购中心的审批范围。",
    "先核验企业唯一法人全称及母子公司签署主体后再正式建档": "建档前核对企业登记名称及合同签约主体。",
    "买方招采品类精准对口切入": "跟进买方公开采购项目",
    "子公司技改与高新研发配套切入": "跟进子公司技改和研发项目",
    "绝不用扩张信号掩盖近期存续风险；同时不将已结历史陈案误判为当前违约": "按原公告核实信用记录状态，签约前复查存续或新增事项。",
    "反映组织与研发投入活跃度，用于定位切入业务条线，不等同直接采购立项": "可从招聘记录了解岗位及相关部门，采购立项另向业务部门确认。",
    "母体拟建与买方招标属采购侧线索；供方中标业绩严格分列，不混淆为买方采购预算": "企业发布的拟建和招标公告可用于查找采购项目。其作为供应方的中标记录另表列出。",
}

def _opportunity_note(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    value = _FOLLOW_UP_COPY.get(value, value)
    value = value.replace("商机研判台账生成时间", "报告编制时间")
    value = value.replace("经营趋势命中", "经营变化")
    value = value.replace("命中高新资质(", "高新技术企业资质（")
    if value.startswith("高新技术企业资质（"):
        value = value.replace(")", "）")
    if value.startswith("母体命中"):
        value = value.replace("母体命中", "母公司有", 1).replace("拟建项目", "拟建项目记录", 1)
    return value


def _follow_up_row(item: Mapping[str, Any]) -> List[Any]:
    stage = item.get("stage", "待研判")
    track = item.get("track")
    action = item.get("owner_action")
    return [
        item.get("id"), priority_label(item.get("priority", "P1")),
        _FOLLOW_UP_COPY.get(track, track), item.get("clue"), _FOLLOW_UP_COPY.get(action, action),
        _FOLLOW_UP_STATUS.get(stage, stage), "", "",
    ]


def _build_batch_workbook(payload: Mapping[str, Any], model: Mapping[str, Any], batch: Mapping[str, Any], out: pathlib.Path) -> pathlib.Path:
    wb = openpyxl.Workbook()
    ranked = list(batch.get("ranked_accounts") or [])
    planned_catalog = list(batch.get("planned_catalog") or [])
    scoring_rules = list(batch.get("scoring_rules") or [])
    crm = list(batch.get("combined_crm_actions") or model.get("crm_actions") or [])
    hygiene = (payload.get("data_source") or {}).get("data_hygiene") or {}

    # Sheet 1: Priority Matrix
    ws1 = wb.active
    ws1.title = "客户跟进顺序"
    r = _banner(ws1, 8, f"{model['subject_name']} · 客户跟进顺序与信用核查", _opportunity_note(model["banner_note"]))
    rows1 = [
        [
            f"{a.get('rank')}", a.get("enterprise"), priority_label(a.get("priority_tier")),
            a.get("final_score"), a.get("raw_score"), a.get("credit_adj"),
            a.get("credit_gate_status"), a.get("primary_hook"),
        ]
        for a in ranked
    ]
    _table(
        ws1, r,
        ["排序", "目标企业", "优先级", "最终得分", "原始增长分", "信用修正", "信用风险核查及评分调整状态", "客户跟进建议"],
        rows1, [9, 30, 16, 11, 12, 11, 26, 48],
        wrap_cols={2, 7, 8}, center_cols={1, 3, 4, 5, 6},
    )
    ws1.freeze_panes = "A5"

    # Sheet 2: 4-Signal Benchmark
    ws2 = wb.create_sheet("经营活动评分明细")
    r = _banner(ws2, 11, "经营活动评分明细", "评分依据见「评分口径与数据核查」。")
    rows2 = [
        [
            a.get("enterprise"),
            (a.get("sub_scores") or {}).get("bidding_planned", 0), a.get("planned_total", 0), a.get("buyer_bid_count", 0), a.get("bid_total", 0),
            (a.get("sub_scores") or {}).get("hiring_expansion", 0), a.get("current_jobs", 0), a.get("hiring_keywords", "-"),
            (a.get("sub_scores") or {}).get("cloud_digital", 0), a.get("effective_domains", 0),
            (a.get("sub_scores") or {}).get("capital_momentum", 0),
        ]
        for a in ranked
    ]
    _table(
        ws2, r,
        ["目标企业", "招采拟建分(35)", "母体拟建(条)", "买方招标样本", "总标讯数", "扩招分(25)", "在招岗位", "核心招聘方向", "云资产分(20)", "有效域名", "融资与公开榜单分(20)"],
        rows2, [28, 13, 12, 12, 11, 11, 11, 22, 12, 11, 13],
        wrap_cols={1, 8}, center_cols={2, 3, 4, 5, 6, 7, 9, 10, 11},
    )
    ws2.freeze_panes = "A5"

    # Sheet 3: Planned Projects Catalog
    ws3 = wb.create_sheet("各企业拟建项目")
    r = _banner(ws3, 5, "各企业优先核查的拟建项目", "清单根据公开的项目备案和拟建公告整理。")
    rows3 = [[p.get("enterprise"), priority_label(p.get("priority_tier")), p.get("title"), p.get("date"), p.get("region")] for p in planned_catalog]
    _table(ws3, r, ["所属企业", "客户优先级", "拟建项目名称", "立项/发布日期", "所在区域"], rows3, [28, 15, 48, 15, 18], wrap_cols={1, 3}, center_cols={2, 4})
    ws3.freeze_panes = "A5"

    # Sheet 4: Dual-Track Risk Credit Gate
    ws4 = wb.create_sheet("信用风险核查")
    r = _banner(ws4, 8, "信用记录（当前及近12个月、较早记录）", "现有失信、限高、经营异常及近12个月新增执行记录影响信用评分。较早记录供背景核查。")
    rows4 = [
        [
            a.get("enterprise"), a.get("severe_redline_count", 0), a.get("current_risk_count", 0),
            a.get("current_enforcement_count", 0), a.get("historical_risk_count", 0),
            a.get("historical_enforcement_count", 0), a.get("credit_adj", 0), a.get("credit_gate_action"),
        ]
        for a in ranked
    ]
    _table(
        ws4, r,
        ["目标企业", "失信、限高、经营异常", "近12月风险项", "近12月新增执行", "12月前历史项", "历史执行(0扣分)", "信用修正分", "风控与授信指引"],
        rows4, [28, 16, 13, 14, 13, 14, 12, 46],
        wrap_cols={1, 8}, center_cols={2, 3, 4, 5, 6, 7},
    )
    ws4.freeze_panes = "A5"

    # Sheet 5: Combined CRM Playbook
    ws5 = wb.create_sheet("各企业跟进计划")
    r = _banner(ws5, 8, "各企业跟进计划", "在「跟进状态」列登记进度。")
    crm_rows = [_follow_up_row(item) for item in crm]
    _table(
        ws5, r,
        ["编号", "层级", "跟进事项", "公开事实线索", "定制跟进动作", "跟进状态", "负责销售", "阶段反馈"],
        crm_rows, [11, 9, 24, 34, 44, 15, 14, 24],
        wrap_cols={3, 4, 5, 8}, center_cols={1, 2, 6},
    )
    if crm_rows:
        dv = DataValidation(type="list", formula1='"' + ",".join(_FOLLOW_UP_STATUS.values()) + '"', allow_blank=True)
        ws5.add_data_validation(dv)
        dv.add(f"F5:F{4 + len(crm_rows)}")
    ws5.freeze_panes = "A5"

    # Sheet 6: Methodology & Hygiene
    ws6 = wb.create_sheet("评分口径与数据核查")
    r = _banner(ws6, 3, "四维量化评分口径与数据核查", str(hygiene.get("summary_text") or ""))
    rule_rows = [[x.get("dimension"), x.get("weight"), x.get("basis")] for x in scoring_rules]
    _table(ws6, r, ["评估维度", "权重/规则", "计算与核验口径"], rule_rows, [24, 14, 72], wrap_cols={3}, center_cols={2})
    ws6.freeze_panes = "A5"

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out))
    return out


def build_bizopp_workbook(payload: Mapping[str, Any], output_path: str | pathlib.Path) -> pathlib.Path:
    """Write B2B Opportunity Leads, Dual-Track Credit Guard & CRM Follow-up Workbook (.xlsx)."""
    core = payload.get("core_analysis") or {}
    ds = payload.get("data_source") or {}
    model = core.get("bizopp_crm") or build_bizopp_model(
        payload, dry_run=bool(ds.get("dry_run"))
    )
    out = pathlib.Path(output_path)

    batch = core.get("batch_leads") if isinstance(core.get("batch_leads"), Mapping) else None
    if batch and batch.get("ranked_accounts"):
        return _build_batch_workbook(payload, model, batch, out)

    forensics = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    risk_dual = payload.get("risk_dual_track") if isinstance(payload.get("risk_dual_track"), Mapping) else (forensics.get("risk_dual_track") or {})
    ds_enabled = ds.get("enabled_modules") or {}
    deep_probe_enabled = bool(
        forensics.get("deep_probe_enabled")
        if "deep_probe_enabled" in forensics
        else ds_enabled.get("deep_probe_enabled", bool(forensics.get("subsidiary_probes")))
    )
    hygiene = ds.get("data_hygiene") if isinstance(ds.get("data_hygiene"), Mapping) else {}
    kpis = forensics.get("summary_kpis") if isinstance(forensics.get("summary_kpis"), Mapping) else {}

    wb = openpyxl.Workbook()

    # Sheet 1: Overview
    ws1 = wb.active
    ws1.title = "商机与信用概况"
    r = _banner(ws1, 4, f"{model['subject_name']} · 商机线索与信用核查", _opportunity_note(model["banner_note"]))
    ws1.cell(r, 1, "一、企业信息、采购线索及信用记录").font = _SEC_FONT
    r += 1
    rg = model.get("risk_guard") or {}
    verdict = rg.get("verdict", "-")
    level = model.get("verdict_level")
    recommendation = model.get("verdict_recommendation")
    ov_rows = [
        ["企业名称核对", _opportunity_note(model.get("confirm_reason")), "跟进判断", _FOLLOW_UP_COPY.get(level, level)],
        ["后续建议", _FOLLOW_UP_COPY.get(recommendation, recommendation), "判断依据", "按企业在采购中的角色整理拟建、招标和中标记录。招聘、云服务使用、融资和榜单用于了解经营活动，采购预算与时间以企业确认为准。信用记录按当前状态和发生时间列示。"],
        ["信用核查结论", _CREDIT_RESULTS.get(verdict, verdict), "信用记录统计范围", f"统计起点 {rg.get('cutoff_date', '-')}｜当前/近12月 {rg.get('current_count', 0)} 项｜历史 {rg.get('historical_count', 0)} 项"],
    ]
    if kpis.get("resonance_level"):
        ov_rows.append([
            "已查到记录的经营活动",
            str(kpis.get("resonance_level")),
            "拟建/采招与时间线",
            f"母体拟建 {kpis.get('planned_total', 0)} 条｜买方招标 {kpis.get('buyer_bid_count', 0)} 条｜经营活动 {kpis.get('timeline_events', 0)} 条",
        ])
    if deep_probe_enabled and forensics:
        ov_rows.append([
            "重点子公司核查",
            f"已核查 {kpis.get('probed_subsidiaries', len(forensics.get('subsidiary_probes') or []))} 家重点主体",
            "子公司拟建项目",
            f"{kpis.get('subsidiary_planned_hits', 0)} 条（详见「子公司标讯与高新核查」工作表）",
        ])
    if hygiene.get("summary_text"):
        ov_rows.append([
            "数据核查",
            str(hygiene["summary_text"]).replace("核查商机多域原始明细", "已查阅").replace("清洗后有效", "核对后保留")
            .replace("标注口径/时间/金额异常", "统计范围、日期或金额需核对的有"),
            "重复记录",
            f"剔除 {hygiene.get('dedup_removed', 0)} 条",
        ])
    r = _table(ws1, r, ["项目", "结果", "项目", "说明"], ov_rows, [22, 36, 22, 58], wrap_cols={2, 4})
    ws1.cell(r, 1, "二、企业登记及规模").font = _SEC_FONT
    r += 1
    p_rows = [
        ["信用记录", _CREDIT_RESULTS.get(v, v)] if k == "信用双轨结论"
        else ["云服务与域名" if k == "云与域名触点" else k, v]
        for k, v in (model.get("profile_kv") or {}).items()
    ]
    _table(ws1, r, ["公开指标/字段", "数值"], p_rows, [28, 58], wrap_cols={2})
    ws1.freeze_panes = "A5"

    # Sheet 2: Planned Projects & Buyer Tenders vs Supplier Wins
    ws2 = wb.create_sheet("拟建、采购及中标记录")
    r = _banner(ws2, 5, f"{model['subject_name']} · 拟建项目、采购招标与供应方中标", "本表分别列出企业拟建项目、作为采购方发布的招标和作为供应方的中标记录。")
    ws2.cell(r, 1, "一、母公司及子公司拟建项目").font = _SEC_FONT
    r += 1
    pl_rows = [[x.get("项目名称"), x.get("主体"), x.get("立项时间"), x.get("区域"), x.get("性质")] for x in (model.get("planned_leads") or [])]
    r = _table(ws2, r, ["拟建项目名称", "项目主体", "立项/发布日期", "所在区域", "线索性质"], pl_rows, [40, 26, 15, 16, 24], wrap_cols={1, 2, 5}, center_cols={3})
    ws2.cell(r, 1, "二、买方公开招标与直采线索").font = _SEC_FONT
    r += 1
    pr_rows = [[x.get("品类/标的"), x.get("频次/状态"), x.get("区域"), x.get("性质")] for x in (model.get("procurement_leads") or [])]
    r = _table(ws2, r, ["采购品类/招标标题", "日期/金额", "区域", "线索性质"], pr_rows, [40, 22, 16, 28], wrap_cols={1, 4})
    ws2.cell(r, 1, "三、作为供应方的历史中标记录").font = _SEC_FONT
    r += 1
    w_rows = [[x.get("标的"), x.get("数量"), x.get("性质")] for x in (model.get("win_leads") or [])]
    _table(ws2, r, ["中标项目/统计指标", "日期/金额/数值", "记录说明"], w_rows, [40, 26, 44], wrap_cols={1, 2, 3})
    ws2.freeze_panes = "A5"

    # Sheet 3: Expansion Signals & Timeline
    ws3 = wb.create_sheet("经营活动与采购线索")
    r = _banner(ws3, 4, f"{model['subject_name']} · 经营活动线索与时间分布", "采购预算和采购计划以招标公告或企业确认为准。")
    ws3.cell(r, 1, "一、采购、招聘、云服务及融资概况").font = _SEC_FONT
    r += 1
    e_rows = [[_opportunity_note(x.get("维度")), _opportunity_note(x.get("事实")), x.get("限制")] for x in (model.get("expansion_signals") or [])]
    r = _table(ws3, r, ["类别", "公开事实摘要", "说明"], e_rows, [22, 56, 42], wrap_cols={2, 3})
    if forensics.get("resonance_matrix"):
        ws3.cell(r, 1, "二、商机线索对照").font = _SEC_FONT
        r += 1
        rm_rows = [[_opportunity_note(x.get("signal_domain")), _opportunity_note(x.get("hit_status")), _opportunity_note(x.get("evidence")), _opportunity_note(x.get("boundary"))] for x in (forensics.get("resonance_matrix") or [])]
        r = _table(ws3, r, ["类别", "查询结果", "公开记录摘要", "核对事项"], rm_rows, [24, 20, 48, 38], wrap_cols={3, 4}, center_cols={2})
    if forensics.get("buying_window_timeline"):
        ws3.cell(r, 1, "三、采购与经营活动时间表").font = _SEC_FONT
        r += 1
        tl_rows = [[x.get("period"), x.get("domain"), x.get("event"), x.get("note")] for x in (forensics.get("buying_window_timeline") or [])]
        _table(ws3, r, ["时间", "类别", "事件摘要", "核验提示"], tl_rows, [15, 14, 54, 34], wrap_cols={3, 4}, center_cols={1, 2})
    ws3.freeze_panes = "A5"

    # Sheet 4: Dual-Track Risk Credit Guard + Sentiment + Entry Angles
    ws4 = wb.create_sheet("信用风险与跟进建议")
    r = _banner(ws4, 4, f"{model['subject_name']} · 信用记录、公开报道与跟进建议", "当前存续及近12个月新增记录与更早的历史记录分列。")
    ws4.cell(r, 1, "一、信用记录（当前及近12个月、较早记录）").font = _SEC_FONT
    r += 1
    risk_rows: List[List[Any]] = []
    for it in (risk_dual.get("current_items") or []):
        if isinstance(it, Mapping):
            risk_rows.append(["当前存续/近12月（优先核验）", it.get("category"), it.get("count"), it.get("label")])
    if not risk_rows:
        risk_rows.append(["当前存续/近12月（优先核验）", "失信、限高及诉讼", 0, "在本次查阅的公开记录中未发现此类事项。"])
    for it in (risk_dual.get("historical_items") or []):
        if isinstance(it, Mapping):
            risk_rows.append(["12个月前历史（背景参考）", it.get("category"), it.get("count"), it.get("label")])
    r = _table(ws4, r, ["记录时段", "风险类别", "数量", "记录说明"], risk_rows, [26, 22, 10, 60], wrap_cols={4}, center_cols={3})

    ws4.cell(r, 1, "二、公开报道分类").font = _SEC_FONT
    r += 1
    s_rows = [[k, v, "确定授信和账期前，查阅报道原文及近期诉讼进展。" if "负" in k else "公开分类计数"] for k, v in (model.get("sentiment") or {}).items()]
    r = _table(ws4, r, ["报道类别", "报道数", "核查建议"], s_rows, [24, 16, 56], wrap_cols={3}, center_cols={2})
    if forensics.get("entry_angles"):
        ws4.cell(r, 1, "三、可跟进的事项").font = _SEC_FONT
        r += 1
        ea_rows = [
            [_opportunity_note(x.get("angle")), _opportunity_note(x.get("trigger_basis")),
             _opportunity_note(x.get("suggested_action")), _opportunity_note(x.get("non_fabrication_guard"))]
            for x in (forensics.get("entry_angles") or [])
        ]
        _table(ws4, r, ["事项", "公开线索", "跟进建议", "核查事项"], ea_rows, [26, 36, 42, 32], wrap_cols={2, 3, 4})
    ws4.freeze_panes = "A5"

    # Sheet 5: Populated CRM Follow-Up Actions
    ws5 = wb.create_sheet("销售跟进台账")
    r = _banner(ws5, 8, f"{model['subject_name']} · 销售跟进台账", "根据公开记录拟定跟进事项，在「跟进状态」列登记进度。")
    crm_rows = [_follow_up_row(item) for item in (model.get("crm_actions") or [])]
    _table(
        ws5, r,
        ["编号", "优先级", "跟进事项", "公开线索摘要", "跟进建议", "跟进状态", "对接销售", "阶段反馈"],
        crm_rows, [11, 10, 22, 34, 42, 16, 15, 24],
        wrap_cols={3, 4, 5, 8}, center_cols={1, 2, 6},
    )
    if crm_rows:
        dv = DataValidation(type="list", formula1='"' + ",".join(_FOLLOW_UP_STATUS.values()) + '"', allow_blank=True)
        ws5.add_data_validation(dv)
        dv.add(f"F5:F{4 + len(crm_rows)}")
    ws5.freeze_panes = "A5"

    # Sheet 6: Subsidiary Probes (strictly omitted when deep_probe_enabled is False)
    if deep_probe_enabled and forensics:
        ws6 = wb.create_sheet("子公司标讯与高新核查")
        r = _banner(
            ws6, 7,
            f"{model['subject_name']} · 重点子公司标讯、拟建项目与高新资质核查",
            "项目是否招标，以采购方正式公告为准。",
        )
        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            sp_rows = [
                [
                    x.get("name"), x.get("relation"), format_source_ratio(x.get("ratio")),
                    x.get("bid_total"), x.get("planned_total"),
                    _opportunity_note(x.get("hitech_status")), x.get("latest_planned_project"),
                ]
                for x in sub_probes
            ]
            _table(
                ws6, r,
                ["核查主体", "关系", "持股比例", "标讯数", "拟建项目数", "高新资质核验", "最新拟建项目线索"],
                sp_rows,
                [30, 16, 12, 11, 13, 20, 44],
                wrap_cols={1, 7},
                center_cols={2, 3, 4, 5},
            )
        else:
            ws6.cell(r, 1, f"已核对 {kpis.get('probed_subsidiaries', 0)} 家子公司，未发现相关标讯、拟建项目或高新资质记录。").font = _MUTED_FONT
        ws6.freeze_panes = "A5"

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out))
    return out
