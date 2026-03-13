"""
PDF解析器
支持PDF文件的文本提取
"""

from typing import Dict, Any, List
import logging
from pathlib import Path
from .base_parser import BaseParser

logger = logging.getLogger("app")


class PDFParser(BaseParser):
    """PDF文件解析器"""

    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.pdf']

    async def parse(self, file_path: str, **kwargs) -> Dict[str, Any]:
        """
        解析PDF文件

        Args:
            file_path: 文件路径
            **kwargs: 额外参数
                - extract_images: 是否提取图片，默认False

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
            # 尝试使用pdfplumber
            text_content = self._parse_with_pdfplumber(file_path, result)

            # 如果pdfplumber失败，尝试PyPDF2
            if not text_content:
                text_content = self._parse_with_pypdf2(file_path)

            # 如果还是失败，尝试pdfminer
            if not text_content:
                text_content = self._parse_with_pdfminer(file_path)

            result["text"] = text_content
            result["metadata"]["page_count"] = len(result.get("pages", []))
            result["metadata"]["char_count"] = len(text_content)

            logger.info(f"PDF文件解析成功: {file_path}, 页数: {result['metadata'].get('page_count', 0)}")

        except Exception as e:
            logger.error(f"PDF文件解析失败: {file_path}, 错误: {str(e)}")
            result["error"] = str(e)

        return result

    def _parse_with_pdfplumber(self, file_path: str, result: Dict) -> str:
        """使用pdfplumber解析PDF"""
        try:
            import pdfplumber

            with pdfplumber.open(file_path) as pdf:
                text_parts = []
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text() or ""
                    text_parts.append(page_text)
                    result["pages"].append({
                        "page_number": i + 1,
                        "text": page_text,
                        "width": page.width,
                        "height": page.height
                    })
                return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("pdfplumber未安装，尝试其他方法")
            return ""
        except Exception as e:
            logger.warning(f"pdfplumber解析失败: {str(e)}")
            return ""

    def _parse_with_pypdf2(self, file_path: str) -> str:
        """使用PyPDF2解析PDF"""
        try:
            import PyPDF2

            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                text_parts = []
                for page in reader.pages:
                    text_parts.append(page.extract_text())
                return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("PyPDF2未安装，尝试其他方法")
            return ""
        except Exception as e:
            logger.warning(f"PyPDF2解析失败: {str(e)}")
            return ""

    def _parse_with_pdfminer(self, file_path: str) -> str:
        """使用pdfminer解析PDF"""
        try:
            from pdfminer.high_level import extract_text

            text = extract_text(file_path)
            return text
        except ImportError:
            logger.warning("pdfminer未安装")
            return ""
        except Exception as e:
            logger.warning(f"pdfminer解析失败: {str(e)}")
            return ""
