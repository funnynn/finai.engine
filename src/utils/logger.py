import logging
import os
from datetime import datetime

def setup_logging(log_level: str = "INFO", log_dir: str = "logs") -> str:
    """設定日誌記錄配置"""
    # 創建日誌目錄
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 生成帶時間戳的日誌檔名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = os.path.join(log_dir, f"receipt_analyzer_{timestamp}.log")
    
    # 配置日誌格式
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_filename, encoding='utf-8'),
            logging.StreamHandler()  # 同時輸出到控制台
        ]
    )
    
    return log_filename