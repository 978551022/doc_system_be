# app/routers/vllm_inference.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from utils.vllm_utils import VLLMModel, SAMPLING_PARAMS, create_vllm_instance

router = APIRouter()

# 全局模型实例 (实际部署中应使用依赖注入)
global_vllm_model = None


class InferenceRequest(BaseModel):
    text: str
    model_type: Optional[str] = "diverse"


class InferenceResponse(BaseModel):
    status: str
    input_text: str
    output_text: str
    model_type: str


@router.post("/vllm/inference", response_model=InferenceResponse)
async def vllm_inference(request: InferenceRequest):
    """
    vLLM 推理接口
    """
    global global_vllm_model

    # 如果模型未初始化，则初始化
    if global_vllm_model is None:
        try:
            global_vllm_model = VLLMModel(
                model_name="microsoft/Phi-3-mini-4k-instruct",  # 替换为你想要的模型
                tensor_parallel_size=1
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"模型初始化失败: {str(e)}")

    try:
        # 获取采样参数
        sampling_param = SAMPLING_PARAMS.get(request.model_type, SAMPLING_PARAMS["diverse"])

        # 生成文本
        result = global_vllm_model.generate([request.text], sampling_param)[0]

        return InferenceResponse(
            status="success",
            input_text=request.text,
            output_text=result,
            model_type=request.model_type
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.on_event("startup")
async def startup_event():
    """
    应用启动时初始化模型
    """
    global global_vllm_model
    print("正在初始化 vLLM 模型...")
    # 这里可以根据配置文件初始化模型
