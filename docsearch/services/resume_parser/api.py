"""
简历解析API
使用训练好的模型解析简历内容
"""

import logging
import torch
import json
from typing import Dict, Any, Optional
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

from .file_parsers.parser_factory import ParserFactory
from .training.model import ResumeParserModel, MODEL_CONFIG

logger = logging.getLogger("app")

router = APIRouter(prefix="/resume", tags=["简历解析"])


# 全局模型实例
_model_instance: Optional[ResumeParserModel] = None


class ResumeParseRequest(BaseModel):
    """简历解析请求"""
    file_path: Optional[str] = None
    text: Optional[str] = None
    use_cached_model: bool = True


class ResumeParseResponse(BaseModel):
    """简历解析响应"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    message: str = ""


def get_model(model_path: Optional[str] = None) -> ResumeParserModel:
    """
    获取模型实例

    Args:
        model_path: 模型权重路径，如果为None则自动查找最佳训练模型

    Returns:
        ResumeParserModel实例
    """
    global _model_instance

    # 使用CPU避免MPS显存不足问题
    device = "cpu"

    if _model_instance is None:
        logger.info(f"初始化简历解析模型，设备: {device}")

        # 如果没有指定模型路径，则自动查找最佳训练模型
        if not model_path:
            checkpoint_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
            best_model_path = None

            # 查找所有checkpoint目录，按时间倒序
            all_checkpoints = sorted([d for d in checkpoint_dir.iterdir() if d.is_dir()], reverse=True)

            for checkpoint in all_checkpoints:
                # 查找best_model.pt
                model_file = checkpoint / "best_model.pt"
                if model_file.exists():
                    best_model_path = str(model_file)
                    logger.info(f"找到最佳训练模型: {best_model_path}")
                    break

            # 如果找到训练好的模型，则使用它
            if best_model_path:
                model_path = best_model_path

        # 加载基础模型
        _model_instance = ResumeParserModel(
            model_name=MODEL_CONFIG["base_model"],
            device=device,
            dtype=torch.float32
        )

        # 如果找到了训练好的权重，则加载
        if model_path and Path(model_path).exists():
            logger.info(f"加载训练权重: {model_path}")
            state_dict = torch.load(model_path, map_location=device)
            _model_instance.load_state_dict(state_dict, strict=False)
            logger.info("权重加载完成")
        else:
            logger.info("未找到训练好的模型，使用基础模型")

        _model_instance.eval()
        logger.info(f"模型参数量: {sum(p.numel() for p in _model_instance.parameters()) / 1e6:.2f}M")

    return _model_instance


@router.post("/parse", response_model=ResumeParseResponse)
async def parse_resume(request: ResumeParseRequest):
    """
    解析简历内容（通过JSON body）

    Args:
        request: 简历解析请求

    Returns:
        ResumeParseResponse: 解析结果
    """
    try:
        logger.info(f"收到请求 - text长度: {len(request.text) if request.text else 0}, file_path: {request.file_path}")

        # 1. 获取简历文本
        resume_text = None

        # 优先级1: 文件路径
        if request.file_path:
            parser = ParserFactory.get_parser(request.file_path)
            if not parser:
                raise HTTPException(status_code=400, detail=f"不支持的文件格式: {request.file_path}")

            parse_result = await parser.parse(request.file_path)
            resume_text = parse_result.get("text", "")

            logger.info(f"从文件路径解析简历，长度: {len(resume_text)}")

        # 优先级2: 直接提供文本
        elif request.text:
            resume_text = request.text
            logger.info(f"使用提供的文本解析简历，长度: {len(resume_text)}")

        else:
            raise HTTPException(status_code=400, detail="必须提供file_path或text中的一种")

        if not resume_text or len(resume_text.strip()) < 50:
            raise HTTPException(status_code=400, detail="简历内容太短，无法解析")

        # 2. 使用模型解析
        logger.info("开始使用模型解析简历...")
        model = get_model()

        with torch.no_grad():
            result = model.parse_resume(resume_text)

        # 3. 返回结果
        logger.info("简历解析完成")
        return ResumeParseResponse(
            success=True,
            data=result,
            message="简历解析成功"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"简历解析失败: {str(e)}", exc_info=True)
        return ResumeParseResponse(
            success=False,
            message=f"解析失败: {str(e)}"
        )


@router.post("/parse/file", response_model=ResumeParseResponse)
async def parse_resume_file(
    file: Optional[UploadFile] = File(None),
    model_path: Optional[str] = None
):
    """
    解析简历文件（通过上传）

    Args:
        file: 上传的简历文件
        model_path: 可选，指定使用哪个训练好的模型

    Returns:
        ResumeParseResponse: 解析结果
    """
    try:
        if not file:
            raise HTTPException(status_code=400, detail="必须上传简历文件")

        logger.info(f"收到文件上传请求 - 文件名: {file.filename}")

        # 保存临时文件
        temp_dir = Path("/tmp/resume_parser")
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_file = temp_dir / file.filename

        with open(temp_file, "wb") as f:
            content = await file.read()
            f.write(content)

        # 使用解析器提取文本
        parser = ParserFactory.get_parser(str(temp_file))
        if not parser:
            raise HTTPException(status_code=400, detail=f"不支持的文件格式: {file.filename}")

        parse_result = await parser.parse(str(temp_file))
        resume_text = parse_result.get("text", "")

        # 删除临时文件
        temp_file.unlink()

        logger.info(f"从上传文件解析简历，长度: {len(resume_text)}")

        if not resume_text or len(resume_text.strip()) < 50:
            raise HTTPException(status_code=400, detail="简历内容太短，无法解析")

        # 使用模型解析
        logger.info("开始使用模型解析简历...")
        model = get_model(model_path)

        with torch.no_grad():
            result = model.parse_resume(resume_text)

        logger.info("简历解析完成")
        return ResumeParseResponse(
            success=True,
            data=result,
            message="简历解析成功"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"简历解析失败: {str(e)}", exc_info=True)
        return ResumeParseResponse(
            success=False,
            message=f"解析失败: {str(e)}"
        )


@router.post("/parse2", response_model=ResumeParseResponse)
async def parse_resume(
    file: Optional[UploadFile] = File(None),
    file_path: Optional[str] = None,
    text: Optional[str] = None,
    model_path: Optional[str] = None
):
    """
    解析简历内容

    三种输入方式（按优先级）：
    1. file: 上传的简历文件
    2. file_path: 简历文件路径
    3. text: 简历文本内容

    Args:
        file: 上传的简历文件
        file_path: 简历文件路径
        text: 简历文本内容
        model_path: 可选，指定使用哪个训练好的模型

    Returns:
        ResumeParseResponse: 解析结果
    """
    try:
        logger.info(f"收到请求参数 - file: {file is not None}, file_path: {file_path}, text: {text is not None}, model_path: {model_path}")
        # 1. 获取简历文本
        resume_text = None

        # 优先级1: 上传的文件
        if file:
            # 保存临时文件
            temp_dir = Path("/tmp/resume_parser")
            temp_dir.mkdir(parents=True, exist_ok=True)
            temp_file = temp_dir / file.filename

            with open(temp_file, "wb") as f:
                content = await file.read()
                f.write(content)

            # 使用解析器提取文本
            parser = ParserFactory.get_parser(str(temp_file))
            if not parser:
                raise HTTPException(status_code=400, detail=f"不支持的文件格式: {file.filename}")

            parse_result = await parser.parse(str(temp_file))
            resume_text = parse_result.get("text", "")

            # 删除临时文件
            temp_file.unlink()

            logger.info(f"从上传文件解析简历，长度: {len(resume_text)}")

        # 优先级2: 文件路径
        elif file_path:
            parser = ParserFactory.get_parser(file_path)
            if not parser:
                raise HTTPException(status_code=400, detail=f"不支持的文件格式: {file_path}")

            parse_result = await parser.parse(file_path)
            resume_text = parse_result.get("text", "")

            logger.info(f"从文件路径解析简历，长度: {len(resume_text)}")

        # 优先级3: 直接提供文本
        elif text:
            resume_text = text
            logger.info(f"使用提供的文本解析简历，长度: {len(resume_text)}")

        else:
            raise HTTPException(status_code=400, detail="必须提供file、file_path或text中的一种")

        if not resume_text or len(resume_text.strip()) < 50:
            raise HTTPException(status_code=400, detail="简历内容太短，无法解析")

        # 2. 使用模型解析
        logger.info("开始使用模型解析简历...")
        model = get_model(model_path)

        with torch.no_grad():
            result = model.parse_resume(resume_text)

        # 3. 返回结果
        logger.info("简历解析完成")
        return ResumeParseResponse(
            success=True,
            data=result,
            message="简历解析成功"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"简历解析失败: {str(e)}", exc_info=True)
        return ResumeParseResponse(
            success=False,
            message=f"解析失败: {str(e)}"
        )


@router.post("/parse/batch", response_model=ResumeParseResponse)
async def parse_resume_batch(
    files: list[UploadFile] = File(...),
    model_path: Optional[str] = None
):
    """
    批量解析简历

    Args:
        files: 上传的简历文件列表
        model_path: 可选，指定使用哪个训练好的模型

    Returns:
        ResumeParseResponse: 批量解析结果
    """
    try:
        if not files:
            raise HTTPException(status_code=400, detail="至少需要上传一个文件")

        results = []
        model = get_model(model_path)

        for idx, file in enumerate(files):
            try:
                # 保存临时文件
                temp_dir = Path("/tmp/resume_parser")
                temp_dir.mkdir(parents=True, exist_ok=True)
                temp_file = temp_dir / f"{idx}_{file.filename}"

                with open(temp_file, "wb") as f:
                    content = await file.read()
                    f.write(content)

                # 使用解析器提取文本
                parser = ParserFactory.get_parser(str(temp_file))
                if not parser:
                    results.append({
                        "filename": file.filename,
                        "success": False,
                        "error": f"不支持的文件格式"
                    })
                    temp_file.unlink()
                    continue

                parse_result = await parser.parse(str(temp_file))
                resume_text = parse_result.get("text", "")
                temp_file.unlink()

                if not resume_text or len(resume_text.strip()) < 50:
                    results.append({
                        "filename": file.filename,
                        "success": False,
                        "error": "简历内容太短"
                    })
                    continue

                # 使用模型解析
                with torch.no_grad():
                    parsed_data = model.parse_resume(resume_text)

                results.append({
                    "filename": file.filename,
                    "success": True,
                    "data": parsed_data
                })

                logger.info(f"[{idx+1}/{len(files)}] {file.filename} 解析成功")

            except Exception as e:
                logger.error(f"{file.filename} 解析失败: {str(e)}")
                results.append({
                    "filename": file.filename,
                    "success": False,
                    "error": str(e)
                })

        # 统计
        success_count = sum(1 for r in results if r["success"])

        return ResumeParseResponse(
            success=True,
            data={
                "total": len(files),
                "success": success_count,
                "failed": len(files) - success_count,
                "results": results
            },
            message=f"批量解析完成，成功: {success_count}/{len(files)}"
        )

    except Exception as e:
        logger.error(f"批量简历解析失败: {str(e)}", exc_info=True)
        return ResumeParseResponse(
            success=False,
            message=f"批量解析失败: {str(e)}"
        )


@router.get("/model/status")
async def get_model_status():
    """获取模型状态"""
    try:
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        is_loaded = _model_instance is not None

        # 查找可用的训练模型
        checkpoint_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
        available_models = []

        if checkpoint_dir.exists():
            # 查找所有best_model.pt（在子目录中）
            for checkpoint in sorted([d for d in checkpoint_dir.iterdir() if d.is_dir()], reverse=True):
                best_model = checkpoint / "best_model.pt"
                if best_model.exists():
                    available_models.append(str(best_model))

        return {
            "device": device,
            "is_loaded": is_loaded,
            "available_models": available_models,
            "base_model": MODEL_CONFIG["base_model"]
        }

    except Exception as e:
        logger.error(f"获取模型状态失败: {str(e)}")
        return {
            "error": str(e)
        }


@router.post("/model/reload")
async def reload_model(model_path: Optional[str] = None):
    """
    重新加载模型

    Args:
        model_path: 指定要加载的模型路径

    Returns:
        重新加载结果
    """
    try:
        global _model_instance

        # 清空当前模型
        _model_instance = None

        # 加载新模型
        model = get_model(model_path)

        return {
            "success": True,
            "message": f"模型重新加载成功，设备: {model.device}",
            "model_path": model_path or "基础模型"
        }

    except Exception as e:
        logger.error(f"重新加载模型失败: {str(e)}", exc_info=True)
        return {
            "success": False,
            "message": f"重新加载失败: {str(e)}"
        }
