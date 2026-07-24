#!/usr/bin/env python3
"""
oa_extract_min.py — 业务系统数据抽取最小片段（核心技巧展示）
============================================================
本文件展示整套方案里最容易踩坑、也最值钱的一招：
**目标系统的列表 / 详情普遍位于嵌套文档（iframe）中，必须遍历 frames 用元素存在性判定来定位。**

这不是可直接运行的完整抽取程序（需要你的系统地址、账号、浏览器环境），
而是落地时的「核心骨架」——你拿去补上元素标识与选择器即可运行。

环境依赖：pip install playwright pyyaml
首次：python -m playwright install chromium

合规说明：本文件不含任何真实内部元素 ID / 类名 / 页面路径。
下列常量均为占位符，请按你自有环境的实际页面替换为对应标识。
"""
import re
import time

from playwright.sync_api import sync_playwright

# ---- 与目标系统页面强相关的占位符（请按实际环境替换）----
# 切勿在公开仓库提交真实内部元素 ID；以下均为示例占位。
LIST_TABLE_ELEMENT_ID = "REPLACE_WITH_LIST_TABLE_ELEMENT_ID"      # 列表「动态表格容器」元素 ID
DETAIL_FIELD_ELEMENT_ID = "REPLACE_WITH_DETAIL_FIELD_ELEMENT_ID"  # 详情「嵌套字段元素」ID
DETAIL_LINK_HREF_PATTERN = r"REPLACE_WITH_DETAIL_PAGE_HREF_PATTERN"  # 详情页链接特征（按实际环境替换）

# 从详情页链接中提取业务唯一键（单据编号）
REQID_PATTERN = re.compile(r"(?:id|REPLACE_WITH_BIZ_KEY_PARAM)=(\w+)")
PATH_PATTERN = re.compile(r"'(.*?)'")


def find_frame_by_element(page, element_id: str):
    """
    遍历所有 frame，返回包含某个元素 ID 的 frame。

    目标系统的列表容器与详情字段均位于子 frame 中，
    主文档直接定位无法命中，必须靠「元素存在性判定」这一招。
    """
    for _ in range(10):
        for f in page.frames:
            try:
                if f.evaluate(f"() => document.getElementById('{element_id}') !== null"):
                    return f
            except Exception:
                continue
        time.sleep(1)
    return None


def extract_list(page, base_url: str):
    """从列表 frame 提取 (业务键, 详情URL) 列表。"""
    frame = find_frame_by_element(page, LIST_TABLE_ELEMENT_ID)
    if not frame:
        return []
    # 选择器中的容器元素使用占位符常量，按实际页面替换
    links = frame.locator(f"#{LIST_TABLE_ELEMENT_ID} a").all()
    out = []
    for el in links:
        href = el.get_attribute("href") or ""
        path = PATH_PATTERN.search(href)
        if not path:
            continue
        m = REQID_PATTERN.search(path.group(1))
        if m:
            out.append((m.group(1), base_url + path.group(1)))
    return out


def extract_detail(page, biz_key: str, detail_url: str, field_map: dict):
    """新开标签页抽取详情，从字段 frame 提取字段。"""
    new_page = page.context.new_page()
    try:
        new_page.goto(detail_url, timeout=15000)
        time.sleep(3)
        frame = find_frame_by_element(new_page, DETAIL_FIELD_ELEMENT_ID)  # 字段所在 frame
        if not frame:
            return {"biz_key": biz_key}
        record = {"biz_key": biz_key}
        for name, sel in field_map.items():
            el = frame.locator(sel).first
            record[name] = (el.inner_text() or "").strip() if el.count() else ""
        return record
    finally:
        new_page.close()


# ---- 字段选择器集中管理（系统改版只改这里，且均为环境相关占位符）----
FIELD_MAP = {
    "业务单号": f"#{DETAIL_FIELD_ELEMENT_ID}",
    "供应方": "#REPLACE_WITH_SUPPLIER_ELEMENT",
    "最终结果": "#REPLACE_WITH_RESULT_ELEMENT",
}


def main():
    # 你需要补上：浏览器启动（Persistent Context，登录态持久化）、
    # 菜单导航、翻页循环。下面给出最小可运行骨架
    # （生产环境用 launch_persistent_context 替代 launch）。
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://YOUR-SYSTEM-SERVER/main")
        base = page.url.rsplit("/", 1)[0]
        links = extract_list(page, base)
        print(f"列表找到 {len(links)} 条")
        for rid, url in links[:3]:                      # 演示前 3 条
            print(extract_detail(page, rid, url, FIELD_MAP))
        browser.close()


if __name__ == "__main__":
    main()
