"""GitHub 趋势数据采集器。

数据来源:
- GitHub Trending (非官方，解析 HTML)
- GitHub Search API (仓库搜索，按 Star 排序)
"""

import json
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.models.schemas import GitHubRepo

# 技术关键词列表 —— 用于搜索 GitHub 仓库
TECH_KEYWORDS = [
    "python", "langchain", "langgraph", "fastapi", "agent",
    "llm", "rag", "vector-database", "mcp", "ai",
    "rust", "go", "typescript", "react", "vue",
    "docker", "kubernetes", "redis", "postgresql",
]

GITHUB_API = "https://api.github.com"
GITHUB_TRENDING = "https://github.com/trending"


async def _github_api(session: httpx.AsyncClient, path: str, params: dict | None = None) -> dict | list:
    """统一的 GitHub API 调用。"""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

    url = f"{GITHUB_API}{path}"
    response = await session.get(url, headers=headers, params=params, timeout=30.0)
    response.raise_for_status()
    return response.json()


async def collect_trending_repos(keyword: str, session: httpx.AsyncClient) -> list[GitHubRepo]:
    """搜索指定关键词的 GitHub 仓库，按 Star 排序。"""
    now = datetime.utcnow()
    one_month_ago = (now - timedelta(days=30)).strftime("%Y-%m-%d")

    try:
        data = await _github_api(
            session,
            "/search/repositories",
            params={
                "q": f"{keyword} created:>={one_month_ago}",
                "sort": "stars",
                "order": "desc",
                "per_page": 5,
            },
        )
    except httpx.HTTPStatusError as e:
        print(f"[GitHub] API 错误 ({keyword}): {e}")
        return []

    repos = []
    for item in (data.get("items", []) if isinstance(data, dict) else data):
        repos.append(GitHubRepo(
            name=item.get("name", ""),
            full_name=item.get("full_name", ""),
            stars=item.get("stargazers_count", 0),
            language=item.get("language", ""),
            description=(item.get("description") or ""),
            topics=item.get("topics", []),
            url=item.get("html_url", ""),
        ))
    return repos


async def collect_all_trending() -> dict[str, list[GitHubRepo]]:
    """采集所有关键词的 GitHub 趋势数据。

    Returns:
        { "python": [repo1, repo2, ...], "langchain": [...], ... }
    """
    results: dict[str, list[GitHubRepo]] = {}

    async with httpx.AsyncClient() as session:
        # 逐关键词采集（加了 sleep 避免 API 限流）
        for kw in TECH_KEYWORDS:
            repos = await collect_trending_repos(kw, session)
            if repos:
                results[kw] = repos
            await asyncio.sleep(0.7)  # GitHub 无认证限流 10次/分钟

    return results


def save_to_cache(data: dict, filename: str = "github_trending.json") -> Path:
    """将采集结果缓存到本地 JSON 文件。"""
    filepath = settings.data_dir_ready / filename

    serializable = {}
    for kw, repos in data.items():
        serializable[kw] = [r.model_dump() for r in repos]

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump({
            "collected_at": datetime.utcnow().isoformat(),
            "data": serializable,
        }, f, ensure_ascii=False, indent=2)

    return filepath


def load_from_cache(filename: str = "github_trending.json") -> dict[str, list[GitHubRepo]] | None:
    """从本地缓存加载上次采集的数据。"""
    filepath = settings.data_dir_ready / filename
    if not filepath.exists():
        return None

    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)

    results: dict[str, list[GitHubRepo]] = {}
    for kw, repos in raw["data"].items():
        results[kw] = [GitHubRepo(**r) for r in repos]
    return results