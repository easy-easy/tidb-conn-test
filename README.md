# TiDB接続アプリケーション

PythonでTiDBに接続するアプリケーションです。構成管理は`uv`を使用しています。

## セットアップ

### 1. 依存関係のインストール

```bash
# uvで依存関係をインストール
uv sync
```

### 2. 環境変数の設定

`.env.example`をコピーして`.env`ファイルを作成し、TiDBの接続情報を設定してください。

```bash
cp .env.example .env
```

`.env`ファイルを編集：

```env
TIDB_HOST=127.0.0.1
TIDB_PORT=4000
TIDB_USER=root
TIDB_PASSWORD=your_password
TIDB_DATABASE=test
```

## 使い方

### アプリケーションの実行

```bash
# uvで実行
uv run main.py

# または、仮想環境をアクティベートして実行
source .venv/bin/activate
python main.py
```

### コード例

```python
from main import TiDBConnection

# コンテキストマネージャーを使用（推奨）
with TiDBConnection() as db:
    # クエリを実行
    users = db.execute_query("SELECT * FROM user")
    for user in users:
        print(user)

# または、手動で接続管理
db = TiDBConnection()
db.connect()
try:
    result = db.execute_query("SELECT * FROM user WHERE 年齢 > %s", (25,))
    print(result)
finally:
    db.disconnect()
```

## 機能

- TiDBへの接続管理
- SQLクエリの実行
- 環境変数による設定管理
- コンテキストマネージャー対応
- エラーハンドリング

## 依存関係

- `pymysql`: MySQL/TiDB接続用ライブラリ
- `python-dotenv`: 環境変数管理

## TiDBの起動

TiDBをローカルで起動する場合は、以下のいずれかの方法を使用できます：

1. **TiDB Cloud**: [TiDB Cloud](https://tidbcloud.com/)で無料クラスターを作成
2. **Docker**: TiDBのDockerイメージを使用
3. **ローカルインストール**: TiDBをローカルにインストール

## 注意事項

- TiDBはMySQL互換プロトコルを使用しているため、`pymysql`で接続できます
- デフォルトポートは`4000`です（MySQLの`3306`とは異なります）
- 接続情報は環境変数で管理することを推奨します

