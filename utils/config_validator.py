"""
配置驗證工具
"""
import os
from config.settings import settings

def validate_configuration():
    """驗證系統配置"""
    print("🔧 驗證系統配置...")
    
    # 驗證處理器配置
    validation_result = settings.validate_processors()
    
    if validation_result["valid"]:
        print("✅ 配置驗證通過")
    else:
        print("❌ 配置驗證失敗")
        for error in validation_result["errors"]:
            print(f"   錯誤: {error}")
    
    if validation_result["warnings"]:
        print("⚠️  配置警告:")
        for warning in validation_result["warnings"]:
            print(f"   警告: {warning}")
    
    # 顯示當前配置
    print("\n📋 當前配置:")
    print(f"   專案ID: {settings.document_ai.project_id}")
    print(f"   區域: {settings.document_ai.location}")
    print(f"   金鑰檔案: {settings.document_ai.credentials_path}")
    
    print("\n🔧 處理器配置:")
    for proc_type, config in settings.document_ai.processors.items():
        status = "✅" if config.processor_id else "❌"
        version_info = f" (版本: {config.processor_version_id})" if config.processor_version_id else ""
        print(f"   {status} {proc_type.value}: {config.processor_id}{version_info}")
        print(f"      說明: {config.description}")
    
    return validation_result["valid"]

def setup_environment_example():
    """顯示環境設定範例"""
    print("\n📝 環境設定範例 (.env):")