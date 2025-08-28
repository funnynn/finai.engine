"""
智能會計傳票生成器
根據會計科目對照表生成正確的借貸傳票
"""
import os
import logging
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Any, Tuple
import pandas as pd
from dataclasses import dataclass

from docx import Document
from docx.shared import Inches, Pt
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement

from src.core.data_models import ProcessedDocument
from src.report_generators.base_generator import BaseReportGenerator
from src.processors.accounting_mapper import AccountingMapper, AccountingMapping
from config.settings import settings

@dataclass
class VoucherEntry:
    """傳票分錄"""
    account_name: str          # 會計科目名稱
    summary: str               # 摘要
    debit_amount: float        # 借方金額
    credit_amount: float       # 貸方金額
    source_info: str          # 來源資訊（除錯用）

class SmartVoucherGenerator(BaseReportGenerator):
    """智能會計傳票生成器"""
    
    def __init__(self, company_name: str = None, company_id: str = None):
        # 從設定讀取公司資訊
        self.company_name = company_name or settings.voucher.default_company_name
        self.company_id = company_id or os.getenv("DEFAULT_COMPANY_ID", "24948048")
        self.invoices_per_voucher = settings.voucher.invoices_per_voucher
        
        # 初始化會計科目對照器
        self.accounting_mapper = AccountingMapper()
        
        logging.info(f"智能傳票生成器初始化: 公司={self.company_name}, 統編={self.company_id}")
    
    def generate(self, documents: List[ProcessedDocument], output_path: str = None) -> str:
        """生成智能會計傳票"""
        logging.info(f"開始生成智能傳票..")
        
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"{self.company_name}_{timestamp}.docx"
    
        # 過濾出通過身份驗證且有效的文件
        valid_documents = [
            doc for doc in documents 
            if (doc.extracted_data and 
                doc.validation_result.is_valid and 
                not any('身份驗證失敗' in error for error in doc.errors))
        ]
        
        logging.info(f"總文件數: {len(documents)}, 通過身份驗證: {len(valid_documents)}")
        
        if not valid_documents:
            skipped_count = len(documents) - len(valid_documents)
            if skipped_count > 0:
                logging.warning(f"所有 {skipped_count} 個文件都因身份驗證失敗而跳過處理")
                raise ValueError(f"沒有找到與登入者({self.company_name})相關的收據，共跳過 {skipped_count} 個文件")
            else:
                raise ValueError("沒有找到可用於生成傳票的發票數據")
        
        # 準備傳票數據
        voucher_data = self._prepare_smart_voucher_data(valid_documents)
        
        if not voucher_data:
            raise ValueError("沒有找到可用於生成傳票的發票數據")
        
        # 生成 Word 文件
        self._generate_word_document(voucher_data, output_path)
        
        return output_path
    
    def _prepare_smart_voucher_data(self, documents: List[ProcessedDocument]) -> List[Dict]:
        """準備智能傳票數據"""
        voucher_data = []
        
        for doc in documents:
            if not doc.extracted_data or not doc.validation_result.is_valid:
                continue
            
            data = doc.extracted_data
            
            # 判斷交易角色
            is_buyer = self._determine_transaction_role(data)
            logging.info(f"判斷交易角色: {is_buyer}")            
            
            # 智能匹配會計科目
            mapping = self._get_accounting_mapping_with_debug(data, is_buyer, doc.document_type)
            logging.info(f"智能匹配會計科目: {mapping}")        
            
            logging.info(f"data: {data}")        
            # 處理金額和稅額
            sales_amount, tax_amount, total_amount = self._calculate_amounts(data) 
            
            # 生成傳票分錄
            entries = self._create_voucher_entries(mapping, sales_amount, tax_amount, data, is_buyer)
            
            voucher_entry = {
                "發票號碼": ''.join((data.invoice_number or '').split()),
                "開立時間": self._format_datetime(data.date),
                "期別": self._generate_period_from_date(data.date) if data.date else "",
                "格式": "07",
                "隨機碼": "",
                "公司名稱": data.seller_name or "未知公司",
                "賣方統編": data.seller_tax_id or "",
                "買方統編": data.buyer_tax_id or "",
                "商品": data.item or "商品/服務",
                "日期": data.date.split('T')[0] if data.date and 'T' in data.date else data.date,
                "entries": entries,  # 智能分錄
                "total_debit": sum(e.debit_amount for e in entries),
                "total_credit": sum(e.credit_amount for e in entries),
                "is_buyer": is_buyer,
                "mapping_info": f"匹配方式: {mapping.matched_by}, 匹配值: {mapping.matched_value}"
            }
            logging.info(f"傳票內容: {voucher_entry}")       
            
            voucher_data.append(voucher_entry)
            
            # 除錯輸出
            logging.info(f"智能傳票數據: {voucher_entry['發票號碼']}")
            logging.info(f"  角色: {'買方' if is_buyer else '賣方'}")
            logging.info(f"  會計科目: {mapping.account_name}")
            logging.info(f"  摘　　要: {mapping.matched_value}")
            logging.info(f"  借方合計: {voucher_entry['total_debit']}, 貸方合計: {voucher_entry['total_credit']}")
        
        return voucher_data
    
    def _determine_transaction_role(self, data) -> bool:
        """判斷交易角色：True=買方，False=賣方"""
        # 檢查買方資訊是否為登入者
        if data.buyer_name and self.company_name:
            if self.company_name in data.buyer_name:
                return True
        
        if data.buyer_tax_id and self.company_id:
            if self.company_id in data.buyer_tax_id:
                return True
        
        # 檢查賣方資訊是否為登入者
        if data.seller_name and self.company_name:
            if self.company_name in data.seller_name:
                return False
        
        if data.seller_tax_id and self.company_id:
            if self.company_id in data.seller_tax_id:
                return False
        
        # 預設為買方（收到別人開的發票）
        return True
    
    def _get_accounting_mapping_with_debug(self, data, is_buyer: bool, document_type=None) -> AccountingMapping:
        """取得會計科目對照"""
        if is_buyer:
            # 買方：根據賣方名稱和項目匹配
            seller_name = data.seller_name or ""
            item_name = data.item or ""
        else:
            # 賣方：根據買方名稱和項目匹配
            seller_name = data.buyer_name or ""
            item_name = data.item or ""
        
        mapping = self.accounting_mapper.find_accounting_mapping(seller_name, item_name, document_type)
        
        if mapping is None:
            # 使用預設現金科目
            mapping = self.accounting_mapper._get_default_cash_mapping()
        
        return mapping
    
    def _calculate_amounts(self, data) -> Tuple[float, float, float]:        
        """計算銷售額、稅額和總金額"""
        
        print(f"sales_amount: {data.sales_amount}")
        print(f"tax_amount: {data.tax_amount}")
        
        if data.sales_amount and data.tax_amount:
            sales_amount = data.sales_amount
            tax_amount = data.tax_amount
            total_amount = sales_amount + tax_amount
        elif data.amount:
            total_amount = data.amount
            sales_amount = round(total_amount / 1.05)
            tax_amount = total_amount - sales_amount
        else:
            sales_amount = tax_amount = total_amount = 0
        
        return sales_amount, tax_amount, total_amount
    
    def _create_voucher_entries(self, mapping: AccountingMapping, sales_amount: float, 
                              tax_amount: float, data, is_buyer: bool) -> List[VoucherEntry]:
        """創建傳票分錄"""
        entries = []
                
        if is_buyer:
            # 買方：找借方科目
            if mapping.debit_credit == '借':
                debit_amount = sales_amount
                credit_amount = 0
            else:
                # 如果找到的是貸方科目，預設使用借方
                debit_amount = sales_amount
                credit_amount = 0
        else:
            # 賣方：找貸方科目
            if mapping.debit_credit == '貸':
                debit_amount = 0
                credit_amount = sales_amount
            else:
                # 如果找到的是借方科目，預設使用貸方
                debit_amount = 0
                credit_amount = sales_amount
                
        if mapping.matched_by == 'item':
            # 如果是透過關鍵字(項目)匹配，使用匹配到的關鍵字作為摘要
            summary = mapping.matched_value
        elif mapping.matched_by == 'seller_name':
            # 如果是透過廠商名稱匹配，使用對照表中的摘要
            if is_buyer:
                summary = mapping.buyer_summary or "支出"
            else:
                summary = mapping.seller_summary or "收入"
        else:
            # 預設情況
            if is_buyer:
                summary = mapping.buyer_summary or "支出"
            else:
                summary = mapping.seller_summary or "收入"
                
        summary = self._process_summary_template(summary, data, is_buyer)
        
        main_entry = VoucherEntry(
            account_name=mapping.account_name,
            summary=summary,
            debit_amount=debit_amount,
            credit_amount=credit_amount,
            source_info=f"主科目-{mapping.matched_by}"
        )
        entries.append(main_entry)
        
        # 進項稅額分錄（如果有稅額且為買方）
        if tax_amount > 0 and is_buyer:
            tax_summary = self._get_tax_summary(mapping, is_buyer, '進項稅額摘要')                
            tax_summary = self._process_summary_template(tax_summary, data, is_buyer)
            tax_entry = VoucherEntry(
                account_name='進項稅額',
                summary=tax_summary,
                debit_amount=tax_amount,
                credit_amount=0,
                source_info="稅額"
            )
            entries.append(tax_entry)
        
        # 銷項稅額分錄（如果有稅額且為賣方）
        elif tax_amount > 0 and not is_buyer:
            tax_summary = self._get_tax_summary(mapping, is_buyer, '銷項稅額摘要')                
            tax_summary = self._process_summary_template(tax_summary, data, is_buyer)
            tax_entry = VoucherEntry(
                account_name='銷項稅額',
                summary=tax_summary,
                debit_amount=0,
                credit_amount=tax_amount,
                source_info="稅額"
            )
            entries.append(tax_entry)
                
        # # 現金分錄（平衡借貸）
        # total_debit = sum(e.debit_amount for e in entries)
        # total_credit = sum(e.credit_amount for e in entries)
        # cash_amount = abs(total_debit - total_credit)
        
        # if cash_amount > 0:
        #     if total_debit > total_credit:
        #         # 需要貸方現金
        #         cash_entry = VoucherEntry(
        #             account_name='現金',
        #             summary='現金支出',
        #             debit_amount=0,
        #             credit_amount=cash_amount,
        #             source_info="平衡分錄"
        #         )
        #     else:
        #         # 需要借方現金
        #         cash_entry = VoucherEntry(
        #             account_name='現金',
        #             summary='現金收入',
        #             debit_amount=cash_amount,
        #             credit_amount=0,
        #             source_info="平衡分錄"
        #         )
        #     entries.append(cash_entry)
        
        return entries
    
    def _generate_word_document(self, voucher_data: List[Dict], output_path: str):
        """生成 Word 傳票文件"""
        df = pd.DataFrame(voucher_data)
        
        if df.empty:
            raise ValueError("沒有有效的傳票數據")
        
        # 按日期分組
        df['日期'] = df['日期'].fillna('')
        valid_df = df[df['日期'] != '']
        
        if valid_df.empty:
            logging.warning("沒有有效的日期資料，使用所有記錄")
            valid_df = df
            # 為沒有日期的記錄設定今天的日期
            today = datetime.now().strftime("%Y-%m-%d")
            valid_df['日期'] = today
        
        date_groups = valid_df.groupby('日期')
        
        # 創建新文件
        doc = Document()
        self._setup_document_style(doc)
        
        voucher_count = 0
        
        for date, group in date_groups:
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
                
                self._create_smart_voucher_page(doc, current_invoices, date, voucher_seq + 1)
        
        # 儲存文件
        doc.save(output_path)
        print(f"智能傳票生成完成！總共生成 {voucher_count} 張傳票")
        print(f"檔案已儲存為：{output_path}")
    
    def _create_smart_voucher_page(self, doc: Document, invoices: pd.DataFrame, date: str, voucher_seq: int):
        """創建智能傳票頁面"""
        voucher_number = self._generate_voucher_number(date, voucher_seq)
        roc_year, month, day = self._format_chinese_date(date)
        
        print(f"  生成智能傳票 {voucher_number}，日期 {roc_year} 年 {month} 月 {day} 日，包含 {len(invoices)} 筆發票")
        
        # 建立表頭
        self._create_header_table(doc, roc_year, month, day, voucher_number)
        
        # 建立智能主表格
        self._create_smart_main_table(doc, invoices)
    
    def _create_smart_main_table(self, doc: Document, invoices: pd.DataFrame):
        """創建智能主要傳票表格"""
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
        
        total_debit = 0
        total_credit = 0
        
        # 處理每張發票的智能分錄
        for _, invoice in invoices.iterrows():
            print(f"智能處理發票: {invoice.get('發票號碼', 'Unknown')}")
            print(f"  {invoice.get('mapping_info', '')}")
            
            entries = invoice.get('entries', [])
            
            for entry in entries:
                row = table.add_row().cells
                row[0].text = entry.account_name
                row[1].text = entry.summary
                row[2].text = self._format_amount(entry.debit_amount) if entry.debit_amount > 0 else ""
                row[3].text = self._format_amount(entry.credit_amount) if entry.credit_amount > 0 else ""
                
                # 設定金額欄位右對齊
                row[2].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
                row[3].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
                
                total_debit += entry.debit_amount
                total_credit += entry.credit_amount
                
                print(f"    {entry.account_name}: 借方={entry.debit_amount}, 貸方={entry.credit_amount}")
        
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
        r_sum[2].text = self._format_amount(total_debit)
        r_sum[3].text = self._format_amount(total_credit)
        r_sum[2].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        r_sum[3].paragraphs[0].alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        
        # 檢查借貸平衡
        if abs(total_debit - total_credit) > 0.01:
            logging.warning(f"借貸不平衡: 借方={total_debit}, 貸方={total_credit}, 差額={abs(total_debit - total_credit)}")
        else:
            logging.info(f"借貸平衡: 借方={total_debit}, 貸方={total_credit}")
        
        # 簽核欄
        self._add_signature_row(table)
        
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # ... 其他輔助方法（從原有的 VoucherGenerator 複製和調整）
    def _setup_document_style(self, doc: Document):
        """設定文件樣式"""
        style = doc.styles["Normal"]
        style.font.name = "標楷體"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        style.font.size = Pt(12)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(3)
    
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
        run2 = p2.add_run("會 計 傳 票")
        run2.font.size = Pt(16)
        run2.font.name = "標楷體"
        run2._element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
        self._add_horizontal_line(p2)
        
        # 日期和編號行
        p_left_blank = header_table.cell(2, 0).paragraphs[0]
        p_left_blank.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        p_left_blank.add_run("")
        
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
        run2 = p2.add_run("會 計 傳 票")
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
        """將日期轉換為中文格式"""
        try:
            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            month = f"{date_obj.month:02d}"
            day = f"{date_obj.day:02d}"
            roc_year = date_obj.year - 1911
            return str(roc_year), month, day
        except:
            return "113", "01", "01"
    
    def _format_datetime(self, date_str: str) -> str:
        """格式化日期時間"""
        if not date_str:
            return ""
        try:
            if 'T' in date_str:
                date_obj = datetime.fromisoformat(date_str)
            else:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            return date_obj.strftime("%Y-%m-%d %H:%M:%S")
        except:
            return date_str
    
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
    
    def _format_amount(self, amount) -> str:
        """格式化金額"""
        try:
            if amount is None or amount == "" or amount == 0:
                return ""
            
            amount_val = int(float(str(amount)))
            return f"{amount_val:,}"
        except:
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
        
    def _process_summary_template(self, summary: str, data, is_buyer: bool) -> str:
        """處理摘要模板，替換佔位符為實際值"""
        if not summary or summary == 'nan':
            return "支出" if is_buyer else "收入"
        
        # 取得實際的買方和賣方名稱
        buyer_name = data.buyer_name or "買方"
        seller_name = data.seller_name or "賣方"
        
        # 取得發票號碼
        invoice_number = data.invoice_number or ""
        
        # 取得民國年月
        roc_year_month = self._get_roc_year_month(data.date)
        
        # 替換模板中的佔位符
        processed_summary = summary.replace("(買方)", f"({buyer_name})")
        processed_summary = processed_summary.replace("(賣方)", f"({seller_name})")
        processed_summary = processed_summary.replace("(發票編號)", f"{invoice_number}")
        processed_summary = processed_summary.replace("(收據民國年月下一個奇數年月)", f"{roc_year_month}")
        
        return processed_summary
        
    def _get_tax_summary(self, mapping: AccountingMapping, is_buyer: bool, tax_column: str) -> str:
        """取得稅額摘要"""
        # 從對照表中找對應的稅額摘要欄位
        if hasattr(mapping, 'tax_summary_data') and mapping.tax_summary_data:
            tax_summary = mapping.tax_summary_data.get(tax_column, '')
            if tax_summary and tax_summary != 'nan':
                return tax_summary
        
        # 預設摘要
        return f"營業稅"
    
    def _get_roc_year_month(self, date_str: str) -> str:
        """取得民國年月格式，使用 DateFormatter"""
        if not date_str:
            return "11401"  # 預設值
        
        try:
            from utils.date_formatter import DateFormatter
            return DateFormatter.format_for_tax_summary(date_str)
        except Exception as e:
            logging.warning(f"格式化民國年月失敗: {e}")
            return "11401"  # 預設值