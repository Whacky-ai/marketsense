"""Pydantic 数据模型 —— 定义整个系统用到的数据结构。"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ============================================================
# 原始数据模型
# ============================================================

class GitHubRepo(BaseModel):
    """GitHub 仓库信息。"""
    name: str
    full_name: str
    stars: int
    stars_today: int = 0
    language: str = ""
    description: str = ""
    topics: list[str] = Field(default_factory=list)
    url: str = ""


class StackOverflowTag(BaseModel):
    """Stack Overflow 标签趋势。"""
    tag_name: str
    question_count_this_week: int
    question_count_last_week: int
    change_pct: float = 0.0


class HackerNewsItem(BaseModel):
    """Hacker News 条目。"""
    title: str
    url: str = ""
    score: int = 0
    comments: int = 0
    time: str = ""


# ============================================================
# 趋势分析模型
# ============================================================

class TechTrend(BaseModel):
    """单个技术关键词的趋势。"""
    keyword: str
    category: str = ""                # "programming_language" | "framework" | "tool" | "concept"
    source_count: int = 0             # 跨几个数据源出现
    github_stars: int = 0
    github_stars_change: float = 0.0
    so_questions: int = 0
    so_questions_change: float = 0.0
    hn_mentions: int = 0
    hn_mentions_change: float = 0.0
    composite_score: float = 0.0      # 综合热度分数 (0-100)
    direction: str = "stable"         # "rising" | "stable" | "declining"
    summary: str = ""                 # Agent 生成的趋势总结


class MarketReport(BaseModel):
    """一次完整的市场分析报告。"""
    generated_at: datetime = Field(default_factory=datetime.now)
    time_range_days: int = 30
    top_trends: list[TechTrend] = Field(default_factory=list)
    rising_keywords: list[str] = Field(default_factory=list)
    declining_keywords: list[str] = Field(default_factory=list)
    ai_recommendation: str = ""       # Agent 综合建议


# ============================================================
# API 请求/响应模型
# ============================================================

class QueryRequest(BaseModel):
    """用户查询请求。"""
    question: str
    city: str = "深圳"
    job_direction: str = "Python 后端"
    top_n: int = 10


class QueryResponse(BaseModel):
    """给前端/Claude 的查询响应。"""
    question: str
    answer: str                       # Agent 综合回答
    report: MarketReport              # 完整数据报告
    data_sources: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.now)


class TrendSummary(BaseModel):
    """Dashboard 展示用的趋势摘要。"""
    keyword: str
    score: float
    direction: str
    sources: list[str] = Field(default_factory=list)