"""
模擬 Document AI 處理器
用於測試，不會呼叫真實的 GCP 服務
"""
import os
import json
import logging
from typing import Dict, Any
from google.cloud import documentai
from src.processors.document_processor import DocumentProcessor

class MockDocumentProcessor(DocumentProcessor):
    """模擬的 Document AI 處理器"""
    
    def __init__(self, mock_data_dir: str = "mock_data"):
        # 不呼叫 super().__init__() 避免初始化真實的 GCP 客戶端
        self.mock_data_dir = mock_data_dir
        os.makedirs(self.mock_data_dir, exist_ok=True)
    
    def process_file(self, file_path: str) -> documentai.Document:
        """使用模擬資料處理文件"""
        # 根據文件名尋找對應的模擬資料
        mock_file = self._find_mock_data(file_path)
        
        if mock_file and os.path.exists(mock_file):
            logging.info(f"使用模擬資料: {mock_file}")
            return self._load_mock_document(mock_file)
        else:
            logging.warning(f"找不到模擬資料，使用預設模擬回應: {file_path}")
            return self._create_default_mock_document(file_path)
    
    def _find_mock_data(self, file_path: str) -> str:
        """尋找對應的模擬資料文件"""
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        
        # 嘗試多種命名方式
        possible_names = [
            f"{base_name}_mock.json",
            f"{base_name}.json",
            "default_mock.json"
        ]
        
        for name in possible_names:
            mock_file = os.path.join(self.mock_data_dir, name)
            if os.path.exists(mock_file):
                return mock_file
        
        return None
    
    def _load_mock_document(self, mock_file: str) -> documentai.Document:
        """從 JSON 文件載入模擬的 Document 物件"""
        try:
            with open(mock_file, 'r', encoding='utf-8') as f:
                mock_data = json.load(f)
            
            # 創建模擬的 Document 物件
            document = documentai.Document()
            document.text = mock_data.get('text', '')
            
            # 創建模擬的實體
            for entity_data in mock_data.get('entities', []):
                entity = documentai.Document.Entity()
                entity.type_ = entity_data.get('type', 'Unknown')
                entity.mention_text = entity_data.get('mention_text', '')
                
                # 創建模擬的位置資訊
                if 'bounding_box' in entity_data:
                    page_anchor = documentai.Document.PageAnchor()
                    page_ref = documentai.Document.PageAnchor.PageRef()
                    page_ref.page = 0
                    
                    bounding_poly = documentai.BoundingPoly()
                    for vertex_data in entity_data['bounding_box']:
                        vertex = documentai.NormalizedVertex()
                        vertex.x = vertex_data['x']
                        vertex.y = vertex_data['y']
                        bounding_poly.normalized_vertices.append(vertex)
                    
                    page_ref.bounding_poly = bounding_poly
                    page_anchor.page_refs.append(page_ref)
                    entity.page_anchor = page_anchor
                
                document.entities.append(entity)
            
            # 創建模擬的頁面
            if not document.pages:
                page = documentai.Document.Page()
                document.pages.append(page)
            
            logging.info(f"載入模擬資料: {len(document.entities)} 個實體")
            return document
            
        except Exception as e:
            logging.error(f"載入模擬資料失敗: {e}")
            return self._create_default_mock_document("")
    
    def _create_default_mock_document(self, file_path: str) -> documentai.Document:
        """創建預設的模擬 Document"""
        document = documentai.Document()
        document.text = "模擬文件內容"
        
        # 創建一些預設的模擬實體
        mock_entities = [
            {'type': 'Amount', 'mention_text': '1000'},
            {'type': 'Date', 'mention_text': '2025-02-06'},
            {'type': 'SellerName', 'mention_text': '測試公司'},
        ]
        
        for entity_data in mock_entities:
            entity = documentai.Document.Entity()
            entity.type_ = entity_data['type']
            entity.mention_text = entity_data['mention_text']
            document.entities.append(entity)
        
        # 創建一個模擬頁面
        page = documentai.Document.Page()
        document.pages.append(page)
        
        return document