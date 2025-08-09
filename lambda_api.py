import json
import boto3
from urllib import request, parse
from decimal import Decimal
import os
from boto3.dynamodb.conditions import Key, Attr

# DynamoDB接続
dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-1')
table_name = os.environ.get('DYNAMODB_TABLE', 'company-earnings')
table = dynamodb.Table(table_name)

def decimal_default(obj):
    """DecimalをJSONシリアライズ可能な型に変換"""
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError

def cors_response(status_code, body):
    """CORS対応のレスポンス"""
    return {
        'statusCode': status_code,
        'headers': {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': '*',
            'Access-Control-Allow-Methods': '*',
            'Access-Control-Allow-Credentials': 'false',
            'Content-Type': 'application/json'
        },
        'body': json.dumps(body, default=decimal_default, ensure_ascii=False)
    }

def get_all_companies():
    """全企業リストを取得（重複排除済み）"""
    try:
        response = table.scan(
            ProjectionExpression='company_name, security_code, filing_date'
        )
        
        # 企業名をキーとした辞書で重複を排除
        companies_dict = {}
        for item in response['Items']:
            company_name = item['company_name']
            filing_date = item.get('filing_date', '')
            
            if company_name not in companies_dict:
                companies_dict[company_name] = {
                    'company_name': company_name,
                    'security_code': item['security_code'],
                    'filing_dates': [filing_date] if filing_date else [],
                    'latest_filing_date': filing_date
                }
            else:
                # 既存企業の場合、決算日リストに追加
                if filing_date and filing_date not in companies_dict[company_name]['filing_dates']:
                    companies_dict[company_name]['filing_dates'].append(filing_date)
                    # 最新の決算日を更新
                    if filing_date > companies_dict[company_name]['latest_filing_date']:
                        companies_dict[company_name]['latest_filing_date'] = filing_date
        
        # 決算日をソートして整理
        for company_name, company_data in companies_dict.items():
            company_data['filing_dates'].sort(reverse=True)  # 新しい順
            # 年度リストも追加
            company_data['available_years'] = sorted(list(set([
                date[:4] for date in company_data['filing_dates'] if date
            ])), reverse=True)
        
        companies = list(companies_dict.values())
        
        # 会社名でソート
        companies.sort(key=lambda x: x['company_name'])
        
        return cors_response(200, {
            'companies': companies,
            'count': len(companies)
        })
    
    except Exception as e:
        print(f"Error getting companies: {str(e)}")
        return cors_response(500, {'error': 'Internal server error'})

def get_company_financial_data(company_name, filing_year=None):
    """特定企業の財務データを取得（年度指定可能）"""
    try:
        print(f"Searching for company: '{company_name}', year: {filing_year}")
        response = table.scan(
            FilterExpression=Attr('company_name').eq(company_name)
        )
        print(f"Scan result: {len(response.get('Items', []))} items found")
        
        if not response['Items']:
            return cors_response(404, {'error': 'Company not found'})
        
        # 年度フィルタリング
        filtered_data = response['Items']
        if filing_year:
            filtered_data = [
                item for item in response['Items'] 
                if item.get('filing_date', '').startswith(filing_year)
            ]
        
        if not filtered_data:
            return cors_response(404, {'error': f'Data not found for {filing_year}' if filing_year else 'No data found'})
        
        # 複数年度データがある場合は最新を選択、指定年度がある場合はその年度データを返す
        company_data = sorted(filtered_data, key=lambda x: x.get('filing_date', ''), reverse=True)[0]
        
        # 利用可能な年度を計算
        available_years = sorted(list(set([
            item.get('filing_date', '')[:4] for item in response['Items'] 
            if item.get('filing_date')
        ])), reverse=True)
        
        # 必要な財務データを整理
        financial_data = {
            'company_name': company_data.get('company_name'),
            'security_code': company_data.get('security_code'),
            'filing_date': company_data.get('filing_date'),
            'created_at': company_data.get('created_at'),
            'available_years': available_years,
            'revenue': float(company_data.get('revenue', 0)),
            'gross_profit': float(company_data.get('gross_profit', 0)),
            'operating_profit': float(company_data.get('operating_profit', 0)),
            'net_income': float(company_data.get('net_income', 0)),
            'assets': float(company_data.get('assets', 0)),
            'liabilities': float(company_data.get('liabilities', 0)),
            'net_assets': float(company_data.get('net_assets', 0)),
            'operating_cf': float(company_data.get('operating_cf', 0)),
            'investing_cf': float(company_data.get('investing_cf', 0)),
            'financing_cf': float(company_data.get('financing_cf', 0))
        }
        
        # 財務比率を計算
        if financial_data['assets'] > 0:
            financial_data['equity_ratio'] = (financial_data['net_assets'] / financial_data['assets']) * 100
        else:
            financial_data['equity_ratio'] = 0
        
        # 企業タイプを判定
        financial_data['company_type'] = analyze_company_type(
            financial_data['operating_cf'],
            financial_data['investing_cf'], 
            financial_data['financing_cf']
        )
        
        return cors_response(200, financial_data)
    
    except Exception as e:
        print(f"Error getting company data: {str(e)}")
        return cors_response(500, {'error': 'Internal server error'})

