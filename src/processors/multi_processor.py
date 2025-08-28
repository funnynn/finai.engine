"""
多處理器文件處理器
根據不同需求使用不同的 Document AI 處理器
"""
import os
import logging
from typing import Union, Optional
from google.cloud import documentai
from google.oauth2 import service_account

from config.settings import settings, ProcessorType, ProcessorConfig

class MultiProcessorClient:
    """多處理器 Document AI 客戶端"""
    
    def __init__(self):
        self.client = self._create_client()
        self._processor_names = {}  # 快取處理器名稱
    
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
    
    def _get_processor_name(self, processor_type: ProcessorType) -> str:
        """獲取處理器完整名稱"""
        if processor_type in self._processor_names:
            return self._processor_names[processor_type]
        
        config = settings.get_processor_config(processor_type)
        
        if config.processor_version_id:
            # 使用特定版本
            processor_name = self.client.processor_version_path(
                settings.document_ai.project_id,
                settings.document_ai.location,
                config.processor_id,
                config.processor_version_id
            )
        else:
            # 使用預設版本
            processor_name = self.client.processor_path(
                settings.document_ai.project_id,
                settings.document_ai.location,
                config.processor_id
            )
        
        self._processor_names[processor_type] = processor_name
        return processor_name
    
    def process_file(self, file_path: str, processor_type: ProcessorType) -> documentai.Document:
        """
        使用指定類型的處理器處理文件
        
        Args:
            file_path: 文件路徑
            processor_type: 處理器類型
            
        Returns:
            documentai.Document: 處理結果
        """
        logging.info(f"使用 {processor_type.value} 處理器處理文件: {file_path}")
        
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
        
        # 獲取處理器名稱
        processor_name = self._get_processor_name(processor_type)
        
        # 建立處理請求
        request = documentai.ProcessRequest(
            name=processor_name,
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
        elif ext in ["png", "jpg", "jpeg", "tiff", "bmp"]:
            return f"image/{ext}"
        else:
            raise ValueError(f"不支援的文件格式: {ext}")