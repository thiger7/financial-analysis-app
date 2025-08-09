from edinet_xbrl.edinet_xbrl_parser import EdinetXbrlParser
import glob
import zipfile
import os
import warnings
import json
import re
from datetime import datetime
from bs4 import XMLParsedAsHTMLWarning

# XMLパース警告を抑制
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

def extract_zip_files(download_dir="download_file"):
    """ZIPファイルを解凍し、.xbrl以外のファイルを削除する"""
    zip_files = glob.glob(os.path.join(download_dir, "*.zip"))
    
    for zip_file in zip_files:
        company_name = os.path.splitext(os.path.basename(zip_file))[0]
        extract_dir = os.path.join(download_dir, company_name)
        
        if os.path.exists(extract_dir):
            continue
            
        try:
            with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            # .xbrl以外のファイルを削除
            cleanup_non_xbrl_files(extract_dir)
            
        except Exception as e:
            print(f"解凍エラー {zip_file}: {e}")

def cleanup_non_xbrl_files(directory):
    """指定ディレクトリ内の.xbrl以外のファイルを削除"""
    for root, dirs, files in os.walk(directory, topdown=False):
        for file in files:
            file_path = os.path.join(root, file)
            if not file.endswith('.xbrl'):
                try:
                    os.remove(file_path)
                except Exception:
                    pass
        
        # 空のディレクトリも削除
        for dir_name in dirs:
            dir_path = os.path.join(root, dir_name)
            try:
                if not os.listdir(dir_path):
                    os.rmdir(dir_path)
            except Exception:
                pass

def extract_security_code_and_filing_date(file_path):
    """ファイル名からEDINETコードと提出日を抽出"""
    filename = os.path.basename(file_path)
    # jpcrp030000-asr-001_E04192-000_2025-04-30_01_2025-07-31.xbrl のような形式
    match = re.search(r'_E(\d+)-\d+_(\d{4}-\d{2}-\d{2})', filename)
    if match:
        edinet_code = match.group(1)
        filing_date = match.group(2)
        return edinet_code, filing_date
    return None, None

def get_security_code_from_xbrl(file_path, context_refs):
    """XBRLファイルから証券コードを取得"""
    parser = EdinetXbrlParser()
    try:
        xbrl_object = parser.parse_file(file_path)
        
        # 証券コード関連のキー（jpdei_cor:SecurityCodeDEIを優先）
        security_code_keys = [
            "jpdei_cor:SecurityCodeDEI",
            "dei:TradingSymbol",
            "jpcrp_cor:SecuritiesCode",
            "jppfs_cor:SecuritiesCode",
            "jpcrp_cor:SecurityCode",
            "jppfs_cor:SecurityCode"
        ]
        
        # 特別なコンテキスト参照も追加
        extended_context_refs = context_refs + ["FilingDateInstant"]
        
        for key in security_code_keys:
            for context_ref in extended_context_refs:
                try:
                    data = xbrl_object.get_data_by_context_ref(key, context_ref)
                    if data and data.get_value():
                        code = str(data.get_value()).strip()
                        # 5桁の証券コードを4桁に変換（末尾の0を削除）
                        if len(code) == 5 and code.endswith('0'):
                            code = code[:4]
                        return code
                except:
                    continue
        
        # context_refなしでも試してみる
        for key in security_code_keys:
            try:
                # すべてのコンテキストで検索
                all_data = xbrl_object.get_data_list(key)
                if all_data:
                    for data in all_data:
                        if data and data.get_value():
                            code = str(data.get_value()).strip()
                            # 5桁の証券コードを4桁に変換（末尾の0を削除）
                            if len(code) == 5 and code.endswith('0'):
                                code = code[:4]
                            return code
            except:
                continue
                
        return None
    except Exception as e:
        return None


