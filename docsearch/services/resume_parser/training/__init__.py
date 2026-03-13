"""
简历解析训练模块
使用原生PyTorch训练Qwen2.5模型进行简历解析
"""

from .model import ResumeParserModel, MODEL_CONFIG
from .custom_data import CustomDataset, ResumeDataGenerator

__all__ = [
    "ResumeParserModel",
    "MODEL_CONFIG",
    "CustomDataset",
    "ResumeDataGenerator",
]
