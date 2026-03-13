"""
文本解析器
支持TXT、Markdown等纯文本文件
"""

from typing import Dict, Any
import logging
from .base_parser import BaseParser

logger = logging.getLogger("app")


class TextParser(BaseParser):
    """纯文本文件解析器"""

    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.txt', '.md', '.markdown', '.log', '.json', '.xml', '.yaml', '.yml']

    async def parse(self, file_path: str, encoding: str = 'utf-8', **kwargs) -> Dict[str, Any]:
        """
        解析纯文本文件

        Args:
            file_path: 文件路径
            encoding: 文件编码，默认utf-8
            **kwargs: 额外参数

        Returns:
            解析结果字典
        """
        result = {
            "text": "",
            "metadata": self._get_file_metadata(file_path),
            "pages": [],
            "images": []
        }

        try:
            # 尝试多种编码读取
            encodings = [encoding, 'utf-8', 'gbk', 'gb2312', 'latin-1']
            content = None

            for enc in encodings:
                try:
                    with open(file_path, 'r', encoding=enc) as f:
                        content = f.read()
                    result["metadata"]["encoding"] = enc
                    break
                except UnicodeDecodeError:
                    continue

            if content is None:
                raise ValueError(f"无法使用任何编码读取文件: {file_path}")

            result["text"] = content
            result["metadata"]["char_count"] = len(content)
            result["metadata"]["line_count"] = len(content.splitlines())

            # 对于markdown，可以特殊处理
            if file_path.endswith(('.md', '.markdown')):
                result["metadata"]["format"] = "markdown"

            logger.info(f"文本文件解析成功: {file_path}, 字符数: {len(content)}")

        except Exception as e:
            logger.error(f"文本文件解析失败: {file_path}, 错误: {str(e)}")
            result["error"] = str(e)

        return result
