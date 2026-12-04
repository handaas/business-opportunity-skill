---
name: business-opportunity-report
description: Use for generating a 商机挖掘报告 (商机挖掘, 销售线索, 客户评估, 商业机会, 销售评估). Directly connects to 6 MCP servers (enterprise / operation / bidding / news / cloudmigration / recruitment), pulls raw data, and runs cross-domain analysis — sales lead matching, digital touchpoints, market reputation, expansion momentum — producing an evidence-bound lead observation report, not an opportunity score or purchase-intent prediction. Trigger when users ask for "商机挖掘", "销售线索", "客户评估", "商业机会", "销售评估". Infer the enterprise name, connect MCPs, cross-analyze, and produce factual metrics, evidence gaps, and a manual-verification boundary.
---

# 商机挖掘报告

## 定位

销售线索 / 商机评估 skill。**直接连接 6 个 MCP server**（工商 / 经营 / 标讯 / 舆情 / 上云 / 招聘），获取多源原始数据，运行**跨维度交叉分析**与 L3/L4 深度取证。**按需关闭的可选模块（如 `--no-deep-probe`）必须在 Excel、HTML 看板与 Markdown 速报中彻底隐藏，严禁出现“未启用”空壳。**

## 分析前需求澄清（表单点选，内置猜想）

若用户仅给出企业名或宽泛商机挖掘意图，**在发起任何计费 MCP 调用前先执行一轮轻量表单澄清**（优先调用 `ask_question` 交互表单，每题首项预填基于企业与场景推导的 `(推荐)` 猜想，用户直接点选即可；若用户已明确全部参数或指示“按默认全量直接跑”，则直接采纳 `(推荐)` 跳过）：

1. **商机挖掘核心目标（单选）**：`全维度商机线索与 Trigger Event 共振研判（含重点子公司穿透）(推荐)` / `仅看买方采购侧线索与扩张触点（快筛）` / `以生态合作与联合投标视角核查历史标讯`
2. **可选深度穿透模块（多选，未选模块交付物直接隐藏）**：
   - `L4 跨标讯/资质 MCP 穿透重点子公司标讯、拟建项目与高新资质 (推荐)` → 未选传 `--no-deep-probe`
3. **穿透与分页预算（单选）**：`重点子公司 Top 10 + 明细单页预算 (推荐)` / `重点子公司 Top 20 + 明细 3 页（--probe-top 20 --max-pages 3）` / `仅本企 L3 信号共振（关闭 L4，传 --no-deep-probe）`

- **采样分页预算（单选，按需控制计费与统计置信度）**：`快速 1 页（默认初筛，--max-pages 1）` / `标准 5 页（推荐，兼顾复购/分布规律与成本，--max-pages 5）` / `深度 20 页（全量深挖，--max-pages 20）`。若单页截断样本 `< 30` 条，结论引擎自动将明细级发现标注为「样本观察」并在摘要提示扩页建议。

## MCP 回数第一步：数据质检与清洗加工（强制）

获取 6 域原始数据后，**第一步必须执行 `bizopp_hygiene.py` 清洗加工**：按统一归一化键（全半角括号、空白与大小写归一化）对股东/投资/人员/融资/榜单/采购/中标/标讯/舆情趋势去重，统一时间戳与日期格式，标注负金额、越界日期与“当前招聘/近三月招聘同值窗口不可区分”异常（保留上游原始比例精度不擅改），并将审计块写入 `data_source.data_hygiene` 后再进入 L3 共振分析与交付物渲染。

- MCP 返回的嵌套 JSON 字符串（如金额 `{"coinType":"人民币","value":430000000.0}`、地址 `{"city":"杭州市",...}`）必须解析为可读文本（如"4.30 亿 人民币"、"浙江省杭州市"），绝不在报告正文、表格或指标中输出原始 JSON 字符串。
- 报告所有章节标题、指标卡标签必须用中文；`core_analysis.sections` 的 `title` 字段必须中文，不可显示英文 key（如 `holders`、`investments`）。
- 指标值必须可读化：金额格式为"X 亿/万 + 币种"，地址拼接省市区，比率显示百分号。详见 `references/report-output.md` 的「数据格式约束」。

## 默认路径边界

默认 direct-mcp 不生成自定义综合/专项分、雷达图或评分仪表盘。`--reports-dir`、`--skills-dir`、`--no-direct-mcp` 的历史融合路径不纳入本轮直连验收，不能用其历史分数作决策。空值和主体未确认须保留，不将未查询司法风险解释为低风险。

## 查询成本与分页纪律（必读）

