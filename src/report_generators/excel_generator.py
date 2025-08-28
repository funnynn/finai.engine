import os
import pandas as pd
from datetime import datetime
from typing import List, Dict
from src.core.data_models import ProcessedDocument
from .base_generator import BaseReportGenerator

class ExcelReportGenerator(BaseReportGenerator):
    """Excel報表生成器"""
    
    def generate(self, documents: List[ProcessedDocument], output_path: str = None) -> str:
        """生成Excel報表"""
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"detailed_report_{timestamp}.xlsx"
        
        # 準備數據
        data = self._prepare_data(documents)
        
        # 創建Excel文件
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # 主要數據表
            main_df = pd.DataFrame(data)
            main_df.to_excel(writer, sheet_name='收據明細', index=False)
            
            # 摘要統計表
            summary_data = self._create_summary_data(documents)
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='摘要統計', index=False)
            
            # 錯誤報告表
            error_data = self._create_error_data(documents)
            if error_data:
                error_df = pd.DataFrame(error_data)
                error_df.to_excel(writer, sheet_name='錯誤報告', index=False)
        
        return output_path
    
    def _prepare_data(self, documents: List[ProcessedDocument]) -> List[Dict]:
        """準備主要數據"""
        data = []
        for doc in documents:
            row = {
                '檔案路徑': doc.file_path,
                '檔案名稱': os.path.basename(doc.file_path),
                '文件類型': doc.document_type.value,
                '信心分數': doc.confidence_score,
                '處理時間(秒)': round(doc.processing_time, 3),
                '驗證結果': '成功' if doc.validation_result.is_valid else '失敗',
                '處理日期': doc.created_at.strftime('%Y-%m-%d %H:%M:%S')
            }
            
            # 添加擷取的數據
            if doc.extracted_data:
                row.update({
                    '總金額': doc.extracted_data.amount,
                    '銷售金額': doc.extracted_data.sales_amount,
                    '稅額': doc.extracted_data.tax_amount,
                    '日期': doc.extracted_data.date,
                    '項目': doc.extracted_data.item,
                    '賣方名稱': doc.extracted_data.seller_name,
                    '買方名稱': doc.extracted_data.buyer_name,
                    '發票號碼': doc.extracted_data.invoice_number,
                    '賣方統編': doc.extracted_data.seller_tax_id,
                    '買方統編': doc.extracted_data.buyer_tax_id
                })
            
            # 添加錯誤信息
            if doc.validation_result.errors:
                row['錯誤信息'] = '; '.join(doc.validation_result.errors)
            if doc.validation_result.warnings:
                row['警告信息'] = '; '.join(doc.validation_result.warnings)
            
            data.append(row)
        
        return data
    
    def _create_summary_data(self, documents: List[ProcessedDocument]) -> List[Dict]:
        """創建摘要統計數據"""
        from collections import Counter
        
        summary_data = []
        
        # 基本統計
        total_docs = len(documents)
        successful_docs = len([d for d in documents if d.validation_result.is_valid])
        
        summary_data.extend([
            {'統計項目': '總文件數', '數值': total_docs},
            {'統計項目': '成功處理數', '數值': successful_docs},
            {'統計項目': '失敗處理數', '數值': total_docs - successful_docs},
            {'統計項目': '成功率', '數值': f"{successful_docs/total_docs*100:.1f}%" if total_docs > 0 else "0%"}
        ])
        
        # 文件類型統計
        type_counter = Counter([doc.document_type.value for doc in documents])
        for doc_type, count in type_counter.items():
            summary_data.append({'統計項目': f'文件類型-{doc_type}', '數值': count})
        
        return summary_data
    
    def _create_error_data(self, documents: List[ProcessedDocument]) -> List[Dict]:
        """創建錯誤報告數據"""
        error_data = []
        
        for doc in documents:
            if not doc.validation_result.is_valid:
                for error in doc.validation_result.errors:
                    error_data.append({
                        '檔案名稱': os.path.basename(doc.file_path),
                        '檔案路徑': doc.file_path,
                        '錯誤類型': '錯誤',
                        '錯誤描述': error
                    })
            
            for warning in doc.validation_result.warnings:
                error_data.append({
                    '檔案名稱': os.path.basename(doc.file_path),
                    '檔案路徑': doc.file_path,
                    '錯誤類型': '警告',
                    '錯誤描述': warning
                })
        
        return error_data