# 会员空间平台 · 试运行周报指标口径说明表

| 项目 | 内容 |
| --- | --- |
| 口径版本 | v1.0 |
| 适用阶段 | 第四阶段 联调、试运行与上线 |
| 统计时区 | Asia/Shanghai（UTC+8） |
| 统计窗口 | 周一 00:00:00 至 周日 23:59:59 |
| 发送时点 | 每周五 17:00 发送上一个完整自然周的数据 |
| 指标数量 | 20 项 |
| 单一事实源 | scripts/catalog.py，本文件由 scripts/render_docs.py 渲染，不手工编辑 |

## 1. 使用说明

本表是试运行周报的取数契约。周报里的每一个数字都必须能在本表找到对应的定义、公式、数据来源、时间窗与排除规则；五要素缺一不可，缺项视为口径未定义，不得出现在周报中。

- 统计窗口固定为周一 00:00:00 至 周日 23:59:59，按事件发生时间归属自然周；跨周的迟到数据在下一周按事件时间回补，周报备注注明回补量。
- 时区固定为Asia/Shanghai（UTC+8），取数脚本、监控面板、数据库会话三者必须一致，避免周末边界差 8 小时。
- 周报在每周五 17:00 发送上一个完整自然周的数据，因此报告覆盖的是上一个完整自然周，不是发送当周；这样保证每期都是满 7 天可比窗口。
- 口径变更走第 6 节的流程，历史周报不回改。

## 2. 指标总览

| 编号 | 指标 | 单位 | 方向 | 主数据源 |
| --- | --- | --- | --- | --- |
| M01 | 活跃员工数 | 人 | 越大越好 | employee_login、employee |
| M02 | 活跃会员数 | 家 | 越大越好 | member_visit、member |
| M03 | 新增会员档案数 | 家 | 越大越好 | member_profile_change、member |
| M04 | 更新会员档案数 | 家 | 越大越好 | member_profile_change |
| M05 | 活动发布数 | 场 | 越大越好 | activity |
| M06 | 活动报名人次 | 人次 | 越大越好 | activity_registration、activity |
| M07 | 商机新建数 | 个 | 越大越好 | opportunity |
| M08 | 商机状态推进数 | 次 | 越大越好 | opportunity_stage_log、opportunity |
| M09 | 知识库检索次数 | 次 | 越大越好 | kb_search |
| M10 | 知识库检索无结果率 | % | 越小越好 | kb_search |
| M11 | AI 工具调用次数 | 次 | 越大越好 | ai_tool_call |
| M12 | AI 人工复核通过率 | % | 越大越好 | ai_tool_call |
| M13 | 反馈数（按类型） | 条 | 越大越好 | feedback |
| M14 | 问题单新增数 | 单 | 越小越好 | ticket |
| M15 | 问题单关闭数 | 单 | 越大越好 | ticket |
| M16 | 问题单遗留数 | 单 | 越小越好 | ticket |
| M17 | P0 平均响应时长 | 分钟 | 越小越好 | ticket |
| M18 | P1 平均响应时长 | 分钟 | 越小越好 | ticket |
| M19 | 系统可用率 | % | 越大越好 | probe_result |
| M20 | 接口 P95 响应时间 | ms | 越小越好 | http_sample |

## 3. 逐项口径

### M01 活跃员工数

- **定义**：统计周内至少成功登录过一次工作台的在职员工人数；同一员工一周内多次登录只计 1 人。只统计工作台 Web 端登录，小程序端与后台运维登录不计入员工活跃。
- **计算公式**：COUNT(DISTINCT employee_id)，筛选条件为 login_at 落在窗口内且 client = workbench。
- **数据来源**：employee_login（登录事件表：employee_id、login_at、client、is_test、deleted_at）；employee（员工主数据：status、is_test、deleted_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 login_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；离职员工（employee.status = left）不计入活跃。
- **拆分维度**：按站点 site_id 可拆分到各空间，周报只报合计。
- **取数实现**：docs/metrics-sql.md 的 M01 小节

