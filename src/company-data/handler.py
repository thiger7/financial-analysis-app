import json
import boto3
import os
from decimal import Decimal
from boto3.dynamodb.conditions import Attr

# DynamoDB接続
dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-1')
table_name = os.environ.get('DYNAMODB_TABLE', 'company-earnings')
table = dynamodb.Table(table_name)

def decimal_default(obj):
    """DecimalをJSONシリアライズ可能な型に変換"""
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError

def create_response(status_code, body):
    """レスポンス作成"""
    return {
        'statusCode': status_code,
        'body': json.dumps(body, default=decimal_default, ensure_ascii=False)
    }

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

def get_company_financial_data(company_name, filing_year=None):
    """特定企業の財務データを取得（年度指定可能）"""
    try:
        print(f"Searching for company: '{company_name}', year: {filing_year}")
        
        # ページネーション対応の企業名完全一致検索
        all_items = []
        last_evaluated_key = None
        
        while True:
            if last_evaluated_key:
                response = table.scan(
                    FilterExpression=Attr('company_name').eq(company_name),
                    ExclusiveStartKey=last_evaluated_key
                )
            else:
                response = table.scan(
                    FilterExpression=Attr('company_name').eq(company_name)
                )
            
            all_items.extend(response['Items'])
            
            # 次のページがない場合は終了
            if 'LastEvaluatedKey' not in response:
                break
                
            last_evaluated_key = response['LastEvaluatedKey']
        
        # 結果を統一形式に変換
        response = {'Items': all_items}
        print(f"Scan result: {len(response.get('Items', []))} items found")
        
        if not response['Items']:
            return create_response(404, {'error': 'Company not found'})
        
        # 年度フィルタリング
        filtered_data = response['Items']
        if filing_year:
            filtered_data = [
                item for item in response['Items'] 
                if item.get('filing_date', '').startswith(filing_year)
            ]
        
        if not filtered_data:
            return create_response(404, {'error': f'Data not found for {filing_year}' if filing_year else 'No data found'})
        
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
        
        return create_response(200, financial_data)
    
    except Exception as e:
        print(f"Error getting company data: {str(e)}")
        return create_response(500, {'error': 'Internal server error'})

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
            # API Gateway形式
            method = event.get('httpMethod', 'GET')
            path = event.get('path', '/')
            query_params = event.get('queryStringParameters') or {}
        
        
        print(f"Request: {method} {path}")
        print(f"Query params: {query_params}")
        
        if method == 'GET':
            # パスパラメータから企業名を取得
            path_segments = path.strip('/').split('/')
            if len(path_segments) >= 2 and path_segments[0] == 'company':
                # /company/{company_name} から会社名を抽出
                company_name = path_segments[1]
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
                        return create_response(400, {'error': f'Invalid company name encoding: {str(e)}'})
                else:
                    return create_response(400, {'error': 'Company name required'})
            else:
                return create_response(404, {'error': 'Endpoint not found'})
        else:
            return create_response(405, {'error': 'Method not allowed'})
    
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return create_response(500, {'error': 'Internal server error'})