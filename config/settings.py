# config\settings.py

import os
from dataclasses import dataclass
from typing import List, Optional
from enum import Enum

@dataclass
class DevelopmentConfig:
    use_cache: bool = True
    use_mock_data: bool = False  # True = 完全不呼叫 API
    cache_expiry_days: int = 30
    
class ProcessorType(Enum):
    """處理器類型枚舉"""
    OCR = "ocr"                    # OCR文字識別處理器
    STRUCTURED = "structured"      # 結構化欄位擷取處理器  
    INVOICE = "invoice"           # 三聯式發票專用處理器

@dataclass
class ProcessorConfig:
    """單一處理器配置"""
    processor_id: str
    processor_version_id: Optional[str] = None
    description: str = ""

@dataclass
class DocumentAIConfig:
    """Document AI 總體配置"""
    project_id: str = os.getenv("PROJECT_ID", "civil-honor-439514-b4")
    location: str = os.getenv("LOCATION", "us")
    default_key_path = (
        "./keys/doc-ai-key.json"  # 雲端容器與本機共用
        if os.path.exists("./keys/doc-ai-key.json")
        else r"C:\project\finance_ai\doc-ai-key.json"  # 備援：本機舊路徑
    )

    credentials_path: str = os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS",
        default_key_path
    )
    
    # 各種處理器配置
    processors: dict = None
    
    def __post_init__(self):
        if self.processors is None:
            self.processors = {
                ProcessorType.OCR: ProcessorConfig(
                    processor_id=os.getenv("OCR_PROCESSOR_ID", "b888c9fc45156ce9"),
                    description="OCR文字識別處理器"
                ),
                ProcessorType.STRUCTURED: ProcessorConfig(
                    processor_id=os.getenv("STRUCTURED_PROCESSOR_ID", "9682468994288ea6"),
                    processor_version_id=os.getenv("STRUCTURED_PROCESSOR_VERSION_ID", "8e336c3c951323f"),
                    description="結構化欄位擷取處理器"
                ),
                ProcessorType.INVOICE: ProcessorConfig(
                    processor_id=os.getenv("INVOICE_PROCESSOR_ID", "b888c9fc45156ce9"),
                    processor_version_id=os.getenv("INVOICE_PROCESSOR_VERSION_ID", ""),
                    description="三聯式發票檢測處理器"
                )
            }

@dataclass
class DetectionConfig:
    confidence_threshold: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.6"))
    triple_invoice_margin: float = 0.10
    hsr_y_range_threshold: float = 0.7
    hsr_date_range_min: float = 0.1
    hsr_date_range_max: float = 0.6

@dataclass
class ProcessingConfig:
    supported_image_formats: List[str] = None
    supported_document_formats: List[str] = None
    max_file_size_mb: int = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
    
    def __post_init__(self):
        if self.supported_image_formats is None:
            self.supported_image_formats = ["png", "jpg", "jpeg", "tiff", "bmp"]
        if self.supported_document_formats is None:
            self.supported_document_formats = ["pdf"]

@dataclass
class OutputConfig:
    default_output_dir: str = os.getenv("DEFAULT_OUTPUT_DIR", "data/output")
    default_report_format: str = os.getenv("DEFAULT_REPORT_FORMAT", "excel")

@dataclass
class VoucherConfig:
    default_company_name: str = os.getenv("DEFAULT_COMPANY_NAME", "和新管理顧問有限公司")
    default_company_id: str = os.getenv("DEFAULT_COMPANY_ID", "24948048")
    invoices_per_voucher: int = int(os.getenv("INVOICES_PER_VOUCHER", "6"))
    
class Settings:
    def __init__(self):
        self.document_ai = DocumentAIConfig()
        self.detection = DetectionConfig()
        self.processing = ProcessingConfig()
        self.output = OutputConfig()
        self.voucher = VoucherConfig()
        
        # 設定環境變數
        if os.path.exists(self.document_ai.credentials_path):
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = self.document_ai.credentials_path
    
    def get_processor_config(self, processor_type: ProcessorType) -> ProcessorConfig:
        """獲取指定類型的處理器配置"""
        if processor_type not in self.document_ai.processors:
            raise ValueError(f"未設定的處理器類型: {processor_type}")
        return self.document_ai.processors[processor_type]
    
    def validate_processors(self) -> dict:
        """驗證處理器配置"""
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        for proc_type, config in self.document_ai.processors.items():
            if not config.processor_id:
                validation_result["errors"].append(f"{proc_type.value} 處理器ID未設定")
                validation_result["valid"] = False
            
            # 結構化處理器需要版本ID
            if proc_type == ProcessorType.STRUCTURED and not config.processor_version_id:
                validation_result["warnings"].append(f"{proc_type.value} 處理器建議設定版本ID")
        
        if not os.path.exists(self.document_ai.credentials_path):
            validation_result["errors"].append(f"金鑰檔案不存在: {self.document_ai.credentials_path}")
            validation_result["valid"] = False
        
        return validation_result

# 全域設定實例
settings = Settings()