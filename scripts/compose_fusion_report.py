#!/usr/bin/env python3
"""Compose a business-opportunity report.

Default mode (direct-mcp): connect to 6 MCP servers (enterprise / operation / bidding / news / cloudmigration / recruitment), pull raw data, run cross-domain
analysis, and produce a rich report with cross-dimensional insights + specialty
score matrix + structured verdict. Use ``--dry-run`` to read cached reports_探迹/
JSONs without contacting MCP.

Legacy modes (``--reports-dir`` / ``--skills-dir`` / ``--no-direct-mcp``):
aggregate pre-existing atomic-skill reports via fusion_engine.

Usage::

  # default: direct multi-MCP (or dry-run from cached reports)
  python compose_fusion_report.py --enterprise "广州探迹科技有限公司" \\
    --dry-run --output output/商机.json --report-output output/商机.html

  # real run (needs MCP connection configured)
  python compose_fusion_report.py --enterprise "广州探迹科技有限公司" \\
    --output output/商机.json --report-output output/商机.html

  # legacy: aggregate pre-existing atomic reports
  python compose_fusion_report.py --enterprise "广州探迹科技有限公司" \\
    --reports-dir ../../reports_探迹 --output output/商机.json --report-output output/商机.html
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
from typing import Any, Dict, List
# V2 compatibility guard: legacy V1 report.html/report.md renderer removed.
def render_html(payload): return ''
def render_markdown(payload): return ''
def html_to_pdf(h, p): return None
# V2 compatibility guard: legacy V1 report.html/report.md renderer removed.
def render_html(payload): return ''
def render_markdown(payload): return ''
def html_to_pdf(h, p): return None



from common import json_dumps, print_json
def prepare_draft(payload): return payload

from bizopp_model import build_bizopp_model
from deliver_bizopp_workbook import build_bizopp_workbook
from deliver_bizopp_board import render_bizopp_board_html
from deliver_bizopp_brief import render_bizopp_brief_markdown
from deliver_bizopp_docx import build_bizopp_docx

SKILLS_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", str(name or "").strip()).strip("_")
    return (cleaned or "目标企业")[:40]


def generate_deliverables(payload: Dict[str, Any], out_dir: pathlib.Path) -> List[Dict[str, str]]:
    """Produce mode-specific V3 deliverables:
    - batch_leads: Word (.docx) ONLY (chart HTML rendered strictly in memory for 2x Retina PNG charts)
    - enterprise : HTML Board + Word (.docx) + Excel (.xlsx)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    subject = payload.get("subject") or {}
    core = payload.setdefault("core_analysis", {})
    if "bizopp_crm" not in core:
        core["bizopp_crm"] = build_bizopp_model(
            payload, dry_run=bool((payload.get("data_source") or {}).get("dry_run"))
        )
    safe_name = _safe_filename(str(subject.get("enterprise") or subject.get("match_raw") or "目标企业"))
    is_batch = bool((core.get("batch_leads") or {}).get("ranked_accounts"))
    # Always render chart HTML in memory first; only write to disk in enterprise mode
    board_html = render_bizopp_board_html(payload)
    if is_batch:
        batch_tag = _safe_filename(re.sub(r"^多客户商机对标[_·\s]*", "", safe_name))
        docx_path = out_dir / f"多客户商机排序与信用核查报告_{batch_tag}.docx"
        build_bizopp_docx(payload, docx_path, board_html=board_html)
        deliverables = [
            {"kind": "docx", "title": "多客户商机排序与信用核查报告（Word）", "path": str(docx_path)},
        ]
    else:
        xlsx_path = out_dir / f"B2B商机线索与跟进CRM台账_{safe_name}.xlsx"
        docx_path = out_dir / f"商机分析与信用核查报告_{safe_name}.docx"
        board_path = out_dir / f"B2B商机信号交互看板_{safe_name}.html"
        board_path.write_text(board_html, encoding="utf-8")
        build_bizopp_workbook(payload, xlsx_path)
        build_bizopp_docx(payload, docx_path, board_html=board_html)
        deliverables = [
            {"kind": "board_html", "title": "B2B商机信号与跟进交互看板（HTML）", "path": str(board_path)},
            {"kind": "docx", "title": "商机分析与信用核查报告（Word）", "path": str(docx_path)},
            {"kind": "xlsx", "title": "B2B商机线索与跟进CRM台账（Excel）", "path": str(xlsx_path)},
        ]
    payload["deliverables"] = deliverables
    return deliverables


