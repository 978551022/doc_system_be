"""
Word文档解析器
支持.docx格式的Word文档
"""

from typing import Dict, Any, List
import logging
from .base_parser import BaseParser

logger = logging.getLogger("app")


class DocxParser(BaseParser):
    """Word文档解析器"""

    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.docx', '.doc']

    async def parse(self, file_path: str, **kwargs) -> Dict[str, Any]:
        """
        解析Word文档

        Args:
            file_path: 文件路径
            **kwargs: 额外参数
                - extract_tables: 是否提取表格，默认True
                - extract_images: 是否提取图片，默认False

        Returns:
            解析结果字典
        """
        result = {
            "text": "",
            "metadata": self._get_file_metadata(file_path),
            "pages": [],  # Word文档没有页的概念，用paragraphs代替
            "images": [],
            "tables": []
        }

        try:
            # .docx文件
            if file_path.endswith('.docx'):
                text_content = self._parse_docx(file_path, result, kwargs)
            # .doc文件 (旧格式)
            else:
                text_content = self._parse_doc(file_path, result)

            result["text"] = text_content
            result["metadata"]["paragraph_count"] = len(result.get("paragraphs", []))
            result["metadata"]["char_count"] = len(text_content)

            logger.info(f"Word文档解析成功: {file_path}, 段落数: {result['metadata'].get('paragraph_count', 0)}")

        except Exception as e:
            logger.error(f"Word文档解析失败: {file_path}, 错误: {str(e)}")
            result["error"] = str(e)

        return result

    def _parse_docx(self, file_path: str, result: Dict, kwargs: Dict) -> str:
        """解析.docx文件"""
        try:
            from docx import Document
            from docx.table import Table

            doc = Document(file_path)
            text_parts = []
            paragraphs_data = []

            # 提取段落
            for i, para in enumerate(doc.paragraphs):
                if para.text.strip():
                    text_parts.append(para.text)
                    paragraphs_data.append({
                        "index": i,
                        "text": para.text,
                        "style": para.style.name if para.style else "Normal"
                    })

            result["paragraphs"] = paragraphs_data

            # 提取表格
            if kwargs.get('extract_tables', True):
                tables_data = []
                for table_idx, table in enumerate(doc.tables):
                    table_data = {
                        "index": table_idx,
                        "rows": [],
                        "row_count": len(table.rows),
                        "col_count": len(table.columns) if table.rows else 0
                    }
                    for row in table.rows:
                        row_data = [cell.text.strip() for cell in row.cells]
                        table_data["rows"].append(row_data)
                    tables_data.append(table_data)

                    # 将表格内容也加入文本
                    for row in table_data["rows"]:
                        text_parts.append(" | ".join(row))

                result["tables"] = tables_data

            return "\n\n".join(text_parts)

        except ImportError:
            logger.warning("python-docx未安装")
            return ""
        except Exception as e:
            logger.warning(f"docx解析失败: {str(e)}")
            return ""

    def _parse_doc(self, file_path: str, result: Dict) -> str:
        """解析.doc文件 (旧格式，需要antiword或textract)"""
        try:
            # 尝试使用textract
            import textract
            text = textract.process(file_path).decode('utf-8')
            return text
        except ImportError:
            logger.warning("textract未安装，无法解析.doc文件")
            return ""
        except Exception as e:
            logger.warning(f"doc解析失败: {str(e)}")
            return ""