1. **每次调用、每一页都计费。** 想算总页数/总数不是拉全量的授权；没有明确预算时绝不自动翻到 total。
2. **先规划后调用。** 动手前先明确：报告需要哪些结论、每个结论需要哪些数据维度、要调哪些工具和参数、每接口必要页数、最大调用预算。总数未知时，第一页明细既是数据也是 total 发现，**同一页绝不付第二次费**。
3. **优先统计/画像/聚合接口。** 能由统计口径回答的不用明细接口；只取结论、图表、代表性记录或明确"全量/计数"需求所需的明细。只有用户真要求综合报告才跑全管线，绝不"因为工具存在就全调"。
4. **用 schema 允许且合理的大 pageSize，够了就停。** 在明确预算内取到所需证据/样本即停止；追加调用必须来自"缺结论"，而不是"想填满所有章节"。不得用样本分布冒充全量结论来省调用。
5. **同一任务内复用相同请求。** 相同 tool+参数只调一次（含第一页规划数据，一律复用）；渲染只用已落盘 JSON，不重跑 compose/MCP；不自动重试、不重复取统计/明细、不并行取相同数据。补充查询必须先列出具体缺口并复用已有记录。
6. **total_pages/remaining_pages 是按请求 pageSize 的估算。** 预算内短页但上游仍有剩余记录时继续翻页；只有稳定有效的 total 与实际扫描条数相等才算"完整"。错误、提前空页、重复页、total 漂移/缺失、超量都算"不完整"。预算或样本截停是部分采集，**绝不宣称全量**。禁止无关工具/维度调用。

预算不足以支撑关键结论时：先在报告中说明证据缺口与预计需要的额外页数，再请求扩大授权；不得悄悄降级结论，也不得擅自扩大计费范围。

### 分页实现口径

- `compose_fusion_report.py` 新增 `--max-pages N`（正整数，默认 1 页）；每接口的分页明细页数预算，非法值在任何真实调用前被拒绝。
- 直连模式下，分页明细接口（`bid_bigdata_bidding_info` 每页 ≤50、`operation_insight_enterprise_rankings` 每页 ≤10）走统一的 total 驱动采集：第 1 页同时用于分析与上游 total 发现，不重复计费；后续页仅在预算内按 total 规划翻页。
- 报告 `data_source.pagination` 与 `data_source.call_usage` 会披露每接口的上游 total、预计页数、实际请求页数、取得/未纳入条数与停止原因；`abstract`/`summary`/`caliber.limit` 同步可见。
- 模糊查询主体确认（`enterprise_get_keyword_search`）不做分页；统计/画像接口（news_stats、bid_win_stats、procurement_stats、financing_info、business_scale、trends、recruitment trend/profile、cloud_assets 等）单次调用不翻页；`enterprise_get_enterprise_invest_info` 与 `enterprise_get_enterprise_main_person_info` 返回 resultList+total 但工具参数不含分页，保持单次调用并在报告中披露 total 与未纳入条数。

## 直连的 6 个 MCP

| MCP server | 工具 | 数据用途 |
| --- | --- | --- |
| enterprise-mcp-server | base_info / holders / invest / main_person | 工商基础、股权 |
| enterprise-operation-mcp-server | business_scale / financing / trends / rankings | 经营规模、资本运作 |
| bidding-mcp-server | procurement_stats / bid_win_stats / bidding_info | 采购需求、中标能力 |
| news-mcp-server | news_stats | 舆情健康、市场口碑 |
| cloudmigration-mcp-server | cloudmigration_stats | 数字化程度、云资产 |
| recruitment-mcp-server | trend / employer_profile | 招聘活跃度、扩张信号 |

## 交叉分析产出

| 产出 | 说明 |
| --- | --- |
| 事实指标 | 采购、中标、经营、招聘、云资产和舆情的可追溯字段，不生成商机分或成交概率 |
| 线索观察 | 数据缺口、未查询的司法/合规边界及人工核验项；不将平台记录当采购意向 |
| 跨维度洞察 | 销售线索匹配 / 数字化触点 / 市场口碑 / 扩张动能 |

## 内容整理与语义审校（生成前必读）

按“原始值 → 规范标签/分类 → 证据位置”逐项整理，不得跳过原始值核对：

1. **先保留原值，再翻译。** 金额、比例、日期、名称先按上游原值记录，再生成中文可读文本；中文标签不得改变数值、币种、时间窗口或主体。
2. **招聘窗口不重复计数。** `recruitingCurrentCount` 与 `recruitingLastThreeMonthCount` 同值时，只能记为一个观察并注明“两窗口不可区分”，不得写成两个独立扩张信号；同值不是缺失，也不是增长。
3. **采购、投标、中标分列。** `bidding_total`（标讯记录）、采购统计项、中标标的/区域/金额统计不得合并成“采购需求”或“中标能力”结论；采购统计为空时保留为空。
4. **标签归类须有证据。** 云服务商、CDN、域名是数字触点，不是迁移意向；行业/产品只能按工商经营范围和上游标讯标的归类，未经证据不扩写同义词。
5. **主体、时间、冲突限定。** 主体未确认时，所有数值只作“同名检索线索”，不得归属；舆情与招聘必须带采集时间，跨时点不可直接比较；上下游字段冲突时并列展示并标“待核验”，不擅自择一。
6. **不新增事实、不删除未知风险。** 负面舆情、数据缺口、未查询的司法/合规边界必须保留；不得用正面舆情或采购量抵消风险，也不得把“未查询”写成“无风险”。
7. **规则脚本只做整理，不冒充审校。** 脚本整理不等同于实际 AI 审校；审校必须按下方门禁执行，推断与事实分开，推断需标注依据字段。

