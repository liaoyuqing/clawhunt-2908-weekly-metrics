# -*- coding: utf-8 -*-
"""生成演示库 build/demo.db（全部为虚构数据）。

演示库用于证明 20 条取数 SQL 可以真实执行，并支撑示例周报的数字。
所有主体使用编号（EMP-0001、MEM-0001 等），不含任何真实企业或个人信息。
随机种子固定，重复运行结果一致。
"""
import os
import random
import sqlite3
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "build", "demo.db")
SEED = 2908
WEEKS = [
    ("2026-W46", datetime(2026, 11, 9)),
    ("2026-W47", datetime(2026, 11, 16)),
    ("2026-W48", datetime(2026, 11, 23)),
]
FMT = "%Y-%m-%d %H:%M:%S"

DDL = [
    "CREATE TABLE employee (id TEXT PRIMARY KEY, employee_no TEXT, site_id TEXT, status TEXT, is_test INTEGER, created_at TEXT, deleted_at TEXT)",
    "CREATE TABLE employee_login (id TEXT PRIMARY KEY, employee_id TEXT, login_at TEXT, client TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE member (id TEXT PRIMARY KEY, member_no TEXT, site_id TEXT, status TEXT, is_test INTEGER, created_at TEXT, deleted_at TEXT)",
    "CREATE TABLE member_visit (id TEXT PRIMARY KEY, member_id TEXT, visited_at TEXT, channel TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE member_profile_change (id TEXT PRIMARY KEY, member_id TEXT, change_type TEXT, change_source TEXT, changed_fields TEXT, changed_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE activity (id TEXT PRIMARY KEY, title TEXT, status TEXT, published_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE activity_registration (id TEXT PRIMARY KEY, activity_id TEXT, member_id TEXT, seat_count INTEGER, status TEXT, registered_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE opportunity (id TEXT PRIMARY KEY, member_id TEXT, stage TEXT, created_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE opportunity_stage_log (id TEXT PRIMARY KEY, opportunity_id TEXT, from_stage TEXT, to_stage TEXT, direction TEXT, moved_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE kb_search (id TEXT PRIMARY KEY, employee_id TEXT, query_text TEXT, hit_count INTEGER, status TEXT, source TEXT, searched_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE ai_tool_call (id TEXT PRIMARY KEY, employee_id TEXT, tool_key TEXT, status TEXT, review_status TEXT, called_at TEXT, reviewed_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE feedback (id TEXT PRIMARY KEY, member_id TEXT, feedback_type TEXT, dedup_key TEXT, is_duplicate INTEGER, submitted_at TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE ticket (id TEXT PRIMARY KEY, ticket_no TEXT, severity TEXT, status TEXT, opened_at TEXT, first_response_seconds INTEGER, closed_at TEXT, reopened_at TEXT, merged_into TEXT, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE probe_result (id TEXT PRIMARY KEY, target TEXT, probe_ts TEXT, success INTEGER, is_maintenance INTEGER, is_test INTEGER, deleted_at TEXT)",
    "CREATE TABLE http_sample (id TEXT PRIMARY KEY, route TEXT, ts TEXT, duration_ms INTEGER, status_code INTEGER, is_test INTEGER, deleted_at TEXT)",
]

INDEXES = [
    "CREATE INDEX ix_login ON employee_login(login_at)",
    "CREATE INDEX ix_visit ON member_visit(visited_at)",
    "CREATE INDEX ix_change ON member_profile_change(changed_at)",
    "CREATE INDEX ix_ticket_open ON ticket(opened_at)",
    "CREATE INDEX ix_probe ON probe_result(probe_ts)",
    "CREATE INDEX ix_http ON http_sample(ts)",
]

QUERIES = [
    "会员权益如何申请",
    "场地预订流程",
    "入驻材料清单",
    "活动报名条件",
    "发票开具方式",
    "企业认证审核时长",
    "会员等级升级规则",
    "招商政策",
    "会议室收费标准",
    "小程序登录失败",
]

TOOLS = ["policy_qa", "doc_summary", "member_profile_draft", "activity_copy", "lead_score"]


