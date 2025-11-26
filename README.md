# 財務分析システム

EDINET APIから日本企業のXBRLファイルをダウンロードし、財務データを抽出・分析するWebアプリケーションです。

## URL

https://dzoy3qvolg5u5.cloudfront.net/

## スクリーンショット

| ホーム画面 | 企業検索 |
|:---:|:---:|
| ![ホーム画面](docs/01_home.png) | ![企業検索](docs/02_search.png) |

| バランスシート | 損益計算書 |
|:---:|:---:|
| ![バランスシート](docs/03_BS.png) | ![損益計算書](docs/04_PL.png) |

| キャッシュフロー | AI分析 |
|:---:|:---:|
| ![キャッシュフロー](docs/05_CF.png) | ![AI分析](docs/06_AI.png) |

## 機能

- EDINET APIから企業のXBRLファイルを自動収集
- 財務指標（売上高、営業利益、総資産、キャッシュフロー等）の抽出・可視化
- Gemini AIによる企業分析
- Amazon Cognitoによるユーザー認証

## 技術スタック

| カテゴリ | 技術 |
|---------|------|
| フロントエンド | React, TypeScript, Recharts |
| バックエンド | AWS Lambda (Python), API Gateway |
| データベース | DynamoDB |
| 認証 | Amazon Cognito |
| AI | Google Gemini |
| インフラ | AWS CDK, CloudFront, S3, SQS, EventBridge |

## システム構成

![AWSアーキテクチャ図](docs/00_aws-architecture.png)

## ローカル開発

```bash
# フロントエンド
cd financial-dashboard
npm install
npm start
```
