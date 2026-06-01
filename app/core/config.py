"""应用配置 —— 从环境变量读取，提供类型安全的配置对象。"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()


def _get_env(key: str, default: str = "") -> str:
    """获取环境变量，去首尾空白。"""
    return os.getenv(key, default).strip()


class Settings:
    """全局配置单例。"""

    # --- 应用 ---
    APP_NAME: str = "MarketSense"
    APP_VERSION: str = "0.1.0"
    ENV: str = _get_env("ENV", "development")
    LOG_LEVEL: str = _get_env("LOG_LEVEL", "INFO")

    # --- 路径 ---
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DATA_DIR: Path = Path(_get_env("DATA_DIR", str(BASE_DIR / "data")))

    # --- LLM ---
    OPENAI_API_KEY: str = _get_env("OPENAI_API_KEY")
    OPENAI_BASE_URL: str = _get_env("OPENAI_BASE_URL", "")

    # --- GitHub ---
    GITHUB_TOKEN: str = _get_env("GITHUB_TOKEN")

    # --- Stack Exchange ---
    STACKEXCHANGE_KEY: str = _get_env("STACKEXCHANGE_KEY")

    # --- 数据采集 ---
    COLLECT_INTERVAL_MINUTES: int = int(_get_env("COLLECT_INTERVAL_MINUTES", "60"))

    @property
    def llm_kwargs(self) -> dict:
        """返回 LangChain ChatOpenAI 所需的参数。"""
        kwargs = {
            "model": "deepseek-chat",
            "api_key": self.OPENAI_API_KEY,
            "temperature": 0.3,
        }
        if self.OPENAI_BASE_URL:
            kwargs["base_url"] = self.OPENAI_BASE_URL
        return kwargs

    @property
    def data_dir_ready(self) -> Path:
        """确保数据目录存在，返回路径。"""
        self.DATA_DIR.mkdir(parents=True, exist_ok=True)
        return self.DATA_DIR


# 全局单例
settings = Settings()
