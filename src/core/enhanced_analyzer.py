"""
在 src/core/enhanced_analyzer.py 中使用新的智能傳票生成器
"""
import os
import logging
from typing import List
from datetime import datetime
from config.settings import settings
from src.core.analyzer import ReceiptAnalyzer
from src.core.data_models import ProcessedDocument
from src.report_generators.smart_voucher_generator import SmartVoucherGenerator

class EnhancedReceiptAnalyzer(ReceiptAnalyzer):
    """增強版收據分析器，包含智能傳票生成功能"""
    
    def __init__(self, company_name: str = None, company_id: str = None):
        super().__init__()
        self.company_name = company_name or settings.voucher.default_company_name
        self.company_id = company_id or settings.voucher.default_company_id
    
    def analyze_and_generate_voucher(self, 
                                   input_path: str, 
                                   output_folder: str = "output",
                                   voucher_format: str = "docx",
                                   use_smart_mapping: bool = False) -> dict:
        """分析收據並生成智能會計傳票"""
        
        # 確保輸出資料夾存在
        os.makedirs(output_folder, exist_ok=True)
        
        # 分析文件
        if os.path.isfile(input_path):
            results = [self.analyze_single_file(input_path)]
        else:
            results = self.analyze_folder(input_path, output_folder)
        
        # 確保 results 是列表類型
        if not isinstance(results, list):
            results = [results] if results else []
            logging.warning("analyze_folder 返回非列表類型，已轉換為列表")
        
        logging.info(f"分析完成，共處理 {len(results)} 個文件")
        
        # 過濾出有效的發票數據（通過身份驗證和資料驗證）
        valid_results = []
        for r in results:
            if (r.validation_result.is_valid and 
                r.extracted_data and 
                not any('身份驗證失敗' in str(error) for error in r.errors)):
                valid_results.append(r)
        
        logging.info(f"其中 {len(valid_results)} 個文件通過身份驗證和資料驗證")
        
        if not valid_results:
            failed_count = len(results) - len(valid_results)
            identity_failed = sum(1 for r in results 
                                if any('身份驗證失敗' in str(error) for error in r.errors))
            other_failed = failed_count - identity_failed
            
            error_msg = f"沒有有效的發票數據用於生成傳票。"
            error_msg += f"身份驗證失敗: {identity_failed}個，"
            error_msg += f"其他驗證失敗: {other_failed}個"
            
            raise ValueError(error_msg)
        
        # 根據 use_smart_mapping 選擇生成器
        if use_smart_mapping:
            if voucher_format.lower() == "pdf":
                from src.report_generators.pdf_voucher_generator import PDFVoucherGenerator
                voucher_generator = PDFVoucherGenerator(self.company_name)
                voucher_ext = ".pdf"
                print("✨ 使用智能會計科目對照模式（PDF格式）")
            else:
                # 使用智能傳票生成器
                voucher_generator = SmartVoucherGenerator(self.company_name, self.company_id)
                print("✨ 使用智能會計科目對照模式")
                voucher_ext = ".docx"  # 智能模式目前只支援 docx
        else:
            # 使用原有的簡單傳票生成器
            if voucher_format.lower() == "pdf":
                from src.report_generators.pdf_voucher_generator import PDFVoucherGenerator
                voucher_generator = PDFVoucherGenerator(self.company_name)
                voucher_ext = ".pdf"
            else:
                from src.report_generators.voucher_generator import VoucherGenerator
                voucher_generator = VoucherGenerator(self.company_name)
                voucher_ext = ".docx"
            print("使用固定會計科目模式")
        
        # 生成傳票文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        voucher_path = os.path.join(output_folder, f"{self.company_name}_{timestamp}{voucher_ext}")
        
        final_voucher_path = voucher_generator.generate(valid_results, voucher_path)
        
        return {
            "analysis_results": results,
            "valid_invoices": len(valid_results),
            "total_processed": len(results),
            "voucher_path": final_voucher_path,
            "success_rate": len(valid_results) / len(results) if results else 0
        }