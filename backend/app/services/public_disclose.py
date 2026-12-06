"""信息公开领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

公开发布的版本一致性由发布归档联（publish_docket）承载：
新增季度/地域字段与联编号回写，经办人在列表中即可凭联追溯对应报表快照。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PublicDiscloseService(BaseModuleService):
    MODULE = "public_disclose"
    ENTITY = "公开档案"
    OPERATION_TERM = "编制公开"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "公开事项", "公开内容", "公开渠道", "所属季度", "所属地域",
        "公开时间", "反馈情况", "发布人", "发布日期", "发布版本号", "备注说明",
    ]
    REQUIRED_FIELDS = ["公开事项", "公开内容", "公开渠道"]
    STATUS_ORDER = ["待公开", "已公开", "已反馈", "已处理"]
    ACTION_RULES = {"编制公开": "已公开", "发布公示": "已反馈", "收集反馈": "已处理", "处理反馈": "待公开"}
    NEGATIVE_ACTIONS = []

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is not None and action == "发布公示":
            docket_id = entry.get("发布归档联ID")
            if not docket_id:
                return None, (
                    "该公开事项尚未建立发布归档联，请先在「发布归档联」中确认发布并"
                    "冻结报表快照，再收集公众反馈，确保反馈可按原发布记录追溯"
                )
            docket = store.find("publish_docket", int(docket_id))
            if docket is None:
                return None, f"发布归档联 {docket_id} 不存在，反馈无原发布记录可依"
        return super()._run_action(entry_id, action)
