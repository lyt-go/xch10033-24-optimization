"""端到端验证：发布归档联版本一致性。

场景（题面第三段）：
  三季度发布后丢失回包 → 另一页面归档面积已修订的V2版本 →
  提交来自首份公告（V1）的意见 → 查旧联识别意见原来针对的面积 →
  其他季度照常发布。

另覆盖：回执重试幂等、反馈禁止跨版本串挂、按原联逐项恢复、
快照冻结（旧联读不到新地块/新面积）、季度与地域隔离。

用独立临时数据库运行：WORKBENCH_DB 指向临时文件。
"""
from __future__ import annotations

import os
import sys
import tempfile
import traceback

BACKEND = "/workspace/backend"
sys.path.insert(0, BACKEND)

_db_fd, db_path = tempfile.mkstemp(prefix="workbench-e2e-", suffix=".sqlite3")
os.close(_db_fd)
os.environ["WORKBENCH_DB"] = db_path

from app.store import store  # noqa: E402
from app.services.publish_docket import (  # noqa: E402
    publish_docket_service as docket,
)

PASS = "PASS"
FAIL = "FAIL"
results: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    results.append((name, bool(condition), detail))
    mark = PASS if condition else FAIL
    print(f"[{mark}] {name}" + (f" — {detail}" if detail and not condition else ""))


def section(title: str) -> None:
    print(f"\n===== {title} =====")


# ---------------------------------------------------------------- 准备季度数据
section("准备：Q3 报表推进到已发布，另一经办人准备修订版")
# 种子里 data_summary#3 是 2026年Q3 / 江城市全境 / V1，状态「已汇总」
q3_report = store.find("data_summary", 3)
check("Q3报表种子存在且为V1", q3_report is not None and q3_report["版本号"] == "V1")
q3_disclose = store.find("public_disclose", 3)  # 第三季度详查进展通报，待公开
check("Q3公开事项种子存在且待公开", q3_disclose is not None and q3_disclose["status"] == "待公开")

# ---------------------------------------------------------------- 1. 发布+回包丢失
section("场景1：Q3 首份公告发布，外部已送达但回包中断")
d1, msg1 = docket.publish(
    disclose_id=3,
    report_id=3,
    quarter="2026年Q3",
    region="江城市全境",
    summary_text="Q3修复工程进度：1个阶段完成",
    download_scope="PLOT-001至PLOT-005共5个地块详查结论",
    receipt_key="RCPT-2026Q3-V1",
    operator="陈雅",
    simulate_lost_callback=True,
)
check("发布建立联", d1 is not None, msg1)
check("发布侧状态=回包中断", d1 and d1["发布侧状态"] == "回包中断")
check("联状态=回包中断", d1 and d1["联状态"] == "回包中断")
check("归档侧仍待办理", d1 and d1["归档侧状态"] == "待办理")
check("公开事项已点发布(已公开)", store.find("public_disclose", 3)["status"] == "已公开")
check("公开事项回写联ID", store.find("public_disclose", 3).get("发布归档联ID") == d1["id"])
check("快照冻结5个地块及原面积", d1 and len(d1["报表快照"]["地块明细"]) == 5
      and d1["报表快照"]["地块明细"][3]["地块面积"] == "21000㎡")
v1_area = {p["地块编号"]: p["地块面积"] for p in d1["报表快照"]["地块明细"]}
v1_fingerprint = d1["快照指纹"]

# ---------------------------------------------------------------- 2. 回执重试幂等
section("场景2：同一审批送达反馈重试，不得再开第二个有效公开事项")
before_count = len(store.rows("publish_docket"))
d1_retry, msg_retry = docket.retry_callback("RCPT-2026Q3-V1", operator="陈雅")
after_count = len(store.rows("publish_docket"))
check("重试不产生新联", before_count == after_count)
check("重试返回同一张联", d1_retry and d1_retry["id"] == d1["id"])
check("重试把回包中断恢复为已恢复", d1_retry and d1_retry["发布侧状态"] == "已恢复")
check("重试留下送达记录", d1_retry and len(d1_retry["送达记录"]) == 2)

# 再用同一回执键走 publish 入口（经办人误点确认发布）
d1_again, msg_again = docket.publish(
    disclose_id=3, report_id=3, quarter="2026年Q3", region="江城市全境",
    summary_text="x", download_scope="y", receipt_key="RCPT-2026Q3-V1", operator="陈雅",
)
check("同回执键再次发布被幂等拦下", d1_again and d1_again["id"] == d1["id"]
      and len(store.rows("publish_docket")) == after_count, msg_again)

