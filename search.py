import json
import requests
from qwen_agent.agents import Assistant
from qwen_agent.tools.base import BaseTool,register_tool
from duckduckgo_search import DDGS

from utils.config_loader import get_tavily_config, get_asr_config

# ==========================================
# 1. 定义基于 Tavily API 的稳定搜索工具
# ==========================================
@register_tool('tavily_search')
class TavilySearch(BaseTool):
    description = '用于联网搜索最新信息。当你需要获取实时新闻、事件或知识时，必须调用此工具。'
    parameters = [{
        'name': 'query',
        'type': 'string',
        'description': '精准的搜索关键词',
        'required': True
    }]

    def call(self, params: str, **kwargs) -> str:
        # 解析大模型传过来的关键词
        query = json.loads(params).get('query', '')
        print(f"\n[系统日志] 大模型正在通过 Tavily 搜索: '{query}' ...")

        tavily_cfg = get_tavily_config()

        try:
            # 发送真实的、稳定的网络请求
            response = requests.post(
                tavily_cfg['base_url'],
                json={
                    "query": query,
                    "api_key": tavily_cfg['api_key'],
                    "search_depth": "basic", # 基础搜索速度最快
                    "max_results": 10         # 只取前10条核心结果
                },
                timeout=10 # 设置超时时间
            )

            if response.status_code == 200:
                results = response.json().get('results', [])
                formatted_results = ""
                # 把 API 返回的干净数据拼接起来给大模型看
                for i, res in enumerate(results):
                    formatted_results += f"结果 {i+1}:\n标题: {res.get('title')}\n摘要: {res.get('content')}\n\n"

                return formatted_results if formatted_results else "未搜索到相关内容。"
            else:
                return f"搜索 API 报错: {response.text}"

        except Exception as e:
            return f"网络请求发生异常: {str(e)}"

# Define LLM
# Using Alibaba Cloud Model Studio
dashscope_cfg = get_asr_config()
llm_cfg = {
    # Use the OpenAI-compatible model service provided by DashScope:
    'model': dashscope_cfg['model'],
    'model_type': 'qwenvl_oai',
    'model_server': dashscope_cfg['base_url'],
    'api_key': dashscope_cfg['api_key'],

    'generate_cfg': {
        'use_raw_api': True,
        # When using Dash Scope OAI API, pass the parameter of whether to enable thinking mode in this way
        'extra_body': {
            'enable_thinking': True
        },
    },
}

# Define Tools
tools = ['tavily_search']

# Define Agent
bot = Assistant(llm=llm_cfg, function_list=tools)

# Streaming generation
messages = [{'role': 'user', 'content': '今天有哪些新闻，我需要知道最新的实时信息.'}]
# 回答渲染
for responses in bot.run(messages=messages):
    pass
print(responses)

