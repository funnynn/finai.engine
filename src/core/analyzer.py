import os
import time
import logging
from typing import List, Union, Optional
from pathlib import Path

from src.core.data_models import ProcessedDocument, DocumentType, ValidationResult
from src.detectors.detector_factory import DetectorFactory
from src.extractors.extractor_factory import ExtractorFactory
from src.validators.common_validator import CommonValidator
from src.core.document_processor import DocumentProcessor
from config.settings import settings

class ReceiptAnalyzer:
    """主要的收據分析器類別"""
    
    def __init__(self, enable_cache: bool = True):
        if enable_cache:
            from src.processors.cached_document_processor import CachedDocumentProcessor
            self.document_processor = CachedDocumentProcessor(enable_cache=True)
        else:
            self.document_processor = DocumentProcessor()
        
        self.validator = CommonValidator()
        self.detectors = DetectorFactory.get_all_detectors()
    
    def analyze_folder(self, input_folder: str, output_folder: str = None) -> List[ProcessedDocument]:
        """分析資料夾中的所有文件"""
        logging.info(f"開始分析資料夾: {input_folder}")
        
        if not os.path.exists(input_folder):
            raise FileNotFoundError(f"輸入資料夾不存在: {input_folder}")
        
        # 準備輸出資料夾
        if output_folder and not os.path.exists(output_folder):
            os.makedirs(output_folder)
        
        # 找出所有支援的文件
        supported_files = self._find_supported_files(input_folder)
        logging.info(f"找到 {len(supported_files)} 個支援的文件")
        
        results = []
        valid_results = []
        for file_path in supported_files:
            try:
                result = self.analyze_single_file(file_path)
                results.append(result)
                
                # 只有身份驗證通過的才納入後續處理
                if result.validation_result.is_valid:
                    valid_results.append(result)
                    logging.info(f"成功處理: {file_path} - 類型: {result.document_type.value}")
                else:
                    logging.info(f"跳過文件: {file_path} - 原因: {result.errors}")
                    
            except Exception as e:
                logging.error(f"處理文件失敗: {file_path} - {str(e)}")
                error_result = ProcessedDocument(
                    file_path=file_path,
                    document_type=DocumentType.UNKNOWN,
                    confidence_score=0.0,
                    extracted_data=None,
                    validation_result=ValidationResult(is_valid=False, errors=[str(e)]),
                    processing_time=0.0,
                    errors=[str(e)]
                )
                results.append(error_result)
        
        logging.info(f"資料夾分析完成，共處理 {len(results)} 個文件，其中 {len(valid_results)} 個通過身份驗證")
        return results
    
    def analyze_single_file(self, file_path: str) -> ProcessedDocument:
        """分析單一文件"""
        start_time = time.time()
        
        try:
            # 1. 處理文件（OCR/解析）
            document = self.document_processor.process_file(file_path)
            
            # 2. 檢測文件類型
            detection_result = self._detect_document_type(document)
            
            # 3. 擷取資訊
            extracted_data = self._extract_information(document, detection_result.document_type)
            
            # 4. 身份驗證 - 傳入 document_type 參數
            identity_check_result = self._validate_user_identity(extracted_data, detection_result.document_type)
            if not identity_check_result['is_valid']:
                logging.info(f"跳過處理文件 {file_path}: {identity_check_result['reason']}")
                
                processing_time = time.time() - start_time
                return ProcessedDocument(
                    file_path=file_path,
                    document_type=detection_result.document_type,
                    confidence_score=detection_result.confidence_score,
                    extracted_data=extracted_data,
                    validation_result=ValidationResult(
                        is_valid=False, 
                        errors=[f"身份驗證失敗: {identity_check_result['reason']}"]
                    ),
                    processing_time=processing_time,
                    errors=[f"身份驗證失敗: {identity_check_result['reason']}"]
                )
            
            # 5. 驗證資料（原有邏輯）
            validation_result = self.validator.validate(extracted_data)
            
            processing_time = time.time() - start_time
            
            return ProcessedDocument(
                file_path=file_path,
                document_type=detection_result.document_type,
                confidence_score=detection_result.confidence_score,
                extracted_data=extracted_data,
                validation_result=validation_result,
                processing_time=processing_time,
                errors=[]
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            logging.error(f"分析文件時發生錯誤: {file_path} - {str(e)}")
            
            return ProcessedDocument(
                file_path=file_path,
                document_type=DocumentType.UNKNOWN,
                confidence_score=0.0,
                extracted_data=None,
                validation_result=ValidationResult(is_valid=False, errors=[str(e)]),
                processing_time=processing_time,
                errors=[str(e)]
            )
    
    def _detect_document_type(self, document):
        """檢測文件類型"""
        best_result = None
        best_score = 0.0
        
        # 依序嘗試各種檢測器
        for detector in self.detectors:
            try:
                result = detector.detect(document)
                if result.confidence_score > best_score:
                    best_score = result.confidence_score
                    best_result = result
            except Exception as e:
                logging.warning(f"檢測器 {detector.__class__.__name__} 執行失敗: {str(e)}")
        
        if best_result is None:
            # 如果所有檢測器都失敗，返回預設結果
            from src.core.data_models import DetectionResult
            best_result = DetectionResult(
                document_type=DocumentType.GENERAL_RECEIPT,
                confidence_score=0.1,
                evidence=[],
                metadata={}
            )
        
        return best_result
    
    def _validate_user_identity(self, extracted_data, document_type=None) -> dict:
        """
        驗證收據是否與登入者相關
        - 三聯式發票、電子發票：需要檢查買賣方統編或名稱
        - 其他收據：預設登入者是買方，直接通過驗證
        """
        if not extracted_data:
            return {'is_valid': False, 'reason': '無提取資料'}
        
        # 檢查文件類型，決定是否需要身份驗證
        needs_validation = self._document_needs_identity_validation(document_type)
        
        if not needs_validation:
            logging.info(f"文件類型 {document_type.value if document_type else 'unknown'} 預設登入者為買方，跳過身份驗證")
            return {'is_valid': True, 'reason': '預設買方身份，無需驗證'}
        
        # 需要驗證的文件類型（三聯式發票、電子發票）
        logging.info(f"文件類型 {document_type.value if document_type else 'unknown'} 需要進行身份驗證")
        
        # 從設定或環境變數取得登入者資訊
        from config.settings import settings
        user_company_name = settings.voucher.default_company_name
        user_tax_id = os.getenv("DEFAULT_COMPANY_ID", "24948048")
        
        # 取得收據中的買賣方資訊
        seller_name = extracted_data.seller_name or ""
        buyer_name = extracted_data.buyer_name or ""
        seller_tax_id = extracted_data.seller_tax_id or ""
        buyer_tax_id = extracted_data.buyer_tax_id or ""
        
        logging.info(f"身份驗證 - 登入者: {user_company_name} ({user_tax_id})")
        logging.info(f"身份驗證 - 收據賣方: {seller_name} ({seller_tax_id})")
        logging.info(f"身份驗證 - 收據買方: {buyer_name} ({buyer_tax_id})")
        
        # 檢查統編匹配（確保不是空字串比較）
        if user_tax_id and len(user_tax_id.strip()) > 0:
            if (seller_tax_id and user_tax_id in seller_tax_id) or (buyer_tax_id and user_tax_id in buyer_tax_id):
                logging.info("✓ 統編匹配成功")
                return {'is_valid': True, 'reason': '統編匹配'}
        
        # 檢查公司名稱匹配（確保不是空字串比較）
        if user_company_name and len(user_company_name.strip()) > 0:
            if seller_name and user_company_name in seller_name:
                logging.info("✓ 公司名稱匹配成功 - 賣方")
                return {'is_valid': True, 'reason': '賣方名稱匹配'}
            if buyer_name and user_company_name in buyer_name:
                logging.info("✓ 公司名稱匹配成功 - 買方")
                return {'is_valid': True, 'reason': '買方名稱匹配'}
            if seller_name and seller_name in user_company_name:
                logging.info("✓ 公司名稱匹配成功 - 賣方包含")
                return {'is_valid': True, 'reason': '賣方名稱包含匹配'}
        
        # 都不匹配
        logging.info("✗ 身份驗證失敗 - 收據與登入者無關")
        return {
            'is_valid': False, 
            'reason': f'收據與登入者({user_company_name})無關'
        }

    def _document_needs_identity_validation(self, document_type) -> bool:
        """
        判斷文件類型是否需要進行身份驗證
        
        需要驗證的類型：
        - TRIPLE_INVOICE (三聯式發票)
        - ELECTRONIC_INVOICE (電子發票) 
        - 其他可能的發票類型
        
        不需要驗證的類型：
        - HSR_TICKET (高鐵票券)
        - GENERAL_RECEIPT (一般收據)
        - UNKNOWN (未知類型)
        - 其他收據類型
        """
        if not document_type:
            return False  # 未知類型預設不需要驗證
        
        # 需要身份驗證的文件類型
        validation_required_types = {
            'TRIPLE_INVOICE',    # 三聯式發票
            'ELECTRONIC_INVOICE' # 電子發票
        }
        
        document_type_value = document_type.value if hasattr(document_type, 'value') else str(document_type)
        return document_type_value.upper() in validation_required_types
        
    def _extract_information(self, document, document_type: DocumentType):
        """擷取資訊"""
        extractor = ExtractorFactory.create_extractor(document_type)
        return extractor.extract(document, document_type)
    
    def _find_supported_files(self, folder_path: str) -> List[str]:
        """找出資料夾中所有支援的文件"""
        supported_files = []
        
        # 合併支援的格式
        supported_extensions = (
            settings.processing.supported_image_formats + 
            settings.processing.supported_document_formats
        )
        
        for file_path in Path(folder_path).rglob("*"):
            if file_path.is_file():
                ext = file_path.suffix.lower().lstrip(".")
                if ext in supported_extensions:
                    supported_files.append(str(file_path))
        
        return sorted(supported_files)