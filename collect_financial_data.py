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

def extract_zip_files(download_dir="download_file", clean_existing=False):
    """ZIPファイルを解凍し、フラット構造で.xbrlファイルを配置する"""
    zip_files = glob.glob(os.path.join(download_dir, "*.zip"))
    
    for zip_file in zip_files:
        company_name = os.path.splitext(os.path.basename(zip_file))[0]
        
        # ZIPファイルの内容に基づいてユニークな解凍ディレクトリを作成
        extract_dir = os.path.join(download_dir, f"{company_name}_temp_{os.path.getmtime(zip_file)}")
        
        try:
            with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            # .xbrl以外のファイルを削除
            cleanup_non_xbrl_files(extract_dir)
            
            # 企業ディレクトリの準備
            final_dir = os.path.join(download_dir, company_name)
            
            # 既存のXBRL構造をクリーンアップ（オプション）
            if clean_existing and os.path.exists(final_dir):
                xbrl_subdir = os.path.join(final_dir, "XBRL")
                if os.path.exists(xbrl_subdir):
                    print(f"既存のXBRL構造をクリーンアップ: {company_name}")
                    import shutil
                    shutil.rmtree(xbrl_subdir, ignore_errors=True)
            
            if not os.path.exists(final_dir):
                os.makedirs(final_dir)
            
            # jpcrp030000で始まるXBRLファイルのみを企業ディレクトリ直下に移動
            moved_files = []
            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file.endswith('.xbrl') and file.startswith('jpcrp030000'):
                        src_path = os.path.join(root, file)
                        # ファイル名のみを使用してフラット構造で配置
                        dst_path = os.path.join(final_dir, file)
                        
                        # ファイル移動（既存ファイルは上書きしない）
                        if not os.path.exists(dst_path):
                            os.rename(src_path, dst_path)
                            moved_files.append(file)
                        else:
                            print(f"ファイル既存のためスキップ: {file}")
                    elif file.endswith('.xbrl'):
                        print(f"jpcrp030000以外のためスキップ: {file}")
            
            if moved_files:
                print(f"解凍完了: {company_name} ({len(moved_files)}ファイル)")
            
            # 一時ディレクトリを削除
            import shutil
            shutil.rmtree(extract_dir, ignore_errors=True)
            
        except Exception as e:
            print(f"解凍エラー {zip_file}: {e}")

def move_file_to_succeeded(file_path):
    """処理済みファイルをsucceededフォルダに移動"""
    import shutil
    
    # download_file/企業名/ファイル名.xbrl の形式
    path_parts = file_path.split('/')
    if len(path_parts) >= 3 and path_parts[0] == "download_file":
        company_name = path_parts[1]
        filename = path_parts[-1]
        
        # succeededフォルダの企業ディレクトリを作成
        succeeded_dir = f"download_file/succeeded/{company_name}"
        os.makedirs(succeeded_dir, exist_ok=True)
        
        # ファイル移動
        dest_path = os.path.join(succeeded_dir, filename)
        try:
            shutil.move(file_path, dest_path)
            print(f"  → {filename} を succeeded/{company_name}/ に移動")
        except Exception as e:
            print(f"  ⚠️  ファイル移動エラー: {e}")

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