def get_data_from_xbrl(file_path, key_groups, context_refs):
    """XBRLファイルから複数の財務データを取得"""
    parser = EdinetXbrlParser()
    try:
        xbrl_object = parser.parse_file(file_path)
        result = {}
        
        for data_name, keys in key_groups.items():
            for key in keys:
                for context_ref in context_refs:
                    try:
                        data = xbrl_object.get_data_by_context_ref(key, context_ref)
                        if data and data.get_value():
                            result[data_name] = str(data.get_value())
                            break
                    except:
                        continue
                if data_name in result:
                    break
        
        # gross_profitが取得できない場合、売上高-売上原価で計算
        if "gross_profit" not in result and "revenue" in result:
            cost_of_sales_keys = ["jppfs_cor:CostOfSales", "jpcrp_cor:CostOfSalesSummaryOfBusinessResults"]
            for key in cost_of_sales_keys:
                for context_ref in context_refs:
                    try:
                        cost_data = xbrl_object.get_data_by_context_ref(key, context_ref)
                        if cost_data and cost_data.get_value():
                            revenue = int(float(result["revenue"]))
                            cost_of_sales = int(float(cost_data.get_value()))
                            result["gross_profit"] = str(revenue - cost_of_sales)
                            break
                    except:
                        continue
                if "gross_profit" in result:
                    break
                    
        return result
    except Exception as e:
        return {"error": f"ファイル解析エラー: {e}"}

