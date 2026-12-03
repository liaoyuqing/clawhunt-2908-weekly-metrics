# 会员空间平台 · 试运行周报与指标口径工具链

把「试运行周报模板 + 指标口径」做成一套可复跑的工具链，而不是一份静态文档：20 个指标的口径、取数 SQL、周报模板（Markdown 与 Word）、示例周报全部由脚本生成，改一处就能用一条命令重出全套文件并自检。

## 一、交付物

| 文件 | 说明 |
| --- | --- |
| docs/metrics-definition.md | 指标口径说明表：20 个指标，每个含定义、计算公式、数据来源、统计时间窗、排除规则、拆分维度与取数实现 |
| docs/metrics-sql.md | 取数 SQL 与监控面板说明：每个指标一段可直接执行的 SQL，监控类指标另给面板查询式 |
| docs/weekly-report-template.md | 周报模板：本周结论三句话、指标表（本周、上周、环比）、Top 5 问题与进展、下周计划、需客户决策事项 |
| docs/weekly-report-template.docx | 周报模板 Word 版，与 Markdown 同构，可直接发给客户填写 |
| docs/sample-weekly-report.md | 示例周报：全部虚构数据，数字由演示库实算得出，不是手填 |
| docs/sample-weekly-report.docx | 示例周报 Word 版 |
| docs/data-sources.md | 数据源字典：15 张表的字段、用途与指标映射，以及换成真实库的步骤 |
| docs/checks/ | 检查日志：取数明细、排除规则生效证明、Word 生成记录、AC 自检、负向对照、一键复跑 |

## 二、快速开始

```
pip install -r requirements.txt
python scripts/run_all.py
```

七个步骤依次执行：生成演示库、渲染口径文档、执行取数、渲染示例周报、生成 Word 版、自检断言、负向对照。本机约 6 秒跑完，任一步返回非零即中止，日志写在 docs/checks/all.log。

只跑自检：

```
python scripts/verify_report.py
```

退出码 0 表示 18 项 AC 断言与 5 项卫生扫描全部通过，明细写 docs/checks/verify.log 与 docs/checks/ac-evidence.log。

## 三、20 个指标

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

## 四、口径约定

- 时区固定为 Asia/Shanghai（UTC+8），统计窗口固定为周一 00:00:00 至周日 23:59:59，闭区间，按事件发生时间归属自然周。
- 发送时点为每周五 17:00，报告覆盖上一个完整自然周，保证每期都是满 7 天可比窗口。
- 每个指标必须具备定义、计算公式、数据来源、统计时间窗、排除规则五个要素，缺一视为口径未定义。
- 统一排除测试账号（is_test 为 true 的账号及其产生的全部事件）与软删除记录（deleted_at 非空）。
- 环比规则：计数类用百分比变化，比率类用百分点差，时长类用百分比变化；相对变化绝对值不超过 0.5% 记作持平。
- 问题单遗留数满足恒等式：本周遗留 = 上周遗留 + 本周新增 - 本周关闭，示例数据已按此校验。

## 五、目录结构

```
scripts/
  catalog.py            20 个指标的单一事实源（定义、公式、来源、窗口、排除、SQL、拆分、面板）
  build_demo_db.py      生成虚构演示库 build/demo.db（SQLite，约 1.85 万行）
  run_metrics.py        对本周与上周两个窗口执行全部取数 SQL，并做排除规则前后对比
  render_docs.py        渲染 docs/metrics-definition.md 与 docs/metrics-sql.md
  render_sample.py      渲染 docs/sample-weekly-report.md
  build_docx.py         把两份 Markdown 渲染成 Word
  verify_report.py      AC1 到 AC4 断言、环比复算、卫生扫描
  negative_control.py   注入破坏，验证自检脚本会变红
  run_all.py            一键复跑全部步骤
docs/
  metrics-definition.md  指标口径说明表
  metrics-sql.md         取数 SQL 与面板说明
  weekly-report-template.md / .docx   周报模板
  sample-weekly-report.md / .docx     示例周报
  data-sources.md        数据源字典
  checks/                全部检查日志
build/                   演示库与取数结果，运行后生成，不入库
```

## 六、自检与证据

- 18 项 AC 断言逐条对应四份验收标准，五列证据表见 docs/checks/ac-evidence.log（检查项、方法、预期、实测、证据文件）。
- 5 项卫生扫描：密钥前缀、40 位提交哈希、裸 IP 与主机名、本机绝对路径、未完成标记，全部要求命中 0。
- 负向对照 4 个用例：删掉某指标的排除规则、篡改某行环比、改掉决策栏目名、插入未完成标记，自检脚本必须全部报错，结果见 docs/checks/negative-control.log。
- 排除规则生效证明见 docs/checks/exclusion-proof.log：抽样 5 个指标，排除前与排除后的数值差均大于 0。

## 七、已知限制

- 演示库是单文件 SQLite，生产库是 PostgreSQL；取数语句是标准 SQL（含窗口函数），换库只需替换连接与 schema 前缀，口径不变。
- 探活记录与接口采样没有账号维度，排除规则只对业务表生效，这两项改为排除维护窗口与健康检查路由，已在口径表 4.4 节写明。
- 演示数据覆盖连续三周（第 46 至 48 周），足以演示环比，但不足以做季节性分析。
- 周报只出表格，不含趋势图；如需图表，可在渲染脚本里接图表库，指标表结构不变。
- 示例周报里的问题描述、责任组与决策事项均为虚构，用于演示栏目写法，不对应任何真实项目。
