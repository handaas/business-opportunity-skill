"""Validate buyer-side demand and credit evidence against the reporting date."""

from __future__ import annotations

from datetime import date


def _count(value):
    text = str(value).replace(",", "").strip()
    return int(text) if text.isdecimal() else None


def _date(value):
    try:
        return date.fromisoformat(value[:10]) if isinstance(value, str) else None
    except ValueError:
        return None


def _batch(data, core):
    scores = {}
    for row in core.get("batch_priority_matrix") or []:
        name = row.get("目标企业")
        score = _count(row.get("综合得分"))
        if name and score is not None:
            scores[name] = score
    if not scores:
        return ["先核验各客户发包主体、近期采购计划与执行状态，再安排跟进顺序。"]

    top_score = max(scores.values())
    leaders = [name for name, score in scores.items() if score == top_score]
    reference = _date((data.get("data_source") or {}).get("generated_at"))
    newest = _newest_projects(core, reference)
    pending = []
    dated_gaps = []
    for name in leaders:
        day = newest.get(name)
        if not day:
            pending.append(name)
        elif (reference - day).days > 365:
            dated_gaps.append(f"{name}（{day.isoformat()}）")
    ranking = "、".join(leaders)
    tied = "并列" if len(leaders) > 1 else ""
    lines = [f"{ranking}以 {top_score} 分{tied}进入优先核查，跟进先后以最新采购计划和发包节点确认结果为准。"]
    recent = {
        row.get("目标企业"): _count(row.get("近12月新增执行"))
        for row in core.get("batch_risk_credit_gate") or []
    }
    credit_actions = [
        f"{name}需核验近12个月执行明细中的 {recent[name]} 条记录" if recent.get(name)
        else f"{name}需补核近期执行状态"
        for name in leaders if recent.get(name) is None or recent[name] > 0
    ]
    gaps = []
    if dated_gaps:
        gaps.append("、".join(dated_gaps) + "的最新可见拟建立项已超过一年，先确认项目是否仍在采购计划")
    if pending:
        gaps.append("、".join(pending) + "缺少可定位日期的拟建明细，需补核发包时间")
    if credit_actions:
        gaps.append("授信前" + "，".join(credit_actions))
    if gaps:
        lines.append("。".join(gaps) + "。")
    return lines


def _direct(data, core):
    probe = core.get("bizopp_forensics") or {}
    models = probe.get("planned_projects_top") or []
    tenders = probe.get("buyer_bids_top") or []
    reference = _date((data.get("data_source") or {}).get("generated_at"))
    pairs = []
    for project in models:
        title = str(project.get("title") or "").strip()
        filed = _date(project.get("date"))
        if not title or title == "-" or not filed:
            continue
        for tender in tenders:
            announced = _date(tender.get("date"))
            if (
                tender.get("role") == "招标"
                and title == str(tender.get("title") or "").strip()
                and announced and filed <= announced
                and (reference is None or announced <= reference)
            ):
                pairs.append((announced, filed, title))
    if pairs:
        announced, filed, title = max(pairs)
        procurement = (
            f"拟建记录显示「{title}」立项于 {filed.isoformat()}，同名买方招标记录发表于 {announced.isoformat()}。"
            "先核对项目编号、发包主体和当前采购阶段，再安排对接。"
        )
    elif models or tenders:
        procurement = "拟建和买方招标线索尚未形成可确认的同一项目进度，先向项目方核对项目编号、发包时间和采购阶段。"
    else:
        procurement = "缺少可定位的买方项目明细，优先核实采购计划和发包单位。"

    risk = data.get("risk_dual_track") or {}
    enforcement = (risk.get("dimensions") or {}).get("enforcement") or {}
    recent = _count(enforcement.get("current"))
    lines = [procurement]
    if recent:
        day = _date(enforcement.get("latest_current"))
        latest = f"（最近一条 {day.isoformat()}）" if day else ""
        lines.append(
            f"信用侧在公开明细中识别到近12个月被执行记录 {recent:,} 条{latest}，授信前核实执行及结案状态。"
        )
    elif recent is None:
        lines.append("近期执行状态待补核，报出授信账期前应确认执行及结案凭证。")
    return lines


def fusion_findings(data: dict) -> list[str]:
    report_type = data.get("report_type")
    if report_type not in {"business_opportunity_direct", "business_opportunity_batch_leads"}:
        return []
    if (data.get("data_source") or {}).get("dry_run"):
        return []
    if (data.get("subject") or {}).get("resolved") is not True:
        return ["先核验潜在客户工商主体与项目发包方，再安排销售对接和授信核查。"]

    core = data.get("core_analysis") or {}
    return _batch(data, core) if report_type == "business_opportunity_batch_leads" else _direct(data, core)


