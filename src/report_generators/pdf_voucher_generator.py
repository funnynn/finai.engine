"""
PDF 傳票生成器（可選）
如果需要直接生成 PDF 格式的傳票
"""
from typing import List
from src.core.data_models import ProcessedDocument
from .smart_voucher_generator import SmartVoucherGenerator

class PDFVoucherGenerator(SmartVoucherGenerator):
    """PDF 傳票生成器"""
    
    def generate(self, documents: List[ProcessedDocument], output_path: str = None) -> str:
        """生成 PDF 格式的會計傳票"""
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"accounting_voucher_{timestamp}.pdf"
        
        # 先生成 Word 文件
        docx_path = output_path.replace('.pdf', '.docx')
        super().generate(documents, docx_path)
        
        # 轉換為 PDF
        try:
            from docx2pdf import convert
            convert(docx_path, output_path)
            print(f"PDF 已儲存為：{output_path}", flush=True)
            
            # 可選：刪除臨時的 Word 文件
            # os.remove(docx_path)
            
            return output_path
        except ImportError:
            print("⚠️  docx2pdf 套件未安裝，請執行：pip install docx2pdf")
            print("⚠️  或手動將 Word 文件轉換為 PDF")
            return docx_path