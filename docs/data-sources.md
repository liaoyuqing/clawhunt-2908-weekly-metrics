# 数据源字典

本文件说明周报取数用到的 15 张表：字段含义、指标映射，以及把演示库换成生产只读副本的步骤。

## 1. 通用约定

- 生产库分两个 schema：业务表在 app，监控结果表在 ops。口径说明表与取数文档里省略前缀，执行时按环境补上。
- 演示库是单文件 SQLite（build/demo.db），表名与字段名与生产一致，时间列存为文本，格式为 YYYY-MM-DD HH:MM:SS，按 Asia/Shanghai 本地时间写入。
- 所有表都带 is_test 与 deleted_at 两个字段：前者标记测试账号产生或测试专用记录，后者标记软删除时间。口径统一按 is_test = 0 且 deleted_at IS NULL 过滤，账号级指标还要按账号主数据再过滤一次。
- 演示库每张表的行数见第 5 节，全部数据由 scripts/build_demo_db.py 用固定随机种子生成，不含任何真实企业或个人信息。

## 2. 表清单

### 2.1 employee（员工主数据）

| 字段 | 含义 |
| --- | --- |
| id | 员工主键，形如 EMP-0001 |
| employee_no | 员工工号 |
| site_id | 所属空间站点 |
| status | 在职状态：active 在职、left 离职 |
| is_test | 是否测试账号 |
| created_at | 建档时间 |
| deleted_at | 软删除时间，非空即已删除 |

用于 M01：只统计 status 为 active、未删除、非测试的员工。

### 2.2 employee_login（员工登录事件）

| 字段 | 含义 |
| --- | --- |
| id | 事件主键 |
| employee_id | 员工外键 |
| login_at | 登录时间 |
| client | 登录端：workbench 工作台、miniprogram 小程序、admin 后台运维 |
| is_test / deleted_at | 同上 |

用于 M01：只统计 client 为 workbench 的登录，按员工去重。

### 2.3 member（会员档案）

| 字段 | 含义 |
| --- | --- |
| id | 会员主键，形如 MEM-0001 |
| member_no | 会员编号 |
| site_id | 所属空间站点 |
| status | active 正常、closed 已注销 |
| is_test / created_at / deleted_at | 同上 |

用于 M02、M03：活跃与新增都要排除测试、软删除与已注销会员。

### 2.4 member_visit（会员访问事件）

| 字段 | 含义 |
| --- | --- |
| id | 事件主键 |
| member_id | 会员外键 |
| visited_at | 访问时间 |
| channel | 访问渠道：miniprogram 小程序、web 官网 |
| is_test / deleted_at | 同上 |

用于 M02：只统计小程序渠道，按会员去重。

### 2.5 member_profile_change（会员档案变更）

| 字段 | 含义 |
| --- | --- |
| id | 变更主键 |
| member_id | 会员外键 |
| change_type | create 建档、update 更新、migrate 数据迁移 |
| change_source | 变更来源：self 会员自助、staff 员工代录、import 批量导入 |
| changed_fields | 本次变更的字段列表 |
| changed_at | 变更时间 |
| is_test / deleted_at | 同上 |

用于 M03（change_type 为 create）、M04（change_type 为 update）。数据迁移产生的变更不计入新增与更新。

### 2.6 activity（活动）

| 字段 | 含义 |
| --- | --- |
| id | 活动主键 |
| title | 活动名称 |
| status | draft 草稿、published 已发布、closed 已结束 |
| published_at | 发布时间 |
| is_test / deleted_at | 同上 |

用于 M05：按发布时间归属自然周，草稿不计。

### 2.7 activity_registration（活动报名）

| 字段 | 含义 |
| --- | --- |
| id | 报名主键 |
| activity_id | 活动外键 |
| member_id | 报名会员 |
| seat_count | 报名人数 |
| status | confirmed 已确认、cancelled 已取消 |
| registered_at | 报名时间 |
| is_test / deleted_at | 同上 |

用于 M06：按报名时间归属自然周，取消的报名不计，人数按 seat_count 求和。

### 2.8 opportunity（商机）

| 字段 | 含义 |
| --- | --- |
| id | 商机主键 |
| member_id | 会员外键 |
| stage | 当前阶段 |
| created_at | 创建时间 |
| is_test / deleted_at | 同上 |

用于 M07：按创建时间归属自然周。

### 2.9 opportunity_stage_log（商机阶段流转）

| 字段 | 含义 |
| --- | --- |
| id | 流转主键 |
| opportunity_id | 商机外键 |
| from_stage / to_stage | 流转前后阶段 |
| direction | forward 前进、back 回退 |
| moved_at | 流转时间 |
| is_test / deleted_at | 同上 |

用于 M08：只统计 forward 方向，回退不计入推进数。

### 2.10 kb_search（知识库检索）

| 字段 | 含义 |
| --- | --- |
| id | 检索主键 |
| employee_id | 检索员工 |
| query_text | 检索词 |
| hit_count | 命中条数 |
| status | ok 有结果、empty 无结果、error 异常 |
| source | 检索入口 |
| searched_at | 检索时间 |
| is_test / deleted_at | 同上 |

用于 M09（检索次数）、M10（无结果率，status 为 empty 的占比）。error 状态单列，不计入分母。

### 2.11 ai_tool_call（AI 工具调用）

| 字段 | 含义 |
| --- | --- |
| id | 调用主键 |
| employee_id | 调用员工 |
| tool_key | 工具标识，如 opp_summary、member_brief |
| status | success 调用成功、failed 调用失败 |
| review_status | 人工复核结果：approved 通过、rejected 驳回、pending 待复核 |
| called_at | 调用时间 |
| reviewed_at | 复核时间 |
| is_test / deleted_at | 同上 |

