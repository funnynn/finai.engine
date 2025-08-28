"""
會計傳票生成器
整合自原有的 output_word.py 邏輯，使用 Document AI 分析結果生成會計傳票
"""
import os
import re
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Any
import pandas as pd

from docx import Document
from docx.shared import Inches, Pt
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement

from src.core.data_models import ProcessedDocument
from src.report_generators.base_generator import BaseReportGenerator

class VoucherGenerator(BaseReportGenerator):
    """會計傳票生成器"""
    
    def __init__(self, company_name: str = "和新管理顧問有限公司"):
        self.company_name = company_name
        self.invoices_per_voucher = 6  # 每張傳票包含的發票數量
    
    def generate(self, documents: List[ProcessedDocument], output_path: str = None) -> str:
        """
        生成會計傳票 Word 文件
        
        Args:
            documents: 處理完成的文件列表
            output_path: 輸出路徑（可選）
            
        Returns:
            str: 生成的傳票文件路徑
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"accounting_voucher_{timestamp}.docx"
        
        # 準備傳票數據
        voucher_data = self._prepare_voucher_data(documents)
        
        if not voucher_data:
            raise ValueError("沒有找到可用於生成傳票的發票數據")
        
        # 生成 Word 文件
        self._generate_word_document(voucher_data, output_path)
        
        return output_path
    
    def _prepare_voucher_data(self, documents: List[ProcessedDocument]) -> List[Dict]:
        """準備傳票數據"""
        voucher_data = []
        
        for doc in documents:
            if not doc.extracted_data or not doc.validation_result.is_valid:
                continue
            
            # 提取發票資訊
            data = doc.extracted_data
            
            # 從檔案名稱或內容中提取發票號碼（如果沒有的話）
            raw_invoice_number = data.invoice_number or self._extract_invoice_number_from_filename(doc.file_path)
            # 去除發票號碼中的所有空白字符（包括空格、製表符等）
            invoice_number = ''.join(raw_invoice_number.split()) if raw_invoice_number else ''
                        
            # 處理日期格式
            invoice_date = data.date
            if invoice_date:
                try:
                    # 將 ISO 格式轉為 datetime
                    date_obj = datetime.fromisoformat(invoice_date)
                    formatted_date = date_obj.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    formatted_date = invoice_date
            else:
                formatted_date = ""
            
            # 處理期別（從日期推導）
            period = self._generate_period_from_date(invoice_date) if invoice_date else ""
            
            # 處理公司名稱
            company_name = data.seller_name or "未知公司"
            
            # 處理項目描述
            item_desc = data.item or "商品/服務"
            
            # 處理金額 - 支援從總金額回推銷售額和稅額
            if data.sales_amount and data.tax_amount:
                # 情況1: 已有銷售額和稅額
                sales_amount = data.sales_amount
                tax_amount = data.tax_amount
                total_amount = sales_amount + tax_amount
            elif data.amount:
                # 情況2: 只有總金額，需要回推
                total_amount = data.amount
                # 銷售金額 = 總金額 / 1.05 (四捨五入到整數)
                sales_amount = round(total_amount / 1.05)
                # 稅額 = 總金額 - 銷售金額
                tax_amount = total_amount - sales_amount
            else:
                # 情況3: 沒有任何金額資訊
                sales_amount = 0
                tax_amount = 0
                total_amount = 0
            
            voucher_entry = {
                "發票號碼": invoice_number,
                "開立時間": formatted_date,
                "期別": period,
                "格式": "07",  # 預設格式
                "隨機碼": "",  # 從原始資料中提取或留空
                "公司名稱": company_name,
                "賣方統編": data.seller_tax_id or "",
                "買方統編": data.buyer_tax_id or "",
                "商品": item_desc,
                "銷售金額": sales_amount,
                "稅額": tax_amount,
                "總計": total_amount,
                "日期": invoice_date.split('T')[0] if 'T' in (invoice_date or '') else invoice_date  # 只保留日期部分
            }
            
            voucher_data.append(voucher_entry)
        
        return voucher_data
    
    def _extract_invoice_number_from_filename(self, file_path: str) -> str:
        """從檔案名稱中提取發票號碼"""
        filename = os.path.basename(file_path)
        
        # 嘗試匹配各種發票號碼格式
        patterns = [
            r'[A-Z]{2}\d{8}',  # 標準電子發票格式 AB12345678
            r'\d{8}',          # 8位數字
        ]
        
        for pattern in patterns:
            match = re.search(pattern, filename)
            if match:
                return match.group(0)
        
        return ""
    
    def _generate_period_from_date(self, date_str: str) -> str:
        """從日期生成期別"""
        try:
            if 'T' in date_str:
                date_str = date_str.split('T')[0]
            
            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            roc_year = date_obj.year - 1911
            
            # 計算雙月期別
            if date_obj.month <= 2:
                period = "01-02月"
            elif date_obj.month <= 4:
                period = "03-04月"
            elif date_obj.month <= 6:
                period = "05-06月"
            elif date_obj.month <= 8:
                period = "07-08月"
            elif date_obj.month <= 10:
                period = "09-10月"
            else:
                period = "11-12月"
            
            return f"{roc_year:03d}年{period}"
        except:
            return ""
    
    def _generate_word_document(self, voucher_data: List[Dict], output_path: str):
        """生成 Word 傳票文件"""
        # 轉換為 DataFrame 以便分組處理
        df = pd.DataFrame(voucher_data)
        
        if df.empty:
            raise ValueError("沒有有效的傳票數據")
        
        # 按日期分組
        df['日期'] = df['日期'].fillna('')
        date_groups = df.groupby('日期')
        
        # 創建新文件
        doc = Document()
        self._setup_document_style(doc)
        
        voucher_count = 0
        
        for date, group in date_groups:
            if not date:  # 跳過空日期
                continue
                
            print(f"處理日期 {date}，共 {len(group)} 筆發票")
            
            total_invoices = len(group)
            vouchers_needed = (total_invoices + self.invoices_per_voucher - 1) // self.invoices_per_voucher
            
            for voucher_seq in range(vouchers_needed):
                voucher_count += 1
                
                if voucher_count > 1:
                    doc.add_page_break()
                
                start_idx = voucher_seq * self.invoices_per_voucher
                end_idx = min(start_idx + self.invoices_per_voucher, total_invoices)
                current_invoices = group.iloc[start_idx:end_idx]
                
                self._create_voucher_page(doc, current_invoices, date, voucher_seq + 1)
        
        # 儲存文件
        doc.save(output_path)
        print(f"傳票生成完成！總共生成 {voucher_count} 張傳票")
        print(f"檔案已儲存為：{output_path}")
    
    def _setup_document_style(self, doc: Document):
        """設定文件樣式"""
        style = doc.styles["Normal"]
        style.font.name = "標楷體"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        style.font.size = Pt(12)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(3)
    
    def _create_voucher_page(self, doc: Document, invoices: pd.DataFrame, date: str, voucher_seq: int):
        """創建單張傳票頁面"""
        voucher_number = self._generate_voucher_number(date, voucher_seq)
        roc_year, month, day = self._format_chinese_date(date)
        
        print(f"  生成傳票 {voucher_number}，日期 {roc_year} 年 {month} 月 {day} 日，包含 {len(invoices)} 筆發票")
        
        # 建立表頭
        self._create_header_table(doc, roc_year, month, day, voucher_number)
        
        # 建立主表格
        self._create_main_table(doc, invoices, roc_year, month)
    
    def _create_header_table(self, doc: Document, roc_year: str, month: str, day: str, voucher_number: str):
        """創建表頭"""
        header_table = doc.add_table(rows=3, cols=3)
        header_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        header_table.autofit = False
        
        col_widths = [Inches(2.0), Inches(3.0), Inches(1.5)]
        for col, width in zip(header_table.columns, col_widths):
            for cell in col.cells:
                cell.width = width
        
        # 公司名稱
        company_cell = header_table.cell(0, 0)
        company_cell.merge(header_table.cell(0, 2))
        p1 = company_cell.paragraphs[0]
        p1.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        run1 = p1.add_run(self.company_name)
        run1.font.size = Pt(16)
        run1.font.name = "標楷體"
        run1._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        
        # 傳票標題
        title_cell = header_table.cell(1, 0)
        title_cell.merge(header_table.cell(1, 2))
        p2 = title_cell.paragraphs[0]
        p2.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        run2 = p2.add_run("現 金 支 出 傳 票")
        run2.font.size = Pt(16)
        run2.font.name = "標楷體"
        run2._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        self._add_horizontal_line(p2)
        
        # 日期和編號行
        p_left_blank = header_table.cell(2, 0).paragraphs[0]
        p_left_blank.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        p_left_blank.add_run("")
        
        cell_mid = header_table.cell(2, 1)
        p3 = cell_mid.paragraphs[0]
        p3.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        run3 = p3.add_run(f"中華民國 {roc_year} 年 {month} 月 {day} 日")
        run3.font.size = Pt(12)
        run3.font.name = "標楷體"
        run3._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        
        cell_right = header_table.cell(2, 2)
        p4 = cell_right.paragraphs[0]
        p4.alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        run4 = p4.add_run(f"編號：{voucher_number}")
        run4.font.size = Pt(12)
        run4.font.name = "標楷體"
        run4._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
    
    def _create_main_table(self, doc: Document, invoices: pd.DataFrame, roc_year: str, month: str):
        """創建主要傳票表格"""
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        table.autofit = False
        
        col_widths = [Inches(1.5), Inches(3.0), Inches(1.0), Inches(1.0)]
        for j in range(4):
            for cell in table.columns[j].cells:
                cell.width = col_widths[j]
        
        # 表頭
        headers = ["會計項目", "摘　　要", "借方金額", "貸方金額"]
        hdr_cells = table.rows[0].cells
        for j in range(4):
            hdr_cells[j].text = headers[j]
            hdr_cells[j].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.CENTER        
        
        # 處理發票資料
        rows_post_fee = []
        rows_input_tax = []
        current_voucher_total = 0
        
        for _, invoice in invoices.iterrows():
            print(f"發票資料: {dict(invoice)}")
    
            # 直接使用原始數值進行計算
            raw_sales_amount = invoice.get("銷售金額", 0)
            raw_tax_amount = invoice.get("稅額", 0)
            
            # 格式化顯示用的金額
            sales_amount = self._format_amount(raw_sales_amount)
            tax_amount = self._format_amount(raw_tax_amount)

            print(f"原始銷售額: {invoice.get('銷售金額')}")
            print(f"格式化後銷售金額: {sales_amount}")
            print(f"原始稅額: {invoice.get('稅額')}")
            print(f"格式化後稅額: {tax_amount}")
            
            try:
                sales_val = int(float(raw_sales_amount)) if raw_sales_amount else 0
                tax_val = int(float(raw_tax_amount)) if raw_tax_amount else 0
                current_voucher_total += sales_val + tax_val
                print(f"當前傳票合計: {current_voucher_total}")
            except:
                pass
            
            rows_post_fee.append((sales_amount,))  # 顯示用的格式化金額
            tax_month_str = self._get_next_odd_month_str(roc_year, month)
            rows_input_tax.append((tax_month_str, tax_amount))  # 顯示用的格式化金額
            
        # 寫入郵電費
        for amount_tuple in rows_post_fee:
            r1 = table.add_row().cells
            r1[0].text = "郵電費"
            r1[1].text = "電信費"
            r1[2].text = amount_tuple[0]
            r1[3].text = ""
            r1[2].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        
        # 寫入進項稅額
        for tax_month_str, tax_amount in rows_input_tax:
            r2 = table.add_row().cells
            r2[0].text = "進項稅額"
            r2[1].text = f"{tax_month_str};營業稅"
            r2[2].text = tax_amount
            r2[3].text = ""
            r2[2].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        
        # 添加空白行
        current_rows = len(table.rows)
        target_rows = 12
        while current_rows < target_rows - 1:
            empty_row = table.add_row().cells
            for j in range(4):
                empty_row[j].text = ""
            current_rows += 1
        
        # 合計行
        r_sum = table.add_row().cells
        r_sum[0].merge(r_sum[1])
        r_sum[0].text = "合　　　　計"
        r_sum[0].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        r_sum[2].text = self._format_amount(current_voucher_total)
        r_sum[3].text = ""
        r_sum[2].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        
        # 簽核欄
        self._add_signature_row(table)
        
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    def _add_signature_row(self, table):
        """添加簽核欄"""
        sign_row = table.add_row()
        sign_row.cells[0].merge(sign_row.cells[1]).merge(sign_row.cells[2]).merge(sign_row.cells[3])
        
        p = sign_row.cells[0].paragraphs[0]
        p.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        
        p_text = "  核准\t 會計\t 覆核\t 出納\t 登帳\t 製單"
        run = p.add_run(p_text)
        run.font.size = Pt(12)
        run.font.name = "標楷體"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        
        tab_stops = p.paragraph_format.tab_stops
        for i in range(1, 6):
            tab_stops.add_tab_stop(Inches(i * 1.1))
    
    def _generate_voucher_number(self, date_str: str, sequence: int) -> str:
        """根據日期生成傳票編號"""
        try:
            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            month = date_obj.month
            day = date_obj.day
            voucher_num = f"{month:02d}{day:02d}{sequence:03d}"
            return voucher_num
        except:
            return f"0101{sequence:03d}"
    
    def _format_chinese_date(self, date_str: str) -> tuple:
        """將日期轉換為中文格式（使用新的格式化器）"""
        from utils.date_formatter import DateFormatter
        
        try:
            return DateFormatter.format_for_voucher_header(date_str)
        except:
            return "114", "01", "01"

    def _get_next_odd_month_str(self, roc_year: str, month: str) -> str:
        """取得下一個奇數月字串（使用新的格式化器）"""
        from utils.date_formatter import DateFormatter
        
        try:
            # 重建日期字串
            year_int = int(roc_year) + 1911
            month_int = int(month)
            date_str = f"{year_int}-{month_int:02d}-01"
            
            return DateFormatter.format_for_tax_summary(date_str)
        except:
            return "11401"
        
    def _format_amount(self, amount) -> str:
        """格式化金額"""
        try:
            if amount is None or amount == "" or amount == 0:
                return ""
            
            # 添加除錯輸出
            print(f"格式化金額輸入: {amount}, 類型: {type(amount)}")
            
            # 處理字串格式的金額
            if isinstance(amount, str):
                amount = amount.replace(',', '').replace('$', '').replace('NT', '').strip()
            
            amount_val = int(float(str(amount)))
            result = f"{amount_val:,}"
            
            print(f"格式化金額結果: {result}")
            return result
        except Exception as e:
            print(f"金額格式化失敗: {amount} - {e}")
            return ""
    
    def _add_horizontal_line(self, paragraph):
        """添加水平分隔線"""
        p = paragraph._element
        pPr = p.get_or_add_pPr()
        pBdr = OxmlElement('w:pBdr')
        bottom = OxmlElement('w:bottom')
        bottom.set(qn('w:val'), 'single')
        bottom.set(qn('w:sz'), '18')
        bottom.set(qn('w:space'), '1')
        bottom.set(qn('w:color'), 'auto')
        pBdr.append(bottom)
        pPr.append(pBdr)