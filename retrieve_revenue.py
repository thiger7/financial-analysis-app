from edinet_xbrl.edinet_xbrl_parser import EdinetXbrlParser
import glob
import zipfile
import os
import warnings
from bs4 import XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

def get_revenue_from_xbrl(file_path, keys, context_refs):
    parser = EdinetXbrlParser()
    try:
        xbrl_object = parser.parse_file(file_path)
        
        # 複数のkeyとcontext_refの組み合わせを試す
        for key in keys:
            for context_ref in context_refs:
                try:
                    data = xbrl_object.get_data_by_context_ref(key, context_ref)
                    if data and data.get_value():
                        return {"value": data.get_value(), "key": key, "context_ref": context_ref}
                except:
                    continue
                
        return {"value": "データが見つかりません", "key": None, "context_ref": None}
    except Exception as e:
        return {"value": f"ファイル解析エラー: {e}", "key": None, "context_ref": None}
    
def extract_zip_files(download_dir="download_file"):
    """ZIPファイルを解凍する"""
    zip_files = glob.glob(os.path.join(download_dir, "*.zip"))
    
    for zip_file in zip_files:
        # 企業名からフォルダ名を作成
        company_name = os.path.splitext(os.path.basename(zip_file))[0]
        extract_dir = os.path.join(download_dir, company_name)
        
        # 既に解凍済みの場合はスキップ
        if os.path.exists(extract_dir):
            continue
            
        try:
            with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
        except Exception as e:
            print(f"解凍エラー {zip_file}: {e}")

def main():
    # ZIPファイルを解凍
    extract_zip_files()
    
    # XBRLファイルを検索し、企業ごとに1つだけ選ぶ
    all_xbrl_files = glob.glob("download_file/**/*.xbrl", recursive=True)
    
    if not all_xbrl_files:
        print("XBRLファイルが見つかりません")
        return
    
    # 企業ごとに1つのXBRLファイルを選択
    company_files = {}
    for file_path in all_xbrl_files:
        company_name = file_path.split('/')[1]
        if company_name not in company_files:
            company_files[company_name] = file_path
    
    # 複数の売上高キーを定義
    keys = [
        "jppfs_cor:NetSales",
        "jpcrp_cor:NetSalesSummaryOfBusinessResults",
        "jppfs_cor:OperatingRevenue1",
        "jpcrp_cor:OperatingRevenue1SummaryOfBusinessResults"
    ]
    
    # 複数のcontext_refを試す
    context_refs = [
        "CurrentYearDuration",
        "CurrentYearDuration_NonConsolidatedMember",
        "CurrentYearDuration_ConsolidatedMember", 
        "CurrentYearInstant_NonConsolidatedMember",
        "CurrentYearInstant_ConsolidatedMember"
    ]
    
    
    # 各企業から売上高を取得
    for company_name, file_path in company_files.items():
        result = get_revenue_from_xbrl(file_path, keys, context_refs)
        
        if result["value"] != "データが見つかりません" and not str(result["value"]).startswith("ファイル解析エラー"):
            try:
                revenue_value = int(float(result["value"]))
                print(f"{company_name}: {revenue_value:,}")
            except (ValueError, TypeError):
                print(f"{company_name}: {result['value']}")
        else:
            print(f"{company_name}: {result['value']}")
    

if __name__ == "__main__":
    main()
