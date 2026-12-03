# 取数 SQL 与监控面板说明

本文件与 docs/metrics-definition.md 一一对应，20 个指标每个都给出一条可直接执行的取数语句；带监控面板的指标另给面板查询式。

## 0. 运行前提

- 表名省略 schema 前缀：业务表在生产库的 app schema 下，监控结果表在 ops schema 下；演示库为单文件 SQLite，表名一致。
- `:ws` 与 `:we` 是统计窗口边界的命名参数，以参数字典绑定（如 sqlite3 的 execute(sql, {"ws": ..., "we": ...})），不做字符串拼接；闭区间，取值形如 2026-11-23 00:00:00 与 2026-11-29 23:59:59，时区 Asia/Shanghai。
- 取数账号只读，仅授予 app 与 ops 两个 schema 的 SELECT 权限；周报取数不得在生产主库上执行聚合，统一走只读副本。
- 一键复跑：python scripts/run_metrics.py，输出 docs/checks/metrics-run.log。

## M01 活跃员工数

```sql
SELECT COUNT(DISTINCT l.employee_id) AS value
FROM employee_login l
JOIN employee e ON e.id = l.employee_id
WHERE l.login_at >= :ws AND l.login_at <= :we
  AND l.client = 'workbench'
  AND l.is_test = 0 AND l.deleted_at IS NULL
  AND e.is_test = 0 AND e.deleted_at IS NULL
  AND e.status = 'active'
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M02 活跃会员数

```sql
SELECT COUNT(DISTINCT v.member_id) AS value
FROM member_visit v
JOIN member m ON m.id = v.member_id
WHERE v.visited_at >= :ws AND v.visited_at <= :we
  AND v.channel = 'miniprogram'
  AND v.is_test = 0 AND v.deleted_at IS NULL
  AND m.is_test = 0 AND m.deleted_at IS NULL
  AND m.status = 'active'
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M03 新增会员档案数

```sql
SELECT COUNT(DISTINCT c.member_id) AS value
FROM member_profile_change c
JOIN member m ON m.id = c.member_id
WHERE c.changed_at >= :ws AND c.changed_at <= :we
  AND c.change_type = 'create'
  AND c.change_source <> 'migration'
  AND c.is_test = 0 AND c.deleted_at IS NULL
  AND m.is_test = 0 AND m.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M04 更新会员档案数

```sql
SELECT COUNT(DISTINCT c.member_id) AS value
FROM member_profile_change c
JOIN member m ON m.id = c.member_id
WHERE c.changed_at >= :ws AND c.changed_at <= :we
  AND c.change_type = 'update'
  AND c.change_source = 'manual'
  AND c.is_test = 0 AND c.deleted_at IS NULL
  AND m.is_test = 0 AND m.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M05 活动发布数

```sql
SELECT COUNT(DISTINCT a.id) AS value
FROM activity a
WHERE a.published_at >= :ws AND a.published_at <= :we
  AND a.status IN ('published', 'closed')
  AND a.is_test = 0 AND a.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M06 活动报名人次

```sql
SELECT COALESCE(SUM(r.seat_count), 0) AS value
FROM activity_registration r
JOIN activity a ON a.id = r.activity_id
WHERE r.registered_at >= :ws AND r.registered_at <= :we
  AND r.status = 'confirmed'
  AND r.is_test = 0 AND r.deleted_at IS NULL
  AND a.is_test = 0 AND a.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M07 商机新建数

```sql
SELECT COUNT(*) AS value
FROM opportunity o
WHERE o.created_at >= :ws AND o.created_at <= :we
  AND o.stage <> 'invalid'
  AND o.is_test = 0 AND o.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M08 商机状态推进数

```sql
SELECT COUNT(*) AS value
FROM opportunity_stage_log s
JOIN opportunity o ON o.id = s.opportunity_id
WHERE s.moved_at >= :ws AND s.moved_at <= :we
  AND s.direction = 'forward'
  AND s.is_test = 0 AND s.deleted_at IS NULL
  AND o.is_test = 0 AND o.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M09 知识库检索次数

```sql
SELECT COUNT(*) AS value
FROM kb_search k
WHERE k.searched_at >= :ws AND k.searched_at <= :we
  AND k.source <> 'warmup'
  AND k.is_test = 0 AND k.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M10 知识库检索无结果率

```sql
SELECT ROUND(SUM(CASE WHEN k.hit_count = 0 THEN 1 ELSE 0 END) * 100.0
             / NULLIF(COUNT(*), 0), 2) AS value