### M02 活跃会员数

- **定义**：统计周内至少打开过一次微信小程序会员端的会员企业数；同一会员一周内多次打开只计 1 家。仅统计小程序访问事件，官网访问不计入。
- **计算公式**：COUNT(DISTINCT member_id)，筛选条件为 visited_at 落在窗口内且 channel = miniprogram。
- **数据来源**：member_visit（小程序访问事件表：member_id、visited_at、channel）；member（会员档案：status、is_test、deleted_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 visited_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；已注销会员（member.status = closed）不计入活跃。
- **拆分维度**：按会员等级可拆分，周报只报合计。
- **取数实现**：docs/metrics-sql.md 的 M02 小节

### M03 新增会员档案数

- **定义**：统计周内首次建档的会员企业数。以档案变更日志的 create 事件为准，不直接用 member.created_at，避免主表时间与变更日志双记导致重复。
- **计算公式**：COUNT(DISTINCT member_id)，筛选条件为 changed_at 落在窗口内且 change_type = create。
- **数据来源**：member_profile_change（档案变更日志：member_id、change_type、change_source、changed_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 changed_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；历史数据迁移导入（change_source = migration）不计入新增，避免回灌数据虚增。
- **拆分维度**：与 M04 互斥：同一会员当周建档后又修改，只计新增，不计更新。
- **取数实现**：docs/metrics-sql.md 的 M03 小节

### M04 更新会员档案数

- **定义**：统计周内至少发生一次人工字段变更的会员企业数；同一会员一周内多次更新只计 1 家，更新次数作为拆分维度在备注给出。
- **计算公式**：COUNT(DISTINCT member_id)，筛选条件为 change_type = update 且 change_source = manual。
- **数据来源**：member_profile_change（档案变更日志：change_type、change_source、changed_fields）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 changed_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；系统自动回填（change_source = sync）与迁移导入不计入人工更新。
- **拆分维度**：更新事件条数（同一会员多次更新按次计），用于判断档案维护强度。
- **取数实现**：docs/metrics-sql.md 的 M04 小节

### M05 活动发布数

- **定义**：统计周内首次发布上线的活动场次，以 published_at 为准；草稿、撤回发布与已取消的活动不计。
- **计算公式**：COUNT(DISTINCT id)，筛选条件为 published_at 落在窗口内且 status in (published, closed)。
- **数据来源**：activity（活动主表：status、published_at、is_test、deleted_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 published_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；撤回发布（status = withdrawn）与草稿（status = draft）不计。
- **拆分维度**：按活动类型（沙龙、路演、培训）可拆分。
- **取数实现**：docs/metrics-sql.md 的 M05 小节

### M06 活动报名人次

- **定义**：统计周内确认生效的活动报名所占席位总数；一场活动一次报名可占多个席位，按席位计人次而不是按报名单数计。
- **计算公式**：SUM(seat_count)，筛选条件为 registered_at 落在窗口内且 status = confirmed。
- **数据来源**：activity_registration（报名表：activity_id、member_id、seat_count、status、registered_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 registered_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；取消报名（status = cancelled）与候补未转正（status = waitlist）不计。
- **拆分维度**：按活动逐场列出报名人次，用于识别冷热活动。
- **取数实现**：docs/metrics-sql.md 的 M06 小节

### M07 商机新建数

- **定义**：统计周内新建的商机数量，以创建时间为准；同一会员企业可以对应多个商机，按商机条数计。
- **计算公式**：COUNT(*)，筛选条件为 created_at 落在窗口内且 stage 不为 invalid。
- **数据来源**：opportunity（商机主表：stage、created_at、is_test、deleted_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 created_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；无效商机（stage = invalid）不计。
- **拆分维度**：按来源渠道（会员推荐、招商拜访、官网表单）可拆分。
- **取数实现**：docs/metrics-sql.md 的 M07 小节

### M08 商机状态推进数

