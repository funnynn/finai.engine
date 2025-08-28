import re
from datetime import datetime
from src.core.data_models import ExtractedData, ValidationResult
from src.validators.base_validator import BaseValidator

class CommonValidator(BaseValidator):
    """通用資料驗證器"""
    
    def validate(self, data: ExtractedData) -> ValidationResult:
        """執行通用驗證邏輯"""
        errors = []
        warnings = []
        
        # 驗證金額
        if data.amount is not None:
            if data.amount <= 0:
                errors.append("金額必須大於0")
            elif data.amount > 1000000:
                warnings.append("金額過大，請確認")
        
        # 驗證日期
        if data.date is not None:
            try:
                date_obj = datetime.fromisoformat(data.date).date()
                today = datetime.now().date()
                
                if date_obj > today:
                    warnings.append("日期為未來日期，請確認")
                elif (today - date_obj).days > 365 * 5:
                    warnings.append("日期過於久遠，請確認")
            except ValueError:
                errors.append("日期格式不正確")
        
        # 驗證統編格式（如果有的話）
        if data.seller_tax_id and not self._validate_tax_id(data.seller_tax_id):
            warnings.append("賣方統編格式可能不正確")
        
        if data.buyer_tax_id and not self._validate_tax_id(data.buyer_tax_id):
            warnings.append("買方統編格式可能不正確")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _validate_tax_id(self, tax_id: str) -> bool:
        """驗證統編格式（台灣）"""
        if not tax_id:
            return True
        
        # 移除空格和特殊字符
        clean_id = re.sub(r'[^\d]', '', tax_id)
        
        # 統編應該是8位數字
        if len(clean_id) != 8:
            return False
        
        # 可以加入更嚴格的統編檢查邏輯
        return True