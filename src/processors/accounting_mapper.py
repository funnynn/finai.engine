"""
會計科目對照處理器
根據 AI會計項目對照表 進行智能會計科目匹配
"""
import os
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

@dataclass
class AccountingMapping:
    """會計科目對照結果"""
    account_code: str          # 會計項目代碼
    account_name: str          # 會計項目名稱
    debit_credit: str          # 借/貸
    buyer_summary: str         # 買方摘要
    seller_summary: str        # 賣方摘要
    matched_by: str           # 匹配方式：seller_name 或 item
    matched_value: str        # 匹配的值
    tax_summary_data: Dict = None  # 稅額摘要資料

class AccountingMapper:
    """會計科目對照器"""
    
    def __init__(self, mapping_file: str = "AI會計 項目對照表202508-6.xlsx"):
        self.mapping_file = mapping_file
        self.mapping_df = None
        self._load_mapping_table()
    
    def _load_mapping_table(self):
        """載入會計項目對照表"""
        try:
            if os.path.exists(self.mapping_file):
                # 讀取 Excel 文件
                self.mapping_df = pd.read_excel(self.mapping_file)
                
                # 確保必要的欄位存在（使用中文欄位名稱）
                required_columns = ['會計項目', '借/貸', '關鍵字', '廠商']
                missing_columns = [col for col in required_columns if col not in self.mapping_df.columns]
                
                if missing_columns:
                    logging.warning(f"會計對照表缺少欄位: {missing_columns}")
                    self.mapping_df = self._create_default_mapping()
                else:
                    # 過濾掉關鍵字和廠商都為空的行
                    self.mapping_df = self.mapping_df.dropna(subset=['關鍵字', '廠商'], how='all')
                    logging.info(f"成功載入會計對照表，共 {len(self.mapping_df)} 筆有效規則")
                    
                    # 顯示載入的資料概況
                    valid_keyword_count = self.mapping_df['關鍵字'].notna().sum()
                    valid_vendor_count = self.mapping_df['廠商'].notna().sum()
                    logging.info(f"其中有關鍵字規則 {valid_keyword_count} 筆，有廠商規則 {valid_vendor_count} 筆")
                    
            else:
                logging.warning(f"會計對照表文件不存在: {self.mapping_file}，使用預設對照")
                self.mapping_df = self._create_default_mapping()
                
        except Exception as e:
            logging.error(f"載入會計對照表失敗: {e}")
            self.mapping_df = self._create_default_mapping()
    
    def _create_default_mapping(self) -> pd.DataFrame:
        """創建預設的會計科目對照表"""
        default_mappings = [
            # 會計項目, 項目名稱, 借貸, 關鍵字, 廠商, 買方摘要, 賣方摘要
            {'會計項目': '6142', '項目名稱': '郵電費', '借/貸': '借', '關鍵字': '電費;電信費;郵費', '廠商': '台灣電力;中華電信;郵局', '買方摘要': '電信費', '賣方摘要': '電費收入'},
            {'會計項目': '1141', '項目名稱': '進項稅額', '借/貸': '借', '關鍵字': '稅額;營業稅', '廠商': '', '買方摘要': '營業稅', '賣方摘要': '銷項稅額'},
            {'會計項目': '6561', '項目名稱': '辦公費', '借/貸': '借', '關鍵字': '文具;辦公用品;影印', '廠商': '統一超商;全家;7-11', '買方摘要': '辦公用品', '賣方摘要': '商品銷售'},
            {'會計項目': '6271', '項目名稱': '旅費', '借/貸': '借', '關鍵字': '車費;交通費;高鐵;捷運;計程車', '廠商': '台灣高鐵;台北捷運;台鐵', '買方摘要': '差旅費', '賣方摘要': '運輸收入'},
            {'會計項目': '6272', '項目名稱': '膳食費', '借/貸': '借', '關鍵字': '餐費;午餐;晚餐;飲料', '廠商': '麥當勞;肯德基;星巴克', '買方摘要': '膳食費', '賣方摘要': '餐飲收入'},
            {'會計項目': '1111', '項目名稱': '現金', '借/貸': '貸', '關鍵字': '', '廠商': '', '買方摘要': '現金支出', '賣方摘要': '現金收入'},
        ]
        
        return pd.DataFrame(default_mappings)
    
    def find_accounting_mapping(self, seller_name: str, item_name: str, document_type=None) -> Optional[AccountingMapping]:
        """
        根據賣方名稱和項目名稱找出對應的會計科目（加入詳細除錯）
        
        Args:
            seller_name: 賣方名稱
            item_name: 項目名稱
            document_type: 文件類型 (新增參數)
            
        Returns:
            AccountingMapping: 匹配的會計科目資訊，沒找到返回 None
        """
        if self.mapping_df is None or self.mapping_df.empty:
            logging.warning("對照表為空，無法進行匹配")
            return None
        
        # 新增：高鐵票券自動匹配交通費
        if document_type and hasattr(document_type, 'value') and document_type.value == 'hsr_ticket':
            logging.info("    檢測到高鐵票券，自動匹配交通費科目")
            
            # 尋找包含交通費關鍵字的規則
            transport_keywords = ['高鐵']
            
            for idx, row in self.mapping_df.iterrows():
                keyword_field = str(row.get('關鍵字', '')).strip()
                account_name = str(row.get('項目名稱', '')).strip()
                
                if not keyword_field or keyword_field == 'nan' or keyword_field == 'NaN':
                    continue
                
                # 檢查是否包含交通費相關關鍵字
                keywords = [k.strip() for k in keyword_field.split(';') if k.strip()]
                for keyword in keywords:
                    if any(transport_kw in keyword for transport_kw in transport_keywords):
                        logging.info(f"    ✓ 高鐵票券匹配到交通費規則: {account_name} (關鍵字: {keyword})")
                        return self._create_mapping_from_row(row, 'hsr_ticket_auto', '高鐵票券自動匹配')
            
            # 如果沒找到交通費規則，創建預設交通費科目
            logging.info("    未找到交通費規則，使用預設交通費科目")
            return AccountingMapping(
                account_code='6271',
                account_name='交通費',
                debit_credit='借',
                buyer_summary='交通費支出',
                seller_summary='交通費收入',
                matched_by='hsr_ticket_default',
                matched_value='高鐵票券預設交通費科目',
                tax_summary_data=None
            )
        
        logging.info(f"    開始匹配 - 賣方名稱: '{seller_name}', 項目名稱: '{item_name}'")
        
        # 1. 優先用賣方名稱匹配（廠商欄位）
        seller_match = self._match_by_seller_name_with_debug(seller_name)
        if seller_match is not None:
            logging.info(f"    ✓ 賣方名稱匹配成功！")
            return seller_match
        
        # 2. 再用項目名稱匹配（關鍵字欄位）
        item_match = self._match_by_item_name_with_debug(item_name)
        if item_match is not None:
            logging.info(f"    ✓ 項目名稱匹配成功！")
            return item_match
        
        # 3. 都找不到
        logging.info(f"    ✗ 無法匹配，將使用預設現金科目")
        return None
    
    def _match_by_seller_name_with_debug(self, seller_name: str) -> Optional[AccountingMapping]:
        """根據賣方名稱匹配會計科目（加入詳細除錯）"""
        if not seller_name:
            logging.info("    賣方名稱為空，跳過廠商匹配")
            return None
        
        seller_name_clean = seller_name.strip()
        logging.info(f"    嘗試廠商匹配，賣方名稱: '{seller_name_clean}'")
        
        for idx, row in self.mapping_df.iterrows():
            vendor_keywords = str(row.get('廠商', '')).strip()
            account_code = str(row.get('會計項目', '')).strip()
            account_name = str(row.get('項目名稱', '')).strip()
            
            logging.info(f"      檢查規則{idx+1}: {account_code} {account_name}, 廠商關鍵字: '{vendor_keywords}'")
            
            if not vendor_keywords or vendor_keywords == 'nan' or vendor_keywords == 'NaN':
                logging.info(f"        跳過（廠商欄位為空）")
                continue
            
            # 廠商欄位可能包含多個關鍵字，用分號分隔
            keywords = [k.strip() for k in vendor_keywords.split(';') if k.strip()]
            logging.info(f"        分解關鍵字: {keywords}")
            
            for keyword in keywords:
                logging.info(f"        測試關鍵字 '{keyword}' 是否在 '{seller_name_clean}' 中")
                if keyword in seller_name_clean:
                    logging.info(f"        ✓ 找到匹配！關鍵字 '{keyword}' 匹配成功")
                    return self._create_mapping_from_row(row, 'seller_name', keyword)
                else:
                    logging.info(f"        ✗ 不匹配")
        
        logging.info(f"    廠商匹配失敗")
        return None
    
    def _match_by_item_name_with_debug(self, item_name: str) -> Optional[AccountingMapping]:
        """根據項目名稱匹配會計科目（加入詳細除錯）"""
        if not item_name:
            logging.info("    項目名稱為空，跳過關鍵字匹配")
            return None
        
        item_name_clean = item_name.strip()
        logging.info(f"    嘗試關鍵字匹配，項目名稱: '{item_name_clean}'")
        
        for idx, row in self.mapping_df.iterrows():
            keyword_field = str(row.get('關鍵字', '')).strip()
            account_code = str(row.get('會計項目', '')).strip()
            account_name = str(row.get('項目名稱', '')).strip()
            
            logging.info(f"      檢查規則{idx+1}: {account_name}, 項目關鍵字: '{keyword_field}'")
            
            if not keyword_field or keyword_field == 'nan' or keyword_field == 'NaN':
                logging.info(f"        跳過（關鍵字欄位為空）")
                continue
            
            # 關鍵字欄位可能包含多個關鍵字，用分號分隔
            keywords = [k.strip() for k in keyword_field.split(';') if k.strip()]
            logging.info(f"        分解關鍵字: {keywords}")
            
            for keyword in keywords:
                logging.info(f"        測試關鍵字 '{keyword}' 是否在 '{item_name_clean}' 中")
                if keyword in item_name_clean:
                    logging.info(f"        ✓ 找到匹配！關鍵字 '{keyword}' 匹配成功")
                    return self._create_mapping_from_row(row, 'item', keyword)
                else:
                    logging.info(f"        ✗ 不匹配")
        
        logging.info(f"    關鍵字匹配失敗")
        return None
    
    def _create_mapping_from_row(self, row: pd.Series, matched_by: str, matched_value: str) -> AccountingMapping:
        """從 DataFrame 行創建 AccountingMapping 物件"""
        mapping = AccountingMapping(
            account_code=str(row.get('會計項目', '')).strip(),
            account_name=str(row.get('項目名稱', '')).strip(),
            debit_credit=str(row.get('借/貸', '借')).strip(),
            buyer_summary=str(row.get('買方摘要', '')).strip(),
            seller_summary=str(row.get('賣方摘要', '')).strip(),
            matched_by=matched_by,
            matched_value=matched_value
        )
        
        # 加入稅額摘要資料
        mapping.tax_summary_data = {
            '進項稅額摘要': str(row.get('進項稅額摘要', '')).strip(),
            '銷項稅額摘要': str(row.get('銷項稅額摘要', '')).strip()
        }
        
        return mapping
    
    def _get_default_cash_mapping(self) -> AccountingMapping:
        """取得預設的現金科目"""
        return AccountingMapping(
            account_code='1111',
            account_name='現金',
            debit_credit='貸',
            buyer_summary='現金支出',
            seller_summary='現金收入',
            matched_by='default',
            matched_value='預設現金科目'
        )
    
    def get_mapping_statistics(self) -> Dict[str, int]:
        """取得對照表統計資訊"""
        if self.mapping_df is None or self.mapping_df.empty:
            return {'total': 0, 'with_keywords': 0, 'with_vendors': 0}
        
        return {
            'total': len(self.mapping_df),
            'with_keywords': self.mapping_df['關鍵字'].notna().sum(),
            'with_vendors': self.mapping_df['廠商'].notna().sum()
        }