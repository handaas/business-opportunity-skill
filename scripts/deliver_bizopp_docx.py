#!/usr/bin/env python3
"""Generate editable Word Report (.docx) with embedded 2x Retina ECharts figures for business-opportunity-skill.

Supports BOTH Single-Account deep opportunity reports and Multi-Account Batch Leads Priority Playbooks:
  - Executive hardcover dark-navy cover banner & metadata block
  - KPI strip + 2x2 highlighted decision cards
  - Offline ECharts SVGs extracted from deliver_bizopp_board.py and rasterized in ONE headless Chromium pass
  - Dual-Track Risk Credit Guard (Current/Recent-12m vs Historical)
  - Full tables (Planned Projects, Buyer vs Supplier Bids, Resonance, Priority Matrix, CRM Playbook)
  - Formal Caliber, Data Hygiene & Glossary
"""
from __future__ import annotations

import datetime as _dt
import html as _html
import io
import pathlib
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from bizopp_model import build_bizopp_model, priority_label
from deliver_bizopp_board import render_bizopp_board_html
from v2_visual_kit import (
    DOMAIN_GLOSSARY,
    _extract_caliber,
    _extract_exec_cards,
    _extract_hygiene_summary,
    sanitize_scope_copy,
)

_NAVY = "0B3768"
_GOLD = "D4AF6A"
_ACCENT = "0369A1"
_INK = "0F172A"
_SLATE = "334155"
_MUTED = "64748B"
_RISK = "B91C1C"
_WARN = "B45309"
_UP = "047857"

_LIGHT_BG = "E8F1FA"
_ZEBRA_BG = "F8FBFF"
_AMBER_BG = "FEF3C7"
_RED_BG = "FEE2E2"
_GREEN_BG = "ECFDF5"
_PANEL_BG = "F8FAFC"

_CN_NUMS = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一"]

_HL_TOKEN_RE = re.compile(
    r"(?P<tag>【[^】]{1,42}】)"
    r"|(?P<risk>红线阻断|失信被执行人?|限制高消费|破产重整|欠税公告|严重违法|高关注|高风险|伪商机预警)"
    r"|(?P<warn>审慎通畅|中关注|需人工复核|公开性边界|统计口径分层|暂缓跟进)"
    r"|(?P<up>优先跟进|信用通畅|信用清洁|高置信(?:（[^）]{1,18}）|\([^)]{1,18}\))?|多域共振|已核查处理)"
    r"|(?P<kw>「[^」]{1,42}」)"
    r"|(?P<num>(?:约\s*)?\d[\d,]*(?:\.\d+)?(?:\s*(?:亿元|万元|万|%|分|项|条|家|次|岗|个|城|年))|\b20\d{2}-\d{2}-\d{2}\b)"
)

_HL_STYLE_MAP: Dict[str, Tuple[str, bool]] = {
    "tag": (_NAVY, True),
    "risk": (_RISK, True),
    "warn": (_WARN, True),
    "up": (_UP, True),
    "kw": (_NAVY, True),
    "num": (_ACCENT, True),
}


def _clean(val: Any, default: str = "-") -> str:
    if val in (None, "", [], {}):
        return default
    txt = sanitize_scope_copy(str(val))
    txt = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", txt)
    txt = txt.replace("**", "")
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt or default


def _rgb(hex_str: str) -> RGBColor:
    return RGBColor.from_string(hex_str)


def _set_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_borders(cell, *, color: str = "CBD5E1", sz: int = 4, left_bar: Optional[Tuple[str, int]] = None) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(old)
    lcol, lsz = left_bar if left_bar else (color, sz)
    bdr = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{lsz}" w:space="0" w:color="{lcol}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tcBorders>'
    )
    tc_pr.append(bdr)


def _set_margins(cell, *, top: int = 80, bottom: int = 80, left: int = 110, right: int = 110) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(old)
    mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tc_pr.append(mar)


