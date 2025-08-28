from typing import Dict, Type, List
from .base_detector import BaseDetector
from .invoice_detector import TripleInvoiceDetector
from .hsr_ticket_detector import HSRTicketDetector
from src.core.data_models import DocumentType

class DetectorFactory:
    """檢測器工廠類別"""
    
    _detectors: Dict[DocumentType, Type[BaseDetector]] = {
        DocumentType.TRIPLE_INVOICE: TripleInvoiceDetector,
        DocumentType.HSR_TICKET: HSRTicketDetector,
    }
    
    @classmethod
    def create_detector(cls, document_type: DocumentType, **kwargs) -> BaseDetector:
        """創建指定類型的檢測器"""
        if document_type not in cls._detectors:
            raise ValueError(f"不支援的文件類型: {document_type}")
        
        detector_class = cls._detectors[document_type]
        return detector_class(**kwargs)
    
    @classmethod
    def get_all_detectors(cls, **kwargs) -> List[BaseDetector]:
        """獲取所有可用的檢測器"""
        return [detector_class(**kwargs) for detector_class in cls._detectors.values()]
    
    @classmethod
    def register_detector(cls, document_type: DocumentType, detector_class: Type[BaseDetector]):
        """註冊新的檢測器類型"""
        cls._detectors[document_type] = detector_class