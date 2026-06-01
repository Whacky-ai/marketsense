# MarketSense

给 AI 装上实时技术趋势雷达 —— 一个 Claude Code Skill（MCP Server）。

## 是什么

MarketSense 是一个 MCP Server，安装后 Claude Code 在回答技术/职业建议时会自动拉取实时数据，而不是用过时的训练数据猜测。

## 安装

### 1. 克隆项目

```bash
git clone https://github.com/你的用户名/marketsense.git
cd marketsense
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置 API Key

```bash
cp .env.example .env
```

编辑 `.env`，填入你的 LLM API Key（推荐用 DeepSeek）：

```env
OPENAI_API_KEY=sk-你的key
OPENAI_BASE_URL=https://api.deepseek.com/v1
```

GitHub Token 可选（不填也能用，只是 API 频率低一些）。

### 4. 注册到 Claude Code

打开 Claude Code 的 `settings.json`，添加：

```json
{
  "mcpServers": {
    "marketsense": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "D:\\你的路径\\marketsense"
    }
  }
}
```

### 5. 使用

重启 Claude Code，然后直接问：

> "零基础该学 Python 的哪个方向？"
> "深圳现在 AI 开发学什么技术最吃香？"

Claude 会自动调 MarketSense 拉数据，基于实时数据回答。

## 数据来源

| 数据源 | 内容 |
|--------|------|
| GitHub Search API | 技术关键词仓库的 Star 趋势 |
| Stack Exchange API | 技术标签的提问量周环比 |
| Hacker News API | 技术相关热帖和讨论量 |

全部是公开 API，合法合规。

## 技术栈

- Python 3.12
- FastAPI（未来 Dashboard 用）
- MCP (Model Context Protocol)
- httpx（HTTP 客户端）
- Pydantic（数据模型）

## 许可证

MIT
