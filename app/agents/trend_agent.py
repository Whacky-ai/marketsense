"""趋势分析 Agent —— 多 Agent 协作进行技术趋势分析。

架构:
  采集 Agent (CollectorAgent)  →  整合原始数据
  分析 Agent (AnalyzerAgent)   →  对比趋势、计算分数
  报告 Agent (ReporterAgent)   →  生成最终建议
"""

import json
from datetime import datetime
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from app.core.config import settings
from app.models.schemas import (
    GitHubRepo,
    StackOverflowTag,
    HackerNewsItem,
    TechTrend,
    MarketReport,
)


# ============================================================
# LLM 工厂
# ============================================================

def _get_llm(temperature: float = 0.3) -> ChatOpenAI:
    """创建 LLM 实例。"""
    return ChatOpenAI(
        model="gpt-4o-mini",  # 性价比高，分析任务足够
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL or None,
        temperature=temperature,
    )


# ============================================================
# Agent 工具函数
# ============================================================

@tool
def compute_trend_score(
    github_stars: int,
    github_change: float,
    so_questions: int,
    so_change: float,
    hn_mentions: int,
    source_count: int,
) -> dict:
    """计算单个技术关键词的综合趋势分数。

    权重分配:
    - GitHub Star 增长: 30%
    - Stack Overflow 讨论量: 25%
    - Hacker News 关注度: 20%
    - 多源覆盖度: 25%
    """
    # 各维度 0-100 归一化（简化版）
    gh_score = min(github_stars / 500 * 100, 100) if github_stars else 0
    so_score = min(so_questions / 100 * 100, 100) if so_questions else 0
    hn_score = min(hn_mentions / 10 * 100, 100) if hn_mentions else 0
    source_bonus = min(source_count / 3 * 100, 100)  # 覆盖 3 个源满分

    # 趋势方向加成
    direction_bonus = 1.0
    if github_change > 10 or so_change > 10:
        direction_bonus = 1.2  # 上升趋势 +20%

    composite = (
        gh_score * 0.30
        + so_score * 0.25
        + hn_score * 0.20
        + source_bonus * 0.25
    ) * direction_bonus

    direction = "rising" if composite > 50 else ("declining" if composite < 15 else "stable")

    return {
        "composite_score": round(min(composite, 100), 1),
        "direction": direction,
        "breakdown": {
            "github": round(gh_score, 1),
            "stackoverflow": round(so_score, 1),
            "hackernews": round(hn_score, 1),
            "source_coverage": round(source_bonus, 1),
        },
    }


# ============================================================
# Agent 主逻辑
# ============================================================

SYSTEM_PROMPT = """你是一个技术趋势分析专家。你的任务是基于提供的真实数据，分析当前技术市场的趋势。

规则:
1. 基于数据说话，不做没有数据支撑的猜测
2. 如果某个技术方向在多源数据中都出现增长，标记为 "rising"
3. 如果数据不足或变化很小，诚实地说 "数据不足以判断"
4. 输出 JSON 格式，不要额外文字

输出格式:
{
  "top_trends": [
    {
      "keyword": "xxx",
      "category": "framework",
      "composite_score": 85.0,
      "direction": "rising",
      "summary": "基于 GitHub Star +35% 和 SO 问题 +20%，该技术正在快速增长"
    }
  ],
  "rising_keywords": ["xxx", "yyy"],
  "declining_keywords": [],
  "ai_recommendation": "基于近30天数据，建议重点关注 xxx 方向..."
}
"""


