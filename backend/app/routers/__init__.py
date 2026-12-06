"""业务路由汇总：发布归档联等专用路由先于通配资源路由注册。"""
from __future__ import annotations

from app.routers import publish_docket, resource

ROUTERS = [publish_docket, resource]
