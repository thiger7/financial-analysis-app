import json
import boto3
import os
from decimal import Decimal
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

def create_response(status_code, body):
    """レスポンス作成"""
    return {
        'statusCode': status_code,
        'body': json.dumps(body, default=decimal_default, ensure_ascii=False)
    }

def search_companies(search_term):
    """企業を部分一致で検索（重複排除済み）"""
    try:
        print(f"Searching companies with term: '{search_term}'")
        # 証券コードが数字のみの場合はQueryを使用（高速）
        if search_term.isdigit():
            # パーティションキーでQuery（最高速）
            response = table.query(
                KeyConditionExpression=Key('security_code').eq(search_term),
                ProjectionExpression='company_name, security_code, filing_date'
            )
            
            # Queryで見つからない場合はScanで企業名検索
            if not response['Items']:
                response = table.scan(
                    FilterExpression=Attr('company_name').contains(search_term),
                    ProjectionExpression='company_name, security_code, filing_date'
                )
        else:
            # 企業名検索はScanを使用（ページネーション対応）
            all_items = []
            last_evaluated_key = None
            
            while True:
                if last_evaluated_key:
                    response = table.scan(
                        FilterExpression=Attr('company_name').contains(search_term),
                        ProjectionExpression='company_name, security_code, filing_date',
                        ExclusiveStartKey=last_evaluated_key
                    )
                else:
                    response = table.scan(
                        FilterExpression=Attr('company_name').contains(search_term),
                        ProjectionExpression='company_name, security_code, filing_date'
                    )
                
                all_items.extend(response['Items'])
                
                # 次のページがない場合は終了
                if 'LastEvaluatedKey' not in response:
                    break
                
                last_evaluated_key = response['LastEvaluatedKey']
            
            # 結果を統一形式に変換
            response = {'Items': all_items}
        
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
        
        return create_response(200, {
            'companies': companies,
            'count': len(companies),
            'search_term': search_term
        })
    
    except Exception as e:
        print(f"Error searching companies: {str(e)}")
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
            query = query_params.get('q', '')
            if query:
                import urllib.parse
                search_term = urllib.parse.unquote(query)
                return search_companies(search_term)
            else:
                return create_response(400, {'error': 'Search query required'})
        else:
            return create_response(405, {'error': 'Method not allowed'})
    
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return create_response(500, {'error': 'Internal server error'})