class TrendAnalyzer:
    """趋势分析 Agent —— 封装分析逻辑。"""

    def __init__(self):
        self.llm = _get_llm()

    def analyze(
        self,
        github_data: dict[str, list[GitHubRepo]],
        so_data: list[StackOverflowTag],
        hn_data: list[HackerNewsItem],
    ) -> MarketReport:
        """综合分析三个数据源，生成趋势报告。"""

        # 1. 预处理：从原始数据中提取关键词统计
        keyword_stats = self._preprocess(github_data, so_data, hn_data)

        # 2. 计算每个关键词的量化分数
        scored_keywords = []
        for kw, stats in keyword_stats.items():
            score_result = compute_trend_score.invoke({
                "github_stars": stats["github_stars"],
                "github_change": stats.get("github_change", 0),
                "so_questions": stats["so_questions"],
                "so_change": stats.get("so_change", 0),
                "hn_mentions": stats["hn_mentions"],
                "source_count": stats["source_count"],
            })
            scored_keywords.append({
                "keyword": kw,
                **stats,
                **score_result,
            })

        # 按综合分数排序
        scored_keywords.sort(key=lambda x: x["composite_score"], reverse=True)

        # 3. 构建数据摘要给 LLM 做最终分析
        data_summary = self._build_data_summary(scored_keywords[:20])

        # 4. 调用 LLM 生成分析
        trends = self._llm_analyze(data_summary, scored_keywords[:20])

        # 5. 组装报告
        return MarketReport(
            generated_at=datetime.utcnow(),
            time_range_days=30,
            top_trends=trends.get("top_trends", []),
            rising_keywords=trends.get("rising_keywords", []),
            declining_keywords=trends.get("declining_keywords", []),
            ai_recommendation=trends.get("ai_recommendation", ""),
        )

    def _preprocess(
        self,
        github_data: dict[str, list[GitHubRepo]],
        so_data: list[StackOverflowTag],
        hn_data: list[HackerNewsItem],
    ) -> dict:
        """预处理：从三源数据中提取关键词级别的统计信息。"""

        stats: dict[str, dict] = {}

        # GitHub: 每个关键词对应仓库的总 Star 数
        for kw, repos in github_data.items():
            total_stars = sum(r.stars for r in repos)
            stats.setdefault(kw, {})["github_stars"] = total_stars
            stats.setdefault(kw, {})["source_count"] = stats.setdefault(kw, {}).get("source_count", 0) + 1

        # Stack Overflow: 标签问题量和变化
        for tag in so_data:
            kw = tag.tag_name
            stats.setdefault(kw, {})["so_questions"] = tag.question_count_this_week
            stats.setdefault(kw, {})["so_change"] = tag.change_pct
            stats.setdefault(kw, {})["source_count"] = stats.setdefault(kw, {}).get("source_count", 0) + 1

        # Hacker News: 关键词提及次数
        hn_keyword_counts: dict[str, int] = {}
        for item in hn_data:
            title_lower = item.title.lower()
            for kw in stats:
                if kw.lower() in title_lower:
                    hn_keyword_counts[kw] = hn_keyword_counts.get(kw, 0) + 1

        for kw, count in hn_keyword_counts.items():
            stats.setdefault(kw, {})["hn_mentions"] = count
            if count > 0:
                stats.setdefault(kw, {})["source_count"] = stats.setdefault(kw, {}).get("source_count", 0) + 1

        # 填充默认值
        for kw in stats:
            stats[kw].setdefault("github_stars", 0)
            stats[kw].setdefault("github_change", 0.0)
            stats[kw].setdefault("so_questions", 0)
            stats[kw].setdefault("so_change", 0.0)
            stats[kw].setdefault("hn_mentions", 0)
            stats[kw].setdefault("source_count", 0)

        return stats

    def _build_data_summary(self, scored: list[dict]) -> str:
        """构建供给 LLM 的结构化数据摘要。"""
        lines = ["以下是一周技术趋势数据摘要:\n"]
        for item in scored:
            lines.append(
                f"- {item['keyword']}: 综合分 {item['composite_score']}, "
                f"方向 {item['direction']}, "
                f"GitHub Stars {item['github_stars']}, "
                f"SO 问题 {item['so_questions']} (变化 {item.get('so_change', 0)}%), "
                f"HN 提及 {item['hn_mentions']}, "
                f"覆盖源数 {item['source_count']}"
            )
        return "\n".join(lines)

    def _llm_analyze(self, data_summary: str, scored: list[dict]) -> dict:
        """调用 LLM 进行最终趋势分析。"""
        try:
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=data_summary),
            ]
            response = self.llm.invoke(messages)
            # 尝试解析 JSON
            content = response.content if hasattr(response, "content") else str(response)
            return json.loads(content)
        except (json.JSONDecodeError, Exception) as e:
            print(f"[Agent] LLM 分析失败，使用量化分数兜底: {e}")
            return self._fallback_analyze(scored)

    def _fallback_analyze(self, scored: list[dict]) -> dict:
        """LLM 不可用时的兜底分析（纯量化）。"""
        trends = []
        for item in scored[:10]:
            trends.append(TechTrend(
                keyword=item["keyword"],
                composite_score=item["composite_score"],
                direction=item["direction"],
                github_stars=item.get("github_stars", 0),
                so_questions=item.get("so_questions", 0),
                hn_mentions=item.get("hn_mentions", 0),
                source_count=item["source_count"],
                summary=f"综合分数 {item['composite_score']}, 方向 {item['direction']}",
            ))

        rising = [t.keyword for t in trends if t.direction == "rising"]
        declining = [t.keyword for t in trends if t.direction == "declining"]

        return {
            "top_trends": [t.model_dump() for t in trends],
            "rising_keywords": rising,
            "declining_keywords": declining,
            "ai_recommendation": f"基于量化分析，增长最快的方向: {', '.join(rising[:5]) if rising else '暂无显著增长方向'}",
        }