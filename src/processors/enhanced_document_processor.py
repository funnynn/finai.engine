"""
增強版文件處理器
整合多處理器功能
"""
from typing import Union, Optional
from google.cloud import documentai

from src.core.document_processor import DocumentProcessor
from src.processors.multi_processor import MultiProcessorClient
from config.settings import ProcessorType

class EnhancedDocumentProcessor(DocumentProcessor):
    """增強版文件處理器，支援多種處理器"""
    
    def __init__(self):
        # 初始化多處理器客戶端
        self.multi_client = MultiProcessorClient()
        # 保持原有的單一處理器邏輯（向後兼容）
        super().__init__()
    
    def process_file_with_processor_type(self, file_path: str, processor_type: ProcessorType) -> documentai.Document:
        """
        使用指定類型的處理器處理文件
        
        Args:
            file_path: 文件路徑
            processor_type: 處理器類型
            
        Returns:
            documentai.Document: 處理結果
        """
        return self.multi_client.process_file(file_path, processor_type)
    
    def process_file(self, file_path: str) -> documentai.Document:
        """
        使用預設的結構化處理器處理文件（保持向後兼容）
        """
        return self.process_file_with_processor_type(file_path, ProcessorType.STRUCTURED)
    
    def extract_text_with_ocr(self, file_path: str) -> str:
        """
        使用 OCR 處理器提取純文字
        
        Args:
            file_path: 文件路徑
            
        Returns:
            str: 提取的文字
        """
        document = self.process_file_with_processor_type(file_path, ProcessorType.OCR)
        return document.text or ""
