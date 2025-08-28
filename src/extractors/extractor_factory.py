from typing import Dict, Type
from src.core.data_models import DocumentType
from .base_extractor import BaseExtractor
from .common_extractor import CommonExtractor

class ExtractorFactory:
    """擷取器工廠類別"""
    
    _extractors: Dict[DocumentType, Type[BaseExtractor]] = {
        DocumentType.TRIPLE_INVOICE: CommonExtractor,
        DocumentType.HSR_TICKET: CommonExtractor,
        DocumentType.GENERAL_RECEIPT: CommonExtractor,
    }
    
    @classmethod
    def create_extractor(cls, document_type: DocumentType, **kwargs) -> BaseExtractor:
        """創建指定類型的擷取器"""
        if document_type not in cls._extractors:
            # 如果沒有特定的擷取器，使用通用擷取器
            return CommonExtractor(**kwargs)
        
        extractor_class = cls._extractors[document_type]
        return extractor_class(**kwargs)
    
    @classmethod
    def register_extractor(cls, document_type: DocumentType, extractor_class: Type[BaseExtractor]):
        """註冊新的擷取器類型"""
        cls._extractors[document_type] = extractor_class