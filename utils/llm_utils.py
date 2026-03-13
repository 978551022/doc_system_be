import os
from langchain_openai import ChatOpenAI

# 设置环境变量（建议从 .env 文件或系统环境变量读取）
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = os.getenv("LANGCHAIN_API_KEY", "")
os.environ["DEEPSEEK_API_KEY"] = os.getenv("DEEPSEEK_API_KEY", "")
os.environ["DASHSCOPE_API_KEY"] = os.getenv("DASHSCOPE_API_KEY", "")
os.environ['TAVILY_API_KEY'] = os.getenv("TAVILY_API_KEY", "")
os.environ['ZHIPU_API_KEY'] = os.getenv("ZHIPU_API_KEY", "")
os.environ['HF_HOME'] = './hf_cache'
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

BASE_MODEL_CONFIG = {
    'llama3': {
        'model': 'llama3.2:latest',
        'api_key': 'ollama',
        'base_url': 'http://localhost:11434/v1',
    },
    "deepseek": {
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com/",
        "api_key": os.getenv("DEEPSEEK_API_KEY", "")
    },
    "qwen2": {
        "model": "qwen-plus",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": os.getenv("DASHSCOPE_API_KEY", "")
    },
    "glm": {
        "model": "GLM-4.5-Flash",
        "base_url": "https://open.bigmodel.cn/api/paas/v4/",
        "api_key": os.getenv("ZHIPU_API_KEY", "")
    },
    "qwen3": {
        'model': 'qwen3-vl:4b',
        'api_key': 'ollama',
        'base_url': 'http://localhost:11434/v1',
    },
    "doubao": {
        'model': 'doubao-seed-2-0-mini-260215',
        'api_key': os.getenv("DOUBAO_API_KEY", ""),
        'base_url': 'https://ark.cn-beijing.volces.com/api/v3',
    }
}

# 创建ChatOpenAI实例（默认使用GLM）
chatmodel = ChatOpenAI(
    model=BASE_MODEL_CONFIG['glm']['model'],
    openai_api_key=BASE_MODEL_CONFIG['glm']['api_key'],
    openai_api_base=BASE_MODEL_CONFIG['glm']['base_url'],
    temperature=0.5,
    streaming=True  # 默认启用流式输出
)


def get_chatmodel(model_name: str = 'glm'):
    """
    根据模型名称动态获取ChatOpenAI实例
    
    Args:
        model_name: 模型名称，可选值：'llama3', 'deepseek', 'qwen2', 'glm', 'qwen3'
                   默认使用 'glm'
    
    Returns:
        ChatOpenAI实例
    
    Raises:
        ValueError: 当model_name不在支持的模型列表中时
    """
    # 转换为小写并去除空格
    model_name = model_name.lower().strip()

    # 验证模型名称
    if model_name not in BASE_MODEL_CONFIG:
        raise ValueError(
            f"不支持的模型: {model_name}。"
            f"支持的模型列表: {', '.join(BASE_MODEL_CONFIG.keys())}"
        )

    config = BASE_MODEL_CONFIG[model_name]

    return ChatOpenAI(
        model=config['model'],
        openai_api_key=config['api_key'],
        openai_api_base=config['base_url'],
        temperature=0.5,
        streaming=True,
        extra_body={
            "enable_thinking": True
        }
    )
