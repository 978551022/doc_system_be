"""
简历解析API路由
提供简历上传、解析和训练接口
"""

import json
import logging
import os
import uuid
import asyncio
import subprocess
from typing import Optional, List, Dict, Any
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Form
from pydantic import BaseModel, Field

from ..services.resume_parser.service import resume_parser_service
from ..services.resume_parser.training import MODEL_SAVE_DIR

logger = logging.getLogger("app")

router = APIRouter(tags=["简历解析"])

# ========== 请求/响应模型 ==========

class ResumeParseTextRequest(BaseModel):
    """文本简历解析请求"""
    text: str = Field(..., description="简历文本内容", min_length=50)


class ResumeParseResponse(BaseModel):
    """简历解析响应"""
    success: bool
    parsed_data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    message: Optional[str] = None
    file_metadata: Optional[Dict[str, Any]] = None


class TrainingStartRequest(BaseModel):
    """开始训练请求"""
    num_samples: int = Field(50, description="训练样本数量", ge=10, le=500)
    epochs: int = Field(3, description="训练轮数", ge=1, le=10)
    batch_size: int = Field(2, description="批次大小", ge=1, le=4)


class TrainingStatusResponse(BaseModel):
    """训练状态响应"""
    status: str  # idle, training, completed, error
    current_epoch: Optional[int] = None
    total_epochs: Optional[int] = None
    loss: Optional[float] = None
    model_path: Optional[str] = None
    message: Optional[str] = None


# ========== 全局训练状态 ==========

training_state = {
    "status": "idle",
    "process": None,
    "current_epoch": 0,
    "total_epochs": 0,
    "loss": None,
    "model_path": None,
    "start_time": None,
    "error": None
}


# ========== 解析接口 ==========

