from typing import Dict, Type
from .base_generator import BaseReportGenerator
from .summary_generator import SummaryReportGenerator
from .excel_generator import ExcelReportGenerator
from .smart_voucher_generator import SmartVoucherGenerator
from .pdf_voucher_generator import PDFVoucherGenerator

class ReportGeneratorFactory:
    """報表生成器工廠"""
    
    _generators: Dict[str, Type[BaseReportGenerator]] = {
        'summary': SummaryReportGenerator,
        'excel': ExcelReportGenerator,
        'detailed': ExcelReportGenerator,
        'voucher': SmartVoucherGenerator,           # 新增
        'voucher_docx': SmartVoucherGenerator,      # Word 格式傳票
        'voucher_pdf': PDFVoucherGenerator,    # PDF 格式傳票
    }
    
    @classmethod
    def create_generator(cls, report_type: str, **kwargs) -> BaseReportGenerator:
        """創建報表生成器"""
        if report_type not in cls._generators:
            raise ValueError(f"不支援的報表類型: {report_type}")
        
        generator_class = cls._generators[report_type]
        return generator_class(**kwargs)
    
    @classmethod
    def register_generator(cls, report_type: str, generator_class: Type[BaseReportGenerator]):
        """註冊新的報表生成器"""
        cls._generators[report_type] = generator_class
    
    @classmethod
    def create_voucher_generator(cls, company_name: str = "和新管理顧問有限公司", 
                               format: str = "docx") -> BaseReportGenerator:
        """創建傳票生成器的便利方法"""
        if format.lower() == "pdf":
            return PDFVoucherGenerator(company_name)
        else:
            return SmartVoucherGenerator(company_name)