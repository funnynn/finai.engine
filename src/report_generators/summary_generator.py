import json
import os
from datetime import datetime
from typing import List, Dict, Any
from collections import Counter, defaultdict
from src.core.data_models import ProcessedDocument
from .base_generator import BaseReportGenerator

class SummaryReportGenerator(BaseReportGenerator):
    """摘要報表生成器"""
    
    def generate(self, documents: List[ProcessedDocument], output_path: str = None) -> str:
        """生成摘要報表"""
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"summary_report_{timestamp}.json"
        
        summary = self._create_summary(documents)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2, default=str)
        
        return output_path
    
    def _create_summary(self, documents: List[ProcessedDocument]) -> Dict[str, Any]:
        """創建摘要統計"""
        total_docs = len(documents)
        successful_docs = [doc for doc in documents if doc.validation_result.is_valid]
        failed_docs = [doc for doc in documents if not doc.validation_result.is_valid]
        
        # 文件類型統計
        type_counter = Counter([doc.document_type.value for doc in documents])
        
        # 金額統計
        amounts = [doc.extracted_data.amount for doc in successful_docs 
                  if doc.extracted_data and doc.extracted_data.amount is not None]
        
        amount_stats = {}
        if amounts:
            amount_stats = {
                "total": sum(amounts),
                "average": sum(amounts) / len(amounts),
                "min": min(amounts),
                "max": max(amounts),
                "count": len(amounts)
            }
        
        # 日期分布統計
        date_counter = defaultdict(int)
        for doc in successful_docs:
            if doc.extracted_data and doc.extracted_data.date:
                # 按月份統計
                month = doc.extracted_data.date[:7]  # YYYY-MM
                date_counter[month] += 1
        
        # 處理時間統計
        processing_times = [doc.processing_time for doc in documents]
        time_stats = {
            "average": sum(processing_times) / len(processing_times) if processing_times else 0,
            "min": min(processing_times) if processing_times else 0,
            "max": max(processing_times) if processing_times else 0
        }
        
        # 錯誤統計
        error_counter = Counter()
        for doc in failed_docs:
            for error in doc.validation_result.errors:
                error_counter[error] += 1
        
        return {
            "generated_at": datetime.now().isoformat(),
            "overview": {
                "total_documents": total_docs,
                "successful_documents": len(successful_docs),
                "failed_documents": len(failed_docs),
                "success_rate": len(successful_docs) / total_docs if total_docs > 0 else 0
            },
            "document_types": dict(type_counter),
            "amount_statistics": amount_stats,
            "date_distribution": dict(date_counter),
            "processing_time_statistics": time_stats,
            "common_errors": dict(error_counter.most_common(10))
        }