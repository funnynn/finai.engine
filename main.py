import argparse
import os
import sys
import logging

# 添加專案根目錄到路徑
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.core.enhanced_analyzer import EnhancedReceiptAnalyzer
from src.report_generators.report_factory import ReportGeneratorFactory
from utils.logger import setup_logging

def main():
    parser = argparse.ArgumentParser(description='收據分析器（含傳票生成功能）')
    parser.add_argument('input', help='輸入文件或資料夾路徑')
    parser.add_argument('-o', '--output', help='輸出資料夾路徑', default='output')
    parser.add_argument('-r', '--report', 
                       choices=['summary', 'excel', 'voucher', 'all'], 
                       default='all', help='報表類型')
    parser.add_argument('-v', '--voucher-format', 
                       choices=['docx', 'pdf'], 
                       default='docx', help='傳票格式')
    parser.add_argument('-c', '--company', 
                       help='公司名稱（用於傳票）', 
                       default='和新管理顧問有限公司')
    parser.add_argument('-l', '--log-level', 
                       choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'], 
                       default='INFO', help='日誌級別')
    parser.add_argument('--no-voucher', action='store_true', 
                       help='不生成傳票（只進行分析）')
    parser.add_argument('--smart-voucher', action='store_true', 
                   help='使用智能會計科目對照（需要對照表）')
    
    args = parser.parse_args()
    
    # 設定日誌
    log_file = setup_logging(args.log_level)
    logging.info(f"收據分析器啟動，日誌檔案: {log_file}")
    
    # 檢查輸入路徑
    if not os.path.exists(args.input):
        print(f"錯誤：輸入路徑不存在 - {args.input}")
        return 1
    
    # 創建輸出資料夾
    os.makedirs(args.output, exist_ok=True)
    
    try:
        if args.no_voucher:
            # 只進行分析，不生成傳票
            from src.core.analyzer import ReceiptAnalyzer
            from src.processors.cached_document_processor import CachedDocumentProcessor
            analyzer = ReceiptAnalyzer()
            
            if os.path.isfile(args.input):
                print(f"分析單一文件: {args.input}")
                results = [analyzer.analyze_single_file(args.input)]
            else:
                print(f"分析資料夾: {args.input}")
                results = analyzer.analyze_folder(args.input, args.output)
            
            # 生成常規報表
            if args.report in ['summary', 'all']:
                summary_generator = ReportGeneratorFactory.create_generator('summary')
                summary_path = summary_generator.generate(results, 
                                                        os.path.join(args.output, 'summary_report.json'))
                print(f"  摘要報表: {summary_path}")
            
            if args.report in ['excel', 'all']:
                excel_generator = ReportGeneratorFactory.create_generator('excel')
                excel_path = excel_generator.generate(results, 
                                                    os.path.join(args.output, 'detailed_report.xlsx'))
                print(f"  詳細報表: {excel_path}")
        
        else:
            # 使用增強版分析器（包含傳票生成）
            analyzer = EnhancedReceiptAnalyzer(args.company)
            
            print(f"分析並生成傳票: {args.input}")
            result = analyzer.analyze_and_generate_voucher(
                input_path=args.input,
                output_folder=args.output,
                voucher_format=args.voucher_format,
                use_smart_mapping=args.smart_voucher
            )
            
            # 顯示結果摘要
            print(f"\n處理完成:")
            print(f"  總文件數: {result['total_processed']}")
            print(f"  有效發票數: {result['valid_invoices']}")
            print(f"  成功率: {result['success_rate']:.1%}")
            print(f"  傳票文件: {result['voucher_path']}")
            
            # 生成額外報表（如果需要）
            if args.report in ['summary', 'all']:
                summary_generator = ReportGeneratorFactory.create_generator('summary')
                summary_path = summary_generator.generate(result['analysis_results'], 
                                                        os.path.join(args.output, 'summary_report.json'))
                print(f"  摘要報表: {summary_path}")
            
            if args.report in ['excel', 'all']:
                excel_generator = ReportGeneratorFactory.create_generator('excel')
                excel_path = excel_generator.generate(result['analysis_results'], 
                                                    os.path.join(args.output, 'detailed_report.xlsx'))
                print(f"  詳細報表: {excel_path}")
        
        print(f"\n所有文件已處理完成，結果保存至: {args.output}")
        return 0
        
    except Exception as e:
        logging.error(f"程式執行失敗: {str(e)}", exc_info=True)
        print(f"錯誤: {str(e)}")
        return 1

if __name__ == "__main__":
    exit(main())