def _emit(payload: Dict[str, Any], args: argparse.Namespace) -> None:
    """Write JSON + optional HTML + Markdown + deliverables output."""
    payload = prepare_draft(payload)

    if not getattr(args, "no_deliverables", False):
        deliv_dir = None
        if args.report_output:
            deliv_dir = pathlib.Path(args.report_output).expanduser().parent
        elif args.output:
            deliv_dir = pathlib.Path(args.output).expanduser().parent
        if deliv_dir is not None:
            generate_deliverables(payload, deliv_dir)

    if args.output:
        out = pathlib.Path(args.output).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json_dumps(payload, pretty=True), encoding="utf-8")
        print_json({"ok": True, "json": str(out), "dry_run": args.dry_run, "deliverables": payload.get("deliverables", [])})
    else:
        print_json(payload)
    if args.report_output:
        base = pathlib.Path(args.report_output).expanduser()
        base.parent.mkdir(parents=True, exist_ok=True)
        html_path = base.with_suffix(".html") if base.suffix.lower() not in (".html", ".htm") else base
        md_path = html_path.with_suffix(".md")
        pass  # V2: flagship HTML emitted by build_deliverables.py
        pass  # V2: IM brief emitted by build_deliverables.py
        pdf_path = None
        if args.pdf_output:
            pdf_path = pathlib.Path(args.pdf_output).expanduser()
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            html_to_pdf(render_html(payload), str(pdf_path))
        print_json({"ok": True, "html": str(html_path), "markdown": str(md_path), "pdf": str(pdf_path) if pdf_path else None, "dry_run": args.dry_run})