# ---------------------------------------------------------------- 3. 修订版V2
section("场景3：另一页面登记面积已修订的 V2 报表")
v2_report, msg_v2 = docket.revise_report(
    source_report_id=3,
    changes={"版本号": "V2", "详查地块": "6个", "超标地块": "4个",
             "备注说明": "PLOT-004边界重测，面积修订；新增PLOT-006地块"},
    editor="刘明宇",
)
check("修订版报表已登记", v2_report is not None, msg_v2)
check("修订版版本号=V2", v2_report and v2_report["版本号"] == "V2")
check("原V1报表未被改写", store.find("data_summary", 3)["版本号"] == "V1"
      and store.find("data_summary", 3)["详查地块"] == "5个")
check("V2记录修订来源", v2_report and v2_report.get("修订自报表ID") == 3)

# 模拟地块档案在 V2 时点新增 PLOT-006、PLOT-004 面积修订（当前数据已变）
with store.edit("plot_register"):
    plots = store.rows("plot_register")
    plots.append({
        "id": 6, "status": "已登记", "pending": True, "abnormal": False,
        "地块编号": "PLOT-006", "地块位置": "城南新增储备地块D-08", "地块类型": "工业用地",
        "地块面积": "9800㎡", "历史用途": "旧仓储", "权属单位": "江城市土地储备中心",
        "登记日期": "2026-10-20", "备注说明": "V2季度新纳入详查范围",
    })
    next(p for p in plots if p["地块编号"] == "PLOT-004")["地块面积"] = "23500㎡"

# 另一页面直接归档 V2（V1 的归档侧仍未完成）
d2, msg2 = docket.archive(
    report_id=v2_report["id"], quarter="2026年Q3", region="江城市全境",
    version="V2", operator="刘明宇",
)
check("V2归档另立一张新联", d2 is not None and d2["id"] != d1["id"], msg2)
check("V2联发布侧待办理（先归档后发布）", d2 and d2["发布侧状态"] == "待办理")
check("V2联归档侧已归档", d2 and d2["归档侧状态"] == "已归档")
check("V1联未被V2归档触碰", docket.get_docket(d1["id"])["归档侧状态"] == "待办理")
check("V2报表状态=已归档", store.find("data_summary", v2_report["id"])["status"] == "已归档")

# ---------------------------------------------------------------- 4. 旧联快照冻结
section("场景4：复查旧发布不能读到新报表中的新地块/新面积")
d1_now = docket.get_docket(d1["id"])
old_plots = {p["地块编号"]: p["地块面积"] for p in d1_now["报表快照"]["地块明细"]}
check("旧联仍只有5个地块（读不到PLOT-006）", "PLOT-006" not in old_plots and len(old_plots) == 5)
check("旧联PLOT-004面积仍是发布时21000㎡", old_plots.get("PLOT-004") == "21000㎡")
check("当前地块档案PLOT-004已是23500㎡",
      next(p for p in store.rows("plot_register") if p["地块编号"] == "PLOT-004")["地块面积"] == "23500㎡")
check("旧联指纹未变", d1_now["快照指纹"] == v1_fingerprint)

# V1 报表若被直接拿去做通用归档，指纹不一致必须拦下
from app.services import SERVICES  # noqa: E402
blocked, block_msg = SERVICES["data_summary"].run_action(3, "归档备案")
check("V1报表通用归档被快照守卫拦下", blocked is None and "快照不一致" in block_msg, block_msg)

# ---------------------------------------------------------------- 5. 反馈按原联受理
section("场景5：来自首份公告(V1)的公众意见受理")
fb, msg_fb = docket.accept_feedback(
    docket_id=d1["id"],
    source="市政府网站公众留言",
    content="PLOT-004地块修复公示中的面积与现场围挡不符，要求说明",
    handler="王经办",
)
check("反馈受理成功", fb is not None, msg_fb)
feedback_code = fb["反馈记录"][-1]["反馈编号"]
check("反馈绑定V1联与V1版本", fb["反馈记录"][-1]["绑定版本号"] == "V1"
      and fb["反馈记录"][-1]["绑定联ID"] == d1["id"])
check("反馈留存的面积快照是旧面积21000㎡",
      any(x["地块编号"] == "PLOT-004" and x["地块面积"] == "21000㎡"
          for x in fb["反馈记录"][-1]["针对面积快照"]))
check("公开事项进入已反馈", store.find("public_disclose", 3)["status"] == "已反馈")

