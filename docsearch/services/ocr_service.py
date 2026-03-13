"""
OCR服务
处理图片和扫描文档的文字识别
"""
from typing import Optional
import logging
from PIL import Image
import pytesseract

logger = logging.getLogger("app.docsearch.ocr_service")


class OCRService:
    """OCR服务类"""
    
    def __init__(self):
        """初始化OCR服务"""
        # 配置Tesseract路径（根据实际安装路径调整）
        # pytesseract.pytesseract.tesseract_cmd = r'/usr/bin/tesseract'
        pass
    
    async def process_image(self, image_path: str) -> Optional[str]:
        """
        处理图片，返回识别的文本
        
        Args:
            image_path: 图片文件路径
            
        Returns:
            识别的文本
        """
        try:
            # 打开图片
            image = Image.open(image_path)
            
            # 使用Tesseract OCR进行文字识别
            # 支持中英文识别
            text = pytesseract.image_to_string(
                image,
                lang='chi_sim+eng',  # 简体中文+英文
                config='--psm 6'  # 页面分割模式
            )
            
            logger.info(f"OCR处理完成: {image_path}")
            return text.strip()
            
        except Exception as e:
            logger.error(f"OCR处理失败: {str(e)}")
            raise
    
    async def process_pdf_images(self, pdf_path: str) -> Optional[str]:
        """
        处理PDF中的图片（OCR）
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            OCR识别的文本
        """
        try:
            from PyPDF2 import PdfReader
            
            reader = PdfReader(pdf_path)
            all_text = ""
            
            for i, page in enumerate(reader.pages):
                # 提取页面中的图片（简化处理）
                # 实际应用中需要更复杂的图片提取逻辑
                content = page.extract_text()
                all_text += f"\n--- 第{i+1}页 ---\n{content}\n"
            
            logger.info(f"PDF OCR处理完成: {pdf_path}")
            return all_text.strip()
            
        except Exception as e:
            logger.error(f"PDF OCR处理失败: {str(e)}")
            raise


# 创建全局OCR服务实例
ocr_service = OCRService()
