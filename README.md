# 財務分析システム

EDINET APIから日本企業のXBRLファイルをダウンロードし、財務データを抽出・分析する統合プラットフォームです。
AWS Lambda、DynamoDB、React、Gemini AIを組み合わせた現代的なフルスタック財務分析システムです。

## 機能

### バックエンド
- EDINET APIから企業のXBRLファイルを自動ダウンロード
- XBRLファイルから10項目の財務指標を抽出
- AWS DynamoDBへの自動アップロード
- AWS Lambda Function URLによるRESTful API
- Gemini 2.5-flash AI統合による企業分析
- 企業検索・比較機能
- 売上総利益の自動計算機能（売上高-売上原価）
- IFRS/JGAAP両基準に対応

### フロントエンド
- React + TypeScript による企業財務ダッシュボード
- Rechartsを使った財務チャート可視化
  - バランスシート図（資産 vs 負債+純資産）
  - 損益計算書階段グラフ
  - キャッシュフロー分析（企業タイプ判定付き）
- 企業検索・選択UI（デバウンス機能付き）
- AI企業分析表示（ReactMarkdown対応）
- レスポンシブデザイン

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

## システム構成

```
├── バックエンド (AWS Lambda + DynamoDB)
│   ├── Lambda Function URL (RESTful API)
│   ├── Gemini AI統合
│   └── DynamoDB データストレージ
└── フロントエンド (React SPA - S3静的ホスティング)
    ├── 企業検索・選択
    ├── 財務チャート可視化
    └── AI分析表示
```


## 必要な環境

### バックエンド
```
Python 3.9+
AWS CLI
```

### フロントエンド
```
Node.js 16+
npm または yarn
```

## 依存関係

### Python (バックエンド)
```
requests
python-dotenv
edinet-xbrl
lxml
boto3
```

### React (フロントエンド)
```
react
typescript
recharts
react-router-dom
swr
react-markdown
```

インストール:
```bash
# バックエンド
pip install -r requirements.txt

# フロントエンド
cd financial-dashboard
npm install
```

## 環境設定

`.env`ファイルを作成し、以下の環境変数を設定:

```
EDINET_API_KEY=your_edinet_api_key
GEMINI_API_KEY=your_gemini_api_key
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_DEFAULT_REGION=ap-northeast-1
```

## 使用方法

### バックエンドセットアップ

#### 1. XBRLファイルのダウンロード

```bash
python xbrlfile_collect.py
```

EDINET APIから企業のXBRLファイルをダウンロードし、`download_file`ディレクトリに保存します。

#### 2. 財務データの抽出

```bash
python collect_financial_data.py
```

ダウンロードしたXBRLファイルから財務データを抽出し、`financial_data.json`に保存します。

#### 3. DynamoDBへのアップロード

```bash
python upload_to_dynamodb.py
```

抽出した財務データをAWS DynamoDBテーブル「company-earnings」にアップロードします。

#### 4. Lambda関数のデプロイ

```bash
# Lambda関数をzipファイル化
zip lambda_function.zip lambda_api.py

# AWS CLIでLambda関数を作成・更新
aws lambda create-function \
  --function-name financial-dashboard-api \
  --runtime python3.9 \
  --role arn:aws:iam::YOUR_ACCOUNT:role/lambda-role \
  --handler lambda_api.lambda_handler \
  --zip-file fileb://lambda_function.zip

# Function URLを有効化
aws lambda create-function-url-config \
  --function-name financial-dashboard-api \
  --auth-type NONE \
  --cors AllowMethods=GET,POST,PUT,DELETE \
      AllowOrigins=* \
      AllowHeaders=*
```

### フロントエンドセットアップ

#### 1. 環境変数設定

```bash
cd financial-dashboard
# .envファイルを作成してLambda Function URLを設定
echo "REACT_APP_API_BASE_URL=https://your-actual-lambda-url.lambda-url.ap-northeast-1.on.aws" > .env
```

#### 2. 開発サーバー起動

```bash
npm start
```

