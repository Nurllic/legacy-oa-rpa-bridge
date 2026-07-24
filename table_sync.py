#!/usr/bin/env python3
"""
table_sync.py — 协作平台多维表格同步接口
========================================
「一个接口」：把任意结构化记录同步到目标协作平台的多维表格服务。

四个动作：
  get_token()      app_key + app_secret → access_token
  list_records()   分页拉全表，返回 {业务键: recordId}
  append_records() POST 新增（批量）
  update_records() PUT 更新（批量）
  sync()           一站式：先建映射，再按 key 决定新增 / 更新

说明：本文件为通用骨架，不含任何具体商业产品名称与内部接口路径。
实际接入时，请将 api_base 与 records_path 替换为目标平台官方文档给出的地址。
"""
from __future__ import annotations

import os
import requests
from typing import Optional

# 目标平台多维表格服务的 API 基址（通过环境变量或 config 注入，不在代码中硬编码品牌域名）
API_BASE = os.getenv("TARGET_TABLE_API_BASE", "https://api.your-collaboration-platform.example.com")


class CollaborationTableClient:
    """协作平台多维表格同步客户端（通用骨架）。"""

    def __init__(self, app_key: str, app_secret: str,
                 base_id: str, sheet_id: str, operator_id: str,
                 api_base: str | None = None):
        self.app_key = app_key
        self.app_secret = app_secret
        self.base_id = base_id
        self.sheet_id = sheet_id
        self.operator_id = operator_id
        self.api_base = (api_base or API_BASE).rstrip("/")
        self._token: Optional[str] = None

    # ---- 鉴权 ----
    def get_token(self) -> str:
        """换取访问令牌（目标平台企业内部应用）。"""
        resp = requests.post(
            f"{self.api_base}/oauth2/accessToken",
            json={"appKey": self.app_key, "appSecret": self.app_secret},
            timeout=10,
        )
        data = resp.json()
        if "accessToken" not in data:
            raise RuntimeError(f"获取访问令牌失败: {data}")
        self._token = data["accessToken"]
        return self._token

    @property
    def token(self) -> str:
        if not self._token:
            return self.get_token()
        return self._token

    def _headers(self) -> dict:
        return {
            "X-Platform-Access-Token": self.token,
            "Content-Type": "application/json",
            "X-Operator-Id": self.operator_id,  # 按目标平台文档替换实际请求头名
        }

    def _records_url(self) -> str:
        # 记录接口路径按目标平台官方文档替换；此处为通用占位模板
        return f"{self.api_base}/v1/{self.base_id}/{self.sheet_id}/records"

    # ---- 读 ----
    def list_records(self, key_field: str, max_results: int = 100) -> dict:
        """
        分页拉取全表，返回 {key_field 的值: recordId}。

        :param key_field: 表格中的业务唯一键列名（如「业务单号」）
        """
        url = self._records_url()
        mapping: dict = {}
        next_token = None
        while True:
            params = {"maxResults": max_results}
            if next_token:
                params["nextToken"] = next_token
            resp = requests.get(url, headers=self._headers(),
                                params=params, timeout=15)
            if resp.status_code != 200:
                raise RuntimeError(
                    f"拉取记录失败: {resp.status_code} {resp.text[:200]}")
            data = resp.json()
            for rec in data.get("records", []):
                fields = rec.get("fields", {})
                val = fields.get(key_field, "")
                if isinstance(val, dict):           # 链接类型字段
                    val = val.get("text", "")
                if val:
                    mapping[str(val).strip()] = rec.get("id")
            next_token = data.get("nextToken")
            if not next_token:
                break
        return mapping

    # ---- 写 ----
    def append_records(self, records_fields: list[dict]) -> int:
        """批量新增，返回成功条数。records_fields 是字段字典列表。"""
        url = self._records_url()
        payload = {"records": [{"fields": f} for f in records_fields]}
        resp = requests.post(url, headers=self._headers(),
                             json=payload, timeout=30)
        if resp.status_code == 200:
            return len(resp.json().get("value", []))
        print(f"新增失败 ({resp.status_code}): {resp.text[:300]}")
        return 0

    def update_records(self, records_with_ids: list[dict]) -> int:
        """
        批量更新。records_with_ids: [{"id": recordId, "fields": {...}}, ...]
        """
        url = self._records_url()
        payload = {"records": records_with_ids}
        resp = requests.put(url, headers=self._headers(),
                            json=payload, timeout=30)
        if resp.status_code == 200:
            return len(resp.json().get("value", []))
        print(f"更新失败 ({resp.status_code}): {resp.text[:300]}")
        return 0

    # ---- 一站式同步 ----
    def sync(self, source_records: list[dict], key_field: str,
             field_map: dict, dry_run: bool = False,
             simulate_existing: Optional[list] = None) -> dict:
        """
        把 source_records 同步到目标多维表格。

        :param source_records:    结构化记录列表（每个是 dict）
        :param key_field:         业务唯一键，如「业务单号」（同时是表格列名）
        :param field_map:         {源字段名: 目标字段名}
        :param dry_run:           True 只打印不写入（无需凭证）
        :param simulate_existing: dry_run 下模拟「已存在」的业务键，用于演示更新分支
        :return:                  {"appended": n, "updated": n}
        """
        # 建立 业务键 → recordId 映射
        target_mapping: dict = {}
        if dry_run:
            target_mapping = {k: "REC_EXISTING" for k in (simulate_existing or [])}
        else:
            target_mapping = self.list_records(key_field)

        appended_keys, updated_keys = [], []
        for rec in source_records:
            fields = {tgt_k: rec.get(src_k, "") for src_k, tgt_k in field_map.items()}
            biz_key = str(rec.get(key_field, "")).strip()
            existing_id = target_mapping.get(biz_key)

            if dry_run:
                action = "更新" if existing_id else "新增"
                print(f"  [{action}] {biz_key} | {rec.get('供应方', '')}")
                (updated_keys if existing_id else appended_keys).append(biz_key)
                continue

            if existing_id:
                n = self.update_records([{"id": existing_id, "fields": fields}])
                if n:
                    updated_keys.append(biz_key)
            else:
                n = self.append_records([fields])
                if n:
                    appended_keys.append(biz_key)

        return {"appended": len(appended_keys), "updated": len(updated_keys)}
