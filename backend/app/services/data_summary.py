"""数据汇总领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

归档备案必须凭发布归档联核实报表快照：联上冻结的是发布时刻的地块面积与
下载范围，当前报表若已修订（指纹不一致），通用归档动作会被拦下，
修订版需走发布归档联的新版本归档流程，旧联保持原样。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.publish_docket import _snapshot_fingerprint, _report_snapshot
from app.store import store


class DataSummaryService(BaseModuleService):
    MODULE = "data_summary"
    ENTITY = "汇总报表"
    OPERATION_TERM = "开始汇总"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "汇总范围", "时间周期", "版本号", "详查地块", "超标地块",
        "修复进度", "编制人", "编制日期", "备注说明",
    ]
    REQUIRED_FIELDS = ["汇总范围", "时间周期", "详查地块"]
    STATUS_ORDER = ["待汇总", "已汇总", "已审核", "已发布", "已归档"]
    ACTION_RULES = {"开始汇总": "已汇总", "完成汇总": "已审核", "审核发布": "已发布", "归档备案": "已归档"}
    NEGATIVE_ACTIONS = []

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is not None and action == "归档备案":
            docket_id = entry.get("发布归档联ID")
            if docket_id:
                docket = store.find("publish_docket", int(docket_id))
                if docket is None:
                    return None, f"报表关联的发布归档联 {docket_id} 不存在，无法核实快照"
                current_fingerprint = _snapshot_fingerprint(
                    _report_snapshot(entry, str(entry.get("汇总范围", "")))
                )
                if current_fingerprint != docket.get("快照指纹"):
                    return None, (
                        "报表当前内容与发布归档联冻结快照不一致（地块面积/范围已修订），"
                        "请以新版本走发布归档联归档，不能覆盖原发布记录"
                    )
        return super()._run_action(entry_id, action)
