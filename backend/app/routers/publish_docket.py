"""发布归档联端点：发布、送达回包、归档、外部反馈与失败恢复。

所有版本一致性判断都在 PublishDocketService 内完成，路由层只做参数接收。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.publish_docket import publish_docket_service

router = APIRouter(prefix="/api/publish-docket", tags=["发布归档联"])


class PublishPayload(BaseModel):
    disclose_id: int | None = None
    report_id: int
    quarter: str
    region: str
    summary_text: str = ""
    download_scope: str = ""
    receipt_key: str
    operator: str = ""
    simulate_lost_callback: bool = Field(default=False, description="演练用：外部已送达但回包中断")


class CallbackPayload(BaseModel):
    receipt_key: str
    operator: str = ""


class ArchivePayload(BaseModel):
    report_id: int
    quarter: str
    region: str
    version: str
    operator: str = ""


class FeedbackPayload(BaseModel):
    docket_id: int
    source: str = ""
    content: str
    handler: str = ""


class ReattachPayload(BaseModel):
    feedback_code: str
    target_docket_id: int
    handler: str = ""


class RecoverPayload(BaseModel):
    docket_id: int
    side: str = Field(..., description="发布侧 或 归档侧")
    confirmed_materials: list[str] = Field(default_factory=list)
    operator: str = ""


class RevisePayload(BaseModel):
    source_report_id: int
    changes: dict[str, Any] = Field(default_factory=dict)
    editor: str = ""


def _unwrap(result: tuple[dict[str, Any] | None, str]) -> dict[str, Any]:
    entry, message = result
    if entry is None:
        raise HTTPException(status_code=409, detail=message)
    return {"ok": True, "message": message, "entry": entry}


@router.get("", summary="发布归档联列表（可按季度、地域、联状态过滤）")
def list_dockets(quarter: str | None = None, region: str | None = None,
                 status: str | None = None):
    items = publish_docket_service.list_dockets(quarter=quarter, region=region, status=status)
    return {"items": items, "total": len(items)}


@router.get("/{docket_id}", summary="查询单张发布归档联（含冻结快照与反馈）")
def get_docket(docket_id: int):
    docket = publish_docket_service.get_docket(docket_id)
    if docket is None:
        raise HTTPException(status_code=404, detail=f"发布归档联 {docket_id} 不存在")
    return docket


@router.post("/publish", summary="确认公开发布并建立发布归档联（回执键幂等）")
def publish(payload: PublishPayload):
    return _unwrap(publish_docket_service.publish(
        disclose_id=payload.disclose_id,
        report_id=payload.report_id,
        quarter=payload.quarter,
        region=payload.region,
        summary_text=payload.summary_text,
        download_scope=payload.download_scope,
        receipt_key=payload.receipt_key,
        operator=payload.operator,
        simulate_lost_callback=payload.simulate_lost_callback,
    ))


@router.post("/callback", summary="审批送达反馈重试（同回执键不新开公开事项）")
def retry_callback(payload: CallbackPayload):
    return _unwrap(publish_docket_service.retry_callback(
        receipt_key=payload.receipt_key,
        operator=payload.operator,
    ))


@router.post("/archive", summary="数据汇总归档：凭联核实报表快照")
def archive(payload: ArchivePayload):
    return _unwrap(publish_docket_service.archive(
        report_id=payload.report_id,
        quarter=payload.quarter,
        region=payload.region,
        version=payload.version,
        operator=payload.operator,
    ))


@router.post("/feedback", summary="受理外部反馈并绑定原发布联快照")
def accept_feedback(payload: FeedbackPayload):
    return _unwrap(publish_docket_service.accept_feedback(
        docket_id=payload.docket_id,
        source=payload.source,
        content=payload.content,
        handler=payload.handler,
    ))


@router.post("/feedback/reattach", summary="反馈改挂另一版本（一侧未完成则拒绝）")
def reattach_feedback(payload: ReattachPayload):
    return _unwrap(publish_docket_service.reattach_feedback(
        feedback_code=payload.feedback_code,
        target_docket_id=payload.target_docket_id,
        handler=payload.handler,
    ))


@router.get("/feedback/{feedback_code}", summary="按反馈编号查原发布记录与原面积快照")
def get_feedback(feedback_code: str):
    result = publish_docket_service.get_feedback(feedback_code)
    if result is None:
        raise HTTPException(status_code=404, detail=f"反馈 {feedback_code} 不存在")
    return result


@router.post("/recover", summary="恢复失败侧：按原联逐项确认已对外发送的材料")
def recover_side(payload: RecoverPayload):
    return _unwrap(publish_docket_service.recover_side(
        docket_id=payload.docket_id,
        side=payload.side,
        confirmed_materials=payload.confirmed_materials,
        operator=payload.operator,
    ))


@router.post("/revise-report", summary="登记修订版报表（原版与旧联快照保留）")
def revise_report(payload: RevisePayload):
    return _unwrap(publish_docket_service.revise_report(
        source_report_id=payload.source_report_id,
        changes=payload.changes,
        editor=payload.editor,
    ))


@router.get("/meta/snapshot", summary="发布归档联总体状态")
def docket_meta():
    return publish_docket_service.domain_snapshot()
