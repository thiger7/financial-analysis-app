#!/usr/bin/env python3
import boto3
from boto3.dynamodb.conditions import Attr

# DynamoDB client
dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-1')
table = dynamodb.Table('company-earnings')

def clear_analytics_fields():
    """analyticsフィールドがあるレコードのみをクリア"""
    
    # ページネーション対応でスキャン
    last_evaluated_key = None
    total_processed = 0
    total_cleared = 0
    
    while True:
        # スキャンパラメータ
        scan_params = {
            'FilterExpression': Attr('analytics').exists()  # analyticsフィールドが存在するレコードのみ
        }
        
        if last_evaluated_key:
            scan_params['ExclusiveStartKey'] = last_evaluated_key
            
        response = table.scan(**scan_params)
        items = response['Items']
        total_processed += len(items)
        
        # 各アイテムのanalyticsフィールドを削除
        for item in items:
            try:
                table.update_item(
                    Key={
                        'security_code': item['security_code'],
                        'filing_date': item['filing_date']
                    },
                    UpdateExpression='SET analytics = :empty, analytics_generated_at = :empty',
                    ExpressionAttributeValues={
                        ':empty': ''  # 空文字列に設定
                    }
                )
                total_cleared += 1
                print(f"Cleared: {item['security_code']} - {item['filing_date']}")
            except Exception as e:
                print(f"Error clearing {item['security_code']} - {item['filing_date']}: {e}")
        
        # 次のページがない場合は終了
        if 'LastEvaluatedKey' not in response:
            break
            
        last_evaluated_key = response['LastEvaluatedKey']
        print(f"Processing next page... (cleared {total_cleared} so far)")
    
    print(f"\n完了: {total_cleared}件のレコードのanalytics値をクリアしました（フィールドは保持）")
    print(f"総スキャン件数: {total_processed}件")

if __name__ == "__main__":
    print("DynamoDB analytics/analytics_generated_at フィールドをクリアします...")
    confirm = input("続行しますか? (yes/no): ")
    if confirm.lower() == 'yes':
        clear_analytics_fields()
    else:
        print("キャンセルしました")