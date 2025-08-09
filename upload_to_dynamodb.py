import json
import boto3
from decimal import Decimal

def upload_to_dynamodb():
    # JSONファイルを読み込み
    with open('financial_data.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    print(f"読み込んだデータ: {len(data)}件")
    
    # DynamoDB接続
    dynamodb = boto3.resource('dynamodb', region_name='ap-northeast-1')
    table = dynamodb.Table('company-earnings')
    
    # データをアップロード
    success_count = 0
    skip_count = 0
    
    for item in data:
        try:
            # DynamoDB形式をPython dict形式に変換
            converted_item = {}
            for key, value_dict in item.items():
                if 'S' in value_dict:
                    converted_item[key] = value_dict['S']
                elif 'N' in value_dict:
                    converted_item[key] = Decimal(value_dict['N'])
            
            company_name = converted_item.get('company_name', 'Unknown')
            security_code = converted_item.get('security_code', 'N/A')
            filing_date = converted_item.get('filing_date', 'N/A')
            
            # 既存データをチェック（security_code + filing_dateで）
            try:
                response = table.get_item(Key={
                    'security_code': security_code,
                    'filing_date': filing_date
                })
                if 'Item' in response:
                    print(f"⏭️  スキップ: {company_name} ({filing_date}) (既存)")
                    skip_count += 1
                    continue
            except Exception:
                pass  # 取得エラーは無視して続行
            
            # DynamoDBに書き込み（新規データのみ）
            table.put_item(
                Item=converted_item,
                ConditionExpression='attribute_not_exists(security_code) AND attribute_not_exists(filing_date)'
            )
            success_count += 1
            print(f"✅ 新規追加: {company_name} ({filing_date})")
            
        except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
            print(f"⏭️  スキップ: {company_name} ({filing_date}) (既存)")
            skip_count += 1
        except Exception as e:
            print(f"❌ エラー: {item.get('company_name', {}).get('S', 'Unknown')} - {e}")
    
    print(f"\n完了: 新規追加 {success_count}件, スキップ {skip_count}件, 合計 {len(data)}件")

if __name__ == "__main__":
    upload_to_dynamodb()