def cleanup_existing_companies(download_dir="download_file"):
    """既存の企業ディレクトリからjpcrp030000以外のXBRLファイルを削除"""
    company_dirs = [d for d in os.listdir(download_dir) 
                   if os.path.isdir(os.path.join(download_dir, d)) and not d.endswith('.zip')]
    
    for company_name in company_dirs:
        company_dir = os.path.join(download_dir, company_name)
        removed_count = 0
        
        # 企業ディレクトリ内のファイルをチェック
        for file in os.listdir(company_dir):
            if file.endswith('.xbrl') and not file.startswith('jpcrp030000'):
                file_path = os.path.join(company_dir, file)
                try:
                    os.remove(file_path)
                    removed_count += 1
                except Exception as e:
                    print(f"ファイル削除エラー {file}: {e}")
        
        if removed_count > 0:
            print(f"{company_name}: {removed_count}個のjpcrp030000以外のファイルを削除")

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
    # 既存企業ディレクトリからjpcrp030000以外のXBRLファイルを削除
    print("既存ファイルのクリーンアップを開始...")
    cleanup_existing_companies()
    
    # ZIPファイルを解凍（既存のXBRL構造をクリーンアップ）
    extract_zip_files(clean_existing=True)
    
    # 既存データを読み込み
    existing_data = []
    existing_combinations = set()
    try:
        with open('financial_data.json', 'r', encoding='utf-8') as f:
            existing_data = json.load(f)
            for item in existing_data:
                company_name = item["company_name"]["S"]
                filing_date = item.get("filing_date", {}).get("S", "")
                existing_combinations.add((company_name, filing_date))
    except FileNotFoundError:
        print("既存のfinancial_data.jsonが見つかりません。新規作成します。")
    
    # succeededフォルダ内は除外してXBRLファイルを検索
    all_xbrl_files = [
        f for f in glob.glob("download_file/**/*.xbrl", recursive=True)
        if "/succeeded/" not in f
    ]
    
    if not all_xbrl_files:
        print("XBRLファイルが見つかりません")
        return
    
    # すべてのXBRLファイルを処理対象とする（重複チェックは後で行う）
    company_files = {}
    for file_path in all_xbrl_files:
        company_name = file_path.split('/')[1]
        # 同じ企業の複数ファイルも含める
        if company_name not in company_files:
            company_files[company_name] = []
        company_files[company_name].append(file_path)
    
    # ファイルをフラットに展開
    all_files_to_process = {}
    for company_name, file_list in company_files.items():
        for i, file_path in enumerate(file_list):
            # ユニークなキーを生成（企業名 + ファイル番号）
            unique_key = f"{company_name}_{i}" if i > 0 else company_name
            all_files_to_process[unique_key] = file_path
    
    if not company_files:
        print("処理対象の新しい企業がありません")
        return
    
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
    processed_companies = set()  # 処理成功した企業を記録
    
    # 各ファイルから財務データを取得
    for unique_key, file_path in all_files_to_process.items():
        # 実際の企業名を取得（ユニークキーから企業名を抽出）
        company_name = unique_key.split('_')[0] if '_' in unique_key else unique_key
        # EDINETコードと提出日を抽出
        edinet_code, filing_date = extract_security_code_and_filing_date(file_path)
        
        # 重複チェック（企業名 + 提出日の組み合わせ）
        if (company_name, filing_date) in existing_combinations:
            print(f"{company_name} ({filing_date}): 既存データのためスキップ")
            continue
        
        # XBRLファイルから証券コードを取得
        security_code = get_security_code_from_xbrl(file_path, context_refs)
        
        # 財務データを取得
        financial_data = get_data_from_xbrl(file_path, key_groups, context_refs)
        
        if "error" not in financial_data and financial_data:
            # DynamoDB形式で整形
            dynamodb_item = format_for_dynamodb(company_name, financial_data, edinet_code, filing_date, security_code)
            results.append(dynamodb_item)
            processed_companies.add(company_name)  # 処理成功した企業を記録
            
            # 処理済みファイルをsucceededフォルダに移動
            move_file_to_succeeded(file_path)
            
            print(f"{company_name} ({filing_date}): データ取得完了 (証券コード: {security_code or 'N/A'})")
        else:
            print(f"{company_name} ({filing_date}): データ取得失敗")
    
    # 既存データに新しいデータを追加してJSONファイルに保存
    all_data = existing_data + results
    with open('financial_data.json', 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
    
    print(f"\n{len(results)}社の新しい財務データを追加しました（合計: {len(all_data)}社）")
    
    # 処理成功した企業とjpcrp030000ファイルが既存の企業のZIPファイルを削除
    zip_files_to_delete = set()
    
    # 処理成功した企業のZIPファイル
    for unique_key, file_path in all_files_to_process.items():
        company_name = unique_key.split('_')[0] if '_' in unique_key else unique_key
        if company_name in processed_companies:
            zip_path = f"download_file/{company_name}.zip"
            if os.path.exists(zip_path):
                zip_files_to_delete.add(zip_path)
    
    # jpcrp030000ファイルが既存の企業のZIPファイルも削除
    all_zip_files = glob.glob("download_file/*.zip")
    for zip_path in all_zip_files:
        company_name = os.path.splitext(os.path.basename(zip_path))[0]
        company_dir = f"download_file/{company_name}"
        
        # 企業ディレクトリが存在し、jpcrp030000ファイルが含まれている場合
        if os.path.exists(company_dir):
            jpcrp_files = glob.glob(f"{company_dir}/jpcrp030000*.xbrl")
            if jpcrp_files:
                zip_files_to_delete.add(zip_path)
    
    deleted_count = 0
    for zip_path in zip_files_to_delete:
        try:
            os.remove(zip_path)
            deleted_count += 1
            company_name = os.path.splitext(os.path.basename(zip_path))[0]
            print(f"ZIPファイル削除: {company_name}")
        except Exception as e:
            print(f"ZIPファイル削除エラー: {zip_path} - {e}")
    
    if deleted_count > 0:
        print(f"\n{deleted_count}個の処理済みZIPファイルを削除しました（容量節約）")
    
    # 残存ZIPファイル数を確認
    remaining_zip_count = len(glob.glob("download_file/*.zip"))
    if remaining_zip_count > 0:
        print(f"{remaining_zip_count}個のZIPファイルを保持しました（処理失敗または未処理）")

if __name__ == "__main__":
    main()