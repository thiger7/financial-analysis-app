import json
import boto3
import xml.etree.ElementTree as ET
import re
from urllib.parse import unquote_plus
from decimal import Decimal, InvalidOperation

# AWSクライアント
s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """
    S3イベントまたはSQSメッセージを処理してXBRLファイルを解析
    """
    print(f"Event received: {json.dumps(event)}")
    
    try:
        # SQSイベントの場合
        if 'Records' in event:
            results = []
            for record in event['Records']:
                if record.get('eventSource') == 'aws:sqs':
                    # SQS経由のS3イベント
                    s3_event = json.loads(record['body'])
                    if 'Records' in s3_event:
                        for s3_record in s3_event['Records']:
                            result = process_xbrl_file(s3_record)
                            results.append(result)
                elif record.get('eventSource') == 'aws:s3':
                    # 直接S3イベント
                    result = process_xbrl_file(record)
                    results.append(result)
            
            return {
                'statusCode': 200,
                'body': json.dumps({'processed': len(results), 'results': results})
            }
        else:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Unknown event format'})
            }
            
    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def process_xbrl_file(s3_record):
    """
    S3のXBRLファイルを解析してDynamoDBに保存
    """
    bucket_name = s3_record['s3']['bucket']['name']
    object_key = unquote_plus(s3_record['s3']['object']['key'])
    
    print(f"Processing XBRL file: s3://{bucket_name}/{object_key}")
    
    # xbrl-files/ で始まり .xbrl で終わるファイルのみ処理
    if not object_key.startswith('xbrl-files/') or not object_key.endswith('.xbrl'):
        print(f"Skipping non-target file: {object_key}")
        return {'skipped': object_key}
    
    try:
        # XBRLファイルをS3から取得
        response = s3.get_object(Bucket=bucket_name, Key=object_key)
        xbrl_content = response['Body'].read().decode('utf-8')
        
        # XBRLファイルを解析
        financial_data = parse_xbrl(xbrl_content, object_key)
        
        if financial_data:
            # DynamoDBに保存
            save_to_dynamodb(financial_data)
            
            print(f"Successfully processed and saved: {object_key}")
            return {
                'success': True,
                'xbrl_file': object_key,
                'company_name': financial_data.get('company_name', 'Unknown'),
                'security_code': financial_data.get('security_code', 'Unknown')
            }
        else:
            print(f"No financial data extracted from: {object_key}")
            return {
                'success': False,
                'xbrl_file': object_key,
                'message': 'No financial data extracted'
            }
            
    except Exception as e:
        print(f"Error processing {object_key}: {str(e)}")
        return {
            'success': False,
            'xbrl_file': object_key,
            'error': str(e)
        }

def parse_xbrl(xbrl_content, file_path):
    """
    XBRLファイルから財務データを抽出
    """
    try:
        # XML名前空間を定義
        namespaces = {
            'xbrli': 'http://www.xbrl.org/2003/instance',
            'jpcrp': 'http://disclosure.edinet-fsa.go.jp/taxonomy/jpcrp/2024-09-01',
            'jpcrp030000': 'http://disclosure.edinet-fsa.go.jp/taxonomy/jpcrp/2024-09-01/jpcrp030000',
            'jppfs': 'http://disclosure.edinet-fsa.go.jp/taxonomy/jppfs/2024-09-01',
            'jpdei_cor': 'http://disclosure.edinet-fsa.go.jp/taxonomy/jpdei/2013-08-31/jpdei_cor',
            'dei': 'http://xbrl.sec.gov/dei/2024'
        }
        
        # XMLを解析
        root = ET.fromstring(xbrl_content)
        
        # ファイルパスから企業名と期間を抽出
        path_parts = file_path.split('/')
        company_name = path_parts[2] if len(path_parts) > 2 else 'Unknown'
        period = path_parts[1] if len(path_parts) > 1 else 'Unknown'
        
        # 証券コードをXBRL内容から抽出
        security_code = extract_security_code_from_xbrl(root, namespaces)
        
        # filing_dateを期間から生成（例: 2025-07 -> 2025-07-31）
        filing_date = f"{period}-31" if period and period != 'Unknown' else None
        
        # 財務データを抽出
        financial_data = {
            'security_code': security_code,
            'filing_date': filing_date,
            'company_name': company_name,
            'period': period,
            'file_path': file_path
        }
        
        # 主要な財務項目を抽出
        financial_items = {
            'sales': extract_financial_value(root, namespaces, 'NetSales'),
            'operating_profit': extract_financial_value(root, namespaces, 'OperatingProfit'),
            'ordinary_profit': extract_financial_value(root, namespaces, 'OrdinaryProfit'),
            'net_income': extract_financial_value(root, namespaces, 'ProfitLoss'),
            'total_assets': extract_financial_value(root, namespaces, 'Assets'),
            'total_equity': extract_financial_value(root, namespaces, 'NetAssets'),
            'total_liabilities': extract_financial_value(root, namespaces, 'Liabilities')
        }
        
        # 抽出できた項目のみを追加
        for key, value in financial_items.items():
            if value is not None:
                financial_data[key] = value
        
        # 証券コードとfiling_dateが必須
        if not security_code or not filing_date:
            print(f"Warning: No security code or filing_date found in {file_path}")
            return None
            
        return financial_data
        
    except ET.ParseError as e:
        print(f"XML parsing error: {str(e)}")
        return None
    except Exception as e:
        print(f"Error parsing XBRL: {str(e)}")
        return None

