# 財務分析システム

EDINET APIから日本企業のXBRLファイルをダウンロードし、財務データを抽出してAWS DynamoDBに格納するシステムです。

## 機能

- EDINET APIから企業のXBRLファイルを自動ダウンロード
- XBRLファイルから10項目の財務指標を抽出
- DynamoDB対応のJSON形式で出力
- AWS DynamoDBへの自動アップロード
- 売上総利益の自動計算機能（売上高-売上原価）
- IFRS/JGAAP両基準に対応

## 抽出される財務指標

1. **売上高** (revenue)
2. **売上総利益** (gross_profit) - 直接取得または売上高-売上原価で計算
3. **営業利益** (operating_profit)
4. **当期純利益** (net_income)
5. **総資産** (assets)
6. **総負債** (liabilities)
7. **純資産** (net_assets)
8. **営業キャッシュフロー** (operating_cf)
9. **投資キャッシュフロー** (investing_cf)
10. **財務キャッシュフロー** (financing_cf)

## 必要な環境

```
Python 3.x
```

## 依存関係

```
requests
python-dotenv
edinet-xbrl
lxml
boto3
```

インストール:
```bash
pip install -r requirements.txt
```

## 環境設定

`.env`ファイルを作成し、以下の環境変数を設定:

```
EDINET_API_KEY=your_edinet_api_key
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_DEFAULT_REGION=ap-northeast-1
```

## 使用方法

### 1. XBRLファイルのダウンロード

```bash
python xbrlfile_collect.py
```

EDINET APIから企業のXBRLファイルをダウンロードし、`download_file`ディレクトリに保存します。

### 2. 財務データの抽出

```bash
python collect_financial_data.py
```

ダウンロードしたXBRLファイルから財務データを抽出し、`financial_data.json`に保存します。
- ZIPファイルの自動解凍
- .xbrl以外のファイルの自動削除（ストレージ最適化）
- 複数のXBRL要素キーによるフォールバック検索
- DynamoDB互換のJSON形式で出力

### 3. DynamoDBへのアップロード

```bash
python upload_to_dynamodb.py
```

抽出した財務データをAWS DynamoDBテーブル「company-earnings」にアップロードします。

## ファイル構成

```
financial_analysis/
├── xbrlfile_collect.py        # XBRLファイルダウンロード
├── collect_financial_data.py  # 財務データ抽出
├── upload_to_dynamodb.py      # DynamoDBアップロード
├── requirements.txt           # 依存関係
├── .env                      # 環境変数（要作成）
├── financial_data.json       # 抽出された財務データ
└── download_file/            # ダウンロードファイル格納
```

## 出力形式

財務データはDynamoDB JSON形式で出力されます：

```json
{
  "company_name": {"S": "企業名"},
  "security_code": {"S": "証券コード"},
  "filing_date": {"S": "提出日"},
  "revenue": {"N": "売上高"},
  "gross_profit": {"N": "売上総利益"},
  "operating_profit": {"N": "営業利益"},
  "net_income": {"N": "当期純利益"},
  "assets": {"N": "総資産"},
  "liabilities": {"N": "総負債"},
  "net_assets": {"N": "純資産"},
  "operating_cf": {"N": "営業CF"},
  "investing_cf": {"N": "投資CF"},
  "financing_cf": {"N": "財務CF"},
  "created_at": {"S": "作成日時"}
}
```

## 特徴

- **包括的なデータ抽出**: 10種類の主要財務指標を一括取得
- **柔軟なXBRL対応**: 複数のXBRL要素キーによるフォールバック機能
- **自動計算機能**: 売上総利益が直接取得できない場合の自動計算
- **IFRS/JGAAP対応**: 両会計基準のXBRL要素に対応

## 制限事項

- EDINET APIキーが必要
- AWS DynamoDBの利用権限が必要
- 一部企業で特定指標が取得できない場合があります