def _add_run(p, text: str, *, size: float = 9.5, bold: bool = False, color: str = _INK) -> None:
    r = p.add_run(text)
    r.font.name = "PingFang SC"
    r.font.size = Pt(size)
    r.bold = bold
    r.font.color.rgb = _rgb(color)
    rPr = r._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:eastAsia="PingFang SC" w:ascii="PingFang SC" w:hAnsi="PingFang SC"/>')
        rPr.append(rFonts)
    else:
        rFonts.set(qn("w:eastAsia"), "PingFang SC")


def _add_hl_runs(p, text: str, *, size: float = 9.5, base_color: str = _INK) -> None:
    clean = _clean(text, "")
    pos = 0
    for m in _HL_TOKEN_RE.finditer(clean):
        if m.start() > pos:
            _add_run(p, clean[pos:m.start()], size=size, color=base_color)
        col, is_b = _HL_STYLE_MAP.get(m.lastgroup or "", (base_color, False))
        _add_run(p, m.group(0), size=size, bold=is_b, color=col)
        pos = m.end()
    if pos < len(clean):
        _add_run(p, clean[pos:], size=size, color=base_color)


def _extract_board_svgs(board_html: str) -> List[Tuple[str, str]]:
    """Extract (title, svg_markup) pairs from pre-rendered static ECharts cards in board_html."""
    cards = re.findall(
        r'<div class="chart-card">\s*<div class="panel-title">(.*?)</div>.*?<div class="chart-static">(<svg\b.*?</svg>)</div>',
        board_html,
        flags=re.S | re.I,
    )
    out: List[Tuple[str, str]] = []
    for raw_t, svg in cards:
        title = _html.unescape(re.sub(r"<[^>]+>", "", raw_t)).strip()
        if title and "<svg" in svg:
            out.append((sanitize_scope_copy(title), svg))
    return out


from chart_evidence import bind_chart_sources, launch_chart_browser


@bind_chart_sources
def _rasterize_svgs_to_pngs(svgs: Sequence[Tuple[str, str]]) -> List[Tuple[str, bytes]]:
    """Batch-rasterize all offline ECharts SVGs into crisp 2x Retina PNGs in ONE Chromium pass."""
    if not svgs:
        return []
    out: List[Tuple[str, bytes]] = []
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = launch_chart_browser(p)
            page = browser.new_page(viewport={"width": 1060, "height": 380}, device_scale_factor=2)
            for title, svg in svgs:
                page.set_content(
                    '<!DOCTYPE html><html><body style="margin:0;padding:12px;background:#ffffff;'
                    'font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\',\'Microsoft YaHei\',sans-serif;">'
                    f'<div id="wrap" style="width:984px;height:310px;background:#ffffff;">{svg}</div>'
                    '</body></html>',
                    wait_until="load",
                )
                png = page.locator("#wrap").screenshot(type="png")
                out.append((title, png))
            browser.close()
    except Exception as exc:
        raise RuntimeError(f"Word 图表栅格化需要 Playwright + Chromium：{exc}") from exc
    return out


def _add_sec_heading(doc: docx.Document, sec_idx: int, title: str, subtitle: str = "") -> int:
    cn = _CN_NUMS[sec_idx] if sec_idx < len(_CN_NUMS) else str(sec_idx + 1)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pPr.append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="10" w:space="4" w:color="{_NAVY}"/></w:pBdr>'))
    _add_run(p, f"{cn}、{_clean(title)}", size=12.5, bold=True, color=_NAVY)
    if subtitle:
        ps = doc.add_paragraph()
        ps.paragraph_format.space_before = Pt(0)
        ps.paragraph_format.space_after = Pt(5)
        ps.paragraph_format.keep_with_next = True
        _add_run(ps, _clean(subtitle), size=8.5, color=_MUTED)
    return sec_idx + 1


