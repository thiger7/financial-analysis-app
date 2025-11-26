# 開発ガイド

## 必要な環境

### バックエンド
- Python 3.9+
- AWS CLI

### フロントエンド
- Node.js 18+
- npm

## 環境設定

`.env`ファイルを作成し、以下の環境変数を設定:

```
EDINET_API_KEY=your_edinet_api_key
GEMINI_API_KEY=your_gemini_api_key
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_DEFAULT_REGION=ap-northeast-1
```

## バックエンドセットアップ

### 1. XBRLファイルのダウンロード

```bash
python scripts/xbrlfile_collect.py
```

### 2. 財務データの抽出

```bash
python scripts/collect_financial_data.py
```

### 3. DynamoDBへのアップロード

```bash
python scripts/upload_to_dynamodb.py
```

### 4. Lambda関数のデプロイ

```bash
zip lambda_function.zip lambda_api.py

aws lambda create-function \
  --function-name financial-dashboard-api \
  --runtime python3.9 \
  --role arn:aws:iam::YOUR_ACCOUNT:role/lambda-role \
  --handler lambda_api.lambda_handler \
  --zip-file fileb://lambda_function.zip

aws lambda create-function-url-config \
  --function-name financial-dashboard-api \
  --auth-type NONE \
  --cors AllowMethods=GET,POST,PUT,DELETE \
      AllowOrigins=* \
      AllowHeaders=*
```

## フロントエンドセットアップ

### 1. 依存関係のインストール

```bash
cd financial-dashboard
npm install
```

### 2. 環境変数設定

```bash
echo "REACT_APP_API_BASE_URL=https://your-api-url" > .env
```

### 3. 開発サーバー起動

```bash
npm start
```

### 4. ビルド・デプロイ

```bash
npm run build

aws s3 sync build/ s3://your-bucket-name --delete
```

## API エンドポイント

- `GET /company/{company_name}` - 個別企業データ取得
- `GET /search?q={query}` - 企業検索
- `GET /analysis/{company_name}` - AI企業分析

## 依存関係

### Python
- requests
- python-dotenv
- edinet-xbrl
- lxml
- boto3

### React
- react
- typescript
- recharts
- react-router-dom
- react-markdown
- axios
- amazon-cognito-identity-js
