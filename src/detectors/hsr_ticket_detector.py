import re
import logging
from typing import List, Union
from google.cloud import documentai
from src.detectors.base_detector import BaseDetector
from src.core.data_models import DocumentType, DetectionResult

class HSRTicketDetector(BaseDetector):
    """高鐵票券檢測器"""
    
    def __init__(self, confidence_threshold: float = 0.6):
        super().__init__(confidence_threshold)
        self.hsr_invoice_pattern = r'^\d{2}-\d{1}-\d{2}-\d{1}-\d{3}-\d{4}$'
        self.seller_buyer_field_types = {
            'SellerName', 'SellerTaxId', 'TaxAmount', 
            'BuyerName', 'BuyerTaxId'
        }
        
        # 高鐵票券關鍵字
        self.hsr_keywords = ["車次", "單程票", "發行"]
    
    def detect(self, document: Union[documentai.Document, List[documentai.Document.Entity]]) -> DetectionResult:
        """檢測是否為高鐵實體票券"""
        if isinstance(document, documentai.Document):
            entities = document.entities
            doc = document
        else:
            entities = document
            doc = None
            
        is_hsr, detection_method, evidence = self._is_hsr_physical_ticket(entities, doc)
        
        document_type = DocumentType.HSR_TICKET if is_hsr else DocumentType.UNKNOWN
        confidence = 0.8 if is_hsr else 0.1
        
        return DetectionResult(
            document_type=document_type,
            confidence_score=confidence,
            evidence=evidence,
            metadata={"detection_method": detection_method}
        )
    
    def _is_hsr_physical_ticket(self, entities: List[documentai.Document.Entity], doc: documentai.Document) -> tuple[bool, str, list]:
        """
        判斷是否為高鐵實體票券的核心邏輯
        
        判斷流程：
        1. 前置條件：無買賣方相關欄位 且 至少有一個Date和Amount
        2. 優先判斷：有高鐵格式發票號碼 → 直接判定為高鐵票券
        3. 次要判斷：邏輯A、B、C 任一符合 → 判定為高鐵票券
        
        返回: (是否為高鐵票券, 檢測方法, 證據列表)
        """
        if not entities:
            return False, "no_entities", []
        
        # 統計各類型欄位
        date_entities = []
        amount_entities = []
        seller_buyer_fields = []
        hsr_invoice_numbers = []
        other_invoice_numbers = []
        
        for entity in entities:
            if not hasattr(entity, 'type_') or not hasattr(entity, 'mention_text'):
                continue
                
            field_type = entity.type_.strip()
            entity_text = entity.mention_text.strip()
            
            if field_type == 'Date':
                date_entities.append(entity)
            elif field_type == 'Amount':
                amount_entities.append(entity)
            elif field_type in ['InvoiceNumber', 'InoviceNumner']:
                # 檢查是否為高鐵格式的發票號碼
                if re.match(self.hsr_invoice_pattern, entity_text):
                    hsr_invoice_numbers.append(entity)
                    logging.info(f"高鐵票券判斷 - 檢測到高鐵格式發票號碼: {entity_text}")
                else:
                    other_invoice_numbers.append(entity)
            elif field_type in self.seller_buyer_field_types:
                seller_buyer_fields.append(entity)
        
        logging.info(f"實體統計 - Date: {len(date_entities)}, Amount: {len(amount_entities)}, "
                    f"買賣方欄位: {len(seller_buyer_fields)}, 高鐵發票: {len(hsr_invoice_numbers)}, "
                    f"其他發票: {len(other_invoice_numbers)}")
        
        # 步驟1: 前置條件檢查
        # 無買賣方相關欄位 且 至少有一個Date和Amount
        has_no_seller_buyer = len(seller_buyer_fields) == 0
        has_date = len(date_entities) >= 1
        has_amount = len(amount_entities) >= 1
        
        basic_condition = has_no_seller_buyer and has_date and has_amount
        
        logging.info(f"前置條件檢查 - 無買賣方: {has_no_seller_buyer}, 有Date: {has_date}, 有Amount: {has_amount} -> {basic_condition}")
        
        if not basic_condition:
            return False, "basic_condition_failed", []
        
        logging.info("前置條件符合 ✓，繼續後續判斷...")
        
        # 步驟2: 優先判斷 - 高鐵格式發票號碼
        if len(hsr_invoice_numbers) > 0:
            evidence = [{
                "text": hsr_invoice_numbers[0].mention_text,
                "rule": "HSR_INVOICE_NUMBER",
                "context": f"符合高鐵發票格式: {self.hsr_invoice_pattern}"
            }]
            logging.info("通過高鐵發票號碼判斷 ✅ (優先判斷)")
            return True, "hsr_invoice_number", evidence
        
        logging.info("沒有高鐵格式發票號碼，繼續檢查邏輯A、B、C...")
        
        # 步驟3: 次要判斷 - 邏輯A、B、C (任一符合即可)
        
        # 邏輯A：至少1個Date + 全部實體Y座標範圍 < 0.7
        logic_a_result = self._check_logic_a(entities, date_entities, doc)
        if logic_a_result:
            evidence = [{"text": "實體位置分析", "rule": "LOGIC_A", "context": "全部實體Y座標範圍 < 0.7"}]
            logging.info("通過邏輯A判斷 ✅")
            return True, "logic_a", evidence
        
        # 邏輯B：2個Date + 兩個Date的Y座標符合範圍比例  
        logic_b_result = self._check_logic_b(date_entities, doc)
        if logic_b_result:
            evidence = [{"text": "日期位置分析", "rule": "LOGIC_B", "context": "兩個Date的Y座標範圍在0.1~0.6之間"}]
            logging.info("通過邏輯B判斷 ✅")
            return True, "logic_b", evidence
        
        # 邏輯C：文字包含高鐵關鍵字
        logic_c_result, text_evidence = self._check_logic_c(doc)
        if logic_c_result:
            logging.info("通過邏輯C判斷 ✅")
            return True, "logic_c", text_evidence
        
        logging.info("所有邏輯都不符合 ❌")
        return False, "all_logic_failed", []
    
    def _check_logic_a(self, entities: List[documentai.Document.Entity], date_entities: list, doc: documentai.Document) -> bool:
        """邏輯A：至少1個Date + 全部實體Y座標範圍 < 0.7"""
        if len(date_entities) < 1 or not doc:
            logging.info("邏輯A - Date數量不足或無文件物件")
            return False
        
        all_entities_with_pos = [e for e in entities 
                               if hasattr(e, 'page_anchor') and e.page_anchor 
                               and hasattr(e, 'mention_text') and e.mention_text]
        
        if not all_entities_with_pos:
            logging.info("邏輯A - 沒有位置資訊的實體")
            return False
        
        y_positions = [self._bbox_center_y(e, doc) for e in all_entities_with_pos]
        y_range = max(y_positions) - min(y_positions)
        
        result = y_range < 0.7
        logging.info(f"邏輯A - Y座標範圍: {y_range:.3f} < 0.7 -> {result}")
        return result
    
    def _check_logic_b(self, date_entities: list, doc: documentai.Document) -> bool:
        """邏輯B：2個Date + 兩個Date的Y座標符合範圍比例"""
        if len(date_entities) != 2 or not doc:
            logging.info(f"邏輯B - Date數量: {len(date_entities)} ≠ 2 或無文件物件")
            return False
        
        date_y_positions = [self._bbox_center_y(e, doc) for e in date_entities]
        date_y_range = max(date_y_positions) - min(date_y_positions)
        
        result = 0.1 < date_y_range < 0.6
        logging.info(f"邏輯B - Date Y座標範圍: {date_y_range:.3f} (0.1 < 範圍 < 0.6) -> {result}")
        return result
    
    def _check_logic_c(self, doc: documentai.Document) -> tuple[bool, list]:
        """邏輯C：文字包含高鐵關鍵字"""
        if not doc or not hasattr(doc, 'text') or not doc.text:
            logging.info("邏輯C - 沒有文字內容")
            return False, []
        
        text = doc.text
        found_keywords = []
        evidence = []
        
        for keyword in self.hsr_keywords:
            if keyword in text:
                found_keywords.append(keyword)
                evidence.append({
                    "text": keyword,
                    "rule": "HSR_TEXT_KEYWORD",
                    "context": self._get_keyword_context(text, keyword)
                })
                logging.info(f"邏輯C - 找到關鍵字: '{keyword}'")
        
        # 需要找到所有三個關鍵字
        all_keywords_found = len(found_keywords) == len(self.hsr_keywords)
        
        logging.info(f"邏輯C - 找到關鍵字: {found_keywords}, 全部找到: {all_keywords_found}")
        return all_keywords_found, evidence
    
    def _get_keyword_context(self, text: str, keyword: str, context_length: int = 20) -> str:
        """獲取關鍵字的上下文"""
        pos = text.find(keyword)
        if pos == -1:
            return ""
        
        start = max(0, pos - context_length)
        end = min(len(text), pos + len(keyword) + context_length)
        
        context = text[start:end].replace('\n', ' ').strip()
        return f"...{context}..." if start > 0 or end < len(text) else context
    
    def _get_entity_bbox(self, entity: documentai.Document.Entity, doc: documentai.Document):
        """獲取實體的邊界框座標"""
        if not entity.page_anchor or not entity.page_anchor.page_refs:
            return (0, 0, 0, 0)
        
        page_ref = entity.page_anchor.page_refs[0]
        
        if not page_ref.bounding_poly or not page_ref.bounding_poly.normalized_vertices:
            return (0, 0, 0, 0)
        
        vertices = page_ref.bounding_poly.normalized_vertices
        x_coords = [v.x for v in vertices]
        y_coords = [v.y for v in vertices]
        
        return (min(x_coords), min(y_coords), max(x_coords), max(y_coords))
    
    def _bbox_center_y(self, entity: documentai.Document.Entity, doc: documentai.Document) -> float:
        """計算實體的 y 中心座標"""
        x_min, y_min, x_max, y_max = self._get_entity_bbox(entity, doc)
        return (y_min + y_max) / 2