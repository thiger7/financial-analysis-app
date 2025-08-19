import json
import boto3
import zipfile
import os
import tempfile
from urllib.parse import unquote_plus

# AWSクライアント
s3 = boto3.client('s3')

def lambda_handler(event, context):
    """
    S3イベントまたはSQSメッセージを処理してZIPファイルを解凍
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
                            result = process_zip_file(s3_record)
                            results.append(result)
                elif record.get('eventSource') == 'aws:s3':
                    # 直接S3イベント
                    result = process_zip_file(record)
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

def process_zip_file(s3_record):
    """
    S3のZIPファイルを解凍してXBRLファイルを抽出
    """
    bucket_name = s3_record['s3']['bucket']['name']
    object_key = unquote_plus(s3_record['s3']['object']['key'])
    
    print(f"Processing ZIP file: s3://{bucket_name}/{object_key}")
    
    # raw-zip/ で始まり .zip で終わるファイルのみ処理
    if not object_key.startswith('raw-zip/') or not object_key.endswith('.zip'):
        print(f"Skipping non-target file: {object_key}")
        return {'skipped': object_key}
    
    try:
        # ZIPファイルを一時ディレクトリにダウンロード
        with tempfile.TemporaryDirectory() as temp_dir:
            zip_file_path = os.path.join(temp_dir, 'download.zip')
            
            # S3からZIPファイルをダウンロード
            s3.download_file(bucket_name, object_key, zip_file_path)
            print(f"Downloaded ZIP file: {zip_file_path}")
            
            # ZIPファイルを解凍
            extracted_files = []
            with zipfile.ZipFile(zip_file_path, 'r') as zip_ref:
                for file_info in zip_ref.filelist:
                    filename = file_info.filename
                    
                    # XBRLファイルのみ処理（jpcrp030000で始まる）
                    if filename.endswith('.xbrl') and 'jpcrp030000' in filename:
                        # ファイルを解凍
                        zip_ref.extract(filename, temp_dir)
                        extracted_file_path = os.path.join(temp_dir, filename)
                        
                        # S3にXBRLファイルをアップロード
                        target_month = object_key.split('/')[1]  # raw-zip/2025-07/... から 2025-07 を取得
                        company_name = os.path.basename(object_key).replace('.zip', '')
                        
                        xbrl_key = f"xbrl-files/{target_month}/{company_name}/{os.path.basename(filename)}"
                        
                        with open(extracted_file_path, 'rb') as f:
                            s3.put_object(
                                Bucket=bucket_name,
                                Key=xbrl_key,
                                Body=f.read(),
                                ContentType='application/xml'
                            )
                        
                        extracted_files.append(xbrl_key)
                        print(f"Uploaded XBRL file: {xbrl_key}")
            
            if extracted_files:
                print(f"Successfully extracted {len(extracted_files)} XBRL files from {object_key}")
                return {
                    'success': True,
                    'zip_file': object_key,
                    'extracted_files': extracted_files,
                    'count': len(extracted_files)
                }
            else:
                print(f"No XBRL files found in {object_key}")
                return {
                    'success': False,
                    'zip_file': object_key,
                    'message': 'No XBRL files found'
                }
                
    except Exception as e:
        print(f"Error processing {object_key}: {str(e)}")
        return {
            'success': False,
            'zip_file': object_key,
            'error': str(e)
        }