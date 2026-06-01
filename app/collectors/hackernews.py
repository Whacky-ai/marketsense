"""Hacker News 数据采集器。

使用 HN 官方 Firebase API (免费、无频率限制)。
"""

import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx

from app.core.config import settings
from app.models.schemas import HackerNewsItem

HN_API = "https://hacker-news.firebaseio.com/v0"

# 技术相关关键词（用于过滤相关条目）
TECH_KEYWORDS = [
    "python", "agent", "llm", "ai", "langchain", "rag",
    "openai", "claude", "anthropic", "gpt", "vector",
    "fastapi", "docker", "kubernetes", "rust", "go",
    "database", "redis", "postgres", "backend", "api",
    "copilot", "cursor", "mcp", "tool",
]


async def _hn_api(session: httpx.AsyncClient, path: str) -> dict | list | int | None:
    """调用 HN API。"""
    url = f"{HN_API}{path}"
    response = await session.get(url, timeout=15.0)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


async def collect_top_stories(session: httpx.AsyncClient, limit: int = 50) -> list[HackerNewsItem]:
    """采集 HN Top Stories，过滤技术相关条目。"""
    # 获取 Top Stories ID 列表
    story_ids = await _hn_api(session, "/topstories.json")
    if not story_ids:
        return []

    items: list[HackerNewsItem] = []
    tasks = []

    # 取前 N 条，并发获取详情
    target_ids = story_ids[:limit * 3]  # 多取一些，过滤后会减少

    async def fetch_one(story_id: int):
        try:
            story = await _hn_api(session, f"/item/{story_id}.json")
            if story and isinstance(story, dict):
                title = story.get("title", "")
                # 检查是否与技术相关
                title_lower = title.lower()
                if any(kw in title_lower for kw in TECH_KEYWORDS):
                    items.append(HackerNewsItem(
                        title=title,
                        url=story.get("url", ""),
                        score=story.get("score", 0),
                        comments=story.get("descendants", 0),
                        time=datetime.utcfromtimestamp(story.get("time", 0)).isoformat(),
                    ))
        except httpx.HTTPStatusError:
            pass  # 单条失败不影响整体

    # 并发获取
    sem = asyncio.Semaphore(10)  # 控制并发

    async def bounded_fetch(sid: int):
        async with sem:
            await fetch_one(sid)

    await asyncio.gather(*(bounded_fetch(sid) for sid in target_ids[:limit * 2]))

    # 按分数排序，取 top N
    items.sort(key=lambda x: x.score, reverse=True)
    return items[:limit]


async def collect_all() -> list[HackerNewsItem]:
    """采集 HN 技术相关热门条目。"""
    async with httpx.AsyncClient() as session:
        return await collect_top_stories(session)


def save_to_cache(data: list[HackerNewsItem], filename: str = "hn_items.json") -> Path:
    """缓存到本地 JSON。"""
    filepath = settings.data_dir_ready / filename

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump({
            "collected_at": datetime.utcnow().isoformat(),
            "data": [item.model_dump() for item in data],
        }, f, ensure_ascii=False, indent=2)

    return filepath


def load_from_cache(filename: str = "hn_items.json") -> list[HackerNewsItem] | None:
    """从本地缓存加载。"""
    filepath = settings.data_dir_ready / filename
    if not filepath.exists():
        return None

    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)

    return [HackerNewsItem(**item) for item in raw["data"]]