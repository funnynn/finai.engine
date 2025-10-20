# src\core\document_processor.py

"""
整合版的文件處理器，結合了原有的分群邏輯
"""
import os
import logging
from typing import List, Dict
from google.cloud import documentai
from src.processors.document_processor import DocumentProcessor as BaseDocumentProcessor
from src.extractors.common_extractor import CommonExtractor

key_candidates = [
    os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
    os.path.join(os.getcwd(), "keys", "doc-ai-key.json"),
    r"C:\project\finance_ai\doc-ai-key.json"
]

for path in key_candidates:
    if path and os.path.exists(path):
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = path
        logging.info(f"✅ 使用金鑰檔案：{path}")
        break
else:
    logging.warning("⚠️ 找不到有效的 GCP 金鑰檔案，請確認 keys/doc-ai-key.json 是否存在。")

class DocumentProcessor(BaseDocumentProcessor):
    """擴展的文件處理器，包含分群邏輯"""
    
    def __init__(self):
        super().__init__()
        self.extractor = CommonExtractor()
    
    def process_with_grouping(self, file_path: str) -> List[Dict]:
        """
        處理文件並進行分群（適用於一頁多張收據的情況）
        這是整合原有 main_log.py 邏輯的方法
        """
        document = self.process_file(file_path)
        return self._extract_records_with_grouping(document)
    
    def _extract_records_with_grouping(self, doc: documentai.Document) -> List[Dict]:
        """提取記錄並進行分群"""
        logging.info("開始提取記錄（含分群）")
        
        # 依頁分群
        page_to_entities: Dict[int, List] = {}
        for entity in doc.entities:
            page_no = 1
            if entity.page_anchor and entity.page_anchor.page_refs:
                page_no = entity.page_anchor.page_refs[0].page + 1
            page_to_entities.setdefault(page_no, []).append(entity)
        
        logging.info(f"文件共 {len(page_to_entities)} 頁有實體")
        
        all_records = []
        for page_no in sorted(page_to_entities.keys()):
            logging.info(f"處理第 {page_no} 頁，共 {len(page_to_entities[page_no])} 個實體")
            records = self._group_entities_to_records(page_to_entities[page_no], doc)
            for record in records:
                record["_page"] = page_no
                all_records.append(record)
        
        logging.info(f"總共提取了 {len(all_records)} 筆記錄")
        return all_records
    
    def _group_entities_to_records(self, entities: List[documentai.Document.Entity], doc: documentai.Document) -> List[Dict]:
        """
        依版面位置把同頁多張收據分群
        整合自原有的 main_log.py 邏輯
        """
        if not entities:
            return []
        
        # 過濾有效的實體
        valid_entities = [
            e for e in entities 
            if (hasattr(e, 'page_anchor') and e.page_anchor and 
                hasattr(e, 'mention_text') and e.mention_text)
        ]
        
        if not valid_entities:
            return []
        
        # 計算 y 座標分布
        y_positions = [self._bbox_center_y(e, doc) for e in valid_entities]
        y_range = max(y_positions) - min(y_positions)
        
        logging.info(f"Y 座標範圍: {y_range:.3f}")
        
        # 判斷是否需要分群
        if y_range < 0.3:
            # 單張收據
            final_groups = [valid_entities]
        else:
            # 多張收據，進行分群
            final_groups = self._perform_grouping(valid_entities, doc)
        
        # 轉換為結構化記錄
        records = []
        for group_idx, group in enumerate(final_groups):
            record = self._group_to_record(group)
            if record:  # 只有當記錄有效時才加入
                records.append(record)
        
        return records
    
    def _perform_grouping(self, entities: List[documentai.Document.Entity], doc: documentai.Document) -> List[List[documentai.Document.Entity]]:
        """執行實體分群邏輯"""
        # 按 y 座標排序
        entities.sort(key=lambda e: self._bbox_center_y(e, doc))
        
        # Y 方向分群
        groups = []
        GAP_Y = 0.25
        current_group = [entities[0]]
        
        for entity in entities[1:]:
            y_gap = abs(self._bbox_center_y(entity, doc) - self._bbox_center_y(current_group[-1], doc))
            if y_gap > GAP_Y:
                groups.append(current_group)
                current_group = [entity]
            else:
                current_group.append(entity)
        groups.append(current_group)
        
        # X 方向進一步分群（處理左右並排的情況）
        final_groups = []
        GAP_X = 0.35
        
        for group in groups:
            if len(group) <= 3:
                final_groups.append(group)
                continue
            
            # 按 x 座標排序並分群
            group.sort(key=lambda e: self._bbox_center_x(e, doc))
            left_group = [group[0]]
            
            for entity in group[1:]:
                x_gap = abs(self._bbox_center_x(entity, doc) - self._bbox_center_x(left_group[-1], doc))
                if x_gap > GAP_X:
                    final_groups.append(left_group)
                    left_group = [entity]
                else:
                    left_group.append(entity)
            final_groups.append(left_group)
        
        return final_groups
    
    def _group_to_record(self, entities: List[documentai.Document.Entity]) -> Dict:
        """將實體群組轉換為結構化記錄"""
        extracted_data = self.extractor.extract(entities)
        
        # 轉換為字典格式（保持與原有代碼的兼容性）
        record = {}
        if extracted_data.amount is not None:
            record["Amount"] = extracted_data.amount
        if extracted_data.sales_amount is not None:
            record["SalesAmount"] = extracted_data.sales_amount
        if extracted_data.tax_amount is not None:
            record["TaxAmount"] = extracted_data.tax_amount
        if extracted_data.date is not None:
            record["Date"] = extracted_data.date
        if extracted_data.item is not None:
            record["item"] = extracted_data.item
        if extracted_data.seller_name is not None:
            record["SellerName"] = extracted_data.seller_name
        if extracted_data.buyer_name is not None:
            record["BuyerName"] = extracted_data.buyer_name
        if extracted_data.invoice_number is not None:
            record["InvoiceNumber"] = extracted_data.invoice_number
        if extracted_data.seller_tax_id is not None:
            record["SellerTaxId"] = extracted_data.seller_tax_id
        if extracted_data.buyer_tax_id is not None:
            record["BuyerTaxId"] = extracted_data.buyer_tax_id
        
        return record
    
    def _bbox_center_y(self, entity: documentai.Document.Entity, doc: documentai.Document) -> float:
        """計算實體的 y 中心座標"""
        if not entity.page_anchor or not entity.page_anchor.page_refs:
            return 0.0
        
        page_ref = entity.page_anchor.page_refs[0]
        if not page_ref.bounding_poly or not page_ref.bounding_poly.normalized_vertices:
            return 0.0
        
        vertices = page_ref.bounding_poly.normalized_vertices
        y_coords = [v.y for v in vertices]
        return (min(y_coords) + max(y_coords)) / 2
    
    def _bbox_center_x(self, entity: documentai.Document.Entity, doc: documentai.Document) -> float:
        """計算實體的 x 中心座標"""
        if not entity.page_anchor or not entity.page_anchor.page_refs:
            return 0.0
        
        page_ref = entity.page_anchor.page_refs[0]
        if not page_ref.bounding_poly or not page_ref.bounding_poly.normalized_vertices:
            return 0.0
        
        vertices = page_ref.bounding_poly.normalized_vertices
        x_coords = [v.x for v in vertices]
        return (min(x_coords) + max(x_coords)) / 2