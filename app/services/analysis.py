"""分析服务 —— 编排数据采集 + Agent 分析的全流程。"""

import asyncio
from typing import Optional

from app.collectors import github as gh_collector
from app.collectors import stackoverflow as so_collector
from app.collectors import hackernews as hn_collector
from app.agents.trend_agent import TrendAnalyzer
from app.models.schemas import (
    GitHubRepo,
    StackOverflowTag,
    HackerNewsItem,
    MarketReport,
    QueryResponse,
    QueryRequest,
)


class AnalysisService:
    """趋势分析服务 —— 单例，持有一个 TrendAnalyzer 实例。"""

    def __init__(self):
        self.analyzer = TrendAnalyzer()

    async def collect_all_data(
        self,
        use_cache: bool = True,
    ) -> tuple[dict[str, list[GitHubRepo]], list[StackOverflowTag], list[HackerNewsItem]]:
        """采集或加载所有数据源。

        Args:
            use_cache: True 时优先读本地缓存，False 时强制重新采集。

        Returns:
            (github_data, so_data, hn_data)
        """

        # --- GitHub ---
        if use_cache:
            github_data = gh_collector.load_from_cache()

        if not use_cache or github_data is None:
            github_data = await gh_collector.collect_all_trending()
            gh_collector.save_to_cache(github_data)

        # --- Stack Overflow ---
        if use_cache:
            so_data = so_collector.load_from_cache()

        if not use_cache or so_data is None:
            so_data = await so_collector.collect_all_tags()
            so_collector.save_to_cache(so_data)

        # --- Hacker News ---
        if use_cache:
            hn_data = hn_collector.load_from_cache()

        if not use_cache or hn_data is None:
            hn_data = await hn_collector.collect_all()
            hn_collector.save_to_cache(hn_data)

        return github_data, so_data, hn_data

    async def generate_report(self, use_cache: bool = True) -> MarketReport:
        """生成完整的市场趋势报告。"""
        github_data, so_data, hn_data = await self.collect_all_data(use_cache=use_cache)
        return self.analyzer.analyze(github_data, so_data, hn_data)

    async def answer_query(self, request: QueryRequest) -> QueryResponse:
        """处理用户查询 —— 完整的"数据采集 → 分析 → 回答"流水线。

        Args:
            request: 用户查询（问题 + 城市 + 岗位方向）。

        Returns:
            QueryResponse，包含 AI 回答 + 完整数据报告。
        """
        # 1. 采集数据
        github_data, so_data, hn_data = await self.collect_all_data()

        # 2. 生成报告
        report = self.analyzer.analyze(github_data, so_data, hn_data)

        # 3. 用 LLM 生成面向用户的中文回答
        answer = self._format_answer(request, report)

        return QueryResponse(
            question=request.question,
            answer=answer,
            report=report,
            data_sources=["GitHub Trending", "Stack Overflow", "Hacker News"],
        )

    def _format_answer(self, request: QueryRequest, report: MarketReport) -> str:
        """使用 LLM 生成面向用户的自然语言回答。"""
        try:
            llm = self.analyzer.llm
            prompt = f"""你是一个技术职业顾问。基于以下实时市场数据，回答用户的问题。

用户问题: {request.question}
关注城市: {request.city}
关注方向: {request.job_direction}

当前技术趋势数据:
- 上升趋势关键词: {', '.join(report.rising_keywords) if report.rising_keywords else '无显著上升'}
- 下降趋势关键词: {', '.join(report.declining_keywords) if report.declining_keywords else '无显著下降'}
- Top 趋势:
{chr(10).join(f'  · {t.keyword}: 综合热度 {t.composite_score}, 方向 {t.direction}' for t in report.top_trends[:10])}

要求:
1. 用中文回答，语气务实、直接
2. 基于数据给出建议，标注数据来源
3. 如果数据不足，诚实说明
4. 控制在 300 字以内
"""
            response = llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            return content.strip()
        except Exception as e:
            # LLM 不可用时兜底
            rising = report.rising_keywords[:5]
            return (
                f"基于 {request.city} 近 30 天技术社区数据，"
                f"{request.job_direction} 方向中增长最快的技术关键词为: "
                f"{', '.join(rising) if rising else '暂无显著增长方向'}。"
                f"（数据来源: GitHub/Stack Overflow/Hacker News）"
            )


# 全局服务单例
analysis_service = AnalysisService()