"""API 路由 —— 对外暴露 RESTful 接口和 MCP Tool。"""

import time
from fastapi import APIRouter, HTTPException

from app.services.analysis import analysis_service
from app.models.schemas import (
    QueryRequest,
    QueryResponse,
    MarketReport,
    TrendSummary,
)

router = APIRouter(prefix="/api/v1", tags=["marketsense"])


@router.get("/health")
async def health_check():
    """健康检查端点。"""
    return {
        "status": "ok",
        "service": "MarketSense",
        "version": "0.1.0",
    }


@router.post("/query", response_model=QueryResponse)
async def query_trends(request: QueryRequest):
    """查询技术趋势 —— 核心 API。

    接收用户问题，返回基于实时数据的分析回答。

    Example:
        POST /api/v1/query
        {
            "question": "零基础该学 Python 的哪个方向？",
            "city": "深圳",
            "job_direction": "Python 后端",
            "top_n": 10
        }
    """
    try:
        return await analysis_service.answer_query(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@router.get("/report", response_model=MarketReport)
async def get_report():
    """获取最新市场趋势报告（不含 AI 回答，仅数据）。"""
    try:
        return await analysis_service.generate_report()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"报告生成失败: {str(e)}")


@router.get("/trends", response_model=list[TrendSummary])
async def get_trend_summaries():
    """获取趋势摘要列表（适合 Dashboard 展示）。"""
    try:
        report = await analysis_service.generate_report()
        return [
            TrendSummary(
                keyword=t.keyword,
                score=t.composite_score,
                direction=t.direction,
                sources=_resolve_sources(t.source_count),
            )
            for t in report.top_trends[:20]
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"趋势获取失败: {str(e)}")


@router.post("/refresh")
async def refresh_data():
    """强制刷新数据采集缓存。"""
    start = time.time()
    try:
        await analysis_service.collect_all_data(use_cache=False)
        elapsed = time.time() - start
        return {"status": "refreshed", "elapsed_seconds": round(elapsed, 2)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"数据刷新失败: {str(e)}")


def _resolve_sources(source_count: int) -> list[str]:
    """根据源数量解析数据来源名称列表。"""
    all_sources = ["GitHub", "Stack Overflow", "Hacker News"]
    return all_sources[:source_count]