- **定义**：统计周内商机阶段向前推进的次数；一次推进指阶段序号增大，阶段回退与同阶段内的字段修改不计。
- **计算公式**：COUNT(*)，筛选条件为 moved_at 落在窗口内且 direction = forward。
- **数据来源**：opportunity_stage_log（阶段变更日志：opportunity_id、from_stage、to_stage、direction、moved_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 moved_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；阶段回退（direction = backward）与同阶段变更（direction = same）不计。
- **拆分维度**：涉及商机数（去重），用于区分推进深度与推进广度。
- **取数实现**：docs/metrics-sql.md 的 M08 小节

### M09 知识库检索次数

- **定义**：统计周内工作台知识库发起的检索请求次数，按请求计数而不是按人去重；一次请求包含多个关键词仍计 1 次。
- **计算公式**：COUNT(*)，筛选条件为 searched_at 落在窗口内且 source 不为 warmup。
- **数据来源**：kb_search（检索日志：employee_id、query_text、hit_count、status、source、searched_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 searched_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；系统预热与健康检查检索（source = warmup）不计。
- **拆分维度**：按检索人、按知识库分类可拆分。
- **取数实现**：docs/metrics-sql.md 的 M09 小节

### M10 知识库检索无结果率

- **定义**：统计周内检索结果条数为 0 的请求占全部有效检索请求的比例；用户中途取消的请求不计入分母，避免把误触算成知识缺口。
- **计算公式**：ROUND(SUM(hit_count = 0 的请求数) * 100.0 / COUNT(*), 2)，分母为排除后请求数。
- **数据来源**：kb_search（hit_count、status）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 searched_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；取消请求（status = cancelled）不计入分子与分母。
- **拆分维度**：按检索人输出无结果 Top 20 查询词，作为知识库补录清单。
- **取数实现**：docs/metrics-sql.md 的 M10 小节

### M11 AI 工具调用次数

- **定义**：统计周内 AI 辅助工具被调用的次数，按调用记录计数；一次调用内部多次模型重试仍计 1 次。
- **计算公式**：COUNT(*)，筛选条件为 called_at 落在窗口内且 status 不为 rejected_input。
- **数据来源**：ai_tool_call（调用记录：tool_key、status、called_at、review_status）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 called_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；入参校验失败（status = rejected_input）不计，避免把误触计入使用量。
- **拆分维度**：按 tool_key 拆分到各工具，用于判断工具使用结构。
- **取数实现**：docs/metrics-sql.md 的 M11 小节

### M12 AI 人工复核通过率

- **定义**：统计周内已人工复核的 AI 输出中复核结论为通过的比例；待复核与无需复核的调用不计入分母，避免把未处理的积压算成质量下降。
- **计算公式**：ROUND(通过数 * 100.0 / (通过数 + 驳回数), 2)，分母不含 pending 与 not_required。
- **数据来源**：ai_tool_call（review_status、reviewed_at）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 reviewed_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；待复核（pending）与无需复核（not_required）不计入分子与分母。
- **拆分维度**：按 tool_key 拆分通过率，用于定位低质量工具。
- **取数实现**：docs/metrics-sql.md 的 M12 小节

### M13 反馈数（按类型）

- **定义**：统计周内会员提交的反馈条数，并按反馈类型分组；一条反馈只归一个类型，重复提交按去重标记只计最早一条。
- **计算公式**：COUNT(*)，按 feedback_type 分组；周报展示总数与四类拆分。
- **数据来源**：feedback（反馈表：feedback_type、submitted_at、is_duplicate、dedup_key）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 submitted_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；重复提交（is_duplicate = true）与已合并反馈不计。
- **拆分维度**：功能建议、内容质量、使用体验、投诉四类，周报备注列展示拆分。
- **取数实现**：docs/metrics-sql.md 的 M13 小节

### M14 问题单新增数

