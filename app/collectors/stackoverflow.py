"""Stack Overflow 标签趋势采集器。

使用 Stack Exchange API (v2.3)，免费额度 300 次/天。
"""

import json
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import httpx

from app.core.config import settings
from app.models.schemas import StackOverflowTag

STACKEXCHANGE_API = "https://api.stackexchange.com/2.3"

# 需要追踪的技术标签
TRACKED_TAGS = [
    "python", "fastapi", "langchain", "langgraph",
    "openai-api", "rag", "llm", "chatgpt-api",
    "docker", "kubernetes", "redis", "postgresql",
    "react", "typescript", "rust",
]


async def _stackexchange_api(
    session: httpx.AsyncClient, path: str, params: dict | None = None
) -> dict:
    """统一的 Stack Exchange API 调用。"""
    base_params = {
        "site": "stackoverflow",
        "key": settings.STACKEXCHANGE_KEY or "",
    }
    if params:
        base_params.update(params)

    url = f"{STACKEXCHANGE_API}{path}"
    response = await session.get(url, params=base_params, timeout=30.0)
    response.raise_for_status()
    return response.json()


async def collect_tag_trends(session: httpx.AsyncClient) -> list[StackOverflowTag]:
    """收集各标签近期问题量及周环比变化。

    Stack Exchange API 的 /tags 端点返回标签列表。
    这里用 /search 按标签搜索 + 日期过滤来近似获取趋势。
    """
    results = []
    now = datetime.utcnow()
    this_week_start = int((now - timedelta(days=7)).timestamp())
    last_week_start = int((now - timedelta(days=14)).timestamp())
    last_week_end = this_week_start - 1

    for tag in TRACKED_TAGS:
        try:
            # 本周问题数
            this_week = await _stackexchange_api(
                session,
                "/search",
                params={
                    "tagged": tag,
                    "fromdate": this_week_start,
                    "filter": "total",
                },
            )
            this_count = this_week.get("total", 0)

            # 上周问题数
            last_week = await _stackexchange_api(
                session,
                "/search",
                params={
                    "tagged": tag,
                    "fromdate": last_week_start,
                    "todate": last_week_end,
                    "filter": "total",
                },
            )
            last_count = last_week.get("total", 0)

            # 计算变化百分比
            if last_count > 0:
                change_pct = round((this_count - last_count) / last_count * 100, 1)
            else:
                change_pct = 0.0 if this_count == 0 else 100.0

            results.append(StackOverflowTag(
                tag_name=tag,
                question_count_this_week=this_count,
                question_count_last_week=last_count,
                change_pct=change_pct,
            ))

            await asyncio.sleep(0.1)  # API 限流

        except httpx.HTTPStatusError as e:
            print(f"[StackOverflow] API 错误 ({tag}): {e}")
            continue

    return results


async def collect_all_tags() -> list[StackOverflowTag]:
    """采集所有标签趋势。"""
    async with httpx.AsyncClient() as session:
        return await collect_tag_trends(session)


def save_to_cache(data: list[StackOverflowTag], filename: str = "so_trends.json") -> Path:
    """缓存到本地 JSON。"""
    filepath = settings.data_dir_ready / filename

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump({
            "collected_at": datetime.utcnow().isoformat(),
            "data": [tag.model_dump() for tag in data],
        }, f, ensure_ascii=False, indent=2)

    return filepath


def load_from_cache(filename: str = "so_trends.json") -> list[StackOverflowTag] | None:
    """从本地缓存加载。"""
    filepath = settings.data_dir_ready / filename
    if not filepath.exists():
        return None

    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)

    return [StackOverflowTag(**tag) for tag in raw["data"]]