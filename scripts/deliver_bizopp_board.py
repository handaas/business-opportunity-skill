#!/usr/bin/env python3
"""Offline interactive B2B Business-Opportunity Pipeline, Credit-Gate & Multi-Account Board HTML generator."""
from __future__ import annotations

import html
import json
import pathlib
from typing import Any, Dict, List, Mapping

from bizopp_model import build_bizopp_model, priority_label
from static_charts import embed_static_charts


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _chart_block(title: str, chart_type: str, spec: Dict[str, Any]) -> str:
    spec_json = html.escape(json.dumps(spec, ensure_ascii=False), quote=True)
    return (
        '<div class="chart-card">'
        f'<div class="panel-title">{_esc(title)}</div>'
        f'<div class="chart-canvas" data-chart="{_esc(chart_type)}" data-spec="{spec_json}"></div>'
        '</div>'
    )


def _priority_badge(tier: str) -> str:
    t = str(tier or "")
    if t.startswith("P0"):
        return f'<span class="badge badge-p0">{_esc(priority_label(t))}</span>'
    if t.startswith("P1"):
        return f'<span class="badge badge-p1">{_esc(priority_label(t))}</span>'
    return f'<span class="badge badge-p2">{_esc(priority_label(t))}</span>'


def _render_batch_board(payload: Mapping[str, Any], model: Mapping[str, Any], batch: Mapping[str, Any], vendor_path: pathlib.Path) -> str:
    ds = payload.get("data_source") or {}
    hygiene = ds.get("data_hygiene") if isinstance(ds.get("data_hygiene"), Mapping) else {}
    ranked = list(batch.get("ranked_accounts") or [])
    scoring_rules = list(batch.get("scoring_rules") or [])
    planned_catalog = list(batch.get("planned_catalog") or [])
    crm = list(batch.get("combined_crm_actions") or model.get("crm_actions") or [])
    vendor_js = vendor_path.read_text(encoding="utf-8") if vendor_path.exists() else ""

    names = [str(a.get("short_name") or a.get("enterprise") or "-") for a in ranked]
    # 4 Offline ECharts SVGs for Multi-Account Batch Leads Mode
    charts: List[str] = [
        _chart_block(
            "多客户原始增长分 vs 信用修正后最终得分（0-100分）",
            "bar",
            {
                "type": "bar",
                "names": names,
                "series": [
                    {"name": "原始增长分（四维）", "data": [int(a.get("raw_score") or 0) for a in ranked], "color": "#0284c7"},
                    {"name": "信用修正后最终分", "data": [int(a.get("final_score") or 0) for a in ranked], "color": "#0b3768"},
                ],
            },
        ),
        _chart_block(
            "招采及拟建、招聘、云服务投入、融资及公开榜单记录",
            "radar",
            {
                "type": "radar",
                "indicators": [
                    {"name": "招采拟建(35)", "max": 35},
                    {"name": "人才扩张(25)", "max": 25},
                    {"name": "云资产(20)", "max": 20},
                    {"name": "融资与公开榜单(20)", "max": 20},
                ],
                "series": [
                    {
                        "name": str(a.get("short_name") or a.get("enterprise")),
                        "value": [
                            int((a.get("sub_scores") or {}).get("bidding_planned") or 0),
                            int((a.get("sub_scores") or {}).get("hiring_expansion") or 0),
                            int((a.get("sub_scores") or {}).get("cloud_digital") or 0),
                            int((a.get("sub_scores") or {}).get("capital_momentum") or 0),
                        ],
                    }
                    for a in ranked[:5]
                ],
            },
        ),
        _chart_block(
            "核心增长信号体量横向对标（拟建项目 / 有效云域名 / 权威榜单）",
            "bar",
            {
                "type": "bar",
                "names": names,
                "series": [
                    {"name": "母公司拟建项目(条)", "data": [int(a.get("planned_total") or 0) for a in ranked], "color": "#059669"},
                    {"name": "有效云域名(个)", "data": [int(a.get("effective_domains") or 0) for a in ranked], "color": "#0284c7"},
                    {"name": "权威榜单(项)", "data": [int(a.get("rankings_count") or 0) for a in ranked], "color": "#d97706"},
                ],
            },
        ),
        _chart_block(
            "近12个月风险与此前信用记录对比",
            "bar",
            {
                "type": "bar",
                "names": names,
                "series": [
                    {"name": "近12月活跃风险项", "data": [int(a.get("current_risk_count") or 0) for a in ranked], "color": "#d97706"},
                    {"name": "近12月新增执行", "data": [int(a.get("current_enforcement_count") or 0) for a in ranked], "color": "#dc2626"},
                    {"name": "12月前历史风险项(背景)", "data": [int(a.get("historical_risk_count") or 0) for a in ranked], "color": "#64748b"},
                ],
            },
        ),
    ]
    charts_html = f'<div class="chart-grid">{"".join(charts)}</div>'

    hygiene_html = (
        f'<div class="hygiene-bar"><strong>数据核查：</strong>{_esc(hygiene.get("summary_text"))}</div>'
        if hygiene.get("summary_text")
        else ""
    )

    tot_planned = sum(int(a.get("planned_total") or 0) for a in ranked)
    tot_jobs = sum(int(a.get("current_jobs") or 0) for a in ranked)
    tot_domains = sum(int(a.get("effective_domains") or 0) for a in ranked)
    redline_cnt = sum(1 for a in ranked if int(a.get("severe_redline_count") or 0) > 0)
    top_acc = ranked[0] if ranked else {}
    top_names = "、".join(a.get("short_name") or a.get("enterprise") or "-" for a in ranked if a.get("rank") == 1)
    kpi_html = (
        '<div class="kpi-grid">'
        f'<div class="kpi"><div class="kl">各类跟进安排</div><div class="kv">优先跟进 {int(batch.get("p0_count") or 0)} 家 · 重点跟进 {int(batch.get("p1_count") or 0)} 家 · 常规跟进或暂缓 {int(batch.get("p2_count") or 0)} 家</div></div>'
        f'<div class="kpi"><div class="kl">优先核查客户</div><div class="kv">{_esc(top_names or "-")}（{_esc(top_acc.get("final_score", 0))} 分）</div></div>'
        f'<div class="kpi"><div class="kl">跨主体拟建 / 在招总量</div><div class="kv">拟建 {tot_planned} 条 · 在招 {tot_jobs:,} 岗</div></div>'
        f'<div class="kpi"><div class="kl">云域名与重大信用风险</div><div class="kv">域名 {tot_domains} 个 · 建议暂缓 {redline_cnt} 家</div></div>'
        '</div>'
    )

    sections: List[str] = []

    # 1. Priority Matrix Table
    if ranked:
        tr = "".join(
            f'<tr>'
            f'<td><strong>No.{_esc(a.get("rank"))}</strong></td>'
            f'<td><strong>{_esc(a.get("enterprise"))}</strong></td>'
            f'<td>{_priority_badge(str(a.get("priority_tier") or ""))}</td>'
            f'<td><strong>{_esc(a.get("final_score"))}</strong> <span class="muted">（增长 {_esc(a.get("raw_score"))} / 信用 {_esc(a.get("credit_adj"))}）</span></td>'
            f'<td>{_esc(a.get("credit_gate_status"))}</td>'
            f'<td>{_esc(a.get("primary_hook"))}</td>'
            f'</tr>'
            for a in ranked
        )
        sections.append(
            f'<section class="card"><div class="panel-title">各企业评分与跟进安排（共 {len(ranked)} 家）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>排序</th><th>目标企业</th><th>优先级</th><th>综合得分（构成）</th><th>信用风险核查及评分调整</th><th>客户跟进建议</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # 2. 4-Signal Quantitative Benchmark Table
    if ranked:
        tr = "".join(
            f'<tr>'
            f'<td><strong>{_esc(a.get("short_name"))}</strong></td>'
            f'<td><strong>{_esc((a.get("sub_scores") or {}).get("bidding_planned", 0))}</strong>/35<div class="subcell">拟建 {_esc(a.get("planned_total"))}｜买方招标 {_esc(a.get("buyer_bid_count"))}｜标讯 {_esc(a.get("bid_total"))}</div></td>'
            f'<td><strong>{_esc((a.get("sub_scores") or {}).get("hiring_expansion", 0))}</strong>/25<div class="subcell">在招 {_esc(a.get("current_jobs"))} 岗｜{_esc(a.get("cities_count"))} 城｜{_esc(a.get("hiring_keywords"))}</div></td>'
            f'<td><strong>{_esc((a.get("sub_scores") or {}).get("cloud_digital", 0))}</strong>/20<div class="subcell">域名 {_esc(a.get("effective_domains"))}｜{_esc(a.get("cloud_spend"))}｜{_esc(a.get("cloud_servers"))}</div></td>'
            f'<td><strong>{_esc((a.get("sub_scores") or {}).get("capital_momentum", 0))}</strong>/20<div class="subcell">榜单 {_esc(a.get("rankings_count"))}｜融资 {_esc(a.get("financing_count"))}｜{_esc(a.get("staff_scale"))}</div></td>'
            f'<td><strong>{_esc(a.get("raw_score"))}</strong></td>'
            f'</tr>'
            for a in ranked
        )
        sections.append(
            '<section class="card"><div class="panel-title">四维增长信号横向量化对标明细</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>主体</th><th>招采与拟建(35分)</th><th>人才扩张(25分)</th><th>云资产投入(20分)</th><th>资本与榜单(20分)</th><th>增长总分</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # 3. Dual-Track Risk Credit-Gate Comparison Table
    if ranked:
        tr = "".join(
            f'<tr>'
            f'<td><strong>{_esc(a.get("enterprise"))}</strong></td>'
            f'<td><span class="badge {"badge-risk" if int(a.get("severe_redline_count") or 0) > 0 else "badge-p0"}">红线 {_esc(a.get("severe_redline_count", 0))} 项</span></td>'
            f'<td><strong>{_esc(a.get("current_risk_count", 0))} 项</strong>（近12月新增执行 {_esc(a.get("current_enforcement_count", 0))} 条）</td>'
            f'<td>{_esc(a.get("historical_risk_count", 0))} 项（历史执行 {_esc(a.get("historical_enforcement_count", 0))} 条 · 0扣分）</td>'
            f'<td><strong>{_esc(a.get("credit_adj", 0))} 分</strong></td>'
            f'<td>{_esc(a.get("credit_gate_action"))}</td>'
            f'</tr>'
            for a in ranked
        )
        sections.append(
            '<section class="card"><div class="panel-title">信用风险核查横向对标（当前存续/近12月 vs 12个月前历史）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>目标企业</th><th>失信/限高/异常红线</th><th>当前/近12月活跃风险</th><th>12个月前历史记录（背景参考）</th><th>信用修正</th><th>风控与授信指引</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # 4. Consolidated Cross-Account Planned Projects Catalog
    if planned_catalog:
        tr = "".join(
            f'<tr>'
            f'<td><strong>{_esc(p.get("short_name"))}</strong></td>'
            f'<td>{_priority_badge(str(p.get("priority_tier") or ""))}</td>'
            f'<td><strong>{_esc(p.get("title"))}</strong></td>'
            f'<td>{_esc(p.get("date"))}</td>'
            f'<td>{_esc(p.get("region"))}</td>'
            f'</tr>'
            for p in planned_catalog[:16]
        )
        sections.append(
            f'<section class="card"><div class="panel-title">各企业优先核查的拟建项目（精选 {min(16, len(planned_catalog))} 条）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>所属企业</th><th>客户优先级</th><th>拟建项目名称（买方前置需求）</th><th>备案/发布日期</th><th>所在区域</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # 5. Scoring Rules Disclosure
    if scoring_rules:
        tr = "".join(
            f'<tr><td><strong>{_esc(r.get("dimension"))}</strong></td><td><span class="badge">{_esc(r.get("weight"))}</span></td><td>{_esc(r.get("basis"))}</td></tr>'
            for r in scoring_rules
        )
        sections.append(
            '<section class="card"><div class="panel-title">客户评分及信用调整规则</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>评估维度</th><th>权重/规则</th><th>客观证据依据与扣分标准</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # 6. Multi-Account CRM Sales Playbook Table (with filter + CSV export)
    crm_section_html = ""
    if crm:
        init_rows = "".join(
            f'<tr data-acc="{_esc(x.get("account") or "")}" data-pri="{_esc(x.get("priority") or "P1")}">'
            f'<td><strong>{_esc(x.get("id"))}</strong></td>'
            f'<td>{_priority_badge(str(x.get("priority") or "P1"))}</td>'
            f'<td><span class="badge">{_esc(x.get("track"))}</span></td>'
            f'<td>{_esc(x.get("clue"))}</td>'
            f'<td>{_esc(x.get("owner_action"))}</td>'
            f'<td><select class="crm-st"><option>待研判</option><option>已建档核验</option><option>联系中</option><option>暂缓跟进</option></select></td>'
            f'</tr>'
            for x in crm
        )
        acc_opts = "".join(f'<option value="{_esc(a.get("enterprise"))}">{_esc(a.get("short_name"))}</option>' for a in ranked)
        crm_section_html = (
            f'<section class="card"><div class="panel-title">各企业跟进计划清单（{len(crm)} 项）</div>'
            '<div class="filter-bar">'
            '<label>按企业筛选：<select id="fltAcc"><option value="">全部目标企业</option>' + acc_opts + '</select></label>'
            '<label>按优先级：<select id="fltPri"><option value="">全部层级</option><option value="P0">优先跟进</option><option value="P1">重点跟进</option><option value="P2">常规跟进或暂缓</option></select></label>'
            '</div>'
            '<div style="overflow-x:auto;"><table id="crmTbl"><thead><tr><th>编号</th><th>层级</th><th>跟进事项</th><th>公开事实线索</th><th>定制跟进动作</th><th>状态</th></tr></thead>'
            f'<tbody>{init_rows}</tbody></table></div></section>'
        )

    crm_json = json.dumps({"subject": model.get("subject_name"), "crm": [dict(x, priority_label=priority_label(x.get("priority") or "P1")) for x in crm]}, ensure_ascii=False).replace("</", "<\\/")
    return _assemble_html_shell(
        title=f"{model.get('subject_name')} · 客户跟进顺序与信用核查",
        h1=f"{model.get('subject_name')}",
        sub=f"排序分布：{model.get('verdict_level')} ｜ 主体确认：{model.get('confirm_reason')}",
        banner_note=f"{model.get('banner_note')} {model.get('methodology_note')}",
        hygiene_html=hygiene_html,
        kpi_html=kpi_html,
        charts_html=charts_html,
        body_sections="".join(sections),
        crm_section_html=crm_section_html,
        crm_json=crm_json,
        vendor_js=vendor_js,
        vendor_path=vendor_path,
        has_batch_filters=True,
    )


def _assemble_html_shell(
    *,
    title: str,
    h1: str,
    sub: str,
    banner_note: str,
    hygiene_html: str,
    kpi_html: str,
    charts_html: str,
    body_sections: str,
    crm_section_html: str,
    crm_json: str,
    vendor_js: str,
    vendor_path: pathlib.Path,
    has_batch_filters: bool = False,
) -> str:
    filter_js = """
(function(){
  var fa=document.getElementById('fltAcc'), fp=document.getElementById('fltPri');
  function applyFlt(){
    var av=fa?fa.value:'', pv=fp?fp.value:'';
    document.querySelectorAll('#crmTbl tbody tr').forEach(function(tr){
      var okA=!av||tr.getAttribute('data-acc')===av;
      var okP=!pv||tr.getAttribute('data-pri')===pv;
      tr.style.display=(okA&&okP)?'':'none';
    });
  }
  if(fa) fa.onchange=applyFlt;
  if(fp) fp.onchange=applyFlt;
})();
""" if has_batch_filters else ""

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title)}</title>
<style>
:root{{--bg:#f4f7fb;--card:#fff;--ink:#0f172a;--muted:#475569;--navy:#0b3768;--accent:#0284c7;--border:#dbe3ef;--amber-bg:#fef3c7;--amber-fg:#92400e;--badge:#e8f1fa;--badge-fg:#0b3768;}}
body.theme-dark{{--bg:#0b1220;--card:#111a2e;--ink:#e2e8f0;--muted:#94a3b8;--navy:#1e3a5f;--accent:#38bdf8;--border:#24324d;--amber-bg:#3b2d12;--amber-fg:#fcd34d;--badge:#1b2c48;--badge-fg:#93c5fd;}}
*{{box-sizing:border-box;}}body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;line-height:1.55;}}
.topbar{{background:var(--navy);color:#fff;padding:18px 28px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;}}
.topbar h1{{margin:0;font-size:20px;}} .topbar .sub{{font-size:12px;opacity:.88;margin-top:4px;}}
.actions{{display:flex;gap:8px;flex-wrap:wrap;}}
.btn{{border:1px solid rgba(255,255,255,.3);background:rgba(255,255,255,.12);color:#fff;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:12px;}}
.wrap{{max-width:1320px;margin:0 auto;padding:20px;display:flex;flex-direction:column;gap:16px;}}
.notice{{background:var(--amber-bg);color:var(--amber-fg);border-left:4px solid #d97706;padding:10px 14px;border-radius:8px;font-size:12.5px;}}
.hygiene-bar{{background:var(--card);border:1px solid var(--border);border-left:4px solid var(--accent);padding:10px 14px;border-radius:8px;font-size:12.5px;}}
.kpi-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;}}
.kpi{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px 14px;}}
.kl{{font-size:11.5px;color:var(--muted);}} .kv{{font-size:15.5px;font-weight:700;color:var(--navy);margin-top:4px;}}
body.theme-dark .kv{{color:var(--accent);}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:16px;}}
.panel-title{{font-weight:700;color:var(--navy);font-size:14px;margin-bottom:10px;border-bottom:2px solid var(--border);padding-bottom:6px;}}
body.theme-dark .panel-title{{color:var(--accent);}}
.chart-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;}}
@media (max-width:900px){{.chart-grid{{grid-template-columns:1fr;}}}}
.chart-card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px;}}
.chart-canvas{{width:100%;height:290px;}}
table{{width:100%;border-collapse:collapse;font-size:12px;}} th{{background:var(--navy);color:#fff;text-align:left;padding:8px 10px;}}
td{{padding:8px 10px;border-bottom:1px solid var(--border);vertical-align:top;}}
.subcell{{font-size:11px;color:var(--muted);margin-top:3px;}}
.muted{{color:var(--muted);font-size:11px;}}
select{{padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--card);color:var(--ink);font-size:12px;}}
.filter-bar{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:10px;font-size:12px;color:var(--muted);align-items:center;}}
.badge{{display:inline-block;padding:2px 8px;border-radius:999px;background:var(--badge);color:var(--badge-fg);font-size:11px;font-weight:600;white-space:nowrap;}}
.badge-p0{{background:#dcfce7;color:#166534;}}
.badge-p1{{background:#e0f2fe;color:#0369a1;}}
.badge-p2{{background:#fef3c7;color:#92400e;}}
.badge-risk{{background:#fee2e2;color:#b91c1c;}}
@media print{{.actions,.filter-bar{{display:none !important;}}.chart-grid{{grid-template-columns:repeat(2,minmax(0,1fr)) !important;}}}}
</style>
</head>
<body>
<header class="topbar">
  <div>
    <h1>{_esc(h1)}</h1>
    <div class="sub">{_esc(sub)}</div>
  </div>
  <div class="actions">
    <button class="btn" id="btnTheme" type="button">切换显示主题</button>
    <button class="btn" id="btnCsv" type="button">导出 CRM 跟进表 CSV</button>
    <button class="btn" onclick="window.print()" type="button">打印 / 存PDF</button>
  </div>
</header>
<main class="wrap">
  <div class="notice"><strong>使用说明：</strong>{_esc(banner_note)}</div>
  {hygiene_html}
  {kpi_html}
  {charts_html}
  {body_sections}
  {crm_section_html}
</main>
<script>
const BO_DATA = {crm_json};
document.getElementById('btnTheme').onclick=()=>document.body.classList.toggle('theme-dark');
document.getElementById('btnCsv').onclick=()=>{{
  const head=['编号','优先级','跟进事项','公开线索','建议核验动作'];
  const lines=[head.join(',')].concat(BO_DATA.crm.map(x=>[x.id,x.priority_label,x.track,x.clue,x.owner_action].map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(',')));
  const blob=new Blob(['\\uFEFF'+lines.join('\\n')],{{type:'text/csv;charset=utf-8;'}});
  const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download=(BO_DATA.subject||'目标企业')+'_B2B商机跟进CRM.csv'; a.click();
}};
{filter_js}
</script>
<script>{vendor_js}</script>
<script>
(function(){{
  if(typeof echarts==='undefined'||typeof handaasChartOption!=='function') return;
  document.querySelectorAll('.chart-frame').forEach(function(frame){{
    var el=frame.querySelector('.chart-canvas'); if(!el) return;
    try{{var spec=JSON.parse(el.getAttribute('data-spec')||'{{}}');var opt=handaasChartOption(spec);if(!opt)return;var ch=echarts.init(el,null,{{renderer:'svg'}});ch.setOption(opt);frame.setAttribute('data-chart-state','ready');var st=frame.querySelector('.chart-status');if(st)st.textContent='交互视图已就绪';}}catch(e){{}}
  }});
}})();
</script>
</body>
</html>"""
    return embed_static_charts(html_doc, vendor_path)


def render_bizopp_board_html(payload: Mapping[str, Any]) -> str:
    """Render offline interactive B2B Opportunity Leads, Credit Guard & CRM Follow-up Board HTML."""
    core = payload.get("core_analysis") or {}
    ds = payload.get("data_source") or {}
    model = core.get("bizopp_crm") or build_bizopp_model(
        payload, dry_run=bool(ds.get("dry_run"))
    )
    vendor_path = pathlib.Path(__file__).resolve().parents[1] / "assets" / "vendor" / "echarts.min.js"

    batch = core.get("batch_leads") if isinstance(core.get("batch_leads"), Mapping) else None
    if batch and batch.get("ranked_accounts"):
        return _render_batch_board(payload, model, batch, vendor_path)

    forensics = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    ds_enabled = ds.get("enabled_modules") or {}
    deep_probe_enabled = bool(
        forensics.get("deep_probe_enabled")
        if "deep_probe_enabled" in forensics
        else ds_enabled.get("deep_probe_enabled", bool(forensics.get("subsidiary_probes")))
    )
    hygiene = ds.get("data_hygiene") if isinstance(ds.get("data_hygiene"), Mapping) else {}
    kpis = forensics.get("summary_kpis") if isinstance(forensics.get("summary_kpis"), Mapping) else {}
    risk_dual = payload.get("risk_dual_track") if isinstance(payload.get("risk_dual_track"), Mapping) else (forensics.get("risk_dual_track") or {})
    vendor_js = vendor_path.read_text(encoding="utf-8") if vendor_path.exists() else ""

    # 4 Offline ECharts SVGs for Single-Account Mode
    charts: List[str] = []
    # Chart 1: Signal Structure Bar
    counts_bar = [
        ("母公司拟建项目", float(kpis.get("planned_total") or len(model.get("planned_leads") or []))),
        ("买方招标样本", float(kpis.get("buyer_bid_count") or len(model.get("procurement_leads") or []))),
        ("扩张触点维度", float(len(model.get("expansion_signals") or []))),
        ("子公司拟建命中", float(kpis.get("subsidiary_planned_hits") or 0)),
        ("CRM跟进动作", float(len(model.get("crm_actions") or []))),
    ]
    charts.append(
        _chart_block(
            "多维商机信号与跟进动作结构（项）",
            "bar",
            {"type": "bar", "orient": "h", "names": [x[0] for x in counts_bar][::-1], "values": [x[1] for x in counts_bar][::-1]},
        )
    )

    # Chart 2: Annual Bidding Trend Line (or Resonance Domain Coverage fallback)
    win_trends = [x for x in (forensics.get("win_trends") or []) if isinstance(x, Mapping) and x.get("year")]
    if len(win_trends) >= 2:
        charts.append(
            _chart_block(
                "年度公开中标/标讯活跃趋势（条）",
                "line",
                {
                    "type": "line",
                    "area": True,
                    "x": [str(x["year"]) for x in win_trends],
                    "series": [{"name": "公开标讯/中标数", "data": [int(x.get("count") or 0) for x in win_trends]}],
                },
            )
        )
    else:
        qr = ds.get("quality_report") or {}
        cov = int(qr.get("coverage_pct") or 0)
        charts.append(
            _chart_block(
                "商机多域数据覆盖度",
                "gauge",
                {"type": "gauge", "value": cov, "max": 100, "level": f"覆盖 {cov}%"},
            )
        )

    # Chart 3: Sentiment Donut Pie
    sent = model.get("sentiment") or {}
    if sent:
        charts.append(
            _chart_block(
                "舆情情感分布（负面线索单列核验）",
                "pie",
                {"type": "pie", "donut": True, "data": [{"name": k, "value": v} for k, v in sent.items()]},
            )
        )

    # Chart 4: Dual-Track Risk Split Grouped Bar (Current/Recent-12m vs Historical)
    r_dims = risk_dual.get("dimensions") if isinstance(risk_dual, Mapping) and isinstance(risk_dual.get("dimensions"), Mapping) else {}
    dim_labels_map = [
        ("enforcement", "被执行人"),
        ("judgments", "裁判文书"),
        ("court_hearings", "开庭公告"),
        ("penalties", "行政处罚"),
        ("anomalies", "经营异常"),
    ]
    r_cats: List[str] = []
    r_cur: List[int] = []
    r_hist: List[int] = []
    for dk, dcn in dim_labels_map:
        dobj = r_dims.get(dk)
        if isinstance(dobj, Mapping):
            r_cats.append(dcn)
            r_cur.append(int(dobj.get("current") or 0))
            r_hist.append(int(dobj.get("historical") or 0))
    if not r_cats:
        r_cats = ["当前/近12月风险项", "12个月前历史风险项"]
        r_cur = [int(risk_dual.get("current_count") or 0), 0]
        r_hist = [0, int(risk_dual.get("historical_count") or 0)]
    charts.append(
        _chart_block(
            "近12个月新增风险与此前信用记录",
            "bar",
            {
                "type": "bar",
                "names": r_cats,
                "series": [
                    {"name": "当前存续/近12月新增", "data": r_cur, "color": "#dc2626"},
                    {"name": "12个月前历史(背景参考)", "data": r_hist, "color": "#64748b"},
                ],
            },
        )
    )
    charts_html = f'<div class="chart-grid">{"".join(charts)}</div>'

    hygiene_html = (
        f'<div class="hygiene-bar"><strong>数据核查：</strong>{_esc(hygiene.get("summary_text"))}</div>'
        if hygiene.get("summary_text")
        else ""
    )

    # KPI strip
    kpi_cards: List[str] = []
    if kpis:
        kpi_cards.append(f'<div class="kpi"><div class="kl">已查到记录的经营活动</div><div class="kv">{_esc(kpis.get("resonance_level", "-"))}</div></div>')
        kpi_cards.append(f'<div class="kpi"><div class="kl">母体拟建 / 买方招标</div><div class="kv">拟建 {_esc(kpis.get("planned_total", 0))} 条 · 买方标 {_esc(kpis.get("buyer_bid_count", 0))} 条</div></div>')
        kpi_cards.append(f'<div class="kpi"><div class="kl">信用风险核查</div><div class="kv">近12月 {_esc(kpis.get("current_risk_count", 0))} 项 / 历史 {_esc(kpis.get("historical_risk_count", 0))} 项</div></div>')
        if deep_probe_enabled:
            kpi_cards.append(f'<div class="kpi"><div class="kl">子公司标讯与拟建</div><div class="kv">{_esc(kpis.get("probed_subsidiaries", 0))} 家 / 拟建 {_esc(kpis.get("subsidiary_planned_hits", 0))} 条</div></div>')
    kpi_html = f'<div class="kpi-grid">{"".join(kpi_cards)}</div>' if kpi_cards else ""

    sections: List[str] = []

    # Planned Projects & Buyer Tenders (Strictly separated from supplier wins!)
    planned_top = list(forensics.get("planned_projects_top") or [])
    if planned_top:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("title"))}</strong></td><td>{_esc(x.get("date"))}</td>'
            f'<td>{_esc(x.get("region"))}</td><td>{_esc(x.get("content"))}</td></tr>'
            for x in planned_top[:10]
        )
        sections.append(
            f'<section class="card"><div class="panel-title">母公司拟建项目招标前采购清单（已披露 {kpis.get("planned_total", len(planned_top))} 条 · 展示最新 {min(10, len(planned_top))} 条）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>拟建项目名称</th><th>立项/发布日期</th><th>所在区域</th><th>项目内容摘要</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    buyer_bids = list(forensics.get("buyer_bids_top") or [])
    if buyer_bids:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("title"))}</strong></td><td><span class="badge badge-p0">{_esc(x.get("role"))}</span></td>'
            f'<td>{_esc(x.get("date"))}</td><td>{_esc(x.get("amount"))}</td><td>{_esc(x.get("region"))}</td><td>{_esc(x.get("subjects"))}</td></tr>'
            for x in buyer_bids[:10]
        )
        sections.append(
            f'<section class="card"><div class="panel-title">买方公开招标采购记录（展示 {min(len(buyer_bids), 10)} / {len(buyer_bids)} 条）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>招标项目名称</th><th>角色</th><th>发布日期</th><th>披露金额</th><th>区域</th><th>采购标的</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    supplier_bids = list(forensics.get("supplier_bids_top") or [])
    if supplier_bids:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("title"))}</strong></td><td><span class="badge">{_esc(x.get("role"))}（非买方）</span></td>'
            f'<td>{_esc(x.get("date"))}</td><td>{_esc(x.get("amount"))}</td><td>{_esc(x.get("buyer"))}</td><td>{_esc(x.get("subjects"))}</td></tr>'
            for x in supplier_bids[:8]
        )
        sections.append(
            f'<section class="card"><div class="panel-title">供方中标及中标候选记录（展示 {min(len(supplier_bids), 8)} / {len(supplier_bids)} 条）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>中标项目名称</th><th>角色标注</th><th>发布日期</th><th>披露金额</th><th>采购甲方</th><th>中标标的</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # Resonance matrix
    res_rows = list(forensics.get("resonance_matrix") or [])
    if res_rows:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("signal_domain"))}</strong></td><td><span class="badge">{_esc(x.get("hit_status"))}</span></td>'
            f'<td>{_esc(x.get("evidence"))}</td><td>{_esc(x.get("boundary"))}</td></tr>'
            for x in res_rows
        )
        sections.append(
            '<section class="card"><div class="panel-title">商机线索对照（基于客观公开记录）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>事项类别</th><th>命中状态</th><th>清洗后事实证据</th><th>口径边界</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # Timeline
    tl_rows = list(forensics.get("buying_window_timeline") or [])
    if tl_rows:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("period"))}</strong></td><td><span class="badge">{_esc(x.get("domain"))}</span></td>'
            f'<td>{_esc(x.get("event"))}</td><td>{_esc(x.get("note"))}</td></tr>'
            for x in tl_rows
        )
        sections.append(
            f'<section class="card"><div class="panel-title">经营与采购事项时间线（{len(tl_rows)} 条）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>时间</th><th>事项类别</th><th>事件摘要</th><th>核验提示</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # Entry angles
    ea_rows = list(forensics.get("entry_angles") or [])
    if ea_rows:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("angle"))}</strong></td><td>{_esc(x.get("trigger_basis"))}</td>'
            f'<td>{_esc(x.get("suggested_action"))}</td><td>{_esc(x.get("non_fabrication_guard"))}</td></tr>'
            for x in ea_rows
        )
        sections.append(
            f'<section class="card"><div class="panel-title">客观销售切入视角映射（{len(ea_rows)} 项）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>切入视角</th><th>事实依据</th><th>建议验证动作</th><th>合规防线</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # Subsidiary probe section (STRICTLY hidden when deep_probe_enabled is False)
    if deep_probe_enabled and forensics:
        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            sp_tr = "".join(
                f'<tr><td><strong>{_esc(x.get("name"))}</strong></td><td>{_esc(x.get("relation"))} ({_esc(x.get("ratio"))})</td>'
                f'<td>{_esc(x.get("bid_total"))}</td><td><strong>{_esc(x.get("planned_total"))}</strong></td>'
                f'<td><span class="badge">{_esc(x.get("hitech_status"))}</span></td><td>{_esc(x.get("latest_planned_project"))}</td></tr>'
                for x in sub_probes
            )
            sections.append(
                f'<section class="card"><div class="panel-title">重点子公司标讯、拟建项目与高新资质核查（已核查 {len(sub_probes)} 家主体）</div>'
                '<div style="overflow-x:auto;"><table><thead><tr><th>核查主体</th><th>股权关系</th><th>标讯数</th><th>拟建项目</th><th>高新资质</th><th>最新拟建项目线索</th></tr></thead>'
                f'<tbody>{sp_tr}</tbody></table></div></section>'
            )

    # Populated CRM Follow-Up Action Table (NEVER emits empty <tbody>)
    crm = list(model.get("crm_actions") or [])
    crm_section_html = ""
    if crm:
        init_rows = "".join(
            f'<tr><td><strong>{_esc(x.get("id"))}</strong></td><td>{_priority_badge(str(x.get("priority") or "P1"))}</td>'
            f'<td><span class="badge">{_esc(x.get("track"))}</span></td>'
            f'<td>{_esc(x.get("clue"))}</td><td>{_esc(x.get("owner_action"))}</td>'
            f'<td><select class="crm-st"><option>待研判</option><option>已建档核验</option><option>联系中</option><option>暂缓跟进</option></select></td></tr>'
            for x in crm
        )
        crm_section_html = (
            f'<section class="card"><div class="panel-title">销售跟进清单（{len(crm)} 项）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>编号</th><th>优先级</th><th>跟进事项</th><th>公开线索</th><th>核验/建档动作</th><th>跟进状态</th></tr></thead>'
            f'<tbody>{init_rows}</tbody></table></div></section>'
        )

    crm_json = json.dumps({"subject": model.get("subject_name"), "crm": [dict(x, priority_label=priority_label(x.get("priority") or "P1")) for x in crm]}, ensure_ascii=False).replace("</", "<\\/")
    return _assemble_html_shell(
        title=f"{model.get('subject_name')} · B2B商机研判与行动看板",
        h1=f"{model.get('subject_name')} · 商机线索与信用核查",
        sub=f"定性：{model.get('verdict_level')} ｜ 确认：{model.get('confirm_reason')}",
        banner_note=f"{model.get('banner_note')} {model.get('methodology_note')}",
        hygiene_html=hygiene_html,
        kpi_html=kpi_html,
        charts_html=charts_html,
        body_sections="".join(sections),
        crm_section_html=crm_section_html,
        crm_json=crm_json,
        vendor_js=vendor_js,
        vendor_path=vendor_path,
        has_batch_filters=False,
    )
