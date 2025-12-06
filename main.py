"""
TiDB接続アプリケーション
"""
import os
import pymysql
from dotenv import load_dotenv
from typing import Optional

# 環境変数を読み込む
load_dotenv()


class TiDBConnection:
    """TiDB接続を管理するクラス"""

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = None,
    ):
        """
        TiDB接続を初期化

        Args:
            host: TiDBホスト（デフォルト: 環境変数TIDB_HOST）
            port: TiDBポート（デフォルト: 環境変数TIDB_PORT）
            user: ユーザー名（デフォルト: 環境変数TIDB_USER）
            password: パスワード（デフォルト: 環境変数TIDB_PASSWORD）
            database: データベース名（デフォルト: 環境変数TIDB_DATABASE）
        """
        self.host = host or os.getenv("TIDB_HOST", "127.0.0.1")
        self.port = port or int(os.getenv("TIDB_PORT", "4000"))
        self.user = user or os.getenv("TIDB_USER", "root")
        self.password = password or os.getenv("TIDB_PASSWORD", "")
        self.database = database or os.getenv("TIDB_DATABASE", "test")
        self.connection: Optional[pymysql.Connection] = None

    def connect(self) -> pymysql.Connection:
        """TiDBに接続"""
        try:
            self.connection = pymysql.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
            )
            print(f"✓ TiDBに接続しました: {self.host}:{self.port}/{self.database}")
            return self.connection
        except Exception as e:
            print(f"✗ 接続エラー: {e}")
            raise

    def disconnect(self):
        """TiDBから切断"""
        if self.connection:
            self.connection.close()
            print("✓ 接続を閉じました")

    def execute_query(self, query: str, params: Optional[tuple] = None) -> list:
        """
        SQLクエリを実行

        Args:
            query: SQLクエリ
            params: パラメータ（タプル）

        Returns:
            クエリ結果のリスト
        """
        if not self.connection:
            self.connect()

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params)
                if query.strip().upper().startswith("SELECT"):
                    return cursor.fetchall()
                else:
                    self.connection.commit()
                    return []
        except Exception as e:
            print(f"✗ クエリ実行エラー: {e}")
            if self.connection:
                self.connection.rollback()
            raise

    def __enter__(self):
        """コンテキストマネージャーのエントリ"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """コンテキストマネージャーのエグジット"""
        self.disconnect()


def main():
    """メイン関数"""
    # TiDB接続
    db = TiDBConnection()

    try:
        # 接続
        db.connect()

        # データベース一覧を取得
        print("\n=== データベース一覧 ===")
        databases = db.execute_query("SHOW DATABASES")
        for db_info in databases:
            print(f"  - {db_info['Database']}")

        # userテーブルが存在するか確認
        print("\n=== テーブル確認 ===")
        tables = db.execute_query("SHOW TABLES")
        if tables:
            for table in tables:
                table_name = list(table.values())[0]
                print(f"  - {table_name}")
        else:
            print("  テーブルが見つかりません")

        # userテーブルからデータを取得
        print("\n=== userテーブルのデータ ===")
        try:
            users = db.execute_query("SELECT * FROM user")
            if users:
                print(f"  合計 {len(users)} 件のレコード")
                for user in users:
                    print(f"  ID: {user['ID']}, 名前: {user['名前']}, 年齢: {user['年齢']}")
            else:
                print("  データがありません")
        except Exception as e:
            print(f"  userテーブルが存在しないか、エラーが発生しました: {e}")

        # 新しいユーザーを追加（例）
        print("\n=== サンプルクエリ実行 ===")
        try:
            # テーブルが存在する場合のみ実行
            result = db.execute_query("SELECT COUNT(*) as count FROM user")
            if result:
                print(f"  userテーブルのレコード数: {result[0]['count']}")
        except Exception as e:
            print(f"  クエリ実行エラー: {e}")

    except Exception as e:
        print(f"\n✗ エラーが発生しました: {e}")
    finally:
        # 切断
        db.disconnect()


if __name__ == "__main__":
    main()