def extract_security_code_from_xbrl(root, namespaces):
    """
    XBRL内容から証券コードを抽出
    """
    try:
        # 証券コード関連の要素名（優先順位順）
        security_code_elements = [
            'SecurityCodeDEI',
            'TradingSymbol', 
            'SecuritiesCode',
            'SecurityCode'
        ]
        
        # 複数の名前空間で検索
        for element_name in security_code_elements:
            for prefix in ['jpdei_cor', 'dei', 'jpcrp_cor', 'jppfs_cor', 'jpcrp030000', 'jppfs']:
                xpath = f".//{prefix}:{element_name}"
                elements = root.findall(xpath, namespaces)
                
                for element in elements:
                    value_text = element.text
                    if value_text:
                        code = str(value_text).strip()
                        # 5桁の証券コードを4桁に変換（末尾の0を削除）
                        if len(code) == 5 and code.endswith('0'):
                            code = code[:4]
                        # 4桁の数字かチェック
                        if len(code) == 4 and code.isdigit():
                            return code
        
        # 名前空間なしでも検索
        for element_name in security_code_elements:
            elements = root.findall(f".//*[local-name()='{element_name}']")
            for element in elements:
                value_text = element.text
                if value_text:
                    code = str(value_text).strip()
                    # 5桁の証券コードを4桁に変換（末尾の0を削除）
                    if len(code) == 5 and code.endswith('0'):
                        code = code[:4]
                    # 4桁の数字かチェック
                    if len(code) == 4 and code.isdigit():
                        return code
                        
        return None
        
    except Exception as e:
        print(f"Error extracting security code: {str(e)}")
        return None

def extract_financial_value(root, namespaces, element_name):
    """
    特定の財務項目の値を抽出
    """
    try:
        # 複数の名前空間で検索
        for prefix in ['jpcrp030000', 'jppfs']:
            xpath = f".//{prefix}:{element_name}"
            elements = root.findall(xpath, namespaces)
            
            for element in elements:
                # contextRefから期間情報を確認（最新期間を優先）
                context_ref = element.get('contextRef')
                if context_ref and 'CurrentYear' in context_ref:
                    value_text = element.text
                    if value_text:
                        try:
                            # 数値に変換（単位は円）
                            value = float(value_text)
                            return Decimal(str(value))
                        except (ValueError, InvalidOperation):
                            continue
            
            # CurrentYearが見つからない場合は任意の値を取得
            if elements:
                element = elements[0]
                value_text = element.text
                if value_text:
                    try:
                        value = float(value_text)
                        return Decimal(str(value))
                    except (ValueError, InvalidOperation):
                        continue
        
        return None
        
    except Exception as e:
        print(f"Error extracting {element_name}: {str(e)}")
        return None

def save_to_dynamodb(financial_data):
    """
    財務データをDynamoDBに保存
    """
    try:
        table = dynamodb.Table('company-earnings')
        
        # DynamoDB用にDecimalオブジェクトを処理
        item = {}
        for key, value in financial_data.items():
            if isinstance(value, Decimal):
                item[key] = value
            else:
                item[key] = str(value) if value is not None else None
        
        # タイムスタンプを追加
        from datetime import datetime
        item['updated_at'] = datetime.now().isoformat()
        item['data_source'] = 'xbrl_parser'
        
        table.put_item(Item=item)
        print(f"Saved to DynamoDB: {financial_data.get('security_code', 'Unknown')}")
        
    except Exception as e:
        print(f"Error saving to DynamoDB: {str(e)}")
        raise