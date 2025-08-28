from abc import ABC, abstractmethod
from src.core.data_models import ExtractedData, ValidationResult

class BaseValidator(ABC):
    """資料驗證器基礎類別"""
    
    @abstractmethod
    def validate(self, data: ExtractedData) -> ValidationResult:
        """
        驗證擷取的資料
        
        Args:
            data: 擷取的資料
            
        Returns:
            ValidationResult: 驗證結果
        """
        pass