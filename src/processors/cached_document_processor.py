"""
帶緩存功能的文件處理器
避免重複呼叫 GCP Document AI 服務
"""
import os
import json
import hashlib
import logging
import pickle
from datetime import datetime
from typing import Union, Optional
from google.cloud import documentai
from src.processors.document_processor import DocumentProcessor

class CachedDocumentProcessor(DocumentProcessor):
    """帶緩存功能的文件處理器"""
    
    def __init__(self, cache_dir: str = "cache", enable_cache: bool = True):
        super().__init__()
        self.cache_dir = cache_dir
        self.enable_cache = enable_cache
        
        # 創建緩存目錄
        if self.enable_cache:
            os.makedirs(self.cache_dir, exist_ok=True)
            os.makedirs(os.path.join(self.cache_dir, "raw"), exist_ok=True)
            os.makedirs(os.path.join(self.cache_dir, "processed"), exist_ok=True)
    
    def process_file(self, file_path: str) -> documentai.Document:
        """處理文件（帶緩存）"""
        if not self.enable_cache:
            return super().process_file(file_path)
        
        # 生成文件的唯一標識
        cache_key = self._generate_cache_key(file_path)
        cache_file = os.path.join(self.cache_dir, "raw", f"{cache_key}.pkl")
        
        # 檢查緩存是否存在
        if os.path.exists(cache_file):
            logging.info(f"使用緩存結果: {cache_file}")
            return self._load_from_cache(cache_file)
        
        # 緩存不存在，呼叫 API
        logging.info(f"緩存不存在，呼叫 Document AI API: {file_path}")
        document = super().process_file(file_path)
        
        # 保存到緩存
        self._save_to_cache(document, cache_file, file_path)
        
        return document
    
    # 使用文件內容的 MD5 雜湊 + 處理器配置
    def _generate_cache_key(self, file_path: str) -> str:
        with open(file_path, 'rb') as f:
            file_content = f.read()  # 讀取文件的二進制內容
        
        content_hash = hashlib.md5(file_content).hexdigest()  # 內容指紋
        processor_hash = hashlib.md5(self.processor_name.encode()).hexdigest()[:8]  # 處理器指紋
        
        return f"{content_hash}_{processor_hash}"
    
    def _save_to_cache(self, document: documentai.Document, cache_file: str, original_path: str):
        """保存 Document AI 結果到緩存"""
        try:
            cache_data = {
                'document': document,
                'original_path': original_path,
                'processor_name': self.processor_name,
                'cached_at': datetime.now().isoformat(),
                'metadata': {
                    'entities_count': len(document.entities),
                    'pages_count': len(document.pages),
                    'text_length': len(document.text or '')
                }
            }
            
            with open(cache_file, 'wb') as f:
                pickle.dump(cache_data, f)
            
            # 同時保存人類可讀的 JSON 版本（用於除錯）
            json_file = cache_file.replace('.pkl', '.json')
            self._save_readable_cache(document, json_file, original_path)
            
            logging.info(f"緩存已保存: {cache_file}")
            
        except Exception as e:
            logging.error(f"保存緩存失敗: {e}")
    
    def _save_readable_cache(self, document: documentai.Document, json_file: str, original_path: str):
        """保存人類可讀的 JSON 格式緩存"""
        try:
            # 提取主要資訊
            readable_data = {
                'original_path': original_path,
                'cached_at': datetime.now().isoformat(),
                'text': document.text,
                'entities': [],
                'pages_count': len(document.pages),
                'metadata': {
                    'entities_count': len(document.entities),
                    'text_length': len(document.text or '')
                }
            }
            
            # 提取實體資訊
            for entity in document.entities:
                entity_data = {
                    'type': entity.type_,
                    'mention_text': entity.mention_text,
                    'confidence': getattr(entity, 'confidence', None)
                }
                
                # 提取位置資訊
                if entity.page_anchor and entity.page_anchor.page_refs:
                    page_ref = entity.page_anchor.page_refs[0]
                    if page_ref.bounding_poly and page_ref.bounding_poly.normalized_vertices:
                        vertices = page_ref.bounding_poly.normalized_vertices
                        entity_data['bounding_box'] = [
                            {'x': v.x, 'y': v.y} for v in vertices
                        ]
                
                readable_data['entities'].append(entity_data)
            
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(readable_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logging.warning(f"保存可讀緩存失敗: {e}")
    
    def _load_from_cache(self, cache_file: str) -> documentai.Document:
        """從緩存載入 Document AI 結果"""
        try:
            with open(cache_file, 'rb') as f:
                cache_data = pickle.load(f)
            
            logging.info(f"從緩存載入: 原始文件={cache_data['original_path']}, "
                        f"實體數={cache_data['metadata']['entities_count']}, "
                        f"緩存時間={cache_data['cached_at']}")
            
            return cache_data['document']
            
        except Exception as e:
            logging.error(f"載入緩存失敗: {e}")
            raise