def f(dt):
    return dt.strftime(FMT)


def at(week_start, day, hour, minute=0):
    return week_start + timedelta(days=day, hours=hour, minutes=minute)


def build():
    rnd = random.Random(SEED)
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    for ddl in DDL:
        cur.execute(ddl)

    employees = []
    for i in range(1, 25):
        eid = "EMP-%04d" % i
        status = "left" if i == 23 else "active"
        is_test = 1 if i == 22 else 0
        deleted = "2026-11-10 09:00:00" if i == 24 else None
        site = "SITE-A" if i % 2 == 0 else "SITE-B"
        employees.append((eid, "E%03d" % i, site, status, is_test, "2026-09-01 10:00:00", deleted))
    cur.executemany("INSERT INTO employee VALUES (?,?,?,?,?,?,?)", employees)

    members = []
    created_week = {}
    for i in range(1, 97):
        mid = "MEM-%04d" % i
        is_test = 1 if i in (7, 8, 9) else 0
        deleted = "2026-11-12 11:00:00" if i in (1, 2) else None
        status = "closed" if i in (3, 4, 5, 6) else "active"
        if i <= 72:
            created = datetime(2026, 10, 5, 10, 0, 0) + timedelta(days=i % 20)
        elif i <= 81:
            created = at(WEEKS[0][1], i % 7, 10, 30)
        elif i <= 88:
            created = at(WEEKS[1][1], i % 7, 10, 30)
        else:
            created = at(WEEKS[2][1], i % 7, 10, 30)
        created_week[mid] = created
        site = "SITE-A" if i % 3 else "SITE-B"
        members.append((mid, "M%03d" % i, site, status, is_test, f(created), deleted))
    cur.executemany("INSERT INTO member VALUES (?,?,?,?,?,?,?)", members)

    emp_map = {r[0]: r for r in employees}
    mem_map = {r[0]: r for r in members}

    n = [0]

    def nid(prefix):
        n[0] += 1
        return "%s-%06d" % (prefix, n[0])

    logins = []
    for wname, wstart in WEEKS:
        for eid, _no, _site, status, is_test, _c, deleted in employees:
            if deleted:
                count = 3
            elif is_test:
                count = 12
            elif status == "left":
                count = 1 if rnd.random() < 0.25 else 0
            else:
                count = rnd.randint(1, 5) if rnd.random() < 0.88 else 0
            for _ in range(count):
                ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 21), rnd.randint(0, 59))
                client = "workbench" if rnd.random() < 0.93 else "miniprogram"
                logins.append((nid("LOG"), eid, f(ts), client, is_test, None))
    for wname, wstart in WEEKS:
        for _ in range(2):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 18))
            logins.append((nid("LOG"), "EMP-0005", f(ts), "workbench", 0, f(ts)))
    cur.executemany("INSERT INTO employee_login VALUES (?,?,?,?,?,?)", logins)

    visits = []
    for wname, wstart in WEEKS:
        for mid, _no, _site, status, is_test, _c, deleted in members:
            if deleted:
                continue
            if is_test:
                count = 10
            elif status == "closed":
                count = 0
            else:
                count = rnd.randint(1, 6) if rnd.random() < 0.62 else 0
            for _ in range(count):
                ts = at(wstart, rnd.randint(0, 6), rnd.randint(7, 23), rnd.randint(0, 59))
                channel = "miniprogram" if rnd.random() < 0.95 else "web"
                visits.append((nid("VIS"), mid, f(ts), channel, is_test, None))
    cur.executemany("INSERT INTO member_visit VALUES (?,?,?,?,?,?)", visits)

    changes = []
    for mid, _no, _site, status, is_test, created, deleted in members:
        ts = datetime.strptime(created, FMT)
        if ts >= WEEKS[0][1]:
            changes.append((nid("CHG"), mid, "create", "manual", "member_name,contact", created, is_test, deleted))
    for wi, (wname, wstart) in enumerate(WEEKS):
        for mid in ("MEM-0010", "MEM-0011"):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 17))
            changes.append((nid("CHG"), mid, "create", "migration", "member_name", f(ts), 0, None))
        pool = [r[0] for r in members if r[4] == 0 and r[6] is None and r[3] == "active"]
        for mid in rnd.sample(pool, 20 + wi * 2):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 19), rnd.randint(0, 59))
            changes.append((nid("CHG"), mid, "update", "manual", "contact,industry", f(ts), 0, None))
        for mid in rnd.sample(pool, 9):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(0, 23))
            changes.append((nid("CHG"), mid, "update", "sync", "annual_revenue", f(ts), 0, None))
        ts = at(wstart, 2, 14, 0)
        changes.append((nid("CHG"), "MEM-0095", "update", "manual", "contact", f(ts), 1, None))
    cur.executemany("INSERT INTO member_profile_change VALUES (?,?,?,?,?,?,?,?)", changes)

    activities = []
    act_ids = []
    week_first_act = []
    for wi, (wname, wstart) in enumerate(WEEKS):
        for k in range(6 + wi):
            aid = "ACT-%s-%02d" % (wname[5:], k + 1)
            ts = at(wstart, k % 7, 10 + (k % 6), 0)
            status = "closed" if (wi < 2 or k < 3) else "published"
            activities.append((aid, "第 %d 周活动 %d" % (wi + 46, k + 1), status, f(ts), 0, None))
            act_ids.append((aid, ts))
            if k == 0:
                week_first_act.append((aid, ts))
        activities.append(("ACT-%s-D1" % wname[5:], "草稿活动", "draft", None, 0, None))
        activities.append(("ACT-%s-W1" % wname[5:], "撤回活动", "withdrawn", f(at(wstart, 3, 15)), 0, None))
    cur.executemany("INSERT INTO activity VALUES (?,?,?,?,?,?)", activities)

    regs = []
    active_members = [r[0] for r in members if r[4] == 0 and r[6] is None]
    for aid, ts in act_ids:
        for mid in rnd.sample(active_members, rnd.randint(5, 12)):
            r = rnd.random()
            if r < 0.9:
                status = "confirmed"
            elif r < 0.97:
                status = "cancelled"
            else:
                status = "waitlist"
            reg_ts = ts + timedelta(hours=rnd.randint(0, 48))
            regs.append((nid("REG"), aid, mid, rnd.randint(1, 3), status, f(reg_ts), 0, None))
    for aid, ts in week_first_act:
        for mid in ("MEM-0007", "MEM-0008"):
            regs.append((nid("REG"), aid, mid, 1, "confirmed", f(ts + timedelta(hours=3)), 1, None))
    cur.executemany("INSERT INTO activity_registration VALUES (?,?,?,?,?,?,?,?)", regs)

    opps = []
    opp_ids = []
    stages = ["lead", "qualified", "proposal", "negotiation", "won"]
    for wi, (wname, wstart) in enumerate(WEEKS):
        for k in range(rnd.randint(10 + wi * 2, 11 + wi * 2)):
            oid = "OPP-%s-%02d" % (wname[5:], k + 1)
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 18), rnd.randint(0, 59))
            stage = stages[min(4, wi + rnd.randint(0, 1))]
            opps.append((oid, rnd.choice(active_members), stage, f(ts), 0, None))
            opp_ids.append(oid)
    opps.append(("OPP-X-01", "MEM-0007", "invalid", f(WEEKS[1][1]), 0, None))
    cur.executemany("INSERT INTO opportunity VALUES (?,?,?,?,?,?)", opps)

    logs = []
    for wi, (wname, wstart) in enumerate(WEEKS):
        for _ in range(20 + wi * 3):
            oid = rnd.choice(opp_ids)
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 19), rnd.randint(0, 59))
            logs.append((nid("STG"), oid, "qualified", "proposal", "forward", f(ts), 0, None))
        for _ in range(4):
            oid = rnd.choice(opp_ids)
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 19))
            logs.append((nid("STG"), oid, "proposal", "qualified", "backward", f(ts), 0, None))
        for _ in range(2):
            oid = rnd.choice(opp_ids)
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 19))
            logs.append((nid("STG"), oid, "lead", "lead", "same", f(ts), 0, None))
    cur.executemany("INSERT INTO opportunity_stage_log VALUES (?,?,?,?,?,?,?,?)", logs)

    searches = []
    active_emp = [r[0] for r in employees if r[4] == 0 and r[6] is None and r[3] == "active"]
    for wi, (wname, wstart) in enumerate(WEEKS):
        for _ in range(rnd.randint(300 + wi * 15, 340 + wi * 15)):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 20), rnd.randint(0, 59))
            hit = 0 if rnd.random() < 0.11 else rnd.randint(1, 18)
            searches.append((nid("KBS"), rnd.choice(active_emp), rnd.choice(QUERIES), hit, "ok", "user", f(ts), 0, None))
        for _ in range(6):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(0, 23))
            searches.append((nid("KBS"), "EMP-0001", "系统预热", 3, "ok", "warmup", f(ts), 0, None))
        for _ in range(3):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 20))
            searches.append((nid("KBS"), "EMP-0002", rnd.choice(QUERIES), 0, "cancelled", "user", f(ts), 0, None))
        for _ in range(15):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 18))
            searches.append((nid("KBS"), "EMP-0022", rnd.choice(QUERIES), 1, "ok", "user", f(ts), 1, None))
    cur.executemany("INSERT INTO kb_search VALUES (?,?,?,?,?,?,?,?,?)", searches)

    calls = []
    for wi, (wname, wstart) in enumerate(WEEKS):
        for _ in range(rnd.randint(190 + wi * 15, 200 + wi * 15)):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 20), rnd.randint(0, 59))
            r = rnd.random()
            status = "ok" if r < 0.95 else "failed"
            if rnd.random() < 0.03:
                status = "rejected_input"
            rr = rnd.random()
            if rr < 0.55:
                review = "approved"
            elif rr < 0.64:
                review = "rejected"
            elif rr < 0.88:
                review = "pending"
            else:
                review = "not_required"
            reviewed = None
            if review in ("approved", "rejected"):
                reviewed = f(ts + timedelta(minutes=rnd.randint(5, 40)))
            calls.append((nid("AIC"), rnd.choice(active_emp), rnd.choice(TOOLS), status, review, f(ts), reviewed, 0, None))
        for _ in range(8):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(9, 18))
            calls.append((nid("AIC"), "EMP-0022", rnd.choice(TOOLS), "ok", "approved", f(ts), f(ts), 1, None))
    cur.executemany("INSERT INTO ai_tool_call VALUES (?,?,?,?,?,?,?,?,?)", calls)

    fbs = []
    types = ["function", "content", "experience", "complaint"]
    weights = [0.4, 0.25, 0.25, 0.1]
    for wi, (wname, wstart) in enumerate(WEEKS):
        for _ in range(rnd.randint(30 + wi * 3, 34 + wi * 3)):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 22), rnd.randint(0, 59))
            t = rnd.choices(types, weights=weights)[0]
            fbs.append((nid("FB"), rnd.choice(active_members), t, "k-%s" % rnd.randint(1000, 9999), 0, f(ts), 0, None))
        for _ in range(2):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 22))
            fbs.append((nid("FB"), "MEM-0012", "function", "dup-%s" % wname, 1, f(ts), 0, None))
        for _ in range(3):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(8, 22))
            fbs.append((nid("FB"), "MEM-0094", "content", "t-%s-%d" % (wname, rnd.randint(1, 999)), 0, f(ts), 1, None))
    cur.executemany("INSERT INTO feedback VALUES (?,?,?,?,?,?,?,?)", fbs)

    tickets = []
    ticket_rows = []
    tn = [0]
    for wi, (wname, wstart) in enumerate(WEEKS):
        plan = [("P0", 1 + wi % 2), ("P1", 5), ("P2", 10 + wi), ("P3", 12 + wi)]
        for sev, cnt in plan:
            for _ in range(cnt):
                tn[0] += 1
                opened = at(wstart, rnd.randint(0, 6), rnd.randint(7, 22), rnd.randint(0, 59))
                if sev == "P0":
                    frs = rnd.randint(600, 3600) if rnd.random() > 0.03 else None
                elif sev == "P1":
                    frs = rnd.randint(3600, 18000) if rnd.random() > 0.03 else None
                elif sev == "P2":
                    frs = rnd.randint(18000, 86400)
                else:
                    frs = rnd.randint(86400, 259200)
                closed = None
                reopened = None
                r = rnd.random()
                if r < 0.58:
                    closed = opened + timedelta(hours=rnd.randint(2, 96))
                elif r < 0.66:
                    closed = opened + timedelta(hours=rnd.randint(2, 48))
                    reopened = closed + timedelta(hours=2)
                    closed = None
                merged = None
                if rnd.random() < 0.05:
                    merged = "TCK-%05d" % max(1, tn[0] - 1)
                row = ("TCK-%05d" % tn[0], "TCK-%05d" % tn[0], sev, "open" if closed is None else "closed",
                       f(opened), frs, f(closed) if closed else None,
                       f(reopened) if reopened else None, merged, 0, None)
                tickets.append(row)
        for _ in range(2):
            tn[0] += 1
            opened = at(wstart, rnd.randint(0, 6), rnd.randint(7, 22))
            tickets.append(("TCK-%05d" % tn[0], "TCK-%05d" % tn[0], "P2", "closed",
                            f(opened), 7200, f(opened + timedelta(hours=5)), None, None, 1, None))
    cur.executemany("INSERT INTO ticket VALUES (?,?,?,?,?,?,?,?,?,?,?)", tickets)

    probes = []
    for wname, wstart in WEEKS:
        for k in range(2016):
            ts = wstart + timedelta(minutes=5 * k)
            success = 1
            if rnd.random() < 0.0022:
                success = 0
            maint = 0
            if wname == "2026-W48" and 864 <= k < 888:
                maint = 1
                success = 0
            probes.append((nid("PRB"), "member-space", f(ts), success, maint, 0, None))
    cur.executemany("INSERT INTO probe_result VALUES (?,?,?,?,?,?,?)", probes)

    http = []
    routes = [
        ("/api/member/search", 1.00),
        ("/api/opportunity/list", 0.95),
        ("/api/kb/search", 1.10),
        ("/api/ai/invoke", 1.35),
        ("/api/activity/list", 0.90),
        ("/api/auth/login", 0.80),
    ]
    for wi, (wname, wstart) in enumerate(WEEKS):
        mu = [5.02, 4.99, 4.93][wi]
        for _ in range(rnd.randint(2600, 3000)):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(0, 23), rnd.randint(0, 59))
            route, factor = rnd.choice(routes)
            ms = int(rnd.lognormvariate(mu, 0.52) * factor)
            r = rnd.random()
            code = 200 if r < 0.965 else (400 if r < 0.995 else 500)
            http.append((nid("HTT"), route, f(ts), ms, code, 0, None))
        for _ in range(120):
            ts = at(wstart, rnd.randint(0, 6), rnd.randint(0, 23))
            http.append((nid("HTT"), "healthz", f(ts), 12, 200, 0, None))
            http.append((nid("HTT"), "static", f(ts), 8, 200, 0, None))
    cur.executemany("INSERT INTO http_sample VALUES (?,?,?,?,?,?,?)", http)

    for idx in INDEXES:
        cur.execute(idx)
    con.commit()

    counts = {}
    for t in ("employee", "employee_login", "member", "member_visit", "member_profile_change",
              "activity", "activity_registration", "opportunity", "opportunity_stage_log",
              "kb_search", "ai_tool_call", "feedback", "ticket", "probe_result", "http_sample"):
        counts[t] = cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
    con.close()
    return counts


if __name__ == "__main__":
    counts = build()
    print("demo db:", DB_PATH)
    for k, v in counts.items():
        print("  %-24s %6d" % (k, v))
    print("total rows:", sum(counts.values()))
