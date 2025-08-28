"""
增強版三聯式發票檢測器
可選擇使用專用的發票檢測處理器或通用檢測邏輯
"""
import logging
from typing import Union
from google.cloud import documentai

from src.detectors.invoice_detector import TripleInvoiceDetector
from src.processors.multi_processor import MultiProcessorClient
from config.settings import ProcessorType, settings

class EnhancedTripleInvoiceDetector(TripleInvoiceDetector):
    """增強版三聯式發票檢測器"""
    
    def __init__(self, confidence_threshold: float = 0.6, margin: float = 0.10, use_dedicated_processor: bool = False):
        super().__init__(confidence_threshold, margin)
        self.use_dedicated_processor = use_dedicated_processor
        self.multi_client = MultiProcessorClient() if use_dedicated_processor else None
    
    def detect(self, document: Union[documentai.Document, str]) -> 'DetectionResult':
        """檢測是否為三聯式發票"""
        
        if self.use_dedicated_processor and isinstance(document, str):
            # 使用專用的發票檢測處理器
            try:
                invoice_config = settings.get_processor_config(ProcessorType.INVOICE)
                if invoice_config.processor_id:
                    logging.info("使用專用發票檢測處理器")
                    doc = self.multi_client.process_file(document, ProcessorType.INVOICE)
                    return self._detect_with_dedicated_processor(doc)
                else:
                    logging.warning("專用發票檢測處理器未設定，使用通用檢測邏輯")
            except Exception as e:
                logging.warning(f"專用處理器檢測失敗，降級使用通用邏輯: {e}")
        
        # 使用原有的通用檢測邏輯
        return super().detect(document)
    
    def _detect_with_dedicated_processor(self, doc: documentai.Document) -> 'DetectionResult':
        """
        使用專用處理器的檢測結果
        這裡假設專用處理器已經訓練好可以直接識別三聯式發票
        """
        from src.core.data_models import DetectionResult, DocumentType
        
        # 檢查處理器是否識別出三聯式發票相關實體
        invoice_indicators = 0
        evidence = []
        
        for entity in doc.entities:
            if hasattr(entity, 'type_') and entity.type_:
                entity_type = entity.type_.lower()
                
                # 檢查是否有三聯式發票相關的實體類型
                if any(keyword in entity_type for keyword in ['triple', 'triplicate', '三聯', 'invoice']):
                    invoice_indicators += 1
                    evidence.append({
                        "text": entity.mention_text,
                        "rule": f"ENTITY_TYPE:{entity.type_}",
                        "corner": None
                    })
        
        # 也檢查文字內容
        full_text = doc.text or ""
        for kw in self.kw_title:
            if re.search(kw, full_text):
                invoice_indicators += 1
                evidence.append({
                    "text": "專用處理器識別",
                    "rule": "DEDICATED_PROCESSOR",
                    "corner": None
                })
        
        score = min(1.0, invoice_indicators * 0.4)
        is_triple_invoice = score >= self.confidence_threshold
        
        document_type = DocumentType.TRIPLE_INVOICE if is_triple_invoice else DocumentType.UNKNOWN
        
        return DetectionResult(
            document_type=document_type,
            confidence_score=round(score, 2),
            evidence=evidence,
            metadata={"detection_method": "dedicated_processor", "indicators": invoice_indicators}
        )
