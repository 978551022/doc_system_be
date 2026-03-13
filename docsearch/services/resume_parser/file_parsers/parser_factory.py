"""
解析器工厂类
根据文件类型自动选择合适的解析器
"""

from typing import Dict, Type, Optional
from pathlib import Path
import logging

from .base_parser import BaseParser
from .pdf_parser import PDFParser
from .docx_parser import DocxParser
from .text_parser import TextParser
from .image_parser import ImageParser

logger = logging.getLogger("app")


class ParserFactory:
    """解析器工厂类，自动选择合适的解析器"""

    _parsers: Dict[str, Type[BaseParser]] = {}

    @classmethod
    def register_parser(cls, extension: str, parser_class: Type[BaseParser]):
        """注册解析器"""
        cls._parsers[extension.lower()] = parser_class

    @classmethod
    def get_parser(cls, file_path: str) -> Optional[BaseParser]:
        """
        根据文件路径获取合适的解析器

        Args:
            file_path: 文件路径

        Returns:
            解析器实例，如果不支持则返回None
        """
        ext = Path(file_path).suffix.lower()

        # 检查已注册的解析器
        if ext in cls._parsers:
            return cls._parsers[ext]()

        # 内置解析器映射
        parser_map = {
            '.pdf': PDFParser,
            '.docx': DocxParser,
            '.doc': DocxParser,
            '.txt': TextParser,
            '.md': TextParser,
            '.markdown': TextParser,
            '.jpg': ImageParser,
            '.jpeg': ImageParser,
            '.png': ImageParser,
            '.bmp': ImageParser,
            '.tiff': ImageParser,
            '.gif': ImageParser,
            '.webp': ImageParser,
        }

        parser_class = parser_map.get(ext)
        if parser_class:
            return parser_class()

        logger.warning(f"不支持的文件格式: {ext}")
        return None

    @classmethod
    async def parse(cls, file_path: str, **kwargs) -> Dict:
        """
        自动解析文件

        Args:
            file_path: 文件路径
            **kwargs: 传递给解析器的额外参数

        Returns:
            解析结果字典
        """
        parser = cls.get_parser(file_path)
        if not parser:
            return {
                "text": "",
                "metadata": {"error": f"不支持的文件格式: {Path(file_path).suffix}"},
                "pages": [],
                "images": []
            }

        return await parser.parse(file_path, **kwargs)

    @classmethod
    def get_supported_extensions(cls) -> list:
        """获取所有支持的文件扩展名"""
        return [
            '.pdf', '.docx', '.doc', '.txt', '.md', '.markdown',
            '.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif', '.webp'
        ]