#### 3. ビルド・デプロイ

```bash
# 本番ビルド
npm run build

# S3静的ホスティングセットアップ
aws s3api create-bucket --bucket your-bucket-name --region ap-northeast-1 --create-bucket-configuration LocationConstraint=ap-northeast-1
aws s3api put-public-access-block --bucket your-bucket-name --public-access-block-configuration "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false"
aws s3api put-bucket-website --bucket your-bucket-name --website-configuration '{"IndexDocument":{"Suffix":"index.html"},"ErrorDocument":{"Key":"error.html"}}'
aws s3api put-bucket-policy --bucket your-bucket-name --policy '{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow", 
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::your-bucket-name/*"
  }]
}'

# ビルドファイルデプロイ（SPA対応）
cp build/index.html build/error.html
aws s3 sync build/ s3://your-bucket-name --delete
```

### API エンドポイント

Lambda Function URLで以下のエンドポイントを提供:

- `GET /companies` - 全企業一覧取得
- `GET /company/{company_name}` - 個別企業データ取得
- `GET /search?q={query}` - 企業検索
- `GET /compare?ids={company1,company2}` - 企業比較
- `GET /analysis/{company_name}` - Gemini 2.5-flash AI企業分析

## ファイル構成

```
financial_analysis/
├── バックエンド
│   ├── xbrlfile_collect.py        # XBRLファイルダウンロード
│   ├── collect_financial_data.py  # 財務データ抽出
│   ├── upload_to_dynamodb.py      # DynamoDBアップロード
│   ├── lambda_api.py              # Lambda Function API
│   ├── requirements.txt           # Python依存関係
│   ├── .env                      # 環境変数（要作成）
│   ├── financial_data.json       # 抽出された財務データ
│   └── download_file/            # ダウンロードファイル格納
├── フロントエンド
│   └── financial-dashboard/
│       ├── src/
│       │   ├── components/       # Reactコンポーネント
│       │   │   ├── CompanySelector.tsx
│       │   │   ├── FinancialCharts.tsx
│       │   │   └── CompanyComparison.tsx
│       │   ├── pages/           # ページコンポーネント
│       │   │   ├── CompanyDetail.tsx
│       │   │   └── CompanyComparison.tsx
│       │   ├── services/        # APIサービス
│       │   │   └── api.ts
│       │   ├── types.ts         # TypeScript型定義
│       │   └── config.ts        # 設定ファイル
│       ├── package.json         # Node.js依存関係
│       └── public/              # 静的ファイル
└── README.md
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

## 主要機能詳細

### 財務チャート可視化
- **バランスシート図**: 資産と負債+純資産のバランス表示、自己資本比率算出
- **損益計算書階段グラフ**: 売上高→売上総利益→営業利益→当期純利益の階層表示
- **キャッシュフロー分析**: 営業・投資・財務CFと企業健全性タイプ判定
  - 優良企業タイプ、積極投資タイプ、選択と集中タイプ等を自動判定

### AI企業分析 (Gemini 2.5-flash)
- 企業概要の自動生成（事業内容・技術的特徴を含む）
- 収益性・安全性・キャッシュフロー分析
- 投資観点からの総合評価
- マークダウン形式で見やすく表示
- thinking機能無効化で高速応答

### 技術特徴
- **包括的なデータ抽出**: 10種類の主要財務指標を一括取得
- **柔軟なXBRL対応**: 複数のXBRL要素キーによるフォールバック機能
- **自動計算機能**: 売上総利益が直接取得できない場合の自動計算
- **IFRS/JGAAP対応**: 両会計基準のXBRL要素に対応
- **外部依存なし**: urllib使用でLambdaレイヤー不要
- **最新AI技術**: Gemini 2.5-flash使用、thinking機能無効化で高速応答
- **レスポンシブ対応**: スマートフォンでも利用可能

## 制限事項・注意事項

- EDINET APIキーが必要
- Gemini APIキーが必要
- AWS DynamoDBの利用権限が必要
- 一部企業で特定指標が取得できない場合があります
