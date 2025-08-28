"""
緩存管理工具
"""
import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict

class CacheManager:
    """緩存管理器"""
    
    def __init__(self, cache_dir: str = "cache"):
        self.cache_dir = cache_dir
    
    def list_cache_files(self) -> List[Dict]:
        """列出所有緩存文件"""
        cache_files = []
        
        raw_cache_dir = os.path.join(self.cache_dir, "raw")
        if not os.path.exists(raw_cache_dir):
            return cache_files
        
        for filename in os.listdir(raw_cache_dir):
            if filename.endswith('.json'):
                json_path = os.path.join(raw_cache_dir, filename)
                try:
                    with open(json_path, 'r', encoding='utf-8') as f:
                        cache_data = json.load(f)
                    
                    file_info = {
                        'cache_file': filename,
                        'original_path': cache_data.get('original_path', 'Unknown'),
                        'cached_at': cache_data.get('cached_at', 'Unknown'),
                        'entities_count': cache_data.get('metadata', {}).get('entities_count', 0),
                        'file_size': os.path.getsize(json_path)
                    }
                    cache_files.append(file_info)
                    
                except Exception as e:
                    logging.warning(f"讀取緩存文件失敗: {filename} - {e}")
        
        return sorted(cache_files, key=lambda x: x['cached_at'], reverse=True)
    
    def clear_old_cache(self, days: int = 7):
        """清理超過指定天數的緩存"""
        cutoff_date = datetime.now() - timedelta(days=days)
        removed_count = 0
        
        raw_cache_dir = os.path.join(self.cache_dir, "raw")
        if not os.path.exists(raw_cache_dir):
            return removed_count
        
        for filename in os.listdir(raw_cache_dir):
            file_path = os.path.join(raw_cache_dir, filename)
            file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
            
            if file_mtime < cutoff_date:
                try:
                    os.remove(file_path)
                    removed_count += 1
                    logging.info(f"已刪除舊緩存: {filename}")
                except Exception as e:
                    logging.error(f"刪除緩存失敗: {filename} - {e}")
        
        return removed_count
    
    def export_cache_to_mock(self, cache_file: str, mock_file: str):
        """將緩存文件轉換為模擬資料"""
        cache_path = os.path.join(self.cache_dir, "raw", cache_file)
        
        if not os.path.exists(cache_path):
            raise FileNotFoundError(f"緩存文件不存在: {cache_path}")
        
        # 如果是 JSON 文件，直接複製
        if cache_file.endswith('.json'):
            import shutil
            shutil.copy2(cache_path, mock_file)
            logging.info(f"緩存已轉換為模擬資料: {mock_file}")
        else:
            raise ValueError("只支援 JSON 格式的緩存文件")