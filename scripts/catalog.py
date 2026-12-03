# -*- coding: utf-8 -*-
"""指标口径单一事实源。

本模块定义试运行周报的 20 个指标（覆盖需求列出的全部统计项），
以及统一的时间窗、排除规则与环比算法。docs 目录下的口径说明表与取数 SQL
均由 scripts/render_docs.py 从本模块渲染，避免文档与实现两处维护。

约定：
- 表名省略 schema 前缀；生产库中业务表位于 app schema，监控结果表位于 ops schema。
- SQL 中的 :ws / :we 为统计窗口边界的命名参数（闭区间），由取数脚本以参数字典绑定，不做字符串拼接。
"""

TIMEZONE = "Asia/Shanghai（UTC+8）"
WEEK_RULE = "周一 00:00:00 至 周日 23:59:59"

SEND_RULE = "每周五 17:00 发送上一个完整自然周的数据"

EXCL_BASE = (
    "排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）"
    "与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）"
)


def win(field):
    return "%s（%s），按 %s 归属自然周" % (WEEK_RULE, TIMEZONE, field)


def excl(extra):
    if extra:
        return EXCL_BASE + "；" + extra
    return EXCL_BASE + "。"


METRICS = [
    {
        "id": "M01",
        "name": "活跃员工数",
        "unit": "人",
        "kind": "count",
        "direction": "up",
        "tables": "employee_login、employee",
        "definition": "统计周内至少成功登录过一次工作台的在职员工人数；同一员工一周内多次登录只计 1 人。只统计工作台 Web 端登录，小程序端与后台运维登录不计入员工活跃。",
        "formula": "COUNT(DISTINCT employee_id)，筛选条件为 login_at 落在窗口内且 client = workbench。",
        "source": "employee_login（登录事件表：employee_id、login_at、client、is_test、deleted_at）；employee（员工主数据：status、is_test、deleted_at）",
        "window": win("login_at"),
        "exclusion": excl("离职员工（employee.status = left）不计入活跃。"),
        "sql": """SELECT COUNT(DISTINCT l.employee_id) AS value
FROM employee_login l
JOIN employee e ON e.id = l.employee_id
WHERE l.login_at >= :ws AND l.login_at <= :we
  AND l.client = 'workbench'
  AND l.is_test = 0 AND l.deleted_at IS NULL
  AND e.is_test = 0 AND e.deleted_at IS NULL
  AND e.status = 'active'""",
        "note": "按站点 site_id 可拆分到各空间，周报只报合计。",
        "panel": "",
    },
    {
        "id": "M02",
        "name": "活跃会员数",
        "unit": "家",
        "kind": "count",
        "direction": "up",
        "tables": "member_visit、member",
        "definition": "统计周内至少打开过一次微信小程序会员端的会员企业数；同一会员一周内多次打开只计 1 家。仅统计小程序访问事件，官网访问不计入。",
        "formula": "COUNT(DISTINCT member_id)，筛选条件为 visited_at 落在窗口内且 channel = miniprogram。",
        "source": "member_visit（小程序访问事件表：member_id、visited_at、channel）；member（会员档案：status、is_test、deleted_at）",
        "window": win("visited_at"),
        "exclusion": excl("已注销会员（member.status = closed）不计入活跃。"),
        "sql": """SELECT COUNT(DISTINCT v.member_id) AS value
FROM member_visit v
JOIN member m ON m.id = v.member_id
WHERE v.visited_at >= :ws AND v.visited_at <= :we
  AND v.channel = 'miniprogram'
  AND v.is_test = 0 AND v.deleted_at IS NULL
  AND m.is_test = 0 AND m.deleted_at IS NULL
  AND m.status = 'active'""",
        "note": "按会员等级可拆分，周报只报合计。",
        "panel": "",
    },
    {
        "id": "M03",
        "name": "新增会员档案数",
        "unit": "家",
        "kind": "count",
        "direction": "up",
        "tables": "member_profile_change、member",
        "definition": "统计周内首次建档的会员企业数。以档案变更日志的 create 事件为准，不直接用 member.created_at，避免主表时间与变更日志双记导致重复。",
        "formula": "COUNT(DISTINCT member_id)，筛选条件为 changed_at 落在窗口内且 change_type = create。",
        "source": "member_profile_change（档案变更日志：member_id、change_type、change_source、changed_at）",
        "window": win("changed_at"),
        "exclusion": excl("历史数据迁移导入（change_source = migration）不计入新增，避免回灌数据虚增。"),
        "sql": """SELECT COUNT(DISTINCT c.member_id) AS value
FROM member_profile_change c
JOIN member m ON m.id = c.member_id
WHERE c.changed_at >= :ws AND c.changed_at <= :we
  AND c.change_type = 'create'
  AND c.change_source <> 'migration'
  AND c.is_test = 0 AND c.deleted_at IS NULL
  AND m.is_test = 0 AND m.deleted_at IS NULL""",
        "note": "与 M04 互斥：同一会员当周建档后又修改，只计新增，不计更新。",
        "panel": "",
    },
    {
        "id": "M04",
        "name": "更新会员档案数",
        "unit": "家",
        "kind": "count",
        "direction": "up",
        "tables": "member_profile_change",
        "definition": "统计周内至少发生一次人工字段变更的会员企业数；同一会员一周内多次更新只计 1 家，更新次数作为拆分维度在备注给出。",
        "formula": "COUNT(DISTINCT member_id)，筛选条件为 change_type = update 且 change_source = manual。",
        "source": "member_profile_change（档案变更日志：change_type、change_source、changed_fields）",
        "window": win("changed_at"),
        "exclusion": excl("系统自动回填（change_source = sync）与迁移导入不计入人工更新。"),
        "sql": """SELECT COUNT(DISTINCT c.member_id) AS value
FROM member_profile_change c
JOIN member m ON m.id = c.member_id
WHERE c.changed_at >= :ws AND c.changed_at <= :we
  AND c.change_type = 'update'
  AND c.change_source = 'manual'
  AND c.is_test = 0 AND c.deleted_at IS NULL
  AND m.is_test = 0 AND m.deleted_at IS NULL""",
        "note": "更新事件条数（同一会员多次更新按次计），用于判断档案维护强度。",
        "panel": "",
    },
    {
        "id": "M05",
        "name": "活动发布数",
        "unit": "场",
        "kind": "count",
        "direction": "up",
        "tables": "activity",
        "definition": "统计周内首次发布上线的活动场次，以 published_at 为准；草稿、撤回发布与已取消的活动不计。",
        "formula": "COUNT(DISTINCT id)，筛选条件为 published_at 落在窗口内且 status in (published, closed)。",
        "source": "activity（活动主表：status、published_at、is_test、deleted_at）",
        "window": win("published_at"),
        "exclusion": excl("撤回发布（status = withdrawn）与草稿（status = draft）不计。"),
        "sql": """SELECT COUNT(DISTINCT a.id) AS value
FROM activity a
WHERE a.published_at >= :ws AND a.published_at <= :we
  AND a.status IN ('published', 'closed')
  AND a.is_test = 0 AND a.deleted_at IS NULL""",
        "note": "按活动类型（沙龙、路演、培训）可拆分。",
        "panel": "",
    },
    {
        "id": "M06",
        "name": "活动报名人次",
        "unit": "人次",
        "kind": "count",
        "direction": "up",
        "tables": "activity_registration、activity",
        "definition": "统计周内确认生效的活动报名所占席位总数；一场活动一次报名可占多个席位，按席位计人次而不是按报名单数计。",
        "formula": "SUM(seat_count)，筛选条件为 registered_at 落在窗口内且 status = confirmed。",
        "source": "activity_registration（报名表：activity_id、member_id、seat_count、status、registered_at）",
        "window": win("registered_at"),
        "exclusion": excl("取消报名（status = cancelled）与候补未转正（status = waitlist）不计。"),
        "sql": """SELECT COALESCE(SUM(r.seat_count), 0) AS value
FROM activity_registration r
JOIN activity a ON a.id = r.activity_id
WHERE r.registered_at >= :ws AND r.registered_at <= :we
  AND r.status = 'confirmed'
  AND r.is_test = 0 AND r.deleted_at IS NULL
  AND a.is_test = 0 AND a.deleted_at IS NULL""",
        "note": "按活动逐场列出报名人次，用于识别冷热活动。",
        "panel": "",
    },
    {
        "id": "M07",
        "name": "商机新建数",
        "unit": "个",
        "kind": "count",
        "direction": "up",
        "tables": "opportunity",
        "definition": "统计周内新建的商机数量，以创建时间为准；同一会员企业可以对应多个商机，按商机条数计。",
        "formula": "COUNT(*)，筛选条件为 created_at 落在窗口内且 stage 不为 invalid。",
        "source": "opportunity（商机主表：stage、created_at、is_test、deleted_at）",
        "window": win("created_at"),
        "exclusion": excl("无效商机（stage = invalid）不计。"),
        "sql": """SELECT COUNT(*) AS value
FROM opportunity o
WHERE o.created_at >= :ws AND o.created_at <= :we
  AND o.stage <> 'invalid'
  AND o.is_test = 0 AND o.deleted_at IS NULL""",
        "note": "按来源渠道（会员推荐、招商拜访、官网表单）可拆分。",
        "panel": "",
    },
    {
        "id": "M08",
        "name": "商机状态推进数",
        "unit": "次",
        "kind": "count",
        "direction": "up",
        "tables": "opportunity_stage_log、opportunity",
        "definition": "统计周内商机阶段向前推进的次数；一次推进指阶段序号增大，阶段回退与同阶段内的字段修改不计。",
        "formula": "COUNT(*)，筛选条件为 moved_at 落在窗口内且 direction = forward。",
        "source": "opportunity_stage_log（阶段变更日志：opportunity_id、from_stage、to_stage、direction、moved_at）",
        "window": win("moved_at"),
        "exclusion": excl("阶段回退（direction = backward）与同阶段变更（direction = same）不计。"),
        "sql": """SELECT COUNT(*) AS value
FROM opportunity_stage_log s
JOIN opportunity o ON o.id = s.opportunity_id
WHERE s.moved_at >= :ws AND s.moved_at <= :we
  AND s.direction = 'forward'
  AND s.is_test = 0 AND s.deleted_at IS NULL
  AND o.is_test = 0 AND o.deleted_at IS NULL""",
        "note": "涉及商机数（去重），用于区分推进深度与推进广度。",
        "panel": "",
    },
    {
        "id": "M09",
        "name": "知识库检索次数",
        "unit": "次",
        "kind": "count",
        "direction": "up",
        "tables": "kb_search",
        "definition": "统计周内工作台知识库发起的检索请求次数，按请求计数而不是按人去重；一次请求包含多个关键词仍计 1 次。",
        "formula": "COUNT(*)，筛选条件为 searched_at 落在窗口内且 source 不为 warmup。",
        "source": "kb_search（检索日志：employee_id、query_text、hit_count、status、source、searched_at）",
        "window": win("searched_at"),
        "exclusion": excl("系统预热与健康检查检索（source = warmup）不计。"),
        "sql": """SELECT COUNT(*) AS value
FROM kb_search k
WHERE k.searched_at >= :ws AND k.searched_at <= :we
  AND k.source <> 'warmup'
  AND k.is_test = 0 AND k.deleted_at IS NULL""",
        "note": "按检索人、按知识库分类可拆分。",
        "panel": "",
    },
    {
        "id": "M10",
        "name": "知识库检索无结果率",
        "unit": "%",
        "kind": "rate",
        "direction": "down",
        "tables": "kb_search",
        "definition": "统计周内检索结果条数为 0 的请求占全部有效检索请求的比例；用户中途取消的请求不计入分母，避免把误触算成知识缺口。",
        "formula": "ROUND(SUM(hit_count = 0 的请求数) * 100.0 / COUNT(*), 2)，分母为排除后请求数。",
        "source": "kb_search（hit_count、status）",
        "window": win("searched_at"),
        "exclusion": excl("取消请求（status = cancelled）不计入分子与分母。"),
        "sql": """SELECT ROUND(SUM(CASE WHEN k.hit_count = 0 THEN 1 ELSE 0 END) * 100.0
             / NULLIF(COUNT(*), 0), 2) AS value
FROM kb_search k
WHERE k.searched_at >= :ws AND k.searched_at <= :we
  AND k.source <> 'warmup'
  AND k.status <> 'cancelled'
  AND k.is_test = 0 AND k.deleted_at IS NULL""",
        "note": "按检索人输出无结果 Top 20 查询词，作为知识库补录清单。",
        "panel": "",
    },
    {
        "id": "M11",
        "name": "AI 工具调用次数",
        "unit": "次",
        "kind": "count",
        "direction": "up",
        "tables": "ai_tool_call",
        "definition": "统计周内 AI 辅助工具被调用的次数，按调用记录计数；一次调用内部多次模型重试仍计 1 次。",
        "formula": "COUNT(*)，筛选条件为 called_at 落在窗口内且 status 不为 rejected_input。",
        "source": "ai_tool_call（调用记录：tool_key、status、called_at、review_status）",
        "window": win("called_at"),
        "exclusion": excl("入参校验失败（status = rejected_input）不计，避免把误触计入使用量。"),
        "sql": """SELECT COUNT(*) AS value
FROM ai_tool_call a
WHERE a.called_at >= :ws AND a.called_at <= :we
  AND a.status <> 'rejected_input'
  AND a.is_test = 0 AND a.deleted_at IS NULL""",
        "note": "按 tool_key 拆分到各工具，用于判断工具使用结构。",
        "panel": "",
    },
    {
        "id": "M12",
        "name": "AI 人工复核通过率",
        "unit": "%",
        "kind": "rate",
        "direction": "up",
        "tables": "ai_tool_call",
        "definition": "统计周内已人工复核的 AI 输出中复核结论为通过的比例；待复核与无需复核的调用不计入分母，避免把未处理的积压算成质量下降。",
        "formula": "ROUND(通过数 * 100.0 / (通过数 + 驳回数), 2)，分母不含 pending 与 not_required。",
        "source": "ai_tool_call（review_status、reviewed_at）",
        "window": win("reviewed_at"),
        "exclusion": excl("待复核（pending）与无需复核（not_required）不计入分子与分母。"),
        "sql": """SELECT ROUND(SUM(CASE WHEN a.review_status = 'approved' THEN 1 ELSE 0 END) * 100.0
             / NULLIF(SUM(CASE WHEN a.review_status IN ('approved', 'rejected') THEN 1 ELSE 0 END), 0), 2) AS value
FROM ai_tool_call a
WHERE a.reviewed_at >= :ws AND a.reviewed_at <= :we
  AND a.review_status IN ('approved', 'rejected')
  AND a.is_test = 0 AND a.deleted_at IS NULL""",
        "note": "按 tool_key 拆分通过率，用于定位低质量工具。",
        "panel": "",
    },
    {
        "id": "M13",
        "name": "反馈数（按类型）",
        "unit": "条",
        "kind": "count",
        "direction": "up",
        "tables": "feedback",
        "definition": "统计周内会员提交的反馈条数，并按反馈类型分组；一条反馈只归一个类型，重复提交按去重标记只计最早一条。",
        "formula": "COUNT(*)，按 feedback_type 分组；周报展示总数与四类拆分。",
        "source": "feedback（反馈表：feedback_type、submitted_at、is_duplicate、dedup_key）",
        "window": win("submitted_at"),
        "exclusion": excl("重复提交（is_duplicate = true）与已合并反馈不计。"),
        "sql": """SELECT COUNT(*) AS value
FROM feedback f
WHERE f.submitted_at >= :ws AND f.submitted_at <= :we
  AND f.is_duplicate = 0
  AND f.is_test = 0 AND f.deleted_at IS NULL""",
        "breakdown_sql": """SELECT f.feedback_type AS label, COUNT(*) AS value
FROM feedback f
WHERE f.submitted_at >= :ws AND f.submitted_at <= :we
  AND f.is_duplicate = 0
  AND f.is_test = 0 AND f.deleted_at IS NULL
GROUP BY f.feedback_type""",
        "breakdown_labels": {
            "function": "功能建议",
            "content": "内容质量",
            "experience": "使用体验",
            "complaint": "投诉",
        },
        "breakdown_order": ["function", "content", "experience", "complaint"],
        "note": "功能建议、内容质量、使用体验、投诉四类，周报备注列展示拆分。",
        "panel": "",
    },
    {
        "id": "M14",
        "name": "问题单新增数",
        "unit": "单",
        "kind": "count",
        "direction": "down",
        "tables": "ticket",
        "definition": "统计周内新建的问题单数量，并按 P0 到 P3 分级展示；由监控告警合并产生的子单只计主单。",
        "formula": "COUNT(*)，按 severity 分组；周报展示总数与 P0 到 P3 拆分。",
        "source": "ticket（问题单：severity、status、opened_at、merged_into）",
        "window": win("opened_at"),
        "exclusion": excl("被合并的子单（merged_into 非空）不计。"),
        "sql": """SELECT COUNT(*) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL""",
        "breakdown_sql": """SELECT t.severity AS label, COUNT(*) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
GROUP BY t.severity""",
        "breakdown_labels": {"P0": "P0", "P1": "P1", "P2": "P2", "P3": "P3"},
        "breakdown_order": ["P0", "P1", "P2", "P3"],
        "note": "分级定义：P0 阻断核心流程或数据错误；P1 主流程受损但有绕行；P2 局部功能异常；P3 体验与文案问题。",
        "panel": "",
    },
    {
        "id": "M15",
        "name": "问题单关闭数",
        "unit": "单",
        "kind": "count",
        "direction": "up",
        "tables": "ticket",
        "definition": "统计周内关闭的问题单数量，以最后一次关闭时间归属周，不要求创建在本周；关闭后又被重开且当前仍打开的单不计入关闭数，回落到遗留数。",
        "formula": "COUNT(*)，筛选条件为 closed_at 落在窗口内。",
        "source": "ticket（closed_at、reopened_at、severity）",
        "window": win("closed_at"),
        "exclusion": excl("关闭后重开（closed_at 为空）的单不计入关闭数，只在遗留数中体现。"),
        "sql": """SELECT COUNT(*) AS value
FROM ticket t
WHERE t.closed_at >= :ws AND t.closed_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL""",
        "breakdown_sql": """SELECT t.severity AS label, COUNT(*) AS value
FROM ticket t
WHERE t.closed_at >= :ws AND t.closed_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
GROUP BY t.severity""",
        "breakdown_labels": {"P0": "P0", "P1": "P1", "P2": "P2", "P3": "P3"},
        "breakdown_order": ["P0", "P1", "P2", "P3"],
        "note": "与 M14 口径独立：本周关闭的单可能是前几周开的，因此关闭数不要求与新增数相等。",
        "panel": "",
    },
    {
        "id": "M16",
        "name": "问题单遗留数",
        "unit": "单",
        "kind": "count",
        "direction": "down",
        "tables": "ticket",
        "definition": "时点指标：截至周日 23:59:59 仍未关闭的问题单累计数量，按 P0 到 P3 展示；不按开单周截断，反映真实积压。",
        "formula": "COUNT(*)，筛选条件为 opened_at 不晚于窗口结束且 closed_at 为空或晚于窗口结束。",
        "source": "ticket（opened_at、closed_at、severity）",
        "window": win("窗口结束时点"),
        "exclusion": excl("已合并的子单（merged_into 非空）不计。"),
        "sql": """SELECT COUNT(*) AS value
FROM ticket t
WHERE t.opened_at <= :we
  AND (t.closed_at IS NULL OR t.closed_at > :we)
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL""",
        "breakdown_sql": """SELECT t.severity AS label, COUNT(*) AS value
FROM ticket t
WHERE t.opened_at <= :we
  AND (t.closed_at IS NULL OR t.closed_at > :we)
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
GROUP BY t.severity""",
        "breakdown_labels": {"P0": "P0", "P1": "P1", "P2": "P2", "P3": "P3"},
        "breakdown_order": ["P0", "P1", "P2", "P3"],
        "note": "时点指标：环比按周末时点对比，不与周内新增或关闭直接相减。",
        "panel": "",
    },
    {
        "id": "M17",
        "name": "P0 平均响应时长",
        "unit": "分钟",
        "kind": "duration",
        "direction": "down",
        "tables": "ticket",
        "definition": "统计周内新建的 P0 问题单，从创建到首次人工响应的平均时长；自动回复与机器人应答不计入首次响应。",
        "formula": "ROUND(AVG(first_response_seconds) / 60, 1)，单位分钟，仅统计已响应的单。",
        "source": "ticket（first_response_seconds：工单服务在首次人工响应时写入的派生列，单位秒）",
        "window": win("opened_at"),
        "exclusion": excl("未响应（first_response_seconds 为空）不计入均值，未响应单数在备注单列。"),
        "sql": """SELECT ROUND(AVG(t.first_response_seconds) / 60.0, 1) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.severity = 'P0'
  AND t.first_response_seconds IS NOT NULL
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL""",
        "note": "本周 P0 单数、未响应单数；目标值 P0 不高于 30 分钟。",
        "panel": "",
    },
    {
        "id": "M18",
        "name": "P1 平均响应时长",
        "unit": "分钟",
        "kind": "duration",
        "direction": "down",
        "tables": "ticket",
        "definition": "统计周内新建的 P1 问题单，从创建到首次人工响应的平均时长；口径与 P0 一致，仅严重级别不同。",
        "formula": "ROUND(AVG(first_response_seconds) / 60, 1)，单位分钟，仅统计已响应的单。",
        "source": "ticket（first_response_seconds）",
        "window": win("opened_at"),
        "exclusion": excl("未响应（first_response_seconds 为空）不计入均值，未响应单数在备注单列。"),
        "sql": """SELECT ROUND(AVG(t.first_response_seconds) / 60.0, 1) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.severity = 'P1'
  AND t.first_response_seconds IS NOT NULL
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL""",
        "note": "本周 P1 单数、未响应单数；目标值 P1 不高于 4 小时。",
        "panel": "",
    },
    {
        "id": "M19",
        "name": "系统可用率",
        "unit": "%",
        "kind": "rate",
        "direction": "up",
        "tables": "probe_result",
        "definition": "统计周内 5 分钟一次探活的成功比例；探活覆盖工作台、小程序接口、管理端三个入口，同一时刻任一入口失败即计该次探活失败。",
        "formula": "ROUND(成功探活数 * 100.0 / 有效探活数, 3)，有效探活数剔除计划维护窗口。",
        "source": "probe_result（探活结果表：probe_ts、target、success、is_maintenance）；监控面板 Prometheus 同名指标",
        "window": win("probe_ts"),
        "exclusion": excl("计划维护窗口（is_maintenance = 1）的探活不计入分子与分母；发布窗口内的失败照常计入，不做豁免。"),
        "sql": """SELECT ROUND(SUM(CASE WHEN p.success = 1 THEN 1 ELSE 0 END) * 100.0
             / NULLIF(COUNT(*), 0), 3) AS value
FROM probe_result p
WHERE p.probe_ts >= :ws AND p.probe_ts <= :we
  AND p.is_maintenance = 0
  AND p.is_test = 0 AND p.deleted_at IS NULL""",
        "note": "理论探活数：一周 7 天 × 24 小时 × 12 次 = 2016 次；剔除维护窗口后为分母。",
        "panel": "Prometheus 面板：sum(probe_success{job=member-space-probe}) / count(probe_success{job=member-space-probe})，按 7 天区间取均值。",
    },
    {
        "id": "M20",
        "name": "接口 P95 响应时间",
        "unit": "ms",
        "kind": "duration",
        "direction": "down",
        "tables": "http_sample",
        "definition": "统计周内网关记录的全部已完成请求的 P95 响应时间；P95 采用 nearest-rank 法，即升序后第 ceil(0.95 × 样本数) 个样本的值。",
        "formula": "对窗口内样本按 duration_ms 升序排序，取第 ceil(0.95 × N) 个值；N 为有效样本数。",
        "source": "http_sample（网关采样表：route、ts、duration_ms、status_code）；监控面板 Prometheus 直方图",
        "window": win("ts"),
        "exclusion": excl("探活与静态资源请求（route 为 healthz 或 static）不计；5xx 请求照常计入，慢失败同样影响体验。"),
        "sql": """WITH ranked AS (
  SELECT h.duration_ms AS duration_ms,
         ROW_NUMBER() OVER (ORDER BY h.duration_ms) AS rn,
         COUNT(*) OVER () AS total
  FROM http_sample h
  WHERE h.ts >= :ws AND h.ts <= :we
    AND h.route NOT IN ('healthz', 'static')
    AND h.is_test = 0 AND h.deleted_at IS NULL
)
SELECT MIN(ranked.duration_ms) AS value
FROM ranked
WHERE ranked.rn >= 0.95 * ranked.total""",
        "note": "按路由分组 P95，用于定位长尾接口；周报只报全局 P95。",
        "panel": "Prometheus 面板：histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job=gateway}[5m])))，按 7 天区间取均值。",
    },
]


def by_id(mid):
    for m in METRICS:
        if m["id"] == mid:
            return m
    raise KeyError(mid)
