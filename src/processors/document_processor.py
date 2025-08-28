# src/processors/document_processor.py
"""
基礎文件處理器
負責將圖片/PDF轉換為 Document AI 格式
"""
import os
import logging
from typing import Union
from google.cloud import documentai
from google.oauth2 import service_account
from config.settings import settings

class DocumentProcessor:
    """文件處理器，負責將圖片/PDF轉換為 Document AI 格式"""
    
    def __init__(self):
        self.client = self._create_client()
        self.processor_name = self._get_processor_name()
    
    def _create_client(self) -> documentai.DocumentProcessorServiceClient:
        """創建 Document AI 客戶端"""
        if os.path.exists(settings.document_ai.credentials_path):
            credentials = service_account.Credentials.from_service_account_file(
                settings.document_ai.credentials_path
            )
            return documentai.DocumentProcessorServiceClient(credentials=credentials)
        else:
            # 使用環境變數或預設認證
            return documentai.DocumentProcessorServiceClient()
    
    def _get_processor_name(self) -> str:
        """獲取處理器名稱"""
        # 使用結構化處理器作為預設
        from config.settings import ProcessorType
        structured_config = settings.get_processor_config(ProcessorType.STRUCTURED)
        
        if structured_config.processor_version_id:
            return self.client.processor_version_path(
                settings.document_ai.project_id,
                settings.document_ai.location,
                structured_config.processor_id,
                structured_config.processor_version_id
            )
        else:
            return self.client.processor_path(
                settings.document_ai.project_id,
                settings.document_ai.location,
                structured_config.processor_id
            )
    
    def process_file(self, file_path: str) -> documentai.Document:
        """處理單一文件"""
        logging.info(f"開始處理文件: {file_path}")
        
        # 檢查文件是否存在
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        # 檢查文件大小
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        if file_size_mb > settings.processing.max_file_size_mb:
            raise ValueError(f"文件過大: {file_size_mb:.2f}MB > {settings.processing.max_file_size_mb}MB")
        
        # 判斷MIME類型
        mime_type = self._get_mime_type(file_path)
        logging.info(f"檢測到文件類型: {mime_type}")
        
        # 讀取文件內容
        with open(file_path, "rb") as f:
            content = f.read()
        
        logging.info(f"文件大小: {len(content)} bytes")
        
        # 建立處理請求
        request = documentai.ProcessRequest(
            name=self.processor_name,
            raw_document=documentai.RawDocument(content=content, mime_type=mime_type),
        )
        
        # 處理文件
        response = self.client.process_document(request=request)
        document = response.document
        
        logging.info(f"文件處理完成，共找到 {len(document.entities)} 個實體，{len(document.pages)} 頁")
        
        return document
    
    def _get_mime_type(self, file_path: str) -> str:
        """根據文件副檔名判斷MIME類型"""
        ext = file_path.lower().split('.')[-1]
        
        if ext == "pdf":
            return "application/pdf"
        elif ext == "png":
            return "image/png"
        elif ext in ["jpg", "jpeg"]:
            return "image/jpeg"  # 統一使用 image/jpeg
        elif ext == "tiff":
            return "image/tiff"
        elif ext == "bmp":
            return "image/bmp"
        else:
            raise ValueError(f"不支援的文件格式: {ext}")