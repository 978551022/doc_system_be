"""
基础解析器抽象类
定义所有文件解析器的通用接口
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from pathlib import Path
import logging

logger = logging.getLogger("app")


class BaseParser(ABC):
    """文件解析器基类"""

    def __init__(self):
        self.supported_extensions = []

    @abstractmethod
    async def parse(self, file_path: str, **kwargs) -> Dict[str, Any]:
        """
        解析文件内容

        Args:
            file_path: 文件路径
            **kwargs: 额外参数

        Returns:
            Dict包含:
                - text: 提取的文本内容
                - metadata: 文件元数据
                - pages: 页面信息(如果有)
                - images: 图片信息(如果有)
        """
        pass

    def is_supported(self, file_path: str) -> bool:
        """
        检查文件格式是否支持

        Args:
            file_path: 文件路径

        Returns:
            是否支持该文件格式
        """
        ext = Path(file_path).suffix.lower()
        return ext in self.supported_extensions

    def _get_file_metadata(self, file_path: str) -> Dict[str, Any]:
        """
        获取文件基础元数据

        Args:
            file_path: 文件路径

        Returns:
            元数据字典
        """
        path = Path(file_path)
        return {
            "filename": path.name,
            "extension": path.suffix.lower(),
            "size": path.stat().st_size if path.exists() else 0,
        }