用于 M11（调用次数，只统计 status 为 success）、M12（人工复核通过率，分母只含已复核记录，pending 不计入分母）。

### 2.12 feedback（反馈）

| 字段 | 含义 |
| --- | --- |
| id | 反馈主键 |
| member_id | 提交会员 |
| feedback_type | function 功能建议、content 内容质量、experience 使用体验、complaint 投诉 |
| dedup_key | 去重键，同一会员同一内容重复提交时相同 |
| is_duplicate | 是否重复提交 |
| submitted_at | 提交时间 |
| is_test / deleted_at | 同上 |

用于 M13：按类型统计条数，重复提交只计 1 条。

### 2.13 ticket（问题单）

| 字段 | 含义 |
| --- | --- |
| id | 问题单主键，形如 TCK-0001 |
| ticket_no | 问题单编号 |
| severity | 级别：P0、P1、P2、P3 |
| status | open 处理中、closed 已关闭 |
| opened_at | 创建时间 |
| first_response_seconds | 首次响应耗时（秒） |
| closed_at | 关闭时间 |
| reopened_at | 重开时间 |
| merged_into | 合并到的主单，非空表示已被合并 |
| is_test / deleted_at | 同上 |

用于 M14（新增，按 opened_at）、M15（关闭，按 closed_at 且关闭后未重开）、M16（遗留，窗口结束时仍为 open）、M17 与 M18（首次响应时长，按级别取平均）。被合并的重复单不计入新增，避免同一问题重复计数。

### 2.14 probe_result（探活结果）

| 字段 | 含义 |
| --- | --- |
| id | 探活主键 |
| target | 探活目标 |
| probe_ts | 探活时间，每 5 分钟一次 |
| success | 是否成功 |
| is_maintenance | 是否落在计划维护窗口 |
| is_test / deleted_at | 同上 |

用于 M19：分母剔除计划维护窗口内的探活，避免把计划内停机算成不可用。

### 2.15 http_sample（接口采样）

| 字段 | 含义 |
| --- | --- |
| id | 采样主键 |
| route | 接口路由 |
| ts | 采样时间 |
| duration_ms | 响应耗时（毫秒） |
| status_code | 状态码 |
| is_test / deleted_at | 同上 |

用于 M20：剔除健康检查与静态资源路由，用窗口函数取 95 分位。

## 3. 指标到表的映射

| 指标 | 主表 | 辅助表 |
| --- | --- | --- |
| M01 活跃员工数 | employee_login | employee |
| M02 活跃会员数 | member_visit | member |
| M03 新增会员档案数 | member_profile_change | member |
| M04 更新会员档案数 | member_profile_change | member |
| M05 活动发布数 | activity | 无 |
| M06 活动报名人次 | activity_registration | activity |
| M07 商机新建数 | opportunity | 无 |
| M08 商机状态推进数 | opportunity_stage_log | opportunity |
| M09 知识库检索次数 | kb_search | employee |
| M10 知识库检索无结果率 | kb_search | employee |
| M11 AI 工具调用次数 | ai_tool_call | employee |
| M12 AI 人工复核通过率 | ai_tool_call | employee |
| M13 反馈数（按类型） | feedback | member |
| M14 问题单新增数 | ticket | 无 |
| M15 问题单关闭数 | ticket | 无 |
| M16 问题单遗留数 | ticket | 无 |
| M17 P0 平均响应时长 | ticket | 无 |
| M18 P1 平均响应时长 | ticket | 无 |
| M19 系统可用率 | probe_result | 无 |
| M20 接口 P95 响应时间 | http_sample | 无 |

## 4. 换成生产只读副本的步骤

1. 申请只读账号，只授予 app 与 ops 两个 schema 的 SELECT 权限，禁止在主库上跑聚合。
2. 把 scripts/run_metrics.py 里的连接改成生产只读副本，保留 :ws 与 :we 两个窗口参数不动。
3. 时间列在生产是 timestamp 类型，演示库是文本；取数语句用字符串字面量比较，两种类型都能隐式转换，无需改写。
4. 首次切换时先跑一遍全量取数，与手工抽样的两三个指标核对，确认口径一致后再进周报。
5. 生产环境建议把取数结果同时落一份快照，便于周报复核时追溯。

## 5. 演示库数据量

| 表 | 行数量级 | 说明 |
| --- | --- | --- |
| employee | 24 | 含 1 个测试账号、1 个离职、1 个软删除 |
| member | 96 | 含 3 个测试账号、2 个软删除、4 个已注销 |
| employee_login | 数百 | 覆盖第 46 至 48 周 |
| member_visit | 数百 | 覆盖第 46 至 48 周 |
| activity | 21 | 每周 6 至 8 场 |
| activity_registration | 数百 | 含少量取消与测试报名 |
| opportunity | 41 | 覆盖第 46 至 48 周 |
| opportunity_stage_log | 近百 | 含前进与回退 |
| kb_search | 约 1000 | 含无结果与异常 |
| ai_tool_call | 约 600 | 含待复核 |
| feedback | 约 110 | 四类反馈 |
| ticket | 90 | 含重开、合并、未响应 |
| probe_result | 6048 | 每周 2016 次，每 5 分钟一次 |
| http_sample | 9169 | 每周约 2600 至 3000 条 |
| member_profile_change | 近百 | 含建档、更新与数据迁移 |

合计约 1.85 万行，全部由脚本生成。