- **定义**：统计周内新建的问题单数量，并按 P0 到 P3 分级展示；由监控告警合并产生的子单只计主单。
- **计算公式**：COUNT(*)，按 severity 分组；周报展示总数与 P0 到 P3 拆分。
- **数据来源**：ticket（问题单：severity、status、opened_at、merged_into）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 opened_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；被合并的子单（merged_into 非空）不计。
- **拆分维度**：分级定义：P0 阻断核心流程或数据错误；P1 主流程受损但有绕行；P2 局部功能异常；P3 体验与文案问题。
- **取数实现**：docs/metrics-sql.md 的 M14 小节

### M15 问题单关闭数

- **定义**：统计周内关闭的问题单数量，以最后一次关闭时间归属周，不要求创建在本周；关闭后又被重开且当前仍打开的单不计入关闭数，回落到遗留数。
- **计算公式**：COUNT(*)，筛选条件为 closed_at 落在窗口内。
- **数据来源**：ticket（closed_at、reopened_at、severity）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 closed_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；关闭后重开（closed_at 为空）的单不计入关闭数，只在遗留数中体现。
- **拆分维度**：与 M14 口径独立：本周关闭的单可能是前几周开的，因此关闭数不要求与新增数相等。
- **取数实现**：docs/metrics-sql.md 的 M15 小节

### M16 问题单遗留数

- **定义**：时点指标：截至周日 23:59:59 仍未关闭的问题单累计数量，按 P0 到 P3 展示；不按开单周截断，反映真实积压。
- **计算公式**：COUNT(*)，筛选条件为 opened_at 不晚于窗口结束且 closed_at 为空或晚于窗口结束。
- **数据来源**：ticket（opened_at、closed_at、severity）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 窗口结束时点 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；已合并的子单（merged_into 非空）不计。
- **拆分维度**：时点指标：环比按周末时点对比，不与周内新增或关闭直接相减。
- **取数实现**：docs/metrics-sql.md 的 M16 小节

### M17 P0 平均响应时长

- **定义**：统计周内新建的 P0 问题单，从创建到首次人工响应的平均时长；自动回复与机器人应答不计入首次响应。
- **计算公式**：ROUND(AVG(first_response_seconds) / 60, 1)，单位分钟，仅统计已响应的单。
- **数据来源**：ticket（first_response_seconds：工单服务在首次人工响应时写入的派生列，单位秒）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 opened_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；未响应（first_response_seconds 为空）不计入均值，未响应单数在备注单列。
- **拆分维度**：本周 P0 单数、未响应单数；目标值 P0 不高于 30 分钟。
- **取数实现**：docs/metrics-sql.md 的 M17 小节

### M18 P1 平均响应时长

- **定义**：统计周内新建的 P1 问题单，从创建到首次人工响应的平均时长；口径与 P0 一致，仅严重级别不同。
- **计算公式**：ROUND(AVG(first_response_seconds) / 60, 1)，单位分钟，仅统计已响应的单。
- **数据来源**：ticket（first_response_seconds）
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 opened_at 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；未响应（first_response_seconds 为空）不计入均值，未响应单数在备注单列。
- **拆分维度**：本周 P1 单数、未响应单数；目标值 P1 不高于 4 小时。
- **取数实现**：docs/metrics-sql.md 的 M18 小节

### M19 系统可用率

- **定义**：统计周内 5 分钟一次探活的成功比例；探活覆盖工作台、小程序接口、管理端三个入口，同一时刻任一入口失败即计该次探活失败。
- **计算公式**：ROUND(成功探活数 * 100.0 / 有效探活数, 3)，有效探活数剔除计划维护窗口。
- **数据来源**：probe_result（探活结果表：probe_ts、target、success、is_maintenance）；监控面板 Prometheus 同名指标
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 probe_ts 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；计划维护窗口（is_maintenance = 1）的探活不计入分子与分母；发布窗口内的失败照常计入，不做豁免。
- **拆分维度**：理论探活数：一周 7 天 × 24 小时 × 12 次 = 2016 次；剔除维护窗口后为分母。
- **取数实现**：docs/metrics-sql.md 的 M19 小节

### M20 接口 P95 响应时间

