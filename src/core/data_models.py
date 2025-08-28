from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any
from datetime import datetime

class DocumentType(Enum):
    TRIPLE_INVOICE = "triple_invoice"
    HSR_TICKET = "hsr_ticket"
    GENERAL_RECEIPT = "general_receipt"
    UNKNOWN = "unknown"

@dataclass
class DetectionResult:
    document_type: DocumentType
    confidence_score: float
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ExtractedData:
    amount: Optional[float] = None
    sales_amount: Optional[float] = None
    tax_amount: Optional[float] = None
    date: Optional[str] = None
    item: Optional[str] = None
    seller_name: Optional[str] = None
    buyer_name: Optional[str] = None
    invoice_number: Optional[str] = None
    seller_tax_id: Optional[str] = None
    buyer_tax_id: Optional[str] = None
    raw_data: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

@dataclass
class ProcessedDocument:
    file_path: str
    document_type: DocumentType
    confidence_score: float
    extracted_data: ExtractedData
    validation_result: ValidationResult
    processing_time: float
    page_number: int = 1
    errors: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)