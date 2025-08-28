import re
import logging
from typing import Dict, Any, List, Union
from dateutil import parser as dateparser
from google.cloud import documentai
from src.core.data_models import ExtractedData
from .base_extractor import BaseExtractor

class CommonExtractor(BaseExtractor):
    """通用的資料擷取器，適用於大部分收據類型"""
    
    def extract(self, document: Union[documentai.Document, List[documentai.Document.Entity]], document_type=None) -> ExtractedData:
        """從文件中擷取通用欄位"""
        if isinstance(document, documentai.Document):
            entities = document.entities
            doc = document
        else:
            entities = document
            doc = None
            
        return self._extract_from_entities(entities, doc, document_type)
    
    def _extract_from_entities(self, entities: List[documentai.Document.Entity], document=None, document_type=None) -> ExtractedData:
        """從實體列表中擷取資料"""
        # 先收集所有欄位的原始值和對應的實體
        raw_fields = {}
        entity_map = {}  # 用於儲存欄位對應的實體物件
        
        for entity in entities:
            if not hasattr(entity, 'type_') or not hasattr(entity, 'mention_text'):
                continue
                
            field_type = entity.type_.strip()
            field_value = entity.mention_text.strip()
            
            # 同欄位多值時，先收集起來
            raw_fields.setdefault(field_type, []).append(field_value)
            entity_map.setdefault(field_type, []).append(entity)
        
        # 清洗並提取各欄位
        extracted_data = ExtractedData()
        extracted_data.raw_data = raw_fields
        
        # 金額相關欄位
        if "Amount" in raw_fields:
            extracted_data.amount = self._clean_amount(raw_fields["Amount"][0])
        if "SalesAmount" in raw_fields:
            extracted_data.sales_amount = self._clean_amount(raw_fields["SalesAmount"][0])
        if "TaxAmount" in raw_fields:
            extracted_data.tax_amount = self._clean_amount(raw_fields["TaxAmount"][0])
        
        # 日期欄位 - 根據文件類型選擇邏輯
        if "Date" in raw_fields:
            date_entities = entity_map.get("Date", [])
            if (len(date_entities) > 1 and 
                document_type and 
                hasattr(document_type, 'value') and 
                document_type.value == 'hsr_ticket'):
                # 高鐵票券且有多個Date時，選擇Y座標較大的
                selected_date = self._select_date_for_hsr(date_entities)
                extracted_data.date = self._clean_date(selected_date)
                logging.info(f"高鐵票券使用位置較下方的日期: {selected_date}")
            else:
                # 一般情況，取第一個Date
                extracted_data.date = self._clean_date(raw_fields["Date"][0])        
        
        # 項目欄位
        if "item" in raw_fields:
            extracted_data.item = self._normalize_item(raw_fields["item"][0])
        
        # 賣方買方資訊
        if "SellerName" in raw_fields:
            extracted_data.seller_name = raw_fields["SellerName"][0].strip()
        if "BuyerName" in raw_fields:
            extracted_data.buyer_name = raw_fields["BuyerName"][0].strip()
        if "SellerTaxId" in raw_fields:
            extracted_data.seller_tax_id = raw_fields["SellerTaxId"][0].strip()
        if "BuyerTaxId" in raw_fields:
            extracted_data.buyer_tax_id = raw_fields["BuyerTaxId"][0].strip()
        
        # 發票號碼（處理可能的拼寫錯誤）
        if "InvoiceNumber" in raw_fields:
            extracted_data.invoice_number = raw_fields["InvoiceNumber"][0].strip()
        elif "InoviceNumner" in raw_fields:
            extracted_data.invoice_number = raw_fields["InoviceNumner"][0].strip()
        
        return extracted_data
    
    def _select_date_for_hsr(self, date_entities: List) -> str:
        """為高鐵票券選擇Y座標較大（位置較下方）的Date"""
        if not date_entities:
            return None
        
        if len(date_entities) == 1:
            return date_entities[0].mention_text
        
        # 按Y座標排序，選擇Y座標較大的（位置較下方）
        dates_with_position = []
        
        for entity in date_entities:
            y_position = self._get_entity_y_center(entity)
            dates_with_position.append({
                'text': entity.mention_text,
                'y_position': y_position
            })
            logging.info(f"Date實體: '{entity.mention_text}', Y座標: {y_position:.3f}")
        
        # 按Y座標降序排列（位置較下方的在前面）
        dates_with_position.sort(key=lambda x: x['y_position'], reverse=True)
        
        selected = dates_with_position[0]
        logging.info(f"選擇位置較下方的Date: '{selected['text']}' (Y座標: {selected['y_position']:.3f})")
        
        return selected['text']

    def _get_entity_y_center(self, entity) -> float:
        """獲取實體的Y座標中心位置"""
        if not entity.page_anchor or not entity.page_anchor.page_refs:
            return 0.0
        
        page_ref = entity.page_anchor.page_refs[0]
        if not page_ref.bounding_poly or not page_ref.bounding_poly.normalized_vertices:
            return 0.0
        
        vertices = page_ref.bounding_poly.normalized_vertices
        y_coords = [v.y for v in vertices]
        return (min(y_coords) + max(y_coords)) / 2
    
    def _clean_amount(self, txt: str) -> float:
        """清洗金額數據"""
        if txt is None:
            return None
        
        # 保留數字與一個小數點
        matches = re.findall(r"[0-9]+(?:\.[0-9]+)?", txt.replace(",", ""))
        if matches:
            try:
                return float(matches[0])
            except ValueError:
                logging.warning(f"金額轉換失敗: {txt}")
                return None
        return None
    
    def _clean_date(self, txt: str) -> str:
        """清洗日期數據（使用新的日期格式化器）"""
        if not txt:
            return None
        
        from utils.date_formatter import DateFormatter
        
        # 使用日期格式化器解析
        date_obj = DateFormatter.parse_date(txt)
        logging.warning(f"日期格式化器解析結果: {date_obj}")
        
        if date_obj:
            # 返回 ISO 格式
            return date_obj.date().isoformat()
        else:
            logging.warning(f"日期解析失敗: '{txt}'")
            return None
        
    def _normalize_item(self, txt: str) -> str:
        """標準化項目名稱"""
        if not txt:
            return None
        
        normalized = txt.strip().upper()
        mapping = {
            "台灣高鐵": "高鐵", "臺灣高鐵": "高鐵", "THSR": "高鐵", "高鐵": "高鐵",
            "捷運": "捷運", "METRO": "捷運",
            "公車": "公車", "BUS": "公車",
        }
        
        for key, value in mapping.items():
            if key in normalized:
                return value
        
        return txt.strip()