@router.post("/resume/parse/text", response_model=ResumeParseResponse)
async def parse_resume_text(request: ResumeParseTextRequest):
    """
    解析文本格式的简历

    Args:
        request: 解析请求

    Returns:
        解析结果
    """
    try:
        logger.info(f"收到简历解析请求，文本长度: {len(request.text)}")
        result = await resume_parser_service.parse_text(request.text)
        return ResumeParseResponse(**result)
    except Exception as e:
        logger.error(f"简历解析失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"简历解析失败: {str(e)}")


@router.post("/resume/parse/file", response_model=ResumeParseResponse)
async def parse_resume_file(
    file: UploadFile = File(..., description="简历文件"),
    extract_metadata: bool = Form(True, description="是否提取文件元数据")
):
    """
    解析文件格式的简历

    支持的文件格式：
    - 文档类: PDF, DOCX, DOC, TXT, MD
    - 图片类: JPG, PNG, BMP, TIFF (需要OCR)

    Args:
        file: 上传的简历文件
        extract_metadata: 是否提取文件元数据

    Returns:
        解析结果
    """
    # 检查文件大小
    MAX_FILE_SIZE = 30 * 1024 * 1024  # 30MB
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过限制(10MB)")

    # 生成临时文件路径
    file_ext = os.path.splitext(file.filename)[1]
    temp_filename = f"temp_resume_{uuid.uuid4().hex}{file_ext}"
    temp_dir = "./uploads/resume_temp"
    os.makedirs(temp_dir, exist_ok=True)
    temp_path = os.path.join(temp_dir, temp_filename)

    try:
        # 保存临时文件
        with open(temp_path, "wb") as f:
            f.write(content)

        logger.info(f"收到简历文件: {file.filename}, 大小: {len(content)} bytes")

        # 解析文件
        result = await resume_parser_service.parse_file(temp_path, extract_metadata)
        return ResumeParseResponse(**result)

    except Exception as e:
        logger.error(f"简历文件解析失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"简历解析失败: {str(e)}")

    finally:
        # 清理临时文件
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except:
                pass


# ========== 训练接口 ==========

@router.post("/resume/training/start", response_model=TrainingStatusResponse)
async def start_training(request: TrainingStartRequest, background_tasks: BackgroundTasks):
    """
    开始训练模型

    Args:
        request: 训练配置
        background_tasks: 后台任务

    Returns:
        训练状态
    """
    if training_state["status"] == "training":
        return TrainingStatusResponse(
            status="training",
            message="训练正在进行中"
        )

    # 定义训练任务
    async def training_task():
        training_state["status"] = "training"
        training_state["total_epochs"] = request.epochs
        training_state["current_epoch"] = 0
        training_state["start_time"] = datetime.now().isoformat()
        training_state["error"] = None

        try:
            # 创建训练脚本
            trainer_path = Path(__file__).parent.parent / "training" / "trainer.py"
            logs_dir = MODEL_SAVE_DIR / "logs"
            logs_dir.mkdir(parents=True, exist_ok=True)

            # 修改训练参数
            script_content = f'''
import sys
sys.path.insert(0, "{str(Path(__file__).parent.parent.parent.parent)}")

from docsearch.services.resume_parser.training.custom_data import CustomDataset
from docsearch.services.resume_parser.training.model import create_model
from docsearch.services.resume_parser.training.trainer import (
    DEVICE, evaluate_model, validate_format, collate_fn, ResumeDataset
)
import torch
from torch.utils.data import DataLoader
from torch.nn.utils import clip_grad_norm_
import torch.optim as optim
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)

# 生成训练数据
train_dataset = CustomDataset(mode="train", num_samples={request.num_samples})
val_dataset = CustomDataset(mode="validation", num_samples=20)

# 创建模型
model = create_model(device=str(DEVICE))

# 创建数据加载器
train_loader = DataLoader(
    ResumeDataset(train_dataset, model),
    batch_size={request.batch_size},
    shuffle=True,
    collate_fn=collate_fn,
    drop_last=True
)

val_loader = DataLoader(
    ResumeDataset(val_dataset, model),
    batch_size={request.batch_size},
    shuffle=False,
    collate_fn=collate_fn
)

# 优化器
optimizer = optim.AdamW(model.parameters(), lr=1e-5, weight_decay=0.01)
ACCUMULATION_STEPS = 4

# 训练
model.train()
best_val_loss = float('inf')

for epoch in range({request.epochs}):
    total_loss = 0
    grad_norm = 0.0

    for i, batch in enumerate(train_loader):
        input_ids = batch["input_ids"].to(DEVICE)
        attention_mask = batch["attention_mask"].to(DEVICE)
        labels = batch["labels"].to(DEVICE)

        outputs = model(input_ids, attention_mask, labels)
        loss = outputs.loss / ACCUMULATION_STEPS
        loss.backward()

        if (i + 1) % ACCUMULATION_STEPS == 0:
            grad_norm = clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            optimizer.zero_grad()

        total_loss += loss.item()

    # 验证
    val_metrics = evaluate_model(model, val_loader, DEVICE)

    # 更新状态
    training_state["current_epoch"] = epoch + 1
    training_state["loss"] = val_metrics["loss"]

    # 保存最佳模型
    if val_metrics["loss"] < best_val_loss:
        best_val_loss = val_metrics["loss"]
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        model_path = MODEL_SAVE_DIR / f"best_model_{{timestamp}}.pt"
        torch.save(model.state_dict(), model_path)
        training_state["model_path"] = str(model_path)

# 训练完成
training_state["status"] = "completed"
'''

            # 保存临时训练脚本
            temp_script = MODEL_SAVE_DIR / f"temp_train_{uuid.uuid4().hex}.py"
            with open(temp_script, "w") as f:
                f.write(script_content)

            # 运行训练
            process = await asyncio.create_subprocess_exec(
                str(Path.home() / "some_code/BE/Demo/FastApi/fastapi_env/bin/python"),
                str(temp_script),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            training_state["process"] = process

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                logger.info("训练完成")
                training_state["message"] = "训练完成"
            else:
                logger.error(f"训练失败: {stderr.decode()}")
                training_state["status"] = "error"
                training_state["error"] = stderr.decode()
                training_state["message"] = "训练失败"

        except Exception as e:
            logger.error(f"训练异常: {str(e)}")
            training_state["status"] = "error"
            training_state["error"] = str(e)
            training_state["message"] = f"训练异常: {str(e)}"

        finally:
            # 清理临时文件
            if temp_script.exists():
                temp_script.unlink()

    # 在后台运行训练
    background_tasks.add_task(training_task)

    return TrainingStatusResponse(
        status="training",
        total_epochs=request.epochs,
        current_epoch=0,
        message="训练已开始"
    )


@router.get("/resume/training/status", response_model=TrainingStatusResponse)
async def get_training_status():
    """
    获取训练状态

    Returns:
        训练状态
    """
    return TrainingStatusResponse(**training_state)


@router.post("/resume/training/stop")
async def stop_training():
    """
    停止训练

    Returns:
        操作结果
    """
    if training_state["status"] == "training" and training_state["process"]:
        try:
            training_state["process"].kill()
            training_state["status"] = "idle"
            return {"success": True, "message": "训练已停止"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    return {"success": True, "message": "没有正在运行的训练"}


@router.get("/resume/models")
async def list_models():
    """
    列出已保存的模型

    Returns:
        模型列表
    """
    model_files = []
    for f in MODEL_SAVE_DIR.glob("*.pt"):
        stat = f.stat()
        model_files.append({
            "name": f.name,
            "path": str(f),
            "size": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
        })

    # 按修改时间排序
    model_files.sort(key=lambda x: x["modified"], reverse=True)

    return {
        "models": model_files,
        "latest_model": resume_parser_service.get_latest_model()
    }


@router.post("/resume/model/load")
async def load_model(model_path: str = Form(..., description="模型文件路径")):
    """
    加载指定的模型

    Args:
        model_path: 模型文件路径

    Returns:
        加载结果
    """
    success = resume_parser_service.load_trained_model(model_path)
    if success:
        return {"success": True, "message": "模型加载成功"}
    else:
        raise HTTPException(status_code=500, detail="模型加载失败")


@router.get("/resume/health")
async def health_check():
    """健康检查"""
    return {
        "service": "resume_parser",
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "training_status": training_state["status"],
        "model_loaded": resume_parser_service._model is not None
    }
