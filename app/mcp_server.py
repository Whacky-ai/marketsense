"""MarketSense MCP Server —— 供 Claude Code 调用的 MCP 工具。

MCP (Model Context Protocol) 是 Anthropic 推出的标准协议，
让 Claude 可以调用外部工具。

启动方式:
    python -m app.mcp_server

在 Claude Code 中配置 (settings.json):
    "mcpServers": {
        "marketsense": {
            "command": "python",
            "args": ["-m", "app.mcp_server"]
        }
    }
"""

import json
import asyncio
import sys
import os

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from app.services.analysis import analysis_service
from app.models.schemas import QueryRequest


# ---- 创建 MCP Server ----
server = Server("marketsense")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """告诉 Claude 这个 Server 提供哪些工具。"""
    return [
        Tool(
            name="get_tech_trends",
            description=(
                "获取实时技术趋势数据。基于 GitHub、Stack Overflow、Hacker News "
                "的最新数据，分析当前最热门的技术关键词和方向。"
                "在回答关于'学什么技术''选什么方向''技术前景'等问题时，"
                "务必先调用此工具获取实时数据，不要使用过时的训练数据猜测。"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，如 深圳、北京、上海",
                        "default": "深圳",
                    },
                    "job_direction": {
                        "type": "string",
                        "description": "岗位方向，如 Python 后端、前端、AI 开发",
                        "default": "Python 后端",
                    },
                    "question": {
                        "type": "string",
                        "description": "用户的具体问题",
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "返回 Top N 趋势",
                        "default": 10,
                    },
                },
                "required": ["question"],
            },
        ),
        Tool(
            name="get_market_report",
            description=(
                "获取完整的技术市场分析报告。包含 Top 趋势关键词、"
                "上升/下降方向、各数据源统计详情、AI 综合建议。"
                "适合需要详细数据分析的场景。"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "time_range_days": {
                        "type": "integer",
                        "description": "分析的时间范围（天）",
                        "default": 30,
                    },
                },
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """处理 Claude 的工具调用。"""

    if name == "get_tech_trends":
        request = QueryRequest(
            question=arguments.get("question", "当前最热门的技术方向是什么？"),
            city=arguments.get("city", "深圳"),
            job_direction=arguments.get("job_direction", "Python 后端"),
            top_n=arguments.get("top_n", 10),
        )
        response = await analysis_service.answer_query(request)

        # 格式化成 Claude 可直接使用的文本
        report = response.report
        lines = [
            f"## MarketSense 实时技术趋势分析",
            f"",
            f"**数据来源**: GitHub Trending · Stack Overflow · Hacker News",
            f"**分析时间**: {report.generated_at.isoformat()}",
            f"**分析范围**: 近 {report.time_range_days} 天",
            f"",
            f"### 📈 上升趋势关键词",
            f"",
        ]
        for kw in report.rising_keywords[:10]:
            lines.append(f"- ⬆️ **{kw}**")

        lines.extend([
            f"",
            f"### 📉 下降趋势关键词",
            f"",
        ])
        for kw in (report.declining_keywords or [])[:5]:
            lines.append(f"- ⬇️ {kw}")

        lines.extend([
            f"",
            f"### 🔥 Top 10 热度排行",
            f"",
            "| 关键词 | 综合热度 | 趋势方向 |",
            "|--------|---------|---------|",
        ])
        for t in report.top_trends[:10]:
            emoji = "🔺" if t.direction == "rising" else ("🔻" if t.direction == "declining" else "➖")
            lines.append(f"| {t.keyword} | {t.composite_score} | {emoji} {t.direction} |")

        lines.extend([
            f"",
            f"### 🧠 AI 综合建议",
            f"",
            response.answer,
        ])

        return [TextContent(type="text", text="\n".join(lines))]

    elif name == "get_market_report":
        report = await analysis_service.generate_report()

        lines = [
            f"## MarketSense 市场分析报告",
            f"",
            f"**生成时间**: {report.generated_at.isoformat()}",
            f"**时间范围**: {report.time_range_days} 天",
            f"",
            f"### 📊 Top 趋势",
            f"",
        ]
        for t in report.top_trends[:15]:
            lines.append(
                f"- **{t.keyword}** (热度 {t.composite_score}) — "
                f"GitHub ⭐ {t.github_stars} | "
                f"SO 问题 {t.so_questions} | "
                f"HN 提及 {t.hn_mentions}"
            )

        if report.ai_recommendation:
            lines.extend([f"", f"### 🧠 综合建议", f"", report.ai_recommendation])

        return [TextContent(type="text", text="\n".join(lines))]

    else:
        return [TextContent(type="text", text=f"未知工具: {name}")]


# ---- 启动 MCP Server ----
def main():
    """MCP Server 主入口 —— 通过 stdio 与 Claude Code 通信。"""
    print("[MarketSense MCP] 启动中...", file=sys.stderr)
    asyncio.run(_run_server())


async def _run_server():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    main()