# 查旧联：按反馈编号能识别意见原来针对的面积
lookup = docket.get_feedback(feedback_code)
check("按反馈编号可查回原联", lookup is not None and lookup["docket"]["id"] == d1["id"])
check("查旧联识别意见针对的原面积",
      any(x["地块编号"] == "PLOT-004" and x["地块面积"] == "21000㎡"
          for x in lookup["feedback"]["针对面积快照"]))

# ---------------------------------------------------------------- 6. 禁止跨版本串挂
section("场景6：一侧未完成时，反馈不允许挂到另一版本(V2)")
reattach, reattach_msg = docket.reattach_feedback(
    feedback_code=feedback_code, target_docket_id=d2["id"], handler="王经办")
check("跨版本改挂被拒绝", reattach is None and "不允许挂到另一版本" in reattach_msg, reattach_msg)
check("反馈仍留在V1联",
      docket.get_docket(d1["id"])["反馈记录"][-1]["反馈编号"] == feedback_code
      and not docket.get_docket(d2["id"])["反馈记录"])

# 无原联的反馈直接受理到不存在的联
bad_fb, bad_msg = docket.accept_feedback(
    docket_id=999, source="x", content="无原发布记录的意见", handler="王经办")
check("无原发布记录的反馈被拒绝", bad_fb is None and "无原发布记录" in bad_msg)

# 公开事项未建联时，通用「发布公示→收集反馈」动作被拦
new_disclose, _ = SERVICES["public_disclose"].create_entry({
    "公开事项": "临时测试公开", "公开内容": "c", "公开渠道": "线上",
    "所属季度": "2026年Q3", "所属地域": "江城市全境",
})
guard, guard_msg = SERVICES["public_disclose"].run_action(new_disclose["id"], "发布公示")
check("未建联的公开事项不能收集反馈", guard is None and "发布归档联" in guard_msg, guard_msg)

# ---------------------------------------------------------------- 7. 按原联逐项恢复
section("场景7：恢复失败侧——按原联逐项确认已对外发送的材料")
# 构造一个发布侧仍中断的联（新回执，再丢一次回包且不重试）
d3, _ = docket.publish(
    disclose_id=None, report_id=1, quarter="2026年Q1", region="江城市全境",
    summary_text="Q1详查完成通报", download_scope="5个地块结论",
    receipt_key="RCPT-2026Q1-V1", operator="陈雅", simulate_lost_callback=True,
)
check("Q1联发布侧回包中断", d3 and d3["发布侧状态"] == "回包中断")
sent_materials = d3["送达记录"][0]["材料"]
# 未勾选材料直接恢复 → 拒绝
no_confirm, no_msg = docket.recover_side(
    docket_id=d3["id"], side="发布侧", confirmed_materials=[], operator="陈雅")
check("未逐项确认材料不能恢复", no_confirm is None and "逐项" in no_msg, no_msg)
# 勾选了不在原联的材料 → 拒绝
fake, fake_msg = docket.recover_side(
    docket_id=d3["id"], side="发布侧", confirmed_materials=["不存在的材料X"], operator="陈雅")
check("非原联材料不能确认", fake is None and "不在原联" in fake_msg, fake_msg)
# 逐项核对一致后恢复
rec, rec_msg = docket.recover_side(
    docket_id=d3["id"], side="发布侧", confirmed_materials=sent_materials, operator="陈雅")
check("按原联逐项确认后发布侧恢复", rec and rec["发布侧状态"] == "已恢复", rec_msg)
check("恢复记录留痕", rec and rec["恢复记录"][0]["确认材料"] == sent_materials)

# V1 联的归档侧恢复（凭原联快照）
rec_arch, arch_msg = docket.recover_side(
    docket_id=d1["id"], side="归档侧",
    confirmed_materials=d1["送达记录"][0]["材料"], operator="刘明宇")
check("V1归档侧凭原联恢复", rec_arch and rec_arch["归档侧状态"] == "已归档", arch_msg)
check("V1联双端齐备", rec_arch and rec_arch["联状态"] == "双端已归档")
check("V1报表状态推进到已归档", store.find("data_summary", 3)["status"] == "已归档")