def format_for_dynamodb(company_name, financial_data, edinet_code, filing_date, security_code):
    """DynamoDB形式でデータを整形"""
    # 現在の日時を取得
    created_at = datetime.utcnow().isoformat() + "Z"
    
    dynamodb_item = {
        "company_name": {"S": company_name},
        "created_at": {"S": created_at}
    }
    
    # EDINETコード、証券コード、提出日を追加（取得できた場合のみ）
    if security_code:
        # 証券コード（jpdei_cor:SecurityCodeDEI）を格納
        dynamodb_item["security_code"] = {"S": security_code}
    elif edinet_code:
        # 証券コードが取得できない場合は後方互換性のためEDINETコードを格納
        dynamodb_item["security_code"] = {"S": edinet_code}
    
    if filing_date:
        dynamodb_item["filing_date"] = {"S": filing_date}
    
    # 財務データを追加
    for key, value in financial_data.items():
        if key != "error" and value:
            try:
                # 数値として変換可能な場合はN型、そうでなければS型
                float_value = float(value)
                dynamodb_item[key] = {"N": str(int(float_value))}
            except (ValueError, TypeError):
                dynamodb_item[key] = {"S": str(value)}
    
    return dynamodb_item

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
    
    # 財務指標のキー定義
    key_groups = {
        "revenue": [
            "jppfs_cor:NetSales",
            "jpcrp_cor:NetSalesSummaryOfBusinessResults",
            "jppfs_cor:OperatingRevenue1",
            "jpcrp_cor:OperatingRevenue1SummaryOfBusinessResults"
        ],
        "gross_profit": [
            "jppfs_cor:GrossProfit",
            "jpcrp_cor:GrossProfitSummaryOfBusinessResults",
            "jppfs_cor:OperatingGrossProfit",
            "jpcrp_cor:OperatingGrossProfitSummaryOfBusinessResults",
            "jppfs_cor:GrossProfitOnSales"
        ],
        "operating_profit": [
            "jppfs_cor:OperatingIncome",
            "jpcrp_cor:OperatingIncomeSummaryOfBusinessResults",
            "jppfs_cor:OperatingProfit",
            "jpcrp_cor:OperatingProfitSummaryOfBusinessResults"
        ],
        "net_income": [
            "jppfs_cor:NetIncome",
            "jpcrp_cor:NetIncomeSummaryOfBusinessResults",
            "jppfs_cor:ProfitLoss",
            "jpcrp_cor:ProfitLossSummaryOfBusinessResults",
            "jppfs_cor:ProfitAttributableToOwnersOfParent",
            "jpcrp_cor:ProfitAttributableToOwnersOfParentSummaryOfBusinessResults",
            "jppfs_cor:ProfitLossAttributableToOwnersOfParent",
            "jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults"
        ],
        "assets": [
            "jppfs_cor:Assets",
            "jppfs_cor:TotalAssets"
        ],
        "liabilities": [
            "jppfs_cor:Liabilities",
            "jppfs_cor:TotalLiabilities"
        ],
        "net_assets": [
            "jppfs_cor:NetAssets",
            "jppfs_cor:TotalNetAssets"
        ],
        "operating_cf": [
            "jppfs_cor:CashFlowsFromOperatingActivities",
            "jppfs_cor:NetCashProvidedByUsedInOperatingActivities",
            "jpcrp_cor:CashFlowsFromOperatingActivitiesSummaryOfBusinessResults",
            "jppfs_cor:NetCashProvidedByUsedInOperatingActivitiesIFRS",
            "jpcrp_cor:CashFlowsFromOperatingActivitiesIFRSSummaryOfBusinessResults",
            "jpcrp_cor:CashFlowsFromUsedInOperatingActivitiesIFRSSummaryOfBusinessResults",
            "jppfs_cor:NetCashFromOperatingActivities",
            "jppfs_cor:OperatingActivitiesNetCashFlow"
        ],
        "investing_cf": [
            "jppfs_cor:CashFlowsFromInvestingActivities",
            "jppfs_cor:NetCashProvidedByUsedInInvestingActivities",
            "jpcrp_cor:CashFlowsFromInvestingActivitiesSummaryOfBusinessResults",
            "jppfs_cor:NetCashUsedInInvestingActivities",
            "jppfs_cor:NetCashProvidedByUsedInInvestmentActivities",
            "jppfs_cor:NetCashFromInvestingActivities",
            "jppfs_cor:InvestingActivitiesNetCashFlow",
            "jpcrp_cor:CashFlowsFromUsedInInvestingActivitiesIFRSSummaryOfBusinessResults",
            "jppfs_cor:NetCashProvidedByUsedInInvestingActivitiesIFRS"
        ],
        "financing_cf": [
            "jppfs_cor:CashFlowsFromFinancingActivities",
            "jppfs_cor:NetCashProvidedByUsedInFinancingActivities",
            "jpcrp_cor:CashFlowsFromFinancingActivitiesSummaryOfBusinessResults",
            "jppfs_cor:NetCashProvidedByUsedInFinancingActivitiesIFRS",
            "jpcrp_cor:CashFlowsFromFinancingActivitiesIFRSSummaryOfBusinessResults",
            "jpcrp_cor:CashFlowsFromUsedInFinancingActivitiesIFRSSummaryOfBusinessResults",
            "jppfs_cor:NetCashFromFinancingActivities",
            "jppfs_cor:FinancingActivitiesNetCashFlow"
        ]
    }
    
    # 複数のcontext_refを試す
    context_refs = [
        "CurrentYearDuration",
        "CurrentYearDuration_NonConsolidatedMember",
        "CurrentYearDuration_ConsolidatedMember",
        "CurrentYearInstant",
        "CurrentYearInstant_NonConsolidatedMember",
        "CurrentYearInstant_ConsolidatedMember"
    ]
    
    results = []
    
    # 各企業から財務データを取得
    for company_name, file_path in company_files.items():
        # EDINETコードと提出日を抽出
        edinet_code, filing_date = extract_security_code_and_filing_date(file_path)
        
        # XBRLファイルから証券コードを取得
        security_code = get_security_code_from_xbrl(file_path, context_refs)
        
        # 財務データを取得
        financial_data = get_data_from_xbrl(file_path, key_groups, context_refs)
        
        if "error" not in financial_data and financial_data:
            # DynamoDB形式で整形
            dynamodb_item = format_for_dynamodb(company_name, financial_data, edinet_code, filing_date, security_code)
            results.append(dynamodb_item)
            
            print(f"{company_name}: データ取得完了 (証券コード: {security_code or 'N/A'})")
        else:
            print(f"{company_name}: データ取得失敗")
    
    # 結果をJSONファイルに保存
    with open('financial_data.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n{len(results)}社の財務データをfinancial_data.jsonに保存しました")

if __name__ == "__main__":
    main()