### 草稿 → AI 审校 → 最终交付

1. **采集一次，只出草稿**：本 Skill 的采集脚本（`compose_report.py` 或 `compose_fusion_report.py`，以脚本速查为准）在正常生成和 `--dry-run` 时都于写盘前标记 `data_source.semantic_review.status=pending`，产出 `output/draft.json` 与 `output/draft.html`/`draft.md`。后两者只是预览，不能交付；`apply_content_review`、`organize_report` 等确定性整理不等于实际 AI 审校。
2. **实际阅读再判断**：当前 AI 智能体打开 draft，逐项阅读 `subject`、`core_analysis`、`metrics`、`caliber`、`analysis_request`、`data_source`，按含义做标准化归类、3–5 句三层摘要和有证据的洞察；只引用本报告实际存在的 JSON Pointer，数字逐字取自所引 values，保留否定、最高/至少/至多、试用期/转正后、仅限/部分、疑似/待定/已失效等限定；无数据不生成事实或业务判断。
3. **准备审校请求**：`python scripts/review_report.py --input output/draft.json --request output/review-request.json`。该命令只读草稿，不调用 MCP、外部模型 API，也不新增查询。
4. **写回实际判断**：按请求的 `response_fields` 将逐句摘要、标准化和含 evidence 的洞察写入 `output/ai-review.json`；`source_sha256` 必须与请求一致。字段与 JSON Pointer 规则见 `references/report-output.md`。
5. **应用并核对成品**：`python scripts/review_report.py --input output/draft.json --review output/ai-review.json --output output/final/report.json --report-output output/final/report.html`；核对最终 JSON、HTML、Markdown（目录、图表、空章节）后才交付。不得停在审校请求文件，也不得另存手工润色件冒充最终报告。
6. **展示纪律**：空板块连标题和目录一起隐藏；真实 `0`/`False` 原样保留；失败或未查询只在口径限制中简述，不补 0、不推断“无风险”或“无数据”。空维度只影响展示，不从 `quality_report` 分母抹去未覆盖维度；AI 标准化/摘要是解释视图，不新增数据来源或源数据覆盖率。

- **渲染前置检查**：执行会产出含图表 HTML / PDF 的报告命令前，先验证 `node --version` 与本 skill 自带 `assets/vendor/echarts.min.js` 存在；内嵌静态 SVG 的生成需要 Node.js（推荐当前 LTS，无需 npm 包），缺失时报告生成明确报错。查看已生成的 HTML 与 Markdown 输出不需要 Node。

## 脚本速查
以下采集示例只生成待审校草稿（`data_source.semantic_review.status=pending`）；最终报告须按上方门禁用 `review_report.py` 生成。

```bash
# 默认：直连多 MCP（明细接口按默认 1 页预算采集并披露 total）
python scripts/compose_fusion_report.py --enterprise "某公司" --output output/商机.json --report-output output/商机.html
# 明确扩大明细页数预算（每页计费，先规划结论与维度再定）
python scripts/compose_fusion_report.py --enterprise "某公司" --max-pages 3 --output output/商机.json --report-output output/商机.html
# dry-run
python scripts/compose_fusion_report.py --enterprise "某公司" --dry-run --output output/商机.json --report-output output/商机.html
```

### 付费主体校验与批次

- 主体模糊查询也是付费请求，计入本任务调用次数并进入同一请求复用范围；存在多个候选或无法确认时立即停止其他维度查询，返回候选名称供选择，不能为不确定主体继续购买数据。显式企业标识不额外做名称模糊查询。
- 可分页标讯、开庭、限高和渠道明细采用接口允许的 50 条批次；企业上榜保持 schema 上限 10 条，减少相同采集范围的分页调用。预算仍为每数据源最多页数，不是全报告总调用次数。
- 招聘画像已包含趋势汇总所需字段，只购买一次同主体统计结果，在本地复用，不再另查招聘趋势工具。

<!-- DOMAIN_DELIVERABLES_SKILL_DOC -->
### 领域原生高价值交付物（Deliverables）

当传入 `--output` 或 `--report-output` 时，采集草稿与 `review_report.py` 终稿会在同目录自动生成下列领域原生交付物（写入 `payload["deliverables"]`）：

- `B2B商机线索与跟进CRM台账_<主体>.xlsx`（``xlsx``）：5-Sheet CRM 台账（商机线索与定性总览 / 采购需求vs历史中标分列 / 扩张信号(经营融资招聘云) / 舆情情绪与跟进避坑 / B2B商机跟进CRM台账），含跟进状态下拉校验
- `B2B商机信号交互看板_<主体>.html`（``board_html``）：纯离线交互 B2B 商机信号与跟进看板（多域线索联动 + 负面舆情预警 + 静态 `<svg>` 保底），零外部 CDN
- `B2B商机跟进速报_<主体>.md`（``brief_md``）：面向销售/BD 团队的 Markdown 商机跟进速报

- **控制参数**：`--no-deliverables` 可跳过上述扩展交付物生成。
- **反幻觉边界**：中标记录与甲方采购需求严格分列不混淆；双招聘统计窗口同值不重复计数；不预测成交概率或采购预算。
