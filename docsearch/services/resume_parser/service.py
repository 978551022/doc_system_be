"""
简历解析服务
整合文件解析和模型推理
使用原生PyTorch训练的Qwen2.5模型
"""

import json
import logging
import torch
from typing import Dict, Any, Optional
from pathlib import Path

from .file_parsers import ParserFactory
from .training.model import ResumeParserModel, create_model, MODEL_CONFIG

logger = logging.getLogger("app")


class ResumeParserService:
    """简历解析服务"""

    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._model is None:
            self._model = None
            # 设备检测
            if torch.backends.mps.is_available():
                self.device = "mps"
                self.dtype = torch.float16
                logger.info("使用 MPS 设备（Apple Silicon）")
            elif torch.cuda.is_available():
                self.device = "cuda"
                self.dtype = torch.float16
                logger.info("使用 CUDA 设备")
            else:
                self.device = "cpu"
                self.dtype = torch.float32
                logger.info("使用 CPU 设备")

            # 模型配置
            self.model_config = {
                "model_name": MODEL_CONFIG["base_model"],
                "device": self.device,
                "dtype": self.dtype
            }

            # 模型保存路径
            self.model_save_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
            self.model_save_dir.mkdir(parents=True, exist_ok=True)

    def get_model(self) -> ResumeParserModel:
        """获取模型实例（延迟加载）"""
        if self._model is None:
            logger.info(f"初始化简历解析模型: {self.model_config['model_name']}")
            self._model = create_model(device=self.device)
        return self._model

    def load_trained_model(self, model_path: str) -> bool:
        """
        加载训练好的模型

        Args:
            model_path: 模型权重路径

        Returns:
            是否加载成功
        """
        try:
            model = self.get_model()
            state_dict = torch.load(model_path, map_location=self.device)
            model.load_state_dict(state_dict)
            logger.info(f"模型加载成功: {model_path}")
            return True
        except Exception as e:
            logger.error(f"模型加载失败: {str(e)}")
            return False

    def get_latest_model(self) -> Optional[str]:
        """获取最新的模型路径"""
        model_files = list(self.model_save_dir.glob("best_model_*.pt"))
        if model_files:
            return str(max(model_files, key=lambda p: p.stat().st_mtime))
        return None

    async def parse_file(
        self,
        file_path: str,
        extract_metadata: bool = True
    ) -> Dict[str, Any]:
        """
        解析简历文件

        Args:
            file_path: 文件路径
            extract_metadata: 是否提取文件元数据

        Returns:
            解析结果
        """
        try:
            # 1. 解析文件获取文本
            logger.info(f"开始解析文件: {file_path}")
            file_result = await ParserFactory.parse(file_path)

            if "error" in file_result:
                return {
                    "success": False,
                    "error": file_result["error"],
                    "message": "文件解析失败"
                }

            resume_text = file_result.get("text", "")

            if not resume_text or len(resume_text.strip()) < 50:
                return {
                    "success": False,
                    "error": "提取的文本内容太少，无法解析",
                    "message": "文件内容提取失败"
                }

            # 2. 使用模型解析简历
            model = self.get_model()
            parsed_data = model.parse_resume(resume_text)

            # 3. 组合结果
            result = {
                "success": True,
                "parsed_data": parsed_data,
            }

            # 添加文件元数据
            if extract_metadata:
                result["file_metadata"] = file_result.get("metadata", {})

            logger.info(f"简历解析完成: {file_path}")
            return result

        except Exception as e:
            logger.error(f"简历解析失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "简历解析过程中发生错误"
            }

    async def parse_text(self, resume_text: str) -> Dict[str, Any]:
        """
        解析简历文本

        Args:
            resume_text: 简历文本内容

        Returns:
            解析结果
        """
        try:
            model = self.get_model()
            parsed_data = model.parse_resume(resume_text)

            return {
                "success": True,
                "parsed_data": parsed_data,
            }

        except Exception as e:
            logger.error(f"简历文本解析失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "简历文本解析失败"
            }


# 全局服务实例
resume_parser_service = ResumeParserService()
