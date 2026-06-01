"""MarketSense 应用入口。

启动方式:
    python -m app.main
    uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理。"""
    # 启动时
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")
    print(f"   环境: {settings.ENV}")
    print(f"   数据目录: {settings.DATA_DIR}")
    settings.data_dir_ready
    yield
    # 关闭时
    print(f"👋 {settings.APP_NAME} 已关闭。")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="给 AI 装上实时技术趋势雷达 —— MCP Server + RESTful API",
    lifespan=lifespan,
)

# CORS 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router)


# ============================================================
# MCP Server 入口（供 Claude Code 调用）
# ============================================================

# MCP Server 会在另一个进程中独立运行。
# 此文件仅定义 FastAPI 服务。
# MCP Server 入口: python -m app.mcp_server


@app.get("/")
async def root():
    """根路径 —— 服务信息。"""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "api_prefix": "/api/v1",
    }


# ---- 直接运行 ----
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)