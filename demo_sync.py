#!/usr/bin/env python3
"""
demo_sync.py — 一个功能证明
===========================
用脱敏示例数据 sample_records.json，跑通「结构化记录 → 协作平台多维表格」同步逻辑。

  python demo_sync.py --dry-run      # 无需凭证，预览会写入什么
  python demo_sync.py                # 填好 config.yaml 后实际写入

证明点：
  1. 源系统抽取结果（JSON）→ 目标平台字段 的映射是可编程、可配置的；
  2. 按业务键（业务单号）自动判断 新增 / 更新，不会重复；
  3. 整条链路无需源系统开放 API，只需目标平台标准 API。
"""
import argparse
import json
import os

import yaml

from table_sync import CollaborationTableClient

# 源字段名 → 目标字段名
FIELD_MAP = {
    "业务单号": "业务单号",
    "接收日期": "发生日期",
    "供应方": "供应方",
    "最终结果": "结论",
}


def load_config(path: str = "config.yaml"):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f).get("target_table", {})


def main():
    ap = argparse.ArgumentParser(description="协作平台多维表格同步功能证明")
    ap.add_argument("--dry-run", action="store_true", help="预览模式，不写入")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()

    with open("sample_records.json", encoding="utf-8") as f:
        records = json.load(f)

    print(f"\n示例记录数: {len(records)}")
    for r in records:
        filled = "有" if r.get("最终结果") else "空"
        print(f"   · {r.get('业务单号')} | {r.get('供应方')} | 最终结果={filled}")

    if args.dry_run:
        # 不调用任何接口：模拟「第一条已存在」以演示更新分支
        client = CollaborationTableClient("", "", "", "", "")
        result = client.sync(
            records, "业务单号", FIELD_MAP,
            dry_run=True,
            simulate_existing=[records[0]["业务单号"]],
        )
        print(f"\n预览完成：将新增 {result['appended']} 条，更新 {result['updated']} 条")
        print("   （--dry-run 不调用任何接口，证明逻辑链路可行）\n")
        return

    cfg = load_config(args.config)
    if not cfg or "your" in str(cfg.get("app_key", "")):
        print("未发现有效 config.yaml，请 cp config.yaml.example config.yaml 并填写目标平台参数")
        print("   或先用 python demo_sync.py --dry-run 预览\n")
        return

    client = CollaborationTableClient(
        cfg["app_key"], cfg["app_secret"],
        cfg.get("base_id") or cfg.get("workbook_id", ""),
        cfg["sheet_id"], cfg["operator_id"],
        api_base=cfg.get("api_base"),
    )
    result = client.sync(records, "业务单号", FIELD_MAP, dry_run=False)
    print(f"\n同步完成：新增 {result['appended']} 条，更新 {result['updated']} 条\n")


if __name__ == "__main__":
    main()
