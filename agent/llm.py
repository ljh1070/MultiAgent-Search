"""DeepSeek 大模型初始化。

本项目通过 OpenAI 兼容协议接入 DeepSeek：
- Base URL: https://api.deepseek.com
- 最新模型：deepseek-flash（V4.1 Flash，便宜、支持工具调用）
             deepseek-v4-pro（V4 Pro，效果更好、价格更高）

只需要修改项目根目录的 .env 即可，不用改代码。
"""

import os

from dotenv import find_dotenv, load_dotenv
from langchain.chat_models import init_chat_model

# find_dotenv() 会从当前文件向上查找 .env，确保在任意目录启动都能读到配置
load_dotenv(find_dotenv(), override=False)

# ---------- 读取 DeepSeek 配置 ----------
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")

# deepseek-flash 是 DeepSeek 当前最新的高性价比模型；
# 如果想用更强的 deepseek-v4-pro，把 .env 里的 LLM_MODEL 改掉即可。
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-flash")

# DeepSeek V4 默认开启“思考模式”。思考模式 + 工具调用时，
# 历史消息里的 reasoning_content 必须原样回传，LangChain 目前对这一点支持不完整，
# 所以默认关闭思考模式，保证多智能体工具调用稳定。
LLM_THINKING = os.getenv("LLM_THINKING", "disabled").strip().lower()
if LLM_THINKING not in {"enabled", "disabled"}:
    LLM_THINKING = "disabled"

if not DEEPSEEK_API_KEY:
    raise RuntimeError(
        "没有找到 DeepSeek API Key。\n"
        "请打开项目根目录的 .env 文件，填写：\n"
        "DEEPSEEK_API_KEY=sk-你的密钥\n"
        "密钥申请地址：https://platform.deepseek.com/api_keys"
    )

model = init_chat_model(
    model=LLM_MODEL,
    model_provider="openai",
    base_url=DEEPSEEK_BASE_URL,
    api_key=DEEPSEEK_API_KEY,
    temperature=0.3,
    timeout=120,
    max_retries=3,
    # DeepSeek 的思考模式开关，通过 OpenAI SDK 的 extra_body 传入
    extra_body={"thinking": {"type": LLM_THINKING}},
)