def search_companies(search_term):
    """企業を部分一致で検索（重複排除済み）"""
    try:
        print(f"Searching companies with term: '{search_term}'")
        response = table.scan(
            FilterExpression=Attr('company_name').contains(search_term),
            ProjectionExpression='company_name, security_code, filing_date'
        )
        
        # 企業名をキーとした辞書で重複を排除
        companies_dict = {}
        for item in response['Items']:
            company_name = item['company_name']
            filing_date = item.get('filing_date', '')
            
            if company_name not in companies_dict:
                companies_dict[company_name] = {
                    'company_name': company_name,
                    'security_code': item['security_code'],
                    'filing_dates': [filing_date] if filing_date else [],
                    'latest_filing_date': filing_date
                }
            else:
                # 既存企業の場合、決算日リストに追加
                if filing_date and filing_date not in companies_dict[company_name]['filing_dates']:
                    companies_dict[company_name]['filing_dates'].append(filing_date)
                    # 最新の決算日を更新
                    if filing_date > companies_dict[company_name]['latest_filing_date']:
                        companies_dict[company_name]['latest_filing_date'] = filing_date
        
        # 決算日をソートして整理
        for company_name, company_data in companies_dict.items():
            company_data['filing_dates'].sort(reverse=True)  # 新しい順
            # 年度リストも追加
            company_data['available_years'] = sorted(list(set([
                date[:4] for date in company_data['filing_dates'] if date
            ])), reverse=True)
        
        companies = list(companies_dict.values())
        
        # 会社名でソート
        companies.sort(key=lambda x: x['company_name'])
        
        return cors_response(200, {
            'companies': companies,
            'count': len(companies),
            'search_term': search_term
        })
    
    except Exception as e:
        print(f"Error searching companies: {str(e)}")
        return cors_response(500, {'error': 'Internal server error'})

def analyze_company_type(operating_cf, investing_cf, financing_cf):
    """キャッシュフローパターンから企業タイプを判定"""
    op_positive = operating_cf > 0
    inv_positive = investing_cf > 0
    fin_positive = financing_cf > 0
    
    if op_positive and not inv_positive and not fin_positive:
        return {
            'type': '優良企業タイプ',
            'description': '本業で稼いだお金で投資し、借入金返済や配当を行う健全な企業',
            'health_score': 5,
            'color': '#28a745'  # 緑
        }
    elif op_positive and not inv_positive and fin_positive:
        return {
            'type': '積極投資タイプ',
            'description': '成長戦略として外部資金を調達し、積極的な投資を行っている企業',
            'health_score': 4,
            'color': '#17a2b8'  # 青
        }
    elif op_positive and inv_positive and not fin_positive:
        return {
            'type': '選択と集中タイプ',
            'description': '資産売却で得た資金で借入金返済を行い、財務体質の改善を図る企業',
            'health_score': 3,
            'color': '#ffc107'  # 黄
        }
    elif not op_positive and not inv_positive and fin_positive:
        return {
            'type': 'ベンチャータイプ',
            'description': '成長段階で外部資金調達により事業拡大を図っている企業',
            'health_score': 2,
            'color': '#fd7e14'  # オレンジ
        }
    else:  # not op_positive and inv_positive and fin_positive
        return {
            'type': 'ジリ貧タイプ',
            'description': '本業で稼げず、資産売却と借入で資金繰りを行っている危険な状態',
            'health_score': 1,
            'color': '#dc3545'  # 赤
        }

