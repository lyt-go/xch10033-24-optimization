# 土壤污染详查数据系统

环境工程师、采样员和数据分析师共同管理农用地和建设用地土壤污染详查，记录样品检测结果和风险分级，核验修复效果后按地块编制污染管控方案。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/views/DocketView.vue         发布归档联专用页面（快照/反馈/恢复）
│   ├── src/data/modules.ts              业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/publish_docket.py  发布归档联专用端点
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/publish_docket.py  发布/归档/反馈/恢复一致性规则
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── tests/e2e_publish_docket.py  发布归档联端到端验证
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 地块登记 | `plot_register` | 地块档案 | 地块编号、地块位置、地块类型 |
| 采样布点 | `sample_point` | 采样点位 | 关联地块、点位编号、经纬度 |
| 样品流转 | `sample_dispatch` | 流转档案 | 采样点位、样品编号、样品类型 |
| 检测结果 | `detect_result` | 检测报告 | 样品编号、检测项目、分析方法 |
| 风险分级 | `risk_grade` | 分级结果 | 关联地块、污染物种类、污染程度 |
| 修复方案 | `remedy_plan` | 方案文档 | 关联地块、修复目标、修复技术 |
| 修复进展 | `remedy_progress` | 实施记录 | 关联方案、施工阶段、完成进度 |
| 效果评估 | `effect_assess` | 评估报告 | 关联方案、评估指标、修复前值 |
| 管控措施 | `control_measure` | 管控档案 | 关联地块、管控类型、管控范围 |
| 监测井管理 | `monitor_well` | 监测井档案 | 井位编号、关联地块、井深 |
| 地下水检测 | `groundwater_test` | 地下水数据 | 关联监测井、检测项目、检出值 |
| 农用地安全 | `agriculture_safe` | 安全利用 | 关联地块、农作物、超标元素 |
| 技术评审 | `tech_review` | 评审档案 | 评审项目、评审专家、评审意见 |
| 企业监管 | `enterprise_super` | 监管档案 | 企业名称、所属行业、监管地块 |
| 信息公开 | `public_disclose` | 公开档案 | 公开事项、公开内容、公开渠道、所属季度/地域 |
| 数据汇总 | `data_summary` | 汇总报表 | 汇总范围、时间周期、版本号、详查地块 |
| 发布归档联 | `publish_docket` | 发布归档联 | 联编号、季度地域、版本号、报表快照、送达回执、反馈记录 |
| 质量控制 | `quality_control` | 质控记录 | 质控项目、质控措施、平行样 |
| 技术培训 | `training_record` | 培训记录 | 培训主题、培训对象、培训讲师 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 发布与归档版本一致性（发布归档联）

信息公开发布与数据汇总归档之间通过「发布归档联」（`publish_docket`，
服务 `app/services/publish_docket.py`，端点前缀 `/api/publish-docket`）保证版本可追溯：

- **发布即冻结快照**：确认公开发布时联上冻结当时的报表快照，含每个地块的编号与
  地块面积、发布摘要与下载范围。之后报表修订（新增地块、面积变更）不会改写旧联，
  复查旧发布读不到新报表中的新地块。
- **同季度多版本并存**：同一季度、同一地域的修订版以新版本号（V1/V2…）另立一联，
  两版在归档中相遇互不覆盖；季度与地域各自独立办理。
- **送达幂等**：每次发布带唯一「送达回执键」，审批送达反馈重试凭该键只确认原联，
  不会再开第二个有效公开事项。
- **反馈按原联受理**：外部反馈一经受理即绑定原发布联与原面积快照；发布侧或归档侧
  任一侧暂未完成时，反馈不允许改挂到另一版本（双端齐备后才允许改挂并留痕）。
- **失败侧逐项恢复**：发布侧回包中断或归档侧未完成时，经办人按原联送达记录逐项
  勾选已对外发送的材料，核对一致后才恢复状态，非原联材料不能确认。
- **归档快照核实**：数据汇总通用「归档备案」动作会比对联上快照指纹，报表当前内容
  与冻结快照不一致（面积/范围已修订）时拒绝覆盖，须走新版本归档。

前端在「发布归档联」页面（`/publish_docket`）查联、看冻结快照、受理反馈与逐项恢复；
联的全部写入规则集中在领域服务，跨模块写库统一用 `store.mutate()` + `store.save_rows()`
在同一事务连接内完成。

### 端到端验证

```bash
cd backend
.venv/bin/python /workspace/tests/e2e_publish_docket.py
```

脚本用独立临时数据库演练题面场景：三季度发布后回包丢失 → 另一页面归档面积已修订的
V2 → 提交来自首份公告 V1 的意见 → 查旧联识别意见原针对的面积 → 其他季度照常发布，
并覆盖回执幂等、禁止跨版本串挂、逐项恢复与快照冻结等断言。