# 双端都完成后，改挂才放行（证明守卫是状态性的，不是一刀切）
# 先把 V2 联发布侧补齐
d2_pub, d2_pub_msg = docket.publish(
    disclose_id=None, report_id=v2_report["id"], quarter="2026年Q3",
    region="江城市全境", summary_text="Q3修订版（面积修订）",
    download_scope="6个地块结论", receipt_key="RCPT-2026Q3-V2", operator="陈雅",
)
check("V2发布侧补建联（同版本不重复）", d2_pub and d2_pub["id"] == d2["id"], d2_pub_msg)
check("V2联双端已归档", docket.get_docket(d2["id"])["联状态"] == "双端已归档")
ok_reattach, ok_msg = docket.reattach_feedback(
    feedback_code=feedback_code, target_docket_id=d2["id"], handler="王经办")
check("双端完成后改挂放行", ok_reattach is not None and ok_reattach["id"] == d2["id"], ok_msg)
# 改挂后按旧联号查反馈，仍能追溯到原快照信息
lookup2 = docket.get_feedback(feedback_code)
check("改挂后反馈仍保留原面积快照(21000㎡)",
      any(x["地块面积"] == "21000㎡" for x in lookup2["feedback"]["针对面积快照"]))

# ---------------------------------------------------------------- 8. 季度/地域隔离
section("场景8：季度与地域各自继续办理，互不阻塞")
d4, msg4 = docket.publish(
    disclose_id=None, report_id=4, quarter="2026年度", region="重点监管企业",
    summary_text="年度企业监管数据发布", download_scope="重点排污单位名录",
    receipt_key="RCPT-2026YEAR-ENT-V1", operator="陈雅",
)
check("其他季度/地域可正常发布", d4 is not None and d4["联状态"] == "已发布待归档", msg4)
check("新联与Q3各联版本号独立(V1)", d4 and d4["版本号"] == "V1")
q3_versions = docket.versions_for_scope("2026年Q3", "江城市全境")
check("Q3/江城市全境下两版并存", {v["版本号"] for v in q3_versions} == {"V1", "V2"})
other_scope = docket.versions_for_scope("2026年Q4", "江城市全境")
check("Q4查询不受Q3影响", other_scope == [])
# 季度不匹配的报表不能挂到该季度发布
bad_scope, bad_scope_msg = docket.publish(
    disclose_id=None, report_id=2, quarter="2026年Q1", region="江城市全境",
    summary_text="x", download_scope="y", receipt_key="RCPT-WRONG-Q", operator="陈雅")
check("季度不一致拒绝发布", bad_scope is None and "季度" in bad_scope_msg, bad_scope_msg)

# ---------------------------------------------------------------- 9. 列表与总览
section("场景9：列表过滤与领域快照")
# 留一张未恢复的回包中断联，验证督办筛选与异常统计始终可见
# 新建独立季度/地域的演练报表，避免与前面已建立的联发生版本冲突
with store.edit("data_summary"):
    _rows = store.rows("data_summary")
    drill_report = {
        "id": max(int(r["id"]) for r in _rows) + 1, "status": "已审核",
        "pending": True, "abnormal": False,
        "汇总范围": "专项督办区", "时间周期": "2026年专项", "版本号": "V1",
        "详查地块": "2个", "超标地块": "1个", "修复进度": "督办演练",
        "编制人": "刘明宇", "编制日期": "2026-11-02", "发布归档联ID": None,
        "备注说明": "回包中断督办演练",
    }
    _rows.append(drill_report)
d5, d5_msg = docket.publish(
    disclose_id=None, report_id=drill_report["id"], quarter="2026年专项", region="专项督办区",
    summary_text="专项督办发布（回包丢失演练，不恢复）", download_scope="2个地块结论",
    receipt_key="RCPT-2026-SPECIAL-LOST", operator="陈雅", simulate_lost_callback=True,
)
check("中断演练联建立成功", d5 is not None, d5_msg)
q3_list = docket.list_dockets(quarter="2026年Q3")
check("按季度过滤", len(q3_list) == 2 and all(x["所属季度"] == "2026年Q3" for x in q3_list))
interrupted_list = docket.list_dockets(status="回包中断")
check("回包中断联可被筛出督办", len(interrupted_list) == 1
      and interrupted_list[0]["id"] == d5["id"]
      and all(x["联状态"] == "回包中断" for x in interrupted_list))
snap = docket.domain_snapshot()
check("领域快照含中断数与反馈总数",
      snap["interrupted"] == 1 and snap["feedback_total"] >= 1, str(snap))

# ---------------------------------------------------------------- 汇总
section("汇总")
failed = [name for name, ok, _ in results if not ok]
for name, ok, detail in results:
    if not ok:
        print(f"  - {name}: {detail}")
print(f"\n共 {len(results)} 项断言，失败 {len(failed)} 项")
sys.exit(1 if failed else 0)