def get_company_analysis(company_name):
    """Gemini APIを使って企業分析を取得"""
    try:
        print(f"Getting AI analysis for company: '{company_name}'")
        
        # 企業の財務データを取得
        response = table.scan(
            FilterExpression=Attr('company_name').eq(company_name)
        )
        
        if not response['Items']:
            return cors_response(404, {'error': 'Company not found'})
        
        company_data = response['Items'][0]
        
        # 財務データを整理
        financial_summary = {
            '企業名': company_data.get('company_name'),
            '証券コード': company_data.get('security_code'),
            '決算日': company_data.get('filing_date'),
            '売上高': f"{float(company_data.get('revenue', 0))/1000000000:.1f}億円",
            '営業利益': f"{float(company_data.get('operating_profit', 0))/1000000000:.1f}億円",
            '当期純利益': f"{float(company_data.get('net_income', 0))/1000000000:.1f}億円",
            '総資産': f"{float(company_data.get('assets', 0))/1000000000:.1f}億円",
            '自己資本比率': f"{(float(company_data.get('net_assets', 0))/float(company_data.get('assets', 1)))*100:.1f}%",
            '営業CF': f"{float(company_data.get('operating_cf', 0))/1000000000:.1f}億円",
            '投資CF': f"{float(company_data.get('investing_cf', 0))/1000000000:.1f}億円",
            '財務CF': f"{float(company_data.get('financing_cf', 0))/1000000000:.1f}億円"
        }
        
        # Gemini APIに送るプロンプト
        prompt = f"""
以下の企業の財務データを分析して、企業概要と財務分析を日本語で簡潔に提供してください。

企業データ:
{json.dumps(financial_summary, ensure_ascii=False, indent=2)}

以下の形式で回答してください:

## 企業概要
この企業の業界、事業内容、特徴について簡潔に説明してください（150文字程度）。

## 財務分析
### 収益性
売上高、営業利益、当期純利益の状況と傾向について分析してください。

### 安全性  
自己資本比率と財務の安全性について評価してください。

### キャッシュフロー
営業CF、投資CF、財務CFの状況から企業の資金状況を分析してください。

## 総合評価
この企業の強みと課題、投資観点からの評価を簡潔にまとめてください（100文字程度）。
"""
        
        # Gemini API呼び出し
        gemini_api_key = os.environ.get('GEMINI_API_KEY')
        if not gemini_api_key:
            return cors_response(500, {'error': 'GEMINI_API_KEY not configured'})
        
        api_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
        
        headers = {
            'x-goog-api-key': gemini_api_key,
            'Content-Type': 'application/json'
        }
        
        payload = {
            "contents": [{
                "parts": [{
                    "text": prompt
                }]
            }],
            "generationConfig": {
                "thinkingConfig": {
                    "thinkingBudget": 0
                }
            }
        }
        
        data = json.dumps(payload).encode('utf-8')
        
        print(f"Calling Gemini API...")
        req = request.Request(api_url, data=data, headers=headers)
        
        with request.urlopen(req, timeout=30) as response:
            response_body = response.read().decode('utf-8')
            gemini_data = json.loads(response_body)
            
            if 'candidates' in gemini_data and len(gemini_data['candidates']) > 0:
                analysis_text = gemini_data['candidates'][0]['content']['parts'][0]['text']
                
                return cors_response(200, {
                    'company_name': company_name,
                    'analysis': analysis_text,
                    'financial_summary': financial_summary,
                    'generated_at': company_data.get('created_at')
                })
            else:
                return cors_response(500, {'error': 'No analysis generated by AI'})
    
    except Exception as e:
        print(f"Error getting AI analysis: {str(e)}")
        if 'timeout' in str(e).lower():
            return cors_response(408, {'error': 'AI analysis service timeout'})
        return cors_response(500, {'error': 'Internal server error'})