- **定义**：统计周内网关记录的全部已完成请求的 P95 响应时间；P95 采用 nearest-rank 法，即升序后第 ceil(0.95 × 样本数) 个样本的值。
- **计算公式**：对窗口内样本按 duration_ms 升序排序，取第 ceil(0.95 × N) 个值；N 为有效样本数。
- **数据来源**：http_sample（网关采样表：route、ts、duration_ms、status_code）；监控面板 Prometheus 直方图
- **统计时间窗**：周一 00:00:00 至 周日 23:59:59（Asia/Shanghai（UTC+8）），按 ts 归属自然周
- **排除规则**：排除测试账号（账号主数据 is_test = true，以及该账号产生的全部事件记录）与软删除记录（deleted_at 非空，含被软删除后再次写入的历史行）；探活与静态资源请求（route 为 healthz 或 static）不计；5xx 请求照常计入，慢失败同样影响体验。
- **拆分维度**：按路由分组 P95，用于定位长尾接口；周报只报全局 P95。
- **取数实现**：docs/metrics-sql.md 的 M20 小节

## 4. 统一排除规则

本节是验收标准第 2 条要求写明的内容，也是第 3 节每条排除规则的共同底座。

### 4.1 测试账号

- 判定依据是账号主数据的 is_test 字段为 true，不按账号名、手机号段或邮箱后缀模糊匹配。
- 排除是双端的：既排除测试账号本身（employee、member 主表行），也排除该账号产生的事件行（登录、访问、报名、检索、调用、反馈、工单）。事件表同样带 is_test 冗余列，取数时两端都要判断，避免主表改了标记而历史事件漏排。
- 测试账号清单由运维在账号主数据维护，新增测试账号必须同时把 is_test 置为 true，否则会污染周报。

### 4.2 软删除记录

- 判定依据是 deleted_at 非空。业务表统一采用软删除，物理删除只发生在合规要求下的离线归档。
- JOIN 关联的两张表都要判断 deleted_at：主表未删但事件行已删、或事件行未删但主表已删，都不计入。
- 被软删除后又因数据修复重新写入的行仍保留 deleted_at，继续排除，直到走完恢复流程清空该字段。

### 4.3 规则生效的证明

规则不能只写在文档里。scripts/run_metrics.py 对 5 个代表性指标同时计算排除前与排除后的数值，差值写入 docs/checks/exclusion-proof.log；差值必须大于 0，否则说明演示数据里没有测试账号或软删除样本，规则未被真正验证。

### 4.4 明确不排除的内容

为避免选择性美化，以下内容照常计入：发布窗口内的探活失败、5xx 请求的响应时间、候补转正前的报名、未关闭的遗留工单。排除规则只针对测试与已删除数据，不针对不好看的数据。

## 5. 环比与数值规则

| 指标类型 | 环比算法 | 展示格式 | 示例 |
| --- | --- | --- | --- |
| 计数类 | (本周 - 上周) / 上周 × 100% | 百分比，保留 1 位小数 | 21 人比 18 人，环比 +16.7% |
| 比率类 | 本周值 - 上周值 | 百分点差，保留 2 位小数 | 99.812% 比 99.901%，环比 -0.089 pp |
| 时长类 | (本周 - 上周) / 上周 × 100% | 百分比，保留 1 位小数 | 22.4 分钟比 25.1 分钟，环比 -10.8% |

- 上周为 0 且本周大于 0 时，环比写「新增」，不做除零。
- 两周都为 0 时，环比写「持平」。
- 相对变化绝对值不超过 0.5% 时按「持平」处理，避免噪声被读成趋势。
- 比率类与时长类同时标注方向：方向为越小越好的指标，环比为负是改善。

## 6. 口径变更流程

1. 修改 scripts/catalog.py 中对应指标的字段，不直接改渲染产物。
2. 重跑 scripts/render_docs.py 与 scripts/verify_report.py，校验通过才可发布。
3. 口径版本号加 0.1，并在周报附录的口径变更记录里写明变更项、原因、生效周。
4. 历史周报保持原口径，不回溯重算；跨版本对比时在周报备注注明口径差异。