FROM kb_search k
WHERE k.searched_at >= :ws AND k.searched_at <= :we
  AND k.source <> 'warmup'
  AND k.status <> 'cancelled'
  AND k.is_test = 0 AND k.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M11 AI 工具调用次数

```sql
SELECT COUNT(*) AS value
FROM ai_tool_call a
WHERE a.called_at >= :ws AND a.called_at <= :we
  AND a.status <> 'rejected_input'
  AND a.is_test = 0 AND a.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M12 AI 人工复核通过率

```sql
SELECT ROUND(SUM(CASE WHEN a.review_status = 'approved' THEN 1 ELSE 0 END) * 100.0
             / NULLIF(SUM(CASE WHEN a.review_status IN ('approved', 'rejected') THEN 1 ELSE 0 END), 0), 2) AS value
FROM ai_tool_call a
WHERE a.reviewed_at >= :ws AND a.reviewed_at <= :we
  AND a.review_status IN ('approved', 'rejected')
  AND a.is_test = 0 AND a.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M13 反馈数（按类型）

```sql
SELECT COUNT(*) AS value
FROM feedback f
WHERE f.submitted_at >= :ws AND f.submitted_at <= :we
  AND f.is_duplicate = 0
  AND f.is_test = 0 AND f.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 拆分查询，用于备注列的分级展示：

```sql
SELECT f.feedback_type AS label, COUNT(*) AS value
FROM feedback f
WHERE f.submitted_at >= :ws AND f.submitted_at <= :we
  AND f.is_duplicate = 0
  AND f.is_test = 0 AND f.deleted_at IS NULL
GROUP BY f.feedback_type
```

- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M14 问题单新增数

```sql
SELECT COUNT(*) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 拆分查询，用于备注列的分级展示：

```sql
SELECT t.severity AS label, COUNT(*) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
GROUP BY t.severity
```

- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M15 问题单关闭数

```sql
SELECT COUNT(*) AS value
FROM ticket t
WHERE t.closed_at >= :ws AND t.closed_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 拆分查询，用于备注列的分级展示：

```sql
SELECT t.severity AS label, COUNT(*) AS value
FROM ticket t
WHERE t.closed_at >= :ws AND t.closed_at <= :we
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
GROUP BY t.severity
```

- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M16 问题单遗留数

```sql
SELECT COUNT(*) AS value
FROM ticket t
WHERE t.opened_at <= :we
  AND (t.closed_at IS NULL OR t.closed_at > :we)
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 拆分查询，用于备注列的分级展示：

```sql
SELECT t.severity AS label, COUNT(*) AS value
FROM ticket t
WHERE t.opened_at <= :we
  AND (t.closed_at IS NULL OR t.closed_at > :we)
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
GROUP BY t.severity
```

- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M17 P0 平均响应时长

```sql
SELECT ROUND(AVG(t.first_response_seconds) / 60.0, 1) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.severity = 'P0'
  AND t.first_response_seconds IS NOT NULL
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M18 P1 平均响应时长

```sql
SELECT ROUND(AVG(t.first_response_seconds) / 60.0, 1) AS value
FROM ticket t
WHERE t.opened_at >= :ws AND t.opened_at <= :we
  AND t.severity = 'P1'
  AND t.first_response_seconds IS NOT NULL
  AND t.merged_into IS NULL
  AND t.is_test = 0 AND t.deleted_at IS NULL
```

- 监控面板：无，离线取数。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M19 系统可用率

```sql
SELECT ROUND(SUM(CASE WHEN p.success = 1 THEN 1 ELSE 0 END) * 100.0
             / NULLIF(COUNT(*), 0), 3) AS value
FROM probe_result p
WHERE p.probe_ts >= :ws AND p.probe_ts <= :we
  AND p.is_maintenance = 0
  AND p.is_test = 0 AND p.deleted_at IS NULL
```

- 监控面板：Prometheus 面板：sum(probe_success{job=member-space-probe}) / count(probe_success{job=member-space-probe})，按 7 天区间取均值。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

## M20 接口 P95 响应时间

```sql
WITH ranked AS (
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
WHERE ranked.rn >= 0.95 * ranked.total
```

- 监控面板：Prometheus 面板：histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job=gateway}[5m])))，按 7 天区间取均值。
- 返回：单行单列 value；空窗口返回 NULL 或 0，由渲染脚本按 0 处理。

