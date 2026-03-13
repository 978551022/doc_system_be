"""
vLLM 推理加速工具模块
此模块演示如何使用 vLLM 进行高效的大模型推理
"""

from vllm import LLM, SamplingParams
import torch
import asyncio
from typing import List, Dict, Optional, Union
import json


class VLLMModel:
    """
    基于 vLLM 的模型推理封装类
    """

    def __init__(self,
                 model_name: str = "microsoft/Phi-3-mini-4k-instruct",
                 tensor_parallel_size: int = 1,
                 dtype: str = "auto",
                 max_model_len: Optional[int] = None):
        """
        初始化 vLLM 模型

        Args:
            model_name: 模型名称或路径
            tensor_parallel_size: 张量并行大小 (GPU 数量)
            dtype: 数据类型 ("auto", "half", "float")
            max_model_len: 最大模型长度
        """
        self.model_name = model_name
        self.tensor_parallel_size = tensor_parallel_size
        self.dtype = dtype
        self.max_model_len = max_model_len

        # 初始化 LLM 实例
        self.llm = LLM(
            model=self.model_name,
            tensor_parallel_size=self.tensor_parallel_size,
            dtype=self.dtype,
            max_model_len=self.max_model_len,
            gpu_memory_utilization=0.9  # GPU 内存利用率
        )

    def generate(self,
                 prompts: Union[str, List[str]],
                 sampling_params: Optional[SamplingParams] = None) -> List[str]:
        """
        生成文本

        Args:
            prompts: 输入提示 (单个字符串或字符串列表)
            sampling_params: 采样参数

        Returns:
            生成的文本列表
        """
        if sampling_params is None:
            sampling_params = SamplingParams(
                temperature=0.7,
                top_p=0.9,
                max_tokens=512,
                stop=["</s>", "<|endoftext|>"]
            )

        # 如果是单个 prompt，转换为列表
        if isinstance(prompts, str):
            prompts = [prompts]

        # 执行推理
        outputs = self.llm.generate(prompts, sampling_params)

        # 提取生成的文本
        generated_texts = []
        for output in outputs:
            generated_text = output.outputs[0].text
            generated_texts.append(generated_text)

        return generated_texts

    async def agenerate(self,
                        prompts: Union[str, List[str]],
                        sampling_params: Optional[SamplingParams] = None) -> List[str]:
        """
        异步生成文本 (适用于高并发场景)
        """
        return self.generate(prompts, sampling_params)


# 预定义的采样参数配置
SAMPLING_PARAMS = {
    "greedy": SamplingParams(
        temperature=0.0,  # 贪心解码
        max_tokens=256
    ),
    "diverse": SamplingParams(
        temperature=0.8,  # 更多样化
        top_p=0.9,
        max_tokens=512
    ),
    "creative": SamplingParams(
        temperature=1.0,  # 创造性更高
        top_p=0.95,
        top_k=50,
        max_tokens=1024
    )
}


def create_vllm_instance(model_config: Dict) -> VLLMModel:
    """
    根据配置创建 vLLM 实例

    Args:
        model_config: 包含模型配置的字典

    Returns:
        VLLMModel 实例
    """
    # 从现有配置获取模型信息 (与 llm_utils.py 中的配置类似)
    vllm_model = VLLMModel(
        model_name=model_config.get('model_path', model_config.get('model', 'microsoft/Phi-3-mini-4k-instruct')),
        tensor_parallel_size=model_config.get('tensor_parallel_size', 1),
        dtype=model_config.get('dtype', 'auto'),
        max_model_len=model_config.get('max_model_len')
    )
    return vllm_model


# 示例：如何在 FastAPI 接口中使用
async def vllm_inference_endpoint(input_text: str,
                                  model_type: str = "diverse") -> Dict:
    """
    FastAPI 推理端点示例

    Args:
        input_text: 输入文本
        model_type: 采样参数类型 ("greedy", "diverse", "creative")

    Returns:
        包含生成结果的字典
    """
    # 使用预设的采样参数
    sampling_param = SAMPLING_PARAMS.get(model_type, SAMPLING_PARAMS["diverse"])

    # 这里应该使用全局实例而不是每次都创建新实例
    # 在实际应用中，通常会将模型实例存储为全局变量或依赖注入
    try:
        # 假设我们有一个全局的 vLLM 实例
        # global_vllm_model = get_global_vllm_instance()  # 获取全局实例
        # result = global_vllm_model.generate([input_text], sampling_param)[0]

        # 为了演示目的，这里模拟调用过程
        # 在实际部署中，你需要预先初始化模型
        result = f"[模拟输出] 基于输入 '{input_text}' 生成的响应"

        return {
            "status": "success",
            "input": input_text,
            "output": result,
            "model_type": model_type
        }
    except Exception as e:
        return {
            "status": "error",
            "error_message": str(e)
        }


# 性能优化建议
"""
vLLM 优化技巧:

1. 批量推理: 将多个请求合并成一个批次处理
2. 张量并行: 使用多GPU进行推理 (tensor_parallel_size > 1)
3. 内存管理: 合理设置 gpu_memory_utilization
4. 请求调度: 使用异步处理支持高并发
"""

# 使用示例
if __name__ == "__main__":
    # 示例1: 基本使用
    print("=== 基本 vLLM 使用示例 ===")

    # 初始化模型 (注意：首次运行会下载模型，可能需要时间)
    try:
        vllm_model = VLLMModel(
            model_name="microsoft/Phi-3-mini-4k-instruct",
            tensor_parallel_size=1
        )

        # 单个提示生成
        prompt = "请简单介绍一下机器学习是什么？"
        result = vllm_model.generate(prompt)
        print(f"输入: {prompt}")
        print(f"输出: {result[0][:200]}...")  # 只显示前200个字符

        # 批量生成示例
        batch_prompts = [
            "Python的优势有哪些?",
            "什么是人工智能?",
            "深度学习的应用领域"
        ]

        results = vllm_model.generate(batch_prompts, SAMPLING_PARAMS["diverse"])
        print("\n=== 批量生成示例 ===")
        for i, (prompt, result) in enumerate(zip(batch_prompts, results)):
            print(f"{i + 1}. 输入: {prompt}")
            print(f"   输出: {result[:100]}...")

    except Exception as e:
        print(f"示例执行出错: {e}")
        print("这可能是因为没有安装 vLLM 或没有足够的 GPU 内存")
        print("安装命令: pip install vllm")