def main() -> None:
    parser = argparse.ArgumentParser(description="Compose a business-opportunity report.")
    parser.add_argument("--enterprise", default="", help="单企业全称或关键词（关键词自动模糊补全）")
    parser.add_argument("--enterprises", default="", help="多客户商机优先级排序列表，逗号/分号分隔（如 \"企业A,企业B,企业C\"）")
    parser.add_argument("--mode", default="single", choices=("single", "batch_leads"), help="分析模式：single（单企业深挖）或 batch_leads（客户评分与信用核查）")
    parser.add_argument("--keyword-type", default="name", help="主体类型：name/nameId/regNumber/socialCreditCode")
    parser.add_argument("--max-pages", type=int, default=None,
                        help="每项明细的严格页数上限（正整数）。省略时以 5 页为基础预算，按可取全范围补采")
    parser.add_argument("--dry-run", action="store_true", help="不调真实 MCP，使用离线演练样例")
    parser.add_argument("--no-direct-mcp", action="store_true", help="禁用多 MCP 直连，改用旧融合引擎聚合原子报告")
    parser.add_argument("--reports-dir", help="[旧模式] 读取已有原子报告 JSON 的目录")
    parser.add_argument("--skills-dir", help="[旧模式] 运行各原子 skill 生成报告")
    parser.add_argument("--output-dir", default="output", help="临时报告输出目录（旧模式）")
    parser.add_argument("--output", help="输出 JSON 路径")
    parser.add_argument("--report-output", help="同时输出 HTML + Markdown")
    parser.add_argument("--pdf-output", help="额外输出 PDF 报告（.pdf）；需要 Playwright + Chromium")
    parser.add_argument("--no-deliverables", action="store_true", help="跳过生成商机CRM Excel、Word、交互看板 HTML 与速报 MD")
    parser.add_argument("--probe-top", type=int, default=10, help="重点子公司标讯与高新资质核查上限（默认 10；多客户模式默认上限 5）")
    parser.add_argument("--no-deep-probe", action="store_true", help="关闭子公司标讯/拟建/高新核查，交付物自动省略对应板块")
    args = parser.parse_args()

    if args.max_pages is not None and (args.max_pages < 1):
        parser.error("--max-pages 必须为正整数")

    deep_on = not args.no_deep_probe

    # Batch multi-account lead scoring mode
    from bizopp_batch import build_batch_leads_payload, parse_enterprises_arg
    ent_list = parse_enterprises_arg(args.enterprises)
    if args.mode == "batch_leads" or len(ent_list) >= 2:
        if len(ent_list) < 2 and args.enterprise:
            ent_list = parse_enterprises_arg(args.enterprise)
        if len(ent_list) < 2:
            parser.error("batch_leads 模式需通过 --enterprises \"企业A,企业B,企业C\" 提供至少 2 家企业")
        print(f"模式: 多客户商机排序与信用核查报告（{len(ent_list)} 家，{'dry-run 演练' if args.dry_run else '真实查询'}）", file=sys.stderr)
        payload = build_batch_leads_payload(
            ent_list,
            args.keyword_type,
            dry_run=args.dry_run,
            skills_root=str(SKILLS_ROOT),
            max_pages=args.max_pages,
            deep_probe=deep_on,
            probe_top=min(5, max(0, int(args.probe_top))),
        )
        _emit(payload, args)
        return

    if not args.enterprise:
        parser.error("请提供 --enterprise <企业名称> 或 --mode batch_leads --enterprises \"企业A,企业B,企业C\"")

    # Default: direct multi-MCP mode (unless legacy flags explicitly request old engine)
    use_direct = not (args.no_direct_mcp or args.reports_dir or args.skills_dir)
    if use_direct:
        print(f"模式: 直连多 MCP 交叉分析（{'dry-run 缓存' if args.dry_run else '真实查询'}）", file=sys.stderr)
        from compose_direct import build_direct_payload
        payload = build_direct_payload(
            args.enterprise,
            args.keyword_type,
            dry_run=args.dry_run,
            skills_root=str(SKILLS_ROOT),
            max_pages=args.max_pages,
            deep_probe=deep_on,
            probe_top=max(0, int(args.probe_top)),
        )
        payload.setdefault("data_source", {})["enabled_modules"] = {"deep_probe_enabled": deep_on}
        if isinstance((payload.get("core_analysis") or {}).get("bizopp_forensics"), dict):
            payload["core_analysis"]["bizopp_forensics"]["deep_probe_enabled"] = deep_on
        _emit(payload, args)
        return

    # Legacy: fusion_engine aggregation
    print("模式: 旧融合引擎（聚合原子报告）", file=sys.stderr)
    from fusion_engine import DIMENSION_MATRIX, build_fusion_payload, load_existing_report, run_atomic_skill

    all_atomic = sorted(set(s for d in DIMENSION_MATRIX for s in d["skills"]))

    def collect_local(reports_dir: str) -> Dict[str, Dict[str, Any]]:
        reports: Dict[str, Dict[str, Any]] = {}
        for skill in all_atomic:
            r = load_existing_report(skill, reports_dir)
            if r:
                reports[skill] = r
        return reports

    def collect_fresh(skills_dir: str, output_dir: str) -> Dict[str, Dict[str, Any]]:
        reports: Dict[str, Dict[str, Any]] = {}
        pathlib.Path(output_dir).mkdir(parents=True, exist_ok=True)
        for skill in all_atomic:
            r = run_atomic_skill(skill, args.enterprise, skills_dir, output_dir=output_dir, dry_run=args.dry_run)
            if r:
                reports[skill] = r
        return reports

    if not args.reports_dir and not args.skills_dir:
        default_reports = SKILLS_ROOT / "reports_探迹"
        if default_reports.exists():
            args.reports_dir = str(default_reports)
        else:
            args.skills_dir = str(SKILLS_ROOT)

    if args.reports_dir:
        reports = collect_local(args.reports_dir)
        source_mode = "existing_reports"
    else:
        reports = collect_fresh(args.skills_dir, args.output_dir)
        source_mode = "local_atomic"

    if not reports:
        print("错误: 未获取到任何原子报告数据", file=sys.stderr)
        raise SystemExit(1)

    print(f"已聚合 {len(reports)}/{len(all_atomic)} 个原子报告 (场景: opportunity)", file=sys.stderr)
    payload = build_fusion_payload(args.enterprise, reports, source_mode=source_mode, scenario="opportunity")
    _emit(payload, args)


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
