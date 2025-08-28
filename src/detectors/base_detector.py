from abc import ABC, abstractmethod
from typing import Any, Union
from google.cloud import documentai
from src.core.data_models import DetectionResult

class BaseDetector(ABC):
    """所有檢測器的基礎類別"""
    
    def __init__(self, confidence_threshold: float = 0.6):
        self.confidence_threshold = confidence_threshold
    
    @abstractmethod
    def detect(self, document: Union[documentai.Document, str]) -> DetectionResult:
        """
        檢測文件類型
        
        Args:
            document: Document AI 文件物件或圖片路徑
            
        Returns:
            DetectionResult: 檢測結果
        """
        pass
    
    def is_confident(self, score: float) -> bool:
        """判斷信心分數是否足夠"""
        return score >= self.confidence_threshold