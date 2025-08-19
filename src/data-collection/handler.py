import json
import boto3
import os
import requests
from datetime import datetime, timedelta, date
import tempfile
import shutil
from pathlib import Path

# AWSクライアント
dynamodb = boto3.client('dynamodb')
s3 = boto3.client('s3')
sqs = boto3.client('sqs')
ssm = boto3.client('ssm')

def lambda_handler(event, context):
    """
    月次データ収集のメイン処理
    """
    print(f"Event received: {json.dumps(event)}")
    
    try:
        # SQSイベントかEventBridgeイベントかを判定
        if 'Records' in event:
            # SQSイベントの場合
            results = []
            for record in event['Records']:
                if record.get('eventSource') == 'aws:sqs':
                    message_body = json.loads(record['body'])
                    result = process_sqs_message(message_body)
                    results.append(result)
            return {
                'statusCode': 200,
                'body': json.dumps({'processed': len(results), 'results': results})
            }
        else:
            # EventBridgeイベントの場合（月次収集開始）
            action = event.get('action', 'monthly_collection')
            
            if action == 'monthly_collection':
                return handle_monthly_collection(event.get('filing_year'))
            else:
                return {
                    'statusCode': 400,
                    'body': json.dumps({'error': f'Unknown action: {action}'})
                }
            
    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def handle_monthly_collection(filing_year):
    """
    月次収集処理：EDINET APIから前月提出分の有価証券報告書一覧を取得してSQSに送信
    """
    # 実行日から前月を計算
    today = date.today()
    if today.month == 1:
        target_year = today.year - 1
        target_month = 12
    else:
        target_year = today.year
        target_month = today.month - 1
    
    print(f"Starting monthly collection for {target_year}-{target_month:02d}")
    
    try:
        # EDINET APIから前月の有価証券報告書一覧を取得
        securities_reports = get_securities_reports_from_edinet(target_year, target_month)
        
        if not securities_reports:
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': f'No securities reports found for {target_year}-{target_month:02d}',
                    'target_month': f'{target_year}-{target_month:02d}'
                })
            }
        
        print(f"Found {len(securities_reports)} securities reports for {target_year}-{target_month:02d}")
        
        # 各報告書をSQSキューに送信（ダウンロード処理用）
        queue_url = os.environ['SQS_QUEUE_URL']
        batch_size = 10  # SQS batch limit
        
        total_sent = 0
        for i in range(0, len(securities_reports), batch_size):
            batch = securities_reports[i:i + batch_size]
            entries = []
            
            for j, report in enumerate(batch):
                entries.append({
                    'Id': str(i + j),
                    'MessageBody': json.dumps({
                        'action': 'download_zip',
                        'doc_id': report['doc_id'],
                        'company_name': report['filename'],
                        'target_month': f'{target_year}-{target_month:02d}'
                    })
                })
            
            response = sqs.send_message_batch(
                QueueUrl=queue_url,
                Entries=entries
            )
            
            total_sent += len(entries)
            print(f"Sent batch {i//batch_size + 1}, total reports queued: {total_sent}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'Successfully queued {total_sent} reports for download',
                'target_month': f'{target_year}-{target_month:02d}',
                'reports_found': len(securities_reports)
            })
        }
        
    except Exception as e:
        print(f"Error in monthly collection: {str(e)}")
        raise

def process_sqs_message(message_body):
    """
    SQSメッセージを処理（ZIPダウンロード）
    """
    action = message_body.get('action')
    
    if action == 'download_zip':
        return handle_download_zip(message_body)
    else:
        return {
            'error': f'Unknown SQS action: {action}',
            'message_body': message_body
        }

def get_securities_reports_from_edinet(target_year, target_month):
    """
    EDINET APIから指定月の有価証券報告書一覧を取得（xbrlfile_collect.pyから移植）
    """
    # SSM Parameter StoreからEDINET APIキーを取得
    try:
        edinet_api_key_param = os.environ.get('EDINET_API_KEY_PARAM')
        if not edinet_api_key_param:
            print("EDINET_API_KEY_PARAM not found in environment variables")
            return []
        
        response = ssm.get_parameter(Name=edinet_api_key_param, WithDecryption=True)
        edinet_api_key = response['Parameter']['Value']
    except Exception as e:
        print(f"Error getting EDINET API key from SSM: {str(e)}")
        return []
    
    # 日付リストを作成
    start_date = date(target_year, target_month, 1)
    if target_month == 12:
        next_month_first = date(target_year + 1, 1, 1)
    else:
        next_month_first = date(target_year, target_month + 1, 1)
    end_date = next_month_first - timedelta(days=1)
    
    day_list = []
    current_date = start_date
    while current_date <= end_date:
        day_list.append(current_date)
        current_date += timedelta(days=1)
    
    # 有価証券報告書を取得
    securities_reports = []
    for day in day_list:
        try:
            url = "https://disclosure.edinet-fsa.go.jp/api/v2/documents.json"
            params = {
                "date": day.strftime("%Y-%m-%d"),
                "type": 2,
                "Subscription-Key": edinet_api_key
            }
            
            response = requests.get(url, params=params, timeout=30)
            print(f"Checking {day}")
            
            if response.status_code == 200:
                json_data = response.json()
                
                if "results" in json_data:
                    for result in json_data["results"]:
                        ordinance_code = result.get("ordinanceCode")
                        form_code = result.get("formCode")
                        
                        if ordinance_code == "010" and form_code == "030000":
                            print(f"Found: {result['filerName']} - {result['docDescription']} - {result['docID']}")
                            securities_reports.append({
                                "doc_id": result["docID"],
                                "filename": result["filerName"]
                            })
            else:
                print(f"Failed to get data for {day}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"Error getting data for {day}: {str(e)}")
    
    return securities_reports

def handle_download_zip(event):
    """
    個別のZIPファイルをEDINET APIからダウンロードしてS3に保存
    """
    doc_id = event.get('doc_id')
    company_name = event.get('company_name')
    target_month = event.get('target_month')
    
    print(f"Downloading ZIP for: {company_name} ({doc_id})")
    
    try:
        # SSM Parameter StoreからEDINET APIキーを取得
        edinet_api_key_param = os.environ.get('EDINET_API_KEY_PARAM')
        if not edinet_api_key_param:
            raise Exception("EDINET_API_KEY_PARAM not found")
        
        response = ssm.get_parameter(Name=edinet_api_key_param, WithDecryption=True)
        edinet_api_key = response['Parameter']['Value']
        
        # EDINET APIからZIPファイルをダウンロード
        url = f"https://disclosure.edinet-fsa.go.jp/api/v2/documents/{doc_id}"
        params = {"type": 1, "Subscription-Key": edinet_api_key}
        
        response = requests.get(url, params=params, stream=True, timeout=60)
        
        if response.status_code == 200:
            # S3にZIPファイルを保存
            bucket_name = os.environ['S3_BUCKET']
            zip_key = f"raw-zip/{target_month}/{company_name}.zip"
            
            # ストリームでS3にアップロード
            s3.put_object(
                Bucket=bucket_name,
                Key=zip_key,
                Body=response.content,
                ContentType='application/zip'
            )
            
            print(f"Successfully uploaded: {zip_key}")
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': f'Successfully downloaded and uploaded ZIP for {company_name}',
                    'doc_id': doc_id,
                    'company_name': company_name,
                    's3_key': zip_key
                })
            }
        else:
            raise Exception(f"Failed to download {doc_id}, status code: {response.status_code}")
            
    except Exception as e:
        print(f"Error downloading ZIP for {company_name}: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e), 'doc_id': doc_id, 'company_name': company_name})
        }

