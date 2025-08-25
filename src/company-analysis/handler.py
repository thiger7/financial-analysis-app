import json
import boto3
import os
from decimal import Decimal
from boto3.dynamodb.conditions import Attr
from urllib import request
from datetime import datetime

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

def get_company_analysis(company_name, year=None):
    """Gemini APIを使って企業分析を取得"""
    try:
        print(f"Getting AI analysis for company: '{company_name}', year: {year}")
        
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
        
        if not all_items:
            return create_response(404, {'error': 'Company not found'})
        
        # 年度が指定されている場合は該当年度のデータを取得
        if year:
            target_year_items = [item for item in all_items if item.get('filing_date', '').startswith(year)]
            if not target_year_items:
                return create_response(404, {'error': f'Data not found for year {year}'})
            company_data = target_year_items[0]  # 該当年度の最初のデータを使用
        else:
            # 年度未指定の場合は最新年度のデータを取得
            sorted_items = sorted(all_items, key=lambda x: x.get('filing_date', ''), reverse=True)
            company_data = sorted_items[0]
        
        # 財務データを整理
        financial_summary = {
            '企業名': company_data.get('company_name'),
            '証券コード': company_data.get('security_code'),
            '決算日': company_data.get('filing_date'),
            '売上高': f"{float(company_data.get('revenue', 0))/100000000:.1f}億円",
            '営業利益': f"{float(company_data.get('operating_profit', 0))/100000000:.1f}億円",
            '当期純利益': f"{float(company_data.get('net_income', 0))/100000000:.1f}億円",
            '総資産': f"{float(company_data.get('assets', 0))/100000000:.1f}億円",
            '自己資本比率': f"{(float(company_data.get('net_assets', 0))/float(company_data.get('assets', 1)))*100:.1f}%",
            '営業CF': f"{float(company_data.get('operating_cf', 0))/100000000:.1f}億円",
            '投資CF': f"{float(company_data.get('investing_cf', 0))/100000000:.1f}億円",
            '財務CF': f"{float(company_data.get('financing_cf', 0))/100000000:.1f}億円"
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
        import boto3
        ssm = boto3.client('ssm', region_name='ap-northeast-1')
        param_name = os.environ.get('GEMINI_API_KEY_PARAM', '/financial-api/gemini-api-key')
        try:
            response = ssm.get_parameter(Name=param_name, WithDecryption=True)
            gemini_api_key = response['Parameter']['Value']
        except Exception as e:
            print(f"Failed to get API key from SSM: {str(e)}")
            return create_response(500, {'error': 'API key not configured'})
        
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
        print(f"Payload: {json.dumps(payload, ensure_ascii=False)}")
        req = request.Request(api_url, data=data, headers=headers)
        
        with request.urlopen(req, timeout=30) as response:
            response_body = response.read().decode('utf-8')
            gemini_data = json.loads(response_body)
            
            if 'candidates' in gemini_data and len(gemini_data['candidates']) > 0:
                analysis_text = gemini_data['candidates'][0]['content']['parts'][0]['text']
                
                # 分析結果をDynamoDBに保存
                try:
                    table.update_item(
                        Key={
                            'security_code': company_data.get('security_code'),
                            'filing_date': company_data.get('filing_date')
                        },
                        UpdateExpression='SET analytics = :analytics, analytics_generated_at = :generated_at',
                        ExpressionAttributeValues={
                            ':analytics': analysis_text,
                            ':generated_at': datetime.now().isoformat()
                        }
                    )
                    print(f"Analytics saved to DynamoDB for {company_name}")
                except Exception as save_error:
                    print(f"Failed to save analytics to DynamoDB: {str(save_error)}")
                    # 保存エラーがあってもレスポンスは返す
                
                return create_response(200, {
                    'company_name': company_name,
                    'analysis': analysis_text,
                    'financial_summary': financial_summary,
                    'generated_at': company_data.get('created_at')
                })
            else:
                return create_response(500, {'error': 'No analysis generated by AI'})
    
    except Exception as e:
        print(f"Error getting AI analysis: {str(e)}")
        # HTTPエラーの場合、レスポンスボディを取得
        if hasattr(e, 'read'):
            try:
                error_body = e.read().decode('utf-8')
                print(f"Error response body: {error_body}")
            except:
                pass
        if 'timeout' in str(e).lower():
            return create_response(408, {'error': 'AI analysis service timeout'})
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
        else:
            # API Gateway形式
            method = event.get('httpMethod', 'GET')
            path = event.get('path', '/')
        
        
        print(f"Request: {method} {path}")
        
        if method == 'GET':
            # パスパラメータから企業名を取得
            path_segments = path.strip('/').split('/')
            if len(path_segments) >= 2 and path_segments[0] == 'analysis':
                # /analysis/{company_name} から会社名を抽出
                company_name = path_segments[1]
                if company_name:
                    # URLデコード（日本語企業名対応）
                    import urllib.parse
                    try:
                        company_name = urllib.parse.unquote(company_name)
                        company_name = urllib.parse.unquote(company_name)  # 二重エンコード対応
                        
                        # クエリパラメータから年度を取得
                        year = None
                        if 'queryStringParameters' in event and event['queryStringParameters']:
                            year = event['queryStringParameters'].get('year')
                        
                        print(f"Getting analysis for company: '{company_name}', year: {year}")
                        return get_company_analysis(company_name, year)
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
