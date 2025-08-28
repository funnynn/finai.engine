from abc import ABC, abstractmethod
from typing import List, Dict, Any
from src.core.data_models import ProcessedDocument

class BaseReportGenerator(ABC):
    """報表生成器基礎類別"""
    
    @abstractmethod
    def generate(self, documents: List[ProcessedDocument], output_path: str = None) -> str:
        """
        生成報表
        
        Args:
            documents: 處理完成的文件列表
            output_path: 輸出路徑（可選）
            
        Returns:
            str: 生成的報表文件路徑
        """
        pass