def compare_companies(company_names):
    """複数企業の比較データを取得"""
    try:
        print(f"Comparing companies: {company_names}")
        companies_data = []
        
        for company_name in company_names:
            print(f"Processing company: '{company_name}'")
            response = table.scan(
                FilterExpression=Attr('company_name').eq(company_name)
            )
            
            if response['Items']:
                company_data = response['Items'][0]
                companies_data.append({
                    'company_name': company_data.get('company_name'),
                    'revenue': float(company_data.get('revenue', 0)),
                    'operating_profit': float(company_data.get('operating_profit', 0)),
                    'net_income': float(company_data.get('net_income', 0)),
                    'assets': float(company_data.get('assets', 0)),
                    'equity_ratio': (float(company_data.get('net_assets', 0)) / 
                                   float(company_data.get('assets', 1))) * 100,
                    'company_type': analyze_company_type(
                        float(company_data.get('operating_cf', 0)),
                        float(company_data.get('investing_cf', 0)),
                        float(company_data.get('financing_cf', 0))
                    )
                })
        
        return cors_response(200, {
            'companies': companies_data,
            'count': len(companies_data)
        })
    
    except Exception as e:
        print(f"Error comparing companies: {str(e)}")
        return cors_response(500, {'error': 'Internal server error'})

def lambda_handler(event, context):
    """Lambda関数のメインハンドラー"""
    try:
        print(f"Event: {event}")
        
        # Lambda関数URLとAPI Gatewayの両方に対応
        if 'requestContext' in event and 'http' in event['requestContext']:
            # Lambda関数URL形式
            method = event['requestContext']['http']['method']
            path = event['requestContext']['http']['path']
            query_params = event.get('queryStringParameters') or {}
        else:
            # API Gateway形式（フォールバック）
            method = event.get('httpMethod', 'GET')
            path = event.get('path', '/')
            query_params = event.get('queryStringParameters') or {}
        
        # CORS プリフライトリクエスト対応
        if method == 'OPTIONS':
            return cors_response(200, {})
        
        print(f"Request: {method} {path}")
        print(f"Query params: {query_params}")
        
        if method == 'GET':
            if path == '/companies':
                return get_all_companies()
            
            elif path.startswith('/company/'):
                # /company/{company_name} から会社名を抽出
                company_name = path.split('/company/')[-1]
                filing_year = query_params.get('year')
                if company_name:
                    # URLデコード（日本語企業名対応）
                    import urllib.parse
                    try:
                        # 複数回のデコードに対応
                        company_name = urllib.parse.unquote(company_name)
                        company_name = urllib.parse.unquote(company_name)  # 二重エンコード対応
                        print(f"Decoded company name: '{company_name}', year: {filing_year}")
                        return get_company_financial_data(company_name, filing_year)
                    except Exception as e:
                        print(f"URL decode error: {str(e)}")
                        return cors_response(400, {'error': f'Invalid company name encoding: {str(e)}'})
                else:
                    return cors_response(400, {'error': 'Company name required'})
            
            elif path == '/search':
                query = query_params.get('q', '')
                if query:
                    import urllib.parse
                    search_term = urllib.parse.unquote(query)
                    return search_companies(search_term)
                else:
                    return cors_response(400, {'error': 'Search query required'})
            
            elif path == '/compare':
                company_ids = query_params.get('ids', '')
                if company_ids:
                    import urllib.parse
                    company_names = [urllib.parse.unquote(name.strip()) 
                                   for name in company_ids.split(',')]
                    return compare_companies(company_names)
                else:
                    return cors_response(400, {'error': 'Company IDs required'})
            
            elif path.startswith('/analysis/'):
                # /analysis/{company_name} から会社名を抽出
                company_name = path.split('/analysis/')[-1]
                if company_name:
                    # URLデコード（日本語企業名対応）
                    import urllib.parse
                    try:
                        company_name = urllib.parse.unquote(company_name)
                        company_name = urllib.parse.unquote(company_name)  # 二重エンコード対応
                        print(f"Getting analysis for company: '{company_name}'")
                        return get_company_analysis(company_name)
                    except Exception as e:
                        print(f"URL decode error: {str(e)}")
                        return cors_response(400, {'error': f'Invalid company name encoding: {str(e)}'})
                else:
                    return cors_response(400, {'error': 'Company name required'})
            
            else:
                return cors_response(404, {'error': 'Endpoint not found'})
        
        else:
            return cors_response(405, {'error': 'Method not allowed'})
    
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return cors_response(500, {'error': 'Internal server error'})

# ローカルテスト用
if __name__ == '__main__':
    # テスト用のeventを作成
    test_event = {
        'httpMethod': 'GET',
        'path': '/companies',
        'queryStringParameters': None
    }
    
    result = lambda_handler(test_event, None)
    print(json.dumps(result, indent=2, ensure_ascii=False))