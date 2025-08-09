# 財務分析プロジェクト

EDINET APIを使用して有価証券報告書(XBRL)をダウンロードし、企業の売上高データを取得するプログラムです。

## セットアップ

### 1. 必要なライブラリのインストール
```bash
pip install -r requirements.txt
```

### 2. 環境変数の設定
`.env`ファイルを作成し、以下を記載：
```
EDINET_API_KEY=your_actual_subscription_key
```

## 実行方法

### 1. XBRLファイルのダウンロード
```bash
python xbrlfile_collect.py
```

### 2. 売上高データの取得
```bash
python retrieve_revenue.py
```

## ファイル構成

- `xbrlfile_collect.py`: EDINET APIからXBRLファイルをダウンロード
- `retrieve_revenue.py`: XBRLファイルから売上高データを抽出
- `requirements.txt`: 必要なライブラリ一覧
- `download_file/`: ダウンロードしたファイルの保存先