def _newest_projects(core, reference):
    newest = {}
    for project in core.get("batch_planned_catalog") or []:
        day = _date(project.get("date"))
        name = project.get("enterprise")
        if name and day and reference and day <= reference and (name not in newest or newest[name] < day):
            newest[name] = day
    return newest


def repair_fusion_caliber(data: dict) -> None:
    """Report equal scores as ties and require status confirmation for old projects."""
    if data.get("report_type") != "business_opportunity_batch_leads":
        return
    core = data.get("core_analysis") or {}
    batch = core.get("batch_leads") or {}
    accounts = batch.get("ranked_accounts") or []
    matrix = core.get("batch_priority_matrix") or []
    scores = {}
    for row in matrix:
        score = _count(row.get("综合得分"))
        if row.get("目标企业") and score is not None:
            scores[row["目标企业"]] = score
    if not scores:
        return
    descending = sorted(scores.values(), reverse=True)
    positions = {name: descending.index(score) + 1 for name, score in scores.items()}
    highest = descending[0]
    leaders = [name for name, score in scores.items() if score == highest]
    names = "、".join(leaders)
    tied = "并列" if len(leaders) > 1 else ""
    headline = f"{names}以 {highest} 分{tied}进入优先核查"
    action = "根据最新采购计划、发包节点及授信核查结果安排跟进"
    recommendation = f"{headline}。{action}。"
    crm = core.get("bizopp_crm") or {}
    reference = _date((data.get("data_source") or {}).get("generated_at"))
    newest = _newest_projects(core, reference)
    inactive = {}
    for name, day in newest.items():
        if (reference - day).days > 365:
            inactive[name] = (
                f"最新可见拟建立项于 {day.isoformat()}。先确认该项目是否仍列入采购计划，核对现行发包安排后再跟进。"
            )
    for row in matrix:
        name = row.get("目标企业")
        if name in positions:
            row["排名"] = positions[name]
        if name in inactive:
            row["核心切入剧本"] = inactive[name]
    for account in accounts:
        name = account.get("enterprise")
        if name in positions:
            account["rank"] = positions[name]
        if name in inactive:
            account["primary_hook"] = inactive[name]
    for actions in (crm.get("crm_actions") or [], batch.get("combined_crm_actions") or []):
        for task in actions:
            name = task.get("account")
            if name in inactive and "核验" not in (task.get("track") or ""):
                task["owner_action"] = inactive[name]
    profile = crm.get("profile_kv") or {}
    if profile and all(account.get("rank") is not None for account in accounts):
        # Reuse the old texts but replace positional prefixes with tied ranks.
        for account in accounts:
            suffix = " " + str(account.get("short_name") or account.get("enterprise") or "")
            source_key = next((key for key in profile if key.startswith("No.") and key.endswith(suffix)), None)
            if source_key:
                target_key = f"No.{account['rank']}{suffix}"
                profile[target_key] = profile.pop(source_key)
    if crm:
        crm["verdict_recommendation"] = recommendation
    verdict = data.get("verdict") or {}
    if verdict:
        verdict.update(recommendation=recommendation, summary=recommendation)
    for key in ("abstract", "summary"):
        if data.get(key):
            data[key] = recommendation
    leader_label = "综合得分最高的客户"
    leader_labels = {"首选攻坚榜首", "优先核查客户", leader_label}
    leader_value = f"{names}（{highest} 分）"
    for metric in data.get("metrics") or []:
        if metric.get("label") in leader_labels:
            metric.update(label=leader_label, value=leader_value, hint=action)
    for record in data.get("representative_records") or []:
        if record.get("维度") in leader_labels:
            record.update(维度=leader_label, 关键记录=leader_value)
    for finding in data.get("synthesized_conclusions") or []:
        layer = finding.get("layer")
        if layer == "多客户商机优先级排序结论":
            old = finding.get("summary_line")
            finding.update(headline=headline, action=action, summary_line=recommendation)
            data["executive_summary"] = [recommendation if s == old else s for s in data.get("executive_summary") or []]
    for insight in data.get("insights") or []:
        feature = insight.get("feature") or ""
        if "多客户商机优先级排序结论" in feature:
            insight["interpretation"] = recommendation
        else:
            for account in accounts:
                short = account.get("short_name")
                if short and f"{short} 商机研判" in feature and account.get("enterprise") in inactive:
                    insight["interpretation"] = inactive[account["enterprise"]]
