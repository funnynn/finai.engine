from abc import ABC, abstractmethod
from typing import Dict, Any, Union, List
from google.cloud import documentai
from src.core.data_models import ExtractedData

class BaseExtractor(ABC):
    """所有擷取器的基礎類別"""
    
    @abstractmethod
    def extract(self, document: Union[documentai.Document, List[documentai.Document.Entity]]) -> ExtractedData:
        """
        從文件中擷取結構化資訊
        
        Args:
            document: Document AI 文件物件或實體列表
            
        Returns:
            ExtractedData: 擷取的結構化資料
        """
        pass
    
    def post_process(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """後處理原始資料"""
        return raw_data