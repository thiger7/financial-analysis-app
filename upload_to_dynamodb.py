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
    for item in data:
        try:
            # DynamoDB形式をPython dict形式に変換
            converted_item = {}
            for key, value_dict in item.items():
                if 'S' in value_dict:
                    converted_item[key] = value_dict['S']
                elif 'N' in value_dict:
                    converted_item[key] = Decimal(value_dict['N'])
            
            # DynamoDBに書き込み
            table.put_item(Item=converted_item)
            success_count += 1
            print(f"✅ {converted_item.get('company_name', 'Unknown')}")
            
        except Exception as e:
            print(f"❌ エラー: {item.get('company_name', {}).get('S', 'Unknown')} - {e}")
    
    print(f"\n完了: {success_count}/{len(data)} 件")

if __name__ == "__main__":
    upload_to_dynamodb()
