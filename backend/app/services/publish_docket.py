"""发布归档联领域服务。

发布归档联（release docket）把「信息公开发布」与「数据汇总归档」两侧的版本
一致性固化为可追溯凭证：

* 经办人确认当期公开发布时，联上冻结当时的报表快照（含详查地块与地块面积）、
  实际送达摘要与下载范围，后续报表修订不会改写旧联，复查旧发布读不到新报表中
  的新地块；
* 同一季度、同一地域的第二份报表按新版本另立一联，两版在归档中相遇互不覆盖；
* 审批送达反馈按回执键幂等重试，同一联的重试不会再开第二个有效公开事项，
  其他季度与其他地域各自继续办理；
* 外部反馈一旦受理即绑定原发布联与原快照，发布侧或归档侧暂未完成时，
  反馈不允许挂到另一版本；
* 任一侧中断（如回包丢失）后，可凭原联逐项核对已对外发送的材料并恢复。
"""
from __future__ import annotations

import copy
from datetime import date
from typing import Any

from app.store import store

DOCKET_MODULE = "publish_docket"
PUBLISH_MODULE = "public_disclose"
SUMMARY_MODULE = "data_summary"
PLOT_MODULE = "plot_register"

# 联的两侧状态：待办理 → 已完成；发布侧可能停留在回包中断。
SIDE_PENDING = "待办理"
SIDE_INTERRUPTED = "回包中断"
SIDE_DELIVERED = "已送达"
SIDE_ARCHIVED = "已归档"
SIDE_RECOVERED = "已恢复"

DOCKET_STATUS_ORDER = ["待发布", "已发布待归档", "回包中断", "双端已归档", "已完成"]


def _today() -> str:
    return date.today().isoformat()


def _next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


def _normalize(value: Any) -> str:
    return str(value or "").strip()


def _plot_snapshot(region: str) -> list[dict[str, Any]]:
    """冻结发布时刻地块档案中与下载范围相关的面积信息。"""
    plots = store.rows(PLOT_MODULE)
    snapshot = []
    for plot in plots:
        snapshot.append({
            "地块编号": plot.get("地块编号", ""),
            "地块位置": plot.get("地块位置", ""),
            "地块类型": plot.get("地块类型", ""),
            "地块面积": plot.get("地块面积", ""),
        })
    return snapshot


def _report_snapshot(report: dict[str, Any], region: str) -> dict[str, Any]:
    """从汇总报表生成不可变快照，作为联上留存的发布内容。"""
    snapshot = {
        "报表编号": report.get("id"),
        "汇总范围": report.get("汇总范围", ""),
        "时间周期": report.get("时间周期", ""),
        "详查地块": report.get("详查地块", ""),
        "超标地块": report.get("超标地块", ""),
        "修复进度": report.get("修复进度", ""),
        "版本号": report.get("版本号", "V1"),
        "快照时间": _today(),
        "地块明细": _plot_snapshot(region),
    }
    return snapshot


def _snapshot_fingerprint(snapshot: dict[str, Any]) -> str:
    """快照指纹：用于归档侧逐项核对发布时的材料，而不是比对当前报表。"""
    parts = [
        str(snapshot.get("报表编号", "")),
        str(snapshot.get("版本号", "")),
        str(snapshot.get("详查地块", "")),
        str(snapshot.get("超标地块", "")),
    ]
    for plot in snapshot.get("地块明细", []):
        parts.append(f"{plot.get('地块编号', '')}:{plot.get('地块面积', '')}")
    return "|".join(parts)


