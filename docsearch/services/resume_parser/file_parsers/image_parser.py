"""
图片解析器
支持JPG、PNG等图片格式的OCR识别
"""

from typing import Dict, Any, List
import logging
from pathlib import Path
from .base_parser import BaseParser

logger = logging.getLogger("app")


class ImageParser(BaseParser):
    """图片OCR解析器"""

    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif', '.webp']
        self._ocr_engine = None

    async def parse(self, file_path: str, ocr_engine: str = 'auto', **kwargs) -> Dict[str, Any]:
        """
        解析图片文件，提取OCR文本

        Args:
            file_path: 文件路径
            ocr_engine: OCR引擎选择 (auto, paddleocr, tesseract, easyocr)
            **kwargs: 额外参数
                - language: 识别语言，默认'ch'
                - detail: 是否返回详细信息，默认False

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
            # 根据指定引擎或自动选择
            if ocr_engine == 'auto':
                text_content = self._ocr_with_auto_engine(file_path, result)
            elif ocr_engine == 'paddleocr':
                text_content = await self._ocr_with_paddleocr(file_path, result, kwargs)
            elif ocr_engine == 'tesseract':
                text_content = await self._ocr_with_tesseract(file_path, result, kwargs)
            elif ocr_engine == 'easyocr':
                text_content = await self._ocr_with_easyocr(file_path, result, kwargs)
            else:
                text_content = await self._ocr_with_paddleocr(file_path, result, kwargs)

            result["text"] = text_content
            result["metadata"]["ocr_engine"] = result.get("ocr_engine", "unknown")
            result["metadata"]["char_count"] = len(text_content)

            logger.info(f"图片OCR解析成功: {file_path}, 引擎: {result['metadata'].get('ocr_engine')}, 字符数: {len(text_content)}")

        except Exception as e:
            logger.error(f"图片OCR解析失败: {file_path}, 错误: {str(e)}")
            result["error"] = str(e)

        return result

    def _ocr_with_auto_engine(self, file_path: str, result: Dict) -> str:
        """自动选择可用的OCR引擎"""
        # 优先级: PaddleOCR > EasyOCR > Tesseract
        engines = [
            ('paddleocr', self._ocr_with_paddleocr),
            ('easyocr', self._ocr_with_easyocr),
            ('tesseract', self._ocr_with_tesseract),
        ]

        for engine_name, engine_func in engines:
            try:
                import asyncio
                text = asyncio.run(engine_func(file_path, result, {}))
                if text:
                    result["ocr_engine"] = engine_name
                    return text
            except Exception as e:
                logger.debug(f"{engine_name}不可用: {str(e)}")
                continue

        logger.warning("没有可用的OCR引擎")
        return ""

    async def _ocr_with_paddleocr(self, file_path: str, result: Dict, kwargs: Dict) -> str:
        """使用PaddleOCR进行识别"""
        try:
            from paddleocr import PaddleOCR

            if self._ocr_engine is None:
                self._ocr_engine = PaddleOCR(
                    use_angle_cls=True,
                    lang=kwargs.get('language', 'ch'),
                    show_log=False
                )

            result_dict = self._ocr_engine.ocr(file_path, cls=True)

            text_parts = []
            if result_dict and result_dict[0]:
                for line in result_dict[0]:
                    if line and len(line) >= 2:
                        box_info, text_info = line[0], line[1]
                        if text_info:
                            text_parts.append(text_info[0])

            result["ocr_engine"] = "paddleocr"
            return "\n".join(text_parts)

        except ImportError:
            logger.warning("PaddleOCR未安装")
            return ""
        except Exception as e:
            logger.warning(f"PaddleOCR识别失败: {str(e)}")
            return ""

    async def _ocr_with_tesseract(self, file_path: str, result: Dict, kwargs: Dict) -> str:
        """使用Tesseract进行识别"""
        try:
            import pytesseract
            from PIL import Image

            # 读取图片
            image = Image.open(file_path)

            # OCR识别
            text = pytesseract.image_to_string(
                image,
                lang=kwargs.get('language', 'chi_sim+eng'),
                config='--psm 6'
            )

            result["ocr_engine"] = "tesseract"
            return text.strip()

        except ImportError:
            logger.warning("pytesseract或PIL未安装")
            return ""
        except Exception as e:
            logger.warning(f"Tesseract识别失败: {str(e)}")
            return ""

    async def _ocr_with_easyocr(self, file_path: str, result: Dict, kwargs: Dict) -> str:
        """使用EasyOCR进行识别"""
        try:
            import easyocr

            if self._ocr_engine is None:
                self._ocr_engine = easyocr.Reader(['ch_sim', 'en'], gpu=False)

            results = self._ocr_engine.readtext(file_path)

            text_parts = []
            for bbox, text, confidence in results:
                if confidence > 0.5:  # 置信度阈值
                    text_parts.append(text)

            result["ocr_engine"] = "easyocr"
            return "\n".join(text_parts)

        except ImportError:
            logger.warning("EasyOCR未安装")
            return ""
        except Exception as e:
            logger.warning(f"EasyOCR识别失败: {str(e)}")
            return ""
