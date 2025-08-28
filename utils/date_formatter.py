"""
日期格式化工具
處理多種日期格式並轉換為民國年格式
"""
import re
from datetime import datetime
from typing import Optional, Tuple

class DateFormatter:
    """日期格式化器"""
    
    @staticmethod
    def parse_date(date_str: str) -> Optional[datetime]:
        """
        解析各種日期格式
        支援格式：
        - 2024-05-15 (西元年)
        - 24-05-15 (西元年簡寫)
        - 113-05-15 (民國年)
        - 2024/05/15, 24/05/15, 113/05/15
        - '113年02月05日、'113年 02月05日、2024年02月05日
        - 12月16日 (只有月日，使用當前年份)
        - 113.01.16-15 (日期範圍，取前面的日期部分)
        """
        if not date_str:
            return None
        
        # 1) 基本清理：去掉前後空白、移除 Excel 常見的前導單引號們
        cleaned = date_str.strip()
        cleaned = re.sub(r"^[\'\u2018\u2019]+", "", cleaned)  # 去除開頭各種單引號（' ' '）

        # **新增：處理日期範圍格式，如 "113.01.16-15"**
        # 檢查是否包含日期範圍模式（日期後接破折號和數字）
        range_pattern = re.match(r"^(\d{2,4}[.\-/]\d{1,2}[.\-/]\d{1,2})\-(\d{1,2})$", cleaned)
        if range_pattern:
            date_part = range_pattern.group(1)  # 提取日期部分 "113.01.16"
            range_end = range_pattern.group(2)  # 提取範圍結束 "15"
            
            print(f"DEBUG: 檢測到日期範圍格式 '{cleaned}' -> 使用日期部分: '{date_part}'")
            
            # 遞歸調用解析日期部分
            return DateFormatter.parse_date(date_part)

        # 2) 中文標記正規化：把「年/月/日」換成分隔符，保留數字
        #   - 先把全形空白變半形空白
        cleaned = cleaned.replace("\u3000", " ")
        #   - 去掉「民國」字樣（若有），不影響數字
        cleaned = cleaned.replace("民國", "")
        #   - 移除多餘空白：例如 "113年 02月05日" 變 "113年02月05日"
        cleaned = re.sub(r"\s+", "", cleaned)
        
        # **新增：修正錯誤格式 - 處理類似 '113年17月30日' 的情況**
        # 檢查是否有不合理的月份（>12月），可能是空格造成的數字連接
        if "年" in cleaned and "月" in cleaned:
            match = re.search(r"(\d+)年(\d+)月(\d+)日?", cleaned)
            if match:
                year, month, day = match.groups()
                month_int = int(month)
                
                print(f"DEBUG: 解析到 年={year}, 月={month}({month_int}), 日={day}")
                
                # 如果月份>12，嘗試修正
                if month_int > 12:
                    month_str = str(month_int)
                    print(f"DEBUG: 月份異常 {month_int}，嘗試修正月份字串: '{month_str}'")

                    if len(month_str) == 2 and month_str.startswith("1"):
                        # 例如 17 → 7,  18 → 8,  19 → 9
                        fixed_month = int(month_str[1])
                        if 1 <= fixed_month <= 12:
                            print(f"修正日期格式: '{date_str}' -> '{year}年{fixed_month:02d}月{int(day):02d}日'")
                            cleaned = f"{year}年{fixed_month:02d}月{int(day):02d}日"

        # 若含有「年」「月」「日」，轉為對應格式
        if any(ch in cleaned for ch in "年月日"):
            # 完整年月日格式：113年02月05日
            m_full_cjk = re.match(r"^(\d{2,4})年(\d{1,2})月(\d{1,2})日?$", cleaned)
            if m_full_cjk:
                y, mm, dd = m_full_cjk.groups()
                # 判斷民國或西元：<=3 位數視為民國；4 位數視為西元
                fmt = "roc_year" if len(y) <= 3 else "full_western"
                return DateFormatter._convert_to_datetime(y, mm, dd, fmt)
            
            # 新增：只有月日格式：12月16日（使用當前年份）
            m_month_day = re.match(r"^(\d{1,2})月(\d{1,2})日?$", cleaned)
            if m_month_day:
                mm, dd = m_month_day.groups()
                current_year = datetime.now().year  # 使用當前年份
                return DateFormatter._convert_to_datetime(str(current_year), mm, dd, "full_western")

        # 3) 其他一般正規化：將 '.' '-' 轉為 '/'
        cleaned = cleaned.replace('.', '/').replace('-', '/')

        # 4) 嘗試各種格式
        patterns = [
            # 完整西元年格式 (2024/05/15)
            (r"^(\d{4})/(\d{1,2})/(\d{1,2})$", "full_western"),
            # 簡寫西元年格式 (24/05/15)
            (r"^(\d{2})/(\d{1,2})/(\d{1,2})$", "short_western"),
            # 民國年格式 (113/05/15)
            (r"^(\d{2,3})/(\d{1,2})/(\d{1,2})$", "roc_year"),
        ]

        for pattern, fmt in patterns:
            m = re.match(pattern, cleaned)
            if m:
                y, mm, dd = m.groups()
                return DateFormatter._convert_to_datetime(y, mm, dd, fmt)

        # 5) 最後試 ISO 原樣（若你仍想保留）
        m_iso = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", date_str.strip())
        if m_iso:
            y, mm, dd = m_iso.groups()
            return DateFormatter._convert_to_datetime(y, mm, dd, "iso_format")

        # 6) 全部失敗
        return DateFormatter._auto_detect_date(cleaned)
        
    @staticmethod
    def _convert_to_datetime(year: str, month: str, day: str, format_type: str) -> Optional[datetime]:
        """根據格式類型轉換為 datetime"""
        try:
            year_int = int(year)
            month_int = int(month)
            day_int = int(day)
            
            if format_type == 'full_western':
                # 完整西元年 (2024)
                return datetime(year_int, month_int, day_int)
            
            elif format_type == 'short_western':
                # 簡寫西元年 (24 → 2024)
                if year_int < 50:  # 假設 00-49 是 2000-2049
                    full_year = 2000 + year_int
                else:  # 50-99 是 1950-1999
                    full_year = 1900 + year_int
                return datetime(full_year, month_int, day_int)
            
            elif format_type == 'roc_year':
                # 民國年 (113 → 2024)
                if year_int < 200:  # 民國年通常小於 200
                    full_year = 1911 + year_int
                else:  # 已經是西元年
                    full_year = year_int
                return datetime(full_year, month_int, day_int)
            
            elif format_type == 'iso_format':
                # ISO 格式
                return datetime(year_int, month_int, day_int)
            
        except (ValueError, TypeError):
            return None
        
        return None
    
    @staticmethod
    def _auto_detect_date(date_str: str) -> Optional[datetime]:
        """自動檢測日期格式"""
        try:
            # 使用 dateutil 進行自動解析
            from dateutil import parser as dateparser
            return dateparser.parse(date_str, dayfirst=False, yearfirst=True)
        except:
            return None
    
    @staticmethod
    def to_roc_date(date_obj: datetime) -> Tuple[int, str, str]:
        """
        轉換為民國年格式
        
        Returns:
            (民國年, 月, 日) 的元組
        """
        roc_year = date_obj.year - 1911
        month = f"{date_obj.month:02d}"
        day = f"{date_obj.day:02d}"
        return roc_year, month, day
    
    @staticmethod
    def to_roc_year_month(date_obj: datetime) -> str:
        """
        轉換為民國年月格式 (用於營業稅摘要)
        
        Returns:
            "11405" 格式的字串
        """
        roc_year = date_obj.year - 1911
        return f"{roc_year:03d}{date_obj.month:02d}"
    
    @staticmethod
    def get_next_odd_month(date_obj: datetime) -> str:
        """
        取得下一個奇數月的民國年月格式
        
        Returns:
            "11405" 格式的字串
        """
        current_year = date_obj.year
        current_month = date_obj.month
        
        # 找下一個奇數月
        while True:
            current_month += 1
            if current_month > 12:
                current_month = 1
                current_year += 1
            if current_month % 2 == 1:  # 奇數月
                break
        
        roc_year = current_year - 1911
        return f"{roc_year:03d}{current_month:02d}"
    
    @staticmethod
    def format_for_voucher_header(date_str: str) -> Tuple[str, str, str]:
        """
        格式化日期用於傳票表頭
        
        Returns:
            (民國年, 月, 日) 的字串元組
        """
        date_obj = DateFormatter.parse_date(date_str)
        if not date_obj:
            return "114", "01", "01"  # 預設值
        
        roc_year, month, day = DateFormatter.to_roc_date(date_obj)
        return str(roc_year), month, day
    
    @staticmethod
    def format_for_tax_summary(date_str: str) -> str:
        """
        格式化日期用於營業稅摘要
        
        Returns:
            "11405" 格式的下一個奇數月字串
        """
        date_obj = DateFormatter.parse_date(date_str)
        if not date_obj:
            return "11401"  # 預設值
        
        return DateFormatter.get_next_odd_month(date_obj)