class PublishDocketService:
    """发布归档联的全部写入规则集中在此，路由层不做业务判断。"""

    MODULE = DOCKET_MODULE
    ENTITY = "发布归档联"

    # -- 查询 ----------------------------------------------------------------

    def list_dockets(
        self,
        *,
        quarter: str | None = None,
        region: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = store.rows(DOCKET_MODULE)
        if quarter:
            rows = [row for row in rows if _normalize(row.get("所属季度")) == quarter.strip()]
        if region:
            rows = [row for row in rows if _normalize(row.get("所属地域")) == region.strip()]
        if status:
            rows = [row for row in rows if row.get("联状态") == status]
        return sorted(rows, key=lambda row: int(row.get("id", 0)))

    def get_docket(self, docket_id: int) -> dict[str, Any] | None:
        return store.find(DOCKET_MODULE, docket_id)

    def find_by_receipt(self, receipt_key: str) -> dict[str, Any] | None:
        receipt_key = _normalize(receipt_key)
        if not receipt_key:
            return None
        return next(
            (row for row in store.rows(DOCKET_MODULE)
             if _normalize(row.get("送达回执键")) == receipt_key),
            None,
        )

    def find_version(self, quarter: str, region: str, version: str) -> dict[str, Any] | None:
        quarter, region, version = _normalize(quarter), _normalize(region), _normalize(version)
        return next(
            (row for row in store.rows(DOCKET_MODULE)
             if _normalize(row.get("所属季度")) == quarter
             and _normalize(row.get("所属地域")) == region
             and _normalize(row.get("版本号")) == version),
            None,
        )

    def versions_for_scope(self, quarter: str, region: str) -> list[dict[str, Any]]:
        quarter, region = _normalize(quarter), _normalize(region)
        return [
            row for row in store.rows(DOCKET_MODULE)
            if _normalize(row.get("所属季度")) == quarter
            and _normalize(row.get("所属地域")) == region
        ]

    # -- 发布侧 --------------------------------------------------------------

    def publish(
        self,
        *,
        disclose_id: int | None,
        report_id: int,
        quarter: str,
        region: str,
        summary_text: str,
        download_scope: str,
        receipt_key: str,
        operator: str,
        simulate_lost_callback: bool = False,
    ) -> tuple[dict[str, Any] | None, str]:
        """确认当期公开发布：建立发布归档联并冻结报表快照。

        同一送达回执键重试时原样返回已建立的联，不会再开第二个有效公开事项。
        """
        quarter, region = _normalize(quarter), _normalize(region)
        receipt_key = _normalize(receipt_key)
        if not quarter or not region:
            return None, "所属季度与所属地域不能为空"
        if not receipt_key:
            return None, "送达回执键不能为空，送达反馈重试凭此键幂等"

        with store.edit(DOCKET_MODULE):
            existing = self.find_by_receipt(receipt_key)
            if existing is not None:
                return existing, (
                    f"送达回执键 {receipt_key} 已建立发布归档联#{existing['id']}，"
                    "重试未重复创建公开事项"
                )

            report = store.find(SUMMARY_MODULE, report_id)
            if report is None:
                return None, f"汇总报表 {report_id} 不存在，无法核实发布快照"
            report_quarter = _normalize(report.get("时间周期"))
            report_region = _normalize(report.get("汇总范围"))
            if report_quarter and report_quarter != quarter:
                return None, f"报表时间周期 {report_quarter} 与发布季度 {quarter} 不一致"
            if report_region and region not in report_region and report_region not in region:
                return None, f"报表汇总范围 {report_region} 与发布地域 {region} 不一致"

            disclose = None
            if disclose_id is not None:
                disclose = store.find(PUBLISH_MODULE, disclose_id)
                if disclose is None:
                    return None, f"公开档案 {disclose_id} 不存在"

            scope_versions = self.versions_for_scope(quarter, region)
            version = _normalize(report.get("版本号")) or f"V{len(scope_versions) + 1}"
            existing_version = self.find_version(quarter, region, version)
            if existing_version is not None:
                # 归档侧先行建立的联：发布侧补建时把送达信息并回原联，
                # 仍然是同一张联、同一个版本，不产生第二个公开事项。
                if existing_version["发布侧状态"] != SIDE_PENDING:
                    return None, (
                        f"{quarter}/{region} 的 {version} 版本发布侧已办理"
                        f"（{existing_version['发布侧状态']}），不能重复发布；"
                        "送达重试请走回执键"
                    )
                docket = existing_version
                snapshot = docket["报表快照"]
                side_status = SIDE_INTERRUPTED if simulate_lost_callback else SIDE_DELIVERED
                docket.update({
                    "汇总报表ID": report_id,
                    "公开档案ID": disclose_id,
                    "公开事项": disclose.get("公开事项", "") if disclose else "",
                    "发布摘要": _normalize(summary_text) or _normalize(report.get("修复进度")),
                    "下载范围": _normalize(download_scope) or _normalize(report.get("详查地块")),
                    "发布侧状态": side_status,
                    "联状态": "回包中断" if simulate_lost_callback else (
                        "双端已归档" if docket["归档侧状态"] == SIDE_ARCHIVED else "已发布待归档"
                    ),
                    "送达回执键": receipt_key,
                    "发布人": _normalize(operator) or (
                        disclose.get("发布人", "") if disclose else ""),
                    "发布日期": _today(),
                    "abnormal": simulate_lost_callback,
                    "备注说明": (
                        "模拟回包丢失，待凭联恢复" if simulate_lost_callback
                        else docket.get("备注说明", "")
                    ),
                })
                docket["送达记录"].append({
                    "回执键": receipt_key,
                    "时间": _today(),
                    "结果": "外部已送达，回包中断" if simulate_lost_callback else "送达成功",
                    "材料": [
                        f"发布摘要：{docket['发布摘要']}",
                        f"下载范围：{docket['下载范围']}",
                    ],
                })
            else:
                snapshot = _report_snapshot(report, region)
                side_status = SIDE_INTERRUPTED if simulate_lost_callback else SIDE_DELIVERED
                docket = {
                    "id": _next_id(store.rows(DOCKET_MODULE)),
                    "status": "待发布",
                    "pending": True,
                    "abnormal": simulate_lost_callback,
                    "联编号": f"DOCKET-{quarter}-{version}",
                    "所属季度": quarter,
                    "所属地域": region,
                    "版本号": version,
                    "公开档案ID": disclose_id,
                    "公开事项": disclose.get("公开事项", "") if disclose else "",
                    "汇总报表ID": report_id,
                    "发布摘要": _normalize(summary_text) or _normalize(report.get("修复进度")),
                    "下载范围": _normalize(download_scope) or _normalize(report.get("详查地块")),
                    "报表快照": snapshot,
                    "快照指纹": _snapshot_fingerprint(snapshot),
                    "发布侧状态": side_status,
                    "归档侧状态": SIDE_PENDING,
                    "联状态": "回包中断" if simulate_lost_callback else "已发布待归档",
                    "送达回执键": receipt_key,
                    "送达记录": [{
                        "回执键": receipt_key,
                        "时间": _today(),
                        "结果": "外部已送达，回包中断" if simulate_lost_callback else "送达成功",
                        "材料": [
                            f"发布摘要：{_normalize(summary_text) or report.get('修复进度', '')}",
                            f"下载范围：{_normalize(download_scope) or report.get('详查地块', '')}",
                        ],
                    }],
                    "反馈记录": [],
                    "发布人": _normalize(operator) or (disclose.get("发布人", "") if disclose else ""),
                    "发布日期": _today(),
                    "归档日期": "",
                    "备注说明": "模拟回包丢失，待凭联恢复" if simulate_lost_callback else "",
                }
                store.rows(DOCKET_MODULE).append(docket)

            if disclose is not None:
                # 直接在 mutate 返回的活动事务列表上修改，避免改到 find 的独立副本
                disclose_rows = store.mutate(PUBLISH_MODULE)
                disclose = next(
                    (row for row in disclose_rows if row.get("id") == disclose_id), None)
                if disclose is not None:
                    disclose["status"] = "已公开"
                    disclose["pending"] = False
                    disclose["发布归档联ID"] = docket["id"]
                    disclose["发布版本号"] = version
                    if not disclose.get("发布日期"):
                        disclose["发布日期"] = _today()
                    store.save_rows(PUBLISH_MODULE, disclose_rows)

            report_rows = store.mutate(SUMMARY_MODULE)
            report = next(
                (row for row in report_rows if row.get("id") == report_id), None)
            if report is not None:
                report["status"] = "已发布"
                report["pending"] = False
                report["发布归档联ID"] = docket["id"]
                store.save_rows(SUMMARY_MODULE, report_rows)
            return docket, (
                f"发布归档联#{docket['id']}已建立，{quarter}/{region} {version} "
                f"发布侧{side_status}，报表快照已冻结"
            )

    def retry_callback(self, receipt_key: str, operator: str) -> tuple[dict[str, Any] | None, str]:
        """审批送达反馈重试：同一回执键只确认原联，绝不新开公开事项。"""
        receipt_key = _normalize(receipt_key)
        with store.edit(DOCKET_MODULE):
            docket = self.find_by_receipt(receipt_key)
            if docket is None:
                return None, f"回执键 {receipt_key} 查不到原发布归档联，不能作为新事项受理"
            docket["送达记录"].append({
                "回执键": receipt_key,
                "时间": _today(),
                "结果": "送达反馈重试，确认原联",
                "材料": [item["材料"] for item in docket["送达记录"]],
                "重试人": _normalize(operator),
            })
            if docket["发布侧状态"] == SIDE_INTERRUPTED:
                docket["发布侧状态"] = SIDE_RECOVERED
                if docket["归档侧状态"] == SIDE_ARCHIVED:
                    docket["联状态"] = "双端已归档"
                else:
                    docket["联状态"] = "已发布待归档"
                docket["abnormal"] = False
                docket["备注说明"] = docket.get("备注说明", "") + "；回包已凭联恢复"
            return docket, f"重试已关联原联#{docket['id']}，未产生第二个有效公开事项"

    # -- 归档侧 --------------------------------------------------------------

    def archive(
        self,
        *,
        report_id: int,
        quarter: str,
        region: str,
        version: str,
        operator: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """数据汇总归档：凭发布归档联核实报表快照后完成归档侧。

        若同季度地域存在另一版本（如面积已修订的V2），为其另立归档联，
        不动旧联；旧联快照中的旧地块面积保持发布时原样。
        """
        quarter, region, version = _normalize(quarter), _normalize(region), _normalize(version)
        with store.edit(DOCKET_MODULE):
            report = store.find(SUMMARY_MODULE, report_id)
            if report is None:
                return None, f"汇总报表 {report_id} 不存在"

            docket = self.find_version(quarter, region, version)
            if docket is None:
                # 另一页面先归档修订版：为该版本新建一联，发布侧保持待办理，
                # 与已经发布的旧版本并存而不是互相覆盖。
                snapshot = _report_snapshot(report, region)
                docket = {
                    "id": _next_id(store.rows(DOCKET_MODULE)),
                    "status": "待发布",
                    "pending": True,
                    "abnormal": False,
                    "联编号": f"DOCKET-{quarter}-{version}",
                    "所属季度": quarter,
                    "所属地域": region,
                    "版本号": version,
                    "公开档案ID": None,
                    "公开事项": "",
                    "汇总报表ID": report_id,
                    "发布摘要": "",
                    "下载范围": "",
                    "报表快照": snapshot,
                    "快照指纹": _snapshot_fingerprint(snapshot),
                    "发布侧状态": SIDE_PENDING,
                    "归档侧状态": SIDE_ARCHIVED,
                    "联状态": "待发布",
                    "送达回执键": "",
                    "送达记录": [],
                    "反馈记录": [],
                    "发布人": "",
                    "发布日期": "",
                    "归档日期": _today(),
                    "备注说明": f"归档侧先行（{_normalize(operator)}），待发布侧补建联",
                }
                store.rows(DOCKET_MODULE).append(docket)
                report_rows = store.mutate(SUMMARY_MODULE)
                report = next(
                    (row for row in report_rows if row.get("id") == report_id), None)
                if report is not None:
                    report["status"] = "已归档"
                    report["pending"] = False
                    report["发布归档联ID"] = docket["id"]
                    store.save_rows(SUMMARY_MODULE, report_rows)
                return docket, f"归档侧已为{quarter}/{region} {version} 新建联#{docket['id']}，未触碰其他版本"

            # 已存在联：必须按联上冻结的快照逐项核实，而不是读当前报表新值。
            current_fingerprint = _snapshot_fingerprint(_report_snapshot(report, region))
            if current_fingerprint != docket["快照指纹"]:
                return None, (
                    f"报表当前内容与联#{docket['id']}冻结快照不一致（地块面积或范围已修订），"
                    "请以新版本归档，不能覆盖原发布联"
                )
            docket["归档侧状态"] = SIDE_ARCHIVED
            docket["归档日期"] = _today()
            report_rows = store.mutate(SUMMARY_MODULE)
            report = next(
                (row for row in report_rows if row.get("id") == report_id), None)
            if report is not None:
                report["status"] = "已归档"
                report["pending"] = False
                store.save_rows(SUMMARY_MODULE, report_rows)
            if docket["发布侧状态"] in (SIDE_DELIVERED, SIDE_RECOVERED):
                docket["联状态"] = "双端已归档"
            return docket, f"联#{docket['id']}归档侧已完成，快照逐项核对一致"

    # -- 外部反馈 ------------------------------------------------------------

    def accept_feedback(
        self,
        *,
        docket_id: int,
        source: str,
        content: str,
        handler: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """受理外部反馈：反馈绑定原发布联与原快照，禁止挂到另一版本。"""
        content = _normalize(content)
        if not content:
            return None, "反馈内容不能为空"
        with store.edit(DOCKET_MODULE):
            docket = store.find(DOCKET_MODULE, docket_id)
            if docket is None:
                return None, f"发布归档联 {docket_id} 不存在，反馈无原发布记录可依"
            snapshot = docket.get("报表快照", {})
            feedback = {
                "反馈编号": f"FB-{docket_id}-{len(docket['反馈记录']) + 1}",
                "来源": _normalize(source),
                "内容": content,
                "受理人": _normalize(handler),
                "受理时间": _today(),
                "绑定联ID": docket_id,
                "绑定版本号": docket.get("版本号", ""),
                "绑定快照指纹": docket.get("快照指纹", ""),
                "针对面积快照": [
                    {"地块编号": item.get("地块编号", ""), "地块面积": item.get("地块面积", "")}
                    for item in snapshot.get("地块明细", [])
                ],
            }
            docket["反馈记录"].append(feedback)
            docket["pending"] = False
            disclose_id = docket.get("公开档案ID")
            if disclose_id is not None:
                disclose_rows = store.mutate(PUBLISH_MODULE)
                disclose = next(
                    (row for row in disclose_rows if row.get("id") == disclose_id), None)
                if disclose is not None and disclose.get("status") == "已公开":
                    disclose["status"] = "已反馈"
                    disclose["pending"] = True
                    store.save_rows(PUBLISH_MODULE, disclose_rows)
            return docket, (
                f"反馈{feedback['反馈编号']}已受理并绑定联#{docket_id}"
                f"（{docket.get('所属季度')}/{docket.get('所属地域')} "
                f"{docket.get('版本号')}），按原发布快照留存"
            )

    def reattach_feedback(
        self,
        *,
        feedback_code: str,
        target_docket_id: int,
        handler: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """尝试把反馈改挂到另一版本：任一侧未完成即拒绝，防止版本串挂。"""
        with store.edit(DOCKET_MODULE):
            source_docket, feedback = self._find_feedback(feedback_code)
            if source_docket is None or feedback is None:
                return None, f"反馈 {feedback_code} 不存在，无法改挂"
            target = store.find(DOCKET_MODULE, target_docket_id)
            if target is None:
                return None, f"目标发布归档联 {target_docket_id} 不存在"
            if target["id"] == source_docket["id"]:
                return None, "目标联与反馈原属联相同，无需改挂"
            source_ready = (
                source_docket["发布侧状态"] in (SIDE_DELIVERED, SIDE_RECOVERED)
                and source_docket["归档侧状态"] == SIDE_ARCHIVED
            )
            target_ready = (
                target["发布侧状态"] in (SIDE_DELIVERED, SIDE_RECOVERED)
                and target["归档侧状态"] == SIDE_ARCHIVED
            )
            if not (source_ready and target_ready):
                return None, (
                    "发布侧或归档侧一侧暂未完成，反馈不允许挂到另一版本；"
                    f"原联#{source_docket['id']}发布侧={source_docket['发布侧状态']}、"
                    f"归档侧={source_docket['归档侧状态']}，"
                    f"目标联#{target['id']}发布侧={target['发布侧状态']}、"
                    f"归档侧={target['归档侧状态']}"
                )
            feedback["改挂记录"] = feedback.get("改挂记录", [])
            feedback["改挂记录"].append({
                "时间": _today(),
                "由联": source_docket["id"],
                "改挂至联": target["id"],
                "操作人": _normalize(handler),
            })
            source_docket["反馈记录"] = [f for f in source_docket["反馈记录"] if f is not feedback]
            target["反馈记录"].append(feedback)
            return target, f"反馈{feedback_code}已改挂至联#{target['id']}"

    def _find_feedback(
        self, feedback_code: str
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        for docket in store.rows(DOCKET_MODULE):
            for feedback in docket.get("反馈记录", []):
                if feedback.get("反馈编号") == feedback_code:
                    return docket, feedback
        return None, None

    def get_feedback(self, feedback_code: str) -> dict[str, Any] | None:
        _, feedback = self._find_feedback(feedback_code)
        if feedback is None:
            return None
        docket_id = feedback["绑定联ID"]
        docket = self.get_docket(docket_id)
        return {
            "feedback": feedback,
            "docket": docket,
            "original_snapshot": docket.get("报表快照") if docket else None,
        }

    # -- 恢复 ----------------------------------------------------------------

    def recover_side(
        self,
        *,
        docket_id: int,
        side: str,
        confirmed_materials: list[str],
        operator: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """恢复失败的一侧：按原联逐项确认已对外发出的材料后再推进状态。"""
        side = _normalize(side)
        with store.edit(DOCKET_MODULE):
            docket = store.find(DOCKET_MODULE, docket_id)
            if docket is None:
                return None, f"发布归档联 {docket_id} 不存在"
            if not confirmed_materials:
                return None, "请按原联逐项勾选已对外发送的材料后再恢复"

            sent_materials: list[str] = []
            for record in docket.get("送达记录", []):
                sent_materials.extend(record.get("材料", []))
            missing = [item for item in confirmed_materials if item not in sent_materials]
            if missing:
                return None, f"以下材料不在原联送达记录中，不能确认：{'、'.join(missing)}"

            if side == "发布侧":
                if docket["发布侧状态"] not in (SIDE_INTERRUPTED, SIDE_PENDING):
                    return None, f"联#{docket_id}发布侧当前为{docket['发布侧状态']}，无需恢复"
                docket["发布侧状态"] = SIDE_RECOVERED
            elif side == "归档侧":
                if docket["归档侧状态"] != SIDE_PENDING:
                    return None, f"联#{docket_id}归档侧当前为{docket['归档侧状态']}，无需恢复"
                docket["归档侧状态"] = SIDE_ARCHIVED
                docket["归档日期"] = _today()
                report_rows = store.mutate(SUMMARY_MODULE)
                report = next(
                    (row for row in report_rows
                     if row.get("id") == docket["汇总报表ID"]), None)
                if report is not None:
                    report["status"] = "已归档"
                    report["pending"] = False
                    store.save_rows(SUMMARY_MODULE, report_rows)
            else:
                return None, "恢复侧别只能是「发布侧」或「归档侧」"

            docket.setdefault("恢复记录", []).append({
                "侧别": side,
                "时间": _today(),
                "操作人": _normalize(operator),
                "确认材料": confirmed_materials,
            })
            docket["abnormal"] = False
            if docket["发布侧状态"] in (SIDE_DELIVERED, SIDE_RECOVERED) \
                    and docket["归档侧状态"] == SIDE_ARCHIVED:
                docket["联状态"] = "双端已归档"
            elif docket["发布侧状态"] in (SIDE_DELIVERED, SIDE_RECOVERED):
                docket["联状态"] = "已发布待归档"
            return docket, f"联#{docket_id}{side}已按原联逐项确认并恢复"

    # -- 报表修订 ------------------------------------------------------------

    def revise_report(
        self,
        *,
        source_report_id: int,
        changes: dict[str, Any],
        editor: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """登记修订版报表：另建新版本记录，原报表与旧联快照保持不变。"""
        with store.edit(SUMMARY_MODULE):
            source = store.find(SUMMARY_MODULE, source_report_id)
            if source is None:
                return None, f"汇总报表 {source_report_id} 不存在"
            rows = store.rows(SUMMARY_MODULE)
            new_report = copy.deepcopy(source)
            new_report["id"] = _next_id(rows)
            new_report["status"] = "已发布"
            new_report["pending"] = False
            new_report["abnormal"] = False
            new_report.pop("发布归档联ID", None)
            base_version = _normalize(source.get("版本号")) or "V1"
            new_report["版本号"] = _normalize(changes.get("版本号")) or self._bump_version(base_version)
            new_report["修订自报表ID"] = source_report_id
            new_report["编制人"] = _normalize(changes.get("编制人")) or _normalize(editor) or source.get("编制人", "")
            new_report["编制日期"] = _today()
            for field in ("汇总范围", "时间周期", "详查地块", "超标地块", "修复进度", "备注说明"):
                if field in changes and _normalize(changes.get(field)):
                    new_report[field] = changes[field]
            new_report["备注说明"] = (
                f"修订自报表#{source_report_id}（{base_version}），地块面积等以本版为准；"
                f"{new_report.get('备注说明', '')}"
            )
            rows.append(new_report)
            return new_report, (
                f"修订版报表#{new_report['id']}（{new_report['版本号']}）已登记，"
                f"原报表#{source_report_id}与旧发布联快照不变"
            )

    @staticmethod
    def _bump_version(version: str) -> str:
        if version.startswith("V") and version[1:].isdigit():
            return f"V{int(version[1:]) + 1}"
        return f"{version}-R1"

    def domain_snapshot(self) -> dict[str, Any]:
        rows = store.rows(DOCKET_MODULE)
        by_status = {
            status: sum(1 for row in rows if row.get("联状态") == status)
            for status in DOCKET_STATUS_ORDER
        }
        return {
            "module": DOCKET_MODULE,
            "entity": self.ENTITY,
            "count": len(rows),
            "by_status": by_status,
            "interrupted": sum(1 for row in rows if row.get("发布侧状态") == SIDE_INTERRUPTED),
            "feedback_total": sum(len(row.get("反馈记录", [])) for row in rows),
        }


publish_docket_service = PublishDocketService()
