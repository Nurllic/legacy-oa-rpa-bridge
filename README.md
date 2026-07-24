# 遗留 OA 系统业务数据集成 — 思路 · 接口 · 可行性证明

> 本仓库**不是**一套可运行的大规模 RPA 产品，而是把「遗留业务系统没有开放接口，如何把业务数据自动导出并同步到可编程平台」这件事的**思路、关键接口、可行性证明**讲清楚。
>
> 完整的生产版本（多账号轮询、容器定时调度、补抓回滚、消息推送等）不在本仓库；本仓库只保留最核心、最值得复用、最容易让人「照着能做出来」的部分。

## 背景与思路

许多企业内部 OA 系统未提供对外的开放 API，但所有业务数据都已完整呈现在 Web 前端。因此思路很直接：

**用浏览器自动化（RPA）模拟人工操作，将页面数据抽取为结构化记录，再同步到支持编程接入的协作平台（如企业多维表格服务）。**

整条数据管道：

```
遗留业务系统（Web 前端，无开放 API）
    │  无头浏览器驱动（核心难点：嵌套文档结构定位）
    ▼
结构化记录（JSON，按业务唯一键增量去重）
    │  标准 HTTP 接口
    ▼
目标协作平台多维表格（可查询 / 可协同）
    │  消息通知（Webhook）
    ▼
业务提醒推送
```

### 三个关键技术点（也是这套方案真正有价值的地方）

1. **目标页面普遍采用多层嵌套文档结构（iframe）**
   列表的「动态表格容器」与详情的「嵌套字段元素」都位于子文档（frame）中，在主文档直接定位无法命中。
   **解决办法：遍历浏览器上下文的 `frames` 集合，以「该 frame 内是否存在目标元素」作为判定依据，动态锁定承载数据的子文档。** 这一招见 `oa_extract_min.py` 的 `find_frame_by_element()`。

2. **登录态需持久化**
   使用浏览器持久化上下文（Persistent Context），为每个账号维护独立的本地配置目录，会话凭证长期有效；会话失效时自动检测并回退到标准登录流程重连。

3. **增量抽取 + 字段级合并**
   按业务唯一键（如单据编号）去重；当某关键字段为空（业务方尚未回填结论）时，下次自动补抓，字段级合并不丢失历史数据。

## 一个接口：协作平台多维表格同步（`table_sync.py`）

「无接口系统 → 协同表格」的最后一公里，依赖目标协作平台公开的**多维表格记录 API**。其核心动作只有四类：

| 动作 | 方法 | 说明 |
|------|------|------|
| 换取访问令牌 | `POST /oauth2/accessToken` | `app_key` + `app_secret` |
| 列记录 | `GET /v1/{base}/{sheet}/records` | 分页，建立「业务键 → recordId」映射 |
| 新增 | `POST .../records` | 不存在则追加 |
| 更新 | `PUT .../records` | 已存在则更新（不产生重复） |

同步前先拉全表建立映射：业务键已存在 → 更新，不存在 → 新增。因此无论执行多少次都不会产生重复行。

```python
from table_sync import CollaborationTableClient

client = CollaborationTableClient(app_key, app_secret, base_id, sheet_id, operator_id)
client.sync(
    records,                           # 结构化记录列表
    key_field="业务单号",              # 业务唯一键
    field_map={"业务单号": "业务单号", "供应方": "供应方", ...},
    dry_run=True,                       # 先预览
)
```

## 一个功能证明（`demo_sync.py`）

`demo_sync.py` 使用一份脱敏的示例数据 `sample_records.json`，跑通「结构化记录 → 协作平台多维表格」整条同步逻辑：

```bash
# 不需要任何凭证，预览将写入什么（证明链路逻辑可行）
python demo_sync.py --dry-run

# 填好 config.yaml 后，实际写入目标平台
python demo_sync.py
```

`--dry-run` 会打印每条记录是「新增」还是「更新」，以及具体字段——证明整条流水线在没有真实业务系统环境的情况下也能被验证。

> 业务系统抽取部分（`oa_extract_min.py`）因依赖你的系统地址、账号与浏览器环境，无法公开运行；但它把最关键的 **嵌套文档结构定位技巧**完整展示出来，可直接作为你自有环境落地的起点。

## 文件结构

```
.
├── README.md            # 思路（本文件）
├── table_sync.py        # 一个接口：协作平台多维表格同步客户端
├── demo_sync.py         # 一个功能证明：用示例数据跑通同步
├── sample_records.json  # 脱敏示例数据
├── oa_extract_min.py    # 业务系统抽取最小片段（展示嵌套文档定位核心技巧）
├── config.yaml.example  # 配置模板
├── requirements.txt
├── LICENSE
└── .gitignore
```

## 快速开始

```bash
pip install -r requirements.txt
cp config.yaml.example config.yaml   # 填入目标平台参数
python demo_sync.py --dry-run        # 先看预览
python demo_sync.py                  # 实际同步
```

## 安全与合规

- `config.yaml`、浏览器 profile、`data/` 均不入库（见 `.gitignore`）。
- 本仓库不含任何真实账号、会话凭证或业务数据。
- 文档与代码均已做脱敏处理：不出现具体商业产品名称，不出现任何内部页面 DOM 特征；所有元素标识均以占位符形式存在，需使用者按自有环境替换。
- 本方案仅模拟人工在自有系统内的既有操作，属于标准的自动化 UI 测试与数据集成实践范畴。

## License

MIT