def _add_styled_table(
    doc: docx.Document,
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    col_widths_cm: Sequence[float],
    *,
    center_cols: set[int] | None = None,
) -> None:
    if not rows:
        return
    center_cols = center_cols or set()
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Header row
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, (h, w_cm) in enumerate(zip(headers, col_widths_cm)):
        cell = hdr_row.cells[j]
        cell.width = Cm(w_cm)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_shading(cell, _NAVY)
        _set_borders(cell, color=_NAVY, sz=4)
        _set_margins(cell, top=70, bottom=70, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        _add_run(p, _clean(h), size=8.8, bold=True, color="FFFFFF")

    # Data rows
    for i, row in enumerate(rows):
        drow = tbl.rows[i + 1]
        drow._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        fill = _ZEBRA_BG if i % 2 == 1 else "FFFFFF"
        for j, (val, w_cm) in enumerate(zip(row, col_widths_cm)):
            cell = drow.cells[j]
            cell.width = Cm(w_cm)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_shading(cell, fill)
            _set_borders(cell, color="CBD5E1", sz=4)
            _set_margins(cell, top=60, bottom=60, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            txt = _clean(val)
            if j == 0:
                _add_run(p, txt, size=8.5, bold=True, color=_INK)
            else:
                _add_hl_runs(p, txt, size=8.4, base_color=_SLATE)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def _add_figure_card(doc: docx.Document, fig_num: int, title: str, png_bytes: bytes) -> None:
    tbl = doc.add_table(rows=2, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    c0, c1 = tbl.rows[0].cells[0], tbl.rows[1].cells[0]
    c0.width = Cm(17.2)
    c1.width = Cm(17.2)
    _set_shading(c0, _LIGHT_BG)
    _set_borders(c0, color="BFDBFE", sz=4, left_bar=(_NAVY, 18))
    _set_margins(c0, top=55, bottom=55, left=110, right=110)
    p0 = c0.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(0)
    p0.paragraph_format.keep_with_next = True
    _add_run(p0, f"图 {fig_num} · {_clean(title)}", size=9.2, bold=True, color=_NAVY)

    _set_shading(c1, "FFFFFF")
    _set_borders(c1, color="CBD5E1", sz=4)
    _set_margins(c1, top=70, bottom=70, left=90, right=90)
    tbl.rows[1]._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    p1.add_run().add_picture(io.BytesIO(png_bytes), width=Cm(16.2))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)


def build_bizopp_docx(
    payload: Mapping[str, Any],
    output_path: str | pathlib.Path,
    *,
    board_html: Optional[str] = None,
) -> pathlib.Path:
    """Build a polished, editable Word (.docx) executive report for single or batch business-opportunity analysis."""
    core = payload.get("core_analysis") or {}
    ds = payload.get("data_source") or {}
    model = core.get("bizopp_crm") or build_bizopp_model(payload, dry_run=bool(ds.get("dry_run")))
    batch = core.get("batch_leads") if isinstance(core.get("batch_leads"), Mapping) else None
    is_batch = bool(batch and batch.get("ranked_accounts"))
    forensics = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    risk_dual = payload.get("risk_dual_track") if isinstance(payload.get("risk_dual_track"), Mapping) else (forensics.get("risk_dual_track") or {})
    cal = _extract_caliber(payload)
    hyg = _extract_hygiene_summary(payload)
    exec_cards = _extract_exec_cards(payload)

    # Extract & rasterize all offline ECharts SVGs from board_html in ONE Playwright pass
    html_src = board_html or render_bizopp_board_html(payload)
    chart_pngs = _rasterize_svgs_to_pngs(_extract_board_svgs(html_src))

    doc = docx.Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.8)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(1.9)
    sec.right_margin = Cm(1.9)
    sec.different_first_page_header_footer = True

    # Running Header & Footer (from page 2)
    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _add_run(hdr_p, f"{_clean(model.get('subject_name'))} · 商机分析与信用核查报告", size=8.0, color=_MUTED)
    ftr_p = sec.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    gen_day = str(ds.get("generated_at") or _dt.date.today().isoformat())[:10]
    _add_run(ftr_p, f"商机分析与信用核查 ｜ 生成日期：{gen_day}", size=8.0, color=_MUTED)

    # === PAGE 1: Hardcover Executive Cover ===
    cover_tbl = doc.add_table(rows=1, cols=1)
    cover_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cover_tbl.autofit = False
    cc = cover_tbl.rows[0].cells[0]
    cc.width = Cm(17.2)
    _set_shading(cc, _NAVY)
    _set_borders(cc, color=_NAVY, sz=6, left_bar=(_GOLD, 36))
    _set_margins(cc, top=520, bottom=520, left=380, right=340)

    cp1 = cc.paragraphs[0]
    cp1.paragraph_format.space_after = Pt(12)
    _add_run(cp1, "B2B ENTERPRISE OPPORTUNITY & CREDIT-GATED INTELLIGENCE", size=9.5, bold=True, color=_GOLD)

    cp2 = cc.add_paragraph()
    cp2.paragraph_format.space_after = Pt(10)
    main_title = (
        "多客户商机排序与信用核查报告"
        if is_batch
        else f"{_clean(model.get('subject_name'))}\n商机分析与信用核查报告"
    )
    _add_run(cp2, main_title, size=21.0, bold=True, color="FFFFFF")

    cp3 = cc.add_paragraph()
    cp3.paragraph_format.space_after = Pt(16)
    sub_line = (
        f"参评企业：{_clean(cal.get('target'))}"
        if is_batch
        else f"项目拟建、招标采购与信用风险"
    )
    _add_run(cp3, sub_line, size=11.0, color="DBEAFE")

    cp4 = cc.add_paragraph()
    cp4.paragraph_format.space_after = Pt(0)
    _add_run(cp4, f"跟进安排：{_clean(model.get('verdict_level'))}", size=10.5, bold=True, color=_GOLD)

    sp_cov = doc.add_paragraph()
    sp_cov.paragraph_format.space_before = Pt(14)
    sp_cov.paragraph_format.space_after = Pt(8)

    # Cover Metadata Table (safe bottom margin so Cover stays strictly 1 page)
    meta_rows = [
        ["分析对象", _clean(cal.get("target"))],
        ["评估模式", "各企业评分与信用核查" if is_batch else "企业商机线索与信用风险"],
        ["主体核验状态", _clean(model.get("confirm_reason"))],
        ["信用核查结论", _clean(risk_dual.get("verdict") if isinstance(risk_dual, Mapping) else "未见显著异常")],
        ["生成日期", gen_day],
    ]
    _add_styled_table(doc, ["报告属性", "摘要说明"], meta_rows, [4.2, 13.0])

    # Cover Executive Notice Box
    ntbl = doc.add_table(rows=1, cols=1)
    ntbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    ntbl.autofit = False
    nc = ntbl.rows[0].cells[0]
    nc.width = Cm(17.2)
    _set_shading(nc, _AMBER_BG)
    _set_borders(nc, color="FDE68A", sz=4, left_bar=(_WARN, 24))
    _set_margins(nc, top=100, bottom=100, left=140, right=140)
    np = nc.paragraphs[0]
    np.paragraph_format.space_before = Pt(0)
    np.paragraph_format.space_after = Pt(0)
    _add_run(np, "使用说明：", size=9.0, bold=True, color=_WARN)
    _add_run(np, _clean(model.get("methodology_note")), size=8.8, color=_SLATE)

    doc.add_page_break()

    # === PAGE 2+: Executive Summary + Visual Charts + Domain Sections ===
    sec_i = 0
    sec_i = _add_sec_heading(doc, sec_i, "核心决策研判摘要", "汇总核心量化指标与多维研判结论，辅助管理层与大客户销售快速决策。")

    # KPI 4-Column Strip
    metrics = [m for m in (payload.get("metrics") or []) if isinstance(m, Mapping) and m.get("value") not in (None, "", "-")][:4]
    if metrics:
        ktbl = doc.add_table(rows=1, cols=len(metrics))
        ktbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        ktbl.autofit = False
        w_each = 17.2 / len(metrics)
        for j, m in enumerate(metrics):
            c = ktbl.rows[0].cells[j]
            c.width = Cm(w_each)
            _set_shading(c, _PANEL_BG)
            _set_borders(c, color="CBD5E1", sz=4, left_bar=(_ACCENT, 18))
            _set_margins(c, top=80, bottom=80, left=90, right=90)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            _add_run(p, _clean(m.get("label")), size=8.2, color=_MUTED)
            p2 = c.add_paragraph()
            p2.paragraph_format.space_after = Pt(0)
            _add_run(p2, _clean(m.get("value")), size=11.5, bold=True, color=_NAVY)
        sp_k = doc.add_paragraph()
        sp_k.paragraph_format.space_after = Pt(5)

    # 2x2 Decision Cards
    if exec_cards:
        rows_c = (len(exec_cards) + 1) // 2
        ctbl = doc.add_table(rows=rows_c, cols=2)
        ctbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        ctbl.autofit = False
        for idx_c, card in enumerate(exec_cards[:4]):
            rr, cc_i = divmod(idx_c, 2)
            cell = ctbl.rows[rr].cells[cc_i]
            cell.width = Cm(8.6)
            tone = str(card.get("tone") or "navy")
            bar_col = _WARN if tone == "warn" else (_UP if tone == "ok" else (_ACCENT if tone == "accent" else _NAVY))
            bg_col = _AMBER_BG if tone == "warn" else (_GREEN_BG if tone == "ok" else _PANEL_BG)
            _set_shading(cell, bg_col)
            _set_borders(cell, color="CBD5E1", sz=4, left_bar=(bar_col, 20))
            _set_margins(cell, top=80, bottom=80, left=100, right=100)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(3)
            _add_run(p, f"【{_clean(card.get('tag'))}】{_clean(card.get('title'))}", size=9.2, bold=True, color=bar_col)
            pb = cell.add_paragraph()
            pb.paragraph_format.space_after = Pt(0)
            pb.paragraph_format.line_spacing = 1.18
            _add_hl_runs(pb, str(card.get("body") or ""), size=8.6, base_color=_INK)
        sp_c = doc.add_paragraph()
        sp_c.paragraph_format.space_after = Pt(4)

    # === Charts Section ===
    fig_idx = 1
    if chart_pngs:
        sec_i = _add_sec_heading(doc, sec_i, "多维可视化洞察图谱", "图表汇总项目、采购和信用记录，并按时间比较。")
        for title, png in chart_pngs:
            _add_figure_card(doc, fig_idx, title, png)
            fig_idx += 1

    # === Dual-Track Risk Section (Mandatory in BOTH Single & Batch!) ===
    sec_i = _add_sec_heading(
        doc, sec_i,
        "信用核查（当前存续及近12个月风险、历史记录）",
        f"切分时间点：{_clean(risk_dual.get('cutoff_date') if isinstance(risk_dual, Mapping) else '-')} ｜ 综合研判：{_clean(risk_dual.get('verdict') if isinstance(risk_dual, Mapping) else '-')}",
    )
    if is_batch and batch:
        ranked = list(batch.get("ranked_accounts") or [])
        rk_rows = [
            [
                a.get("enterprise"),
                f"红线 {a.get('severe_redline_count', 0)} 项",
                f"{a.get('current_risk_count', 0)} 项（新增执行 {a.get('current_enforcement_count', 0)} 条）",
                f"{a.get('historical_risk_count', 0)} 项（历史执行 {a.get('historical_enforcement_count', 0)} 条 · 0扣分）",
                f"{a.get('credit_adj', 0)} 分",
                a.get("credit_gate_action"),
            ]
            for a in ranked
        ]
        _add_styled_table(
            doc,
            ["目标企业", "重大信用风险事项", "当前/近12月风险", "12月前历史(背景)", "信用修正", "授信与核验指引"],
            rk_rows, [3.6, 1.8, 3.0, 3.0, 1.4, 4.4],
            center_cols={1, 4},
        )
    else:
        cur_items = list(risk_dual.get("current_items") or []) if isinstance(risk_dual, Mapping) else []
        hist_items = list(risk_dual.get("historical_items") or []) if isinstance(risk_dual, Mapping) else []
        rk_rows = [
            ["当前存续/近12月（优先核验）", x.get("category"), x.get("count"), x.get("label")]
            for x in cur_items if isinstance(x, Mapping)
        ]
        if not rk_rows:
            rk_rows.append(["当前存续/近12月（优先核验）", "实质红线/涉诉", "0", "当前存续及近12个月内未检出新增实质风险"])
        for x in hist_items:
            if isinstance(x, Mapping):
                rk_rows.append(["12个月前历史（背景参考）", x.get("category"), x.get("count"), x.get("label")])
        _add_styled_table(doc, ["时效分层", "风险类别", "数量", "客观事实详情"], rk_rows, [3.6, 2.8, 1.4, 9.4], center_cols={2})

    # === Mode-Specific Core Tables ===
    if is_batch and batch:
        ranked = list(batch.get("ranked_accounts") or [])
        sec_i = _add_sec_heading(doc, sec_i, "各企业评分与跟进安排", "按四类经营指标计分，再根据公开信用记录调整得分和跟进安排。")
        pm_rows = [
            [
                f"No.{a.get('rank')}", a.get("enterprise"), priority_label(a.get("priority_tier")),
                f"{a.get('final_score')}（增长 {a.get('raw_score')} / 信用 {a.get('credit_adj')}）",
                a.get("primary_hook"),
            ]
            for a in ranked
        ]
        _add_styled_table(doc, ["排序", "目标企业", "优先级", "综合得分", "客户跟进建议"], pm_rows, [1.3, 3.6, 2.3, 3.2, 6.8], center_cols={0, 2, 3})

        sec_i = _add_sec_heading(doc, sec_i, "四维增长信号横向对标与评分口径", "所有子分均对应公开实采量化指标。")
        bm_rows = [
            [
                a.get("short_name"),
                f"{(a.get('sub_scores') or {}).get('bidding_planned', 0)}/35（拟建{a.get('planned_total', 0)}）",
                f"{(a.get('sub_scores') or {}).get('hiring_expansion', 0)}/25（{a.get('current_jobs', 0)}岗）",
                f"{(a.get('sub_scores') or {}).get('cloud_digital', 0)}/20（{a.get('effective_domains', 0)}域）",
                f"{(a.get('sub_scores') or {}).get('capital_momentum', 0)}/20（{a.get('rankings_count', 0)}榜）",
                a.get("raw_score"),
            ]
            for a in ranked
        ]
        _add_styled_table(doc, ["主体", "招采拟建(35)", "人才扩张(25)", "云资产(20)", "融资与公开榜单(20)", "增长分"], bm_rows, [2.4, 3.4, 3.4, 3.2, 3.2, 1.6], center_cols={5})

        planned_cat = list(batch.get("planned_catalog") or [])
        if planned_cat:
            sec_i = _add_sec_heading(doc, sec_i, "各企业优先核查的拟建项目", "备案拟建项目代表买方前置资本开支方向，适合招标前技术对接。")
            pc_rows = [[p.get("short_name"), priority_label(p.get("priority_tier")), p.get("title"), p.get("date"), p.get("region")] for p in planned_cat[:12]]
            _add_styled_table(doc, ["企业", "优先级", "拟建项目名称", "立项日期", "区域"], pc_rows, [2.3, 2.2, 7.9, 2.3, 2.5], center_cols={1, 3})

        crm = list(batch.get("combined_crm_actions") or [])
        if crm:
            sec_i = _add_sec_heading(doc, sec_i, f"各企业跟进计划（{len(crm)} 项）", "按企业列示首次拜访、技术沟通和信用核验事项。")
            c_rows = [[x.get("id"), priority_label(x.get("priority", "P1")), x.get("track"), x.get("clue"), x.get("owner_action")] for x in crm]
            _add_styled_table(doc, ["编号", "层级", "跟进事项", "事实线索", "建议跟进动作"], c_rows, [1.7, 1.2, 3.4, 4.7, 6.2], center_cols={0, 1})
    else:
        # Single-Account Core Tables
        planned_top = list(forensics.get("planned_projects_top") or [])
        buyer_top = list(forensics.get("buyer_bids_top") or [])
        supplier_top = list(forensics.get("supplier_bids_top") or [])
        def _fmt_planned_content(raw_c: Any) -> str:
            s = str(raw_c or "").strip()
            if not s or s == "-":
                return "-"
            if re.search(r"\b(?:postTime|projectStage|projectType|floorNumber|isTenderedConvertProject|decoration|projectSubCategory)\s*:", s):
                kv_labels = [
                    ("projectStage", "建设阶段"),
                    ("projectType", "项目性质"),
                    ("projectSubCategory", "工程分类"),
                    ("decoration", "装修情况"),
                    ("postTime", "发布时间"),
                ]
                parts = []
                for key, lbl in kv_labels:
                    m = re.search(rf"\b{key}\s*:\s*([^\s]+(?:\s+[^\s:]+)*?)(?=\s+[a-z]+[A-Z][A-Za-z0-9_]*\s*:|\s+decoration\s*:|$)", s)
                    if m:
                        val = m.group(1).strip().strip(",，;；")
                        if val and val.lower() not in ("none", "null", "0", "-"):
                            parts.append(f"{lbl}：{val.replace(',', '、')}")
                if parts:
                    return "；".join(parts)
            s = re.sub(r"\b[a-z]+[A-Z][A-Za-z0-9_]*\s*:\s*(?:None|null)\b", "", s)
            s = re.sub(r"\s+", " ", s).strip()
            return s or "-"

        if planned_top or buyer_top or supplier_top:
            sec_i = _add_sec_heading(doc, sec_i, "拟建项目与采招角色分列", "严格分离买方拟建/招标需求与供方历史中标交付记录。")
            if planned_top:
                _add_styled_table(
                    doc,
                    ["母公司拟建项目名称", "立项/发布日期", "区域", "项目摘要"],
                    [[x.get("title"), x.get("date"), x.get("region"), _fmt_planned_content(x.get("content"))] for x in planned_top[:10]],
                    [6.0, 2.3, 2.6, 6.3],
                    center_cols={1},
                )
            if buyer_top:
                _add_styled_table(
                    doc,
                    ["买方公开招标项目", "角色", "日期", "披露金额", "标的"],
                    [[x.get("title"), x.get("role"), x.get("date"), x.get("amount"), x.get("subjects")] for x in buyer_top[:10]],
                    [6.6, 1.5, 2.3, 2.4, 4.4],
                    center_cols={1, 2},
                )
            if supplier_top:
                _add_styled_table(
                    doc,
                    ["供方历史中标样本（非买方需求）", "日期", "金额", "采购甲方"],
                    [[x.get("title"), x.get("date"), x.get("amount"), x.get("buyer")] for x in supplier_top[:8]],
                    [7.2, 2.3, 2.4, 5.3],
                    center_cols={1},
                )

        res_rows = list(forensics.get("resonance_matrix") or [])
        if res_rows:
            sec_i = _add_sec_heading(doc, sec_i, "商机线索与时间分布", "交叉验证招采拟建、人才扩招、云基建与资本舆情四维活跃度。")
            _add_styled_table(
                doc,
                ["信号域", "命中状态", "核验后事实证据", "口径边界"],
                [[x.get("signal_domain"), x.get("hit_status"), x.get("evidence"), x.get("boundary")] for x in res_rows],
                [3.2, 2.6, 6.6, 4.8],
                center_cols={1},
            )
        tl_rows = list(forensics.get("buying_window_timeline") or [])
        if tl_rows:
            _add_styled_table(
                doc,
                ["时间", "信号域", "关键事件摘要", "核验提示"],
                [[x.get("period"), x.get("domain"), x.get("event"), x.get("note")] for x in tl_rows[:15]],
                [2.4, 2.2, 7.6, 5.0],
                center_cols={0, 1},
            )

        ea_rows = list(forensics.get("entry_angles") or [])
        if ea_rows:
            sec_i = _add_sec_heading(doc, sec_i, f"客观销售切入视角映射（{len(ea_rows)} 项）", "列出已查到的项目和采购线索，以及接洽或签约前需要核查的信用事项。")
            _add_styled_table(
                doc,
                ["切入视角", "事实依据", "建议验证动作", "合规防线"],
                [[x.get("angle"), x.get("trigger_basis"), x.get("suggested_action"), x.get("non_fabrication_guard")] for x in ea_rows],
                [3.2, 4.8, 5.0, 4.2],
            )

        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            sec_i = _add_sec_heading(doc, sec_i, f"重点子公司标讯、拟建项目与高新资质核查（{len(sub_probes)} 家）", "延伸识别集团控股子公司维度的技改拟建与自主采购机会。")
            _add_styled_table(
                doc,
                ["核查主体", "股权关系", "标讯数", "拟建数", "高新资质", "最新拟建项目线索"],
                [
                    [
                        x.get("name"),
                        f"{x.get('relation') or '-'}（{x.get('ratio') or '-'}）" if x.get("ratio") not in (None, "", "-") else (x.get("relation") or "-"),
                        x.get("bid_total"),
                        x.get("planned_total"),
                        x.get("hitech_status"),
                        x.get("latest_planned_project"),
                    ]
                    for x in sub_probes[:10]
                ],
                [3.8, 2.6, 1.3, 1.3, 2.5, 5.7],
                center_cols={2, 3},
            )

        crm = list(model.get("crm_actions") or [])
        if crm:
            sec_i = _add_sec_heading(doc, sec_i, f"销售跟进动作清单（{len(crm)} 项）", "跟进建议参考拟建项目、采购、招聘、云服务及信用记录。")
            _add_styled_table(
                doc,
                ["编号", "层级", "跟进事项", "公开事实线索", "建议跟进动作"],
                [[x.get("id"), priority_label(x.get("priority", "P1")), x.get("track"), x.get("clue"), x.get("owner_action")] for x in crm],
                [1.7, 1.2, 3.1, 5.0, 6.2],
                center_cols={0, 1},
            )

    # === Bottom Appendices: ONLY 口径与边界 + 指标口径与专业术语注释 ===
    sec_i = _add_sec_heading(doc, sec_i, "口径与边界", "明确本次分析的数据范围、公开参考依据与阅读使用边界。")
    attn_val = _clean(cal.get("attention_text"), "")
    if not attn_val or attn_val in ("-", "—", "无", "暂无"):
        attn_val = "本报告全部信号与信用记录均基于公开检索快照形成，不涵盖未公开预算、线下授信与未披露合同，正式推进前须结合商务拜访与原件核验确认。"
    cal_rows = [
        ["数据范围", _clean(cal.get("data_scope"))],
        ["参考依据", _clean(cal.get("reference_basis"))],
        ["需要注意的点", attn_val],
    ]
    _add_styled_table(doc, ["口径与边界维度", "详细说明"], cal_rows, [4.2, 13.0])

    sec_i = _add_sec_heading(doc, sec_i, "指标口径与专业术语注释", "统一解释本报告涉及的核心业务概念与统计约定。")
    _add_styled_table(doc, ["专业术语", "口径解释"], [[t, d] for t, d in DOMAIN_GLOSSARY], [4.2, 13.0])

    out = pathlib.Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    return out
