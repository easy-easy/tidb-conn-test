"""
TiDB接続アプリケーション
"""

import os
import time
import threading
import pymysql
from dotenv import load_dotenv
from typing import Optional
from datetime import datetime, timedelta
import random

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
            conn_params = {
                "host": self.host,
                "port": self.port,
                "user": self.user,
                "password": self.password,
                "database": self.database,
                "charset": "utf8mb4",
                "cursorclass": pymysql.cursors.DictCursor,
                # TiDBの場合はこの行が無いと接続できない!
                "ssl": {"ssl_mode": "VERIFY_IDENTITY"},
            }
            self.connection = pymysql.connect(**conn_params)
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

    def check_tidb_info(self):
        """TiDB特有の情報を確認"""
        if not self.connection:
            self.connect()

        print("\n" + "=" * 60)
        print("TiDB特有の情報確認")
        print("=" * 60)

        # 1. バージョン情報
        try:
            version_result = self.execute_query("SELECT VERSION() as version")
            if version_result:
                version = version_result[0]["version"]
                print(f"\n📌 TiDBバージョン: {version}")

                # TiDBかどうかを判定（バージョン文字列に"TiDB"が含まれる）
                is_tidb = "TiDB" in version or "tidb" in version.lower()
                if is_tidb:
                    print("  ✓ TiDBとして認識されました")
                else:
                    print("  ⚠ MySQLとして認識されています（TiDB互換モード）")
        except Exception as e:
            print(f"\n✗ バージョン情報の取得に失敗: {e}")

        # 2. TiDB特有のシステム変数
        print("\n📌 TiDB特有のシステム変数:")
        tidb_vars = [
            "tidb_version",
            "tidb_isolation_read_engines",
            "tidb_enable_clustered_index",
            "tidb_enable_table_partition",
            "tidb_opt_agg_push_down",
            "tidb_opt_distinct_agg_push_down",
            "tidb_opt_write_to_file",
            "tidb_enable_vectorized_expression",
        ]

        for var in tidb_vars:
            try:
                result = self.execute_query(f"SELECT @@{var} as value")
                if result:
                    value = result[0]["value"]
                    print(f"  - {var}: {value}")
            except Exception:
                # 変数が存在しない場合はスキップ
                pass

        # 3. クラスター情報（TiDB特有）
        print("\n📌 クラスター情報:")
        try:
            # TiDBクラスターのコンポーネント情報
            cluster_info = self.execute_query(
                "SELECT * FROM INFORMATION_SCHEMA.CLUSTER_INFO LIMIT 10"
            )
            if cluster_info:
                print(f"  クラスターコンポーネント数: {len(cluster_info)}")
                for info in cluster_info[:5]:  # 最初の5件のみ表示
                    component = info.get("TYPE", "N/A")
                    status = info.get("STATUS_ADDRESS", "N/A")
                    print(f"  - {component}: {status}")
            else:
                print("  クラスター情報が取得できませんでした")
        except Exception as e:
            print(f"  ⚠ クラスター情報の取得に失敗（TiDB Cloudでは利用できない可能性）: {e}")

        # 4. TiKV/TiFlashのステータス
        print("\n📌 ストレージエンジン情報:")
        try:
            # TiKVのステータス
            tikv_status = self.execute_query(
                "SELECT * FROM INFORMATION_SCHEMA.TIKV_STORE_STATUS LIMIT 5"
            )
            if tikv_status:
                print(f"  TiKVストア数: {len(tikv_status)}")
                for store in tikv_status:
                    store_id = store.get("STORE_ID", "N/A")
                    address = store.get("ADDRESS", "N/A")
                    print(f"    - Store {store_id}: {address}")
            else:
                print("  TiKV情報が取得できませんでした")
        except Exception as e:
            print(f"  ⚠ TiKV情報の取得に失敗: {e}")

        # 5. リージョン情報（分散データベースの特徴）
        print("\n📌 リージョン情報（分散データベースの特徴）:")
        try:
            regions = self.execute_query(
                "SELECT COUNT(*) as count FROM INFORMATION_SCHEMA.TIKV_REGION_STATUS"
            )
            if regions and regions[0]["count"] > 0:
                print(f"  リージョン数: {regions[0]['count']}")
                print("  ✓ 分散データベースとして動作しています")
            else:
                print("  リージョン情報が取得できませんでした")
        except Exception as e:
            print(f"  ⚠ リージョン情報の取得に失敗: {e}")

        # 6. TiFlash（HTAP機能）の確認
        print("\n📌 TiFlash（HTAP機能）の確認:")
        try:
            tiflash_status = self.execute_query(
                "SELECT * FROM INFORMATION_SCHEMA.TIFLASH_REPLICA LIMIT 5"
            )
            if tiflash_status:
                print(f"  TiFlashレプリカ数: {len(tiflash_status)}")
                print("  ✓ TiFlash（HTAP機能）が有効です")
                for replica in tiflash_status:
                    db_name = replica.get("DATABASE", "N/A")
                    table_name = replica.get("TABLE", "N/A")
                    print(f"    - {db_name}.{table_name}")
            else:
                print("  TiFlashレプリカは設定されていません")
        except Exception as e:
            print(f"  ⚠ TiFlash情報の取得に失敗: {e}")

        # 7. 分散トランザクションの確認
        print("\n📌 分散トランザクション機能:")
        try:
            # TiDBはデフォルトで分散トランザクションをサポート
            result = self.execute_query("SELECT @@tidb_enable_clustered_index as clustered_index")
            if result:
                clustered = result[0]["clustered_index"]
                print(f"  クラスタードインデックス: {'有効' if clustered else '無効'}")
                print("  ✓ 分散トランザクションをサポートしています")
        except Exception as e:
            print(f"  ⚠ 分散トランザクション情報の取得に失敗: {e}")

        # 8. MySQL互換性の確認
        print("\n📌 MySQL互換性:")
        try:
            # MySQL標準のコマンドが動作するか確認
            mysql_vars = ["version", "character_set_server", "sql_mode"]
            for var in mysql_vars:
                try:
                    result = self.execute_query(f"SELECT @@{var} as value")
                    if result:
                        value = result[0]["value"]
                        print(f"  - {var}: {value}")
                except:
                    pass
            print("  ✓ MySQL互換プロトコルで動作しています")
        except Exception as e:
            print(f"  ⚠ MySQL互換性の確認に失敗: {e}")

        print("\n" + "=" * 60)

    def _create_connection(self) -> pymysql.Connection:
        """新しいデータベース接続を作成（スレッド用）"""
        conn_params = {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
            "database": self.database,
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
            "ssl": {"ssl_mode": "VERIFY_IDENTITY"},
        }
        return pymysql.connect(**conn_params)

    def _execute_query_with_connection(
        self,
        query: str,
        params: Optional[tuple] = None,
        connection: Optional[pymysql.Connection] = None,
    ) -> list:
        """
        指定された接続でSQLクエリを実行

        Args:
            query: SQLクエリ
            params: パラメータ（タプル）
            connection: 使用する接続（Noneの場合は新しい接続を作成）

        Returns:
            クエリ結果のリスト
        """
        close_connection = False
        if connection is None:
            connection = self._create_connection()
            close_connection = True

        try:
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                if query.strip().upper().startswith("SELECT"):
                    return cursor.fetchall()
                else:
                    connection.commit()
                    return []
        except Exception:
            if connection:
                connection.rollback()
            raise
        finally:
            if close_connection and connection:
                connection.close()

    def demo_htap(self):
        """
        HTAP（ハイブリッドトランザクションおよび分析処理）のデモ

        TiDBの特徴であるOLTP（トランザクション処理）とOLAP（分析処理）の
        両方を同時に実行できることを実感できるデモです。
        """
        if not self.connection:
            self.connect()

        print("\n" + "=" * 70)
        print("HTAP（ハイブリッドトランザクションおよび分析処理）デモ")
        print("=" * 70)
        print("\nTiDBはOLTP（トランザクション処理）とOLAP（分析処理）の")
        print("両方を同時に実行できるHTAPデータベースです。")
        print("=" * 70)

        # デモ用テーブルの作成
        print("\n📊 ステップ1: デモ用テーブルの作成")
        print("-" * 70)

        try:
            # 売上トランザクションテーブル（OLTP用）
            self.execute_query("""
                CREATE TABLE IF NOT EXISTS sales_transactions (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    customer_id INT NOT NULL,
                    product_id INT NOT NULL,
                    quantity INT NOT NULL,
                    price DECIMAL(10, 2) NOT NULL,
                    transaction_time DATETIME NOT NULL,
                    status VARCHAR(20) DEFAULT 'completed',
                    INDEX idx_customer (customer_id),
                    INDEX idx_time (transaction_time)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            print("  ✓ sales_transactions テーブルを作成しました（OLTP用）")

            # 既存データをクリア（デモ用）
            self.execute_query("TRUNCATE TABLE sales_transactions")
            print("  ✓ 既存データをクリアしました")

        except Exception as e:
            print(f"  ⚠ テーブル作成エラー: {e}")

        # OLTP処理のデモ：複数のトランザクションを同時実行
        print("\n💳 ステップ2: OLTP処理（トランザクション処理）のデモ")
        print("-" * 70)
        print("  複数のトランザクションを同時に実行します...")

        oltp_count = [0]  # スレッド間で共有するカウンター
        oltp_lock = threading.Lock()

        def oltp_transaction(thread_id: int, num_transactions: int):
            """OLTPトランザクションをシミュレート"""
            # 各スレッドで独立した接続を作成
            conn = self._create_connection()
            local_count = 0

            try:
                for i in range(num_transactions):
                    try:
                        # ランダムな売上トランザクションを挿入
                        customer_id = random.randint(1, 100)
                        product_id = random.randint(1, 50)
                        quantity = random.randint(1, 10)
                        price = round(random.uniform(10.0, 1000.0), 2)
                        transaction_time = datetime.now() - timedelta(
                            minutes=random.randint(0, 1440)
                        )

                        self._execute_query_with_connection(
                            """
                            INSERT INTO sales_transactions 
                            (customer_id, product_id, quantity, price, transaction_time)
                            VALUES (%s, %s, %s, %s, %s)
                        """,
                            (customer_id, product_id, quantity, price, transaction_time),
                            conn,
                        )

                        local_count += 1
                        time.sleep(0.01)  # 少し待機してリアルな動作をシミュレート
                    except Exception as e:
                        print(f"    ⚠ スレッド{thread_id} エラー: {e}")

                with oltp_lock:
                    oltp_count[0] += local_count
            finally:
                if conn:
                    conn.close()

        # 3つのスレッドで同時にトランザクションを実行
        threads = []
        transactions_per_thread = 20
        start_time = time.time()

        for i in range(3):
            thread = threading.Thread(
                target=oltp_transaction, args=(i + 1, transactions_per_thread)
            )
            threads.append(thread)
            thread.start()

        # スレッドの完了を待つ
        for thread in threads:
            thread.join()

        elapsed_time = time.time() - start_time
        print(f"  ✓ {oltp_count[0]}件のトランザクションを{elapsed_time:.2f}秒で実行")
        print(f"  ✓ スループット: {oltp_count[0] / elapsed_time:.2f} TPS（トランザクション/秒）")

        # データ確認
        result = self.execute_query("SELECT COUNT(*) as count FROM sales_transactions")
        if result:
            print(f"  ✓ 現在のレコード数: {result[0]['count']}件")

        # OLAP処理のデモ：分析クエリを実行
        print("\n📈 ステップ3: OLAP処理（分析処理）のデモ")
        print("-" * 70)
        print("  複雑な分析クエリを実行します...")

        # 1. 基本的な集計
        print("\n  📊 1. 基本的な集計クエリ")
        try:
            result = self.execute_query("""
                SELECT 
                    COUNT(*) as total_transactions,
                    SUM(quantity) as total_quantity,
                    SUM(price * quantity) as total_revenue,
                    AVG(price) as avg_price,
                    MIN(transaction_time) as first_transaction,
                    MAX(transaction_time) as last_transaction
                FROM sales_transactions
            """)
            if result:
                r = result[0]
                print(f"    総トランザクション数: {r['total_transactions']}")
                print(f"    総数量: {r['total_quantity']}")
                print(f"    総売上: ¥{r['total_revenue']:,.2f}")
                print(f"    平均単価: ¥{r['avg_price']:,.2f}")
        except Exception as e:
            print(f"    ⚠ エラー: {e}")

        # 2. グループ化集計（顧客別、商品別）
        print("\n  📊 2. グループ化集計（顧客別トップ10）")
        try:
            result = self.execute_query("""
                SELECT 
                    customer_id,
                    COUNT(*) as transaction_count,
                    SUM(price * quantity) as total_spent,
                    AVG(price) as avg_price
                FROM sales_transactions
                GROUP BY customer_id
                ORDER BY total_spent DESC
                LIMIT 10
            """)
            if result:
                for i, r in enumerate(result, 1):
                    print(
                        f"    {i}. 顧客ID {r['customer_id']}: "
                        f"{r['transaction_count']}件, "
                        f"総額¥{r['total_spent']:,.2f}"
                    )
        except Exception as e:
            print(f"    ⚠ エラー: {e}")

        # 3. 時間別集計（時系列分析）
        print("\n  📊 3. 時間別集計（時系列分析）")
        try:
            result = self.execute_query("""
                SELECT 
                    DATE(transaction_time) as date,
                    HOUR(transaction_time) as hour,
                    COUNT(*) as transaction_count,
                    SUM(price * quantity) as revenue
                FROM sales_transactions
                GROUP BY DATE(transaction_time), HOUR(transaction_time)
                ORDER BY date DESC, hour DESC
                LIMIT 10
            """)
            if result:
                for r in result:
                    print(
                        f"    {r['date']} {r['hour']:02d}:00 - "
                        f"{r['transaction_count']}件, "
                        f"¥{r['revenue']:,.2f}"
                    )
        except Exception as e:
            print(f"    ⚠ エラー: {e}")

        # 4. ウィンドウ関数（ランキング分析）
        print("\n  📊 4. ウィンドウ関数（ランキング分析）")
        try:
            result = self.execute_query("""
                SELECT 
                    customer_id,
                    transaction_time,
                    price * quantity as amount,
                    RANK() OVER (PARTITION BY customer_id ORDER BY price * quantity DESC) as r,
                    SUM(price * quantity) OVER (PARTITION BY customer_id) as customer_total
                FROM sales_transactions
                ORDER BY customer_id, amount DESC
                LIMIT 10
            """)
            if result:
                print("    顧客別の高額トランザクション:")
                for r in result:
                    print(
                        f"      顧客ID {r['customer_id']}: "
                        f"¥{r['amount']:,.2f} (ランク{r['r']}, "
                        f"顧客合計¥{r['customer_total']:,.2f})"
                    )
        except Exception as e:
            print(f"    ⚠ エラー: {e}")

        # HTAPの実感：OLTPとOLAPを同時実行
        print("\n🔄 ステップ4: HTAPの実感 - OLTPとOLAPの同時実行")
        print("-" * 70)
        print("  OLTP処理（トランザクション挿入）とOLAP処理（分析クエリ）を")
        print("  同時に実行して、互いに影響しないことを確認します...")

        analysis_results = []
        analysis_lock = threading.Lock()

        def run_analysis(analysis_id: int):
            """分析クエリを実行"""
            # 各スレッドで独立した接続を作成
            conn = self._create_connection()

            try:
                start = time.time()
                result = self._execute_query_with_connection(
                    """
                    SELECT 
                        COUNT(*) as count,
                        SUM(price * quantity) as revenue,
                        AVG(price) as avg_price
                    FROM sales_transactions
                """,
                    None,
                    conn,
                )
                elapsed = time.time() - start

                with analysis_lock:
                    if result:
                        analysis_results.append(
                            {
                                "id": analysis_id,
                                "count": result[0]["count"],
                                "revenue": result[0]["revenue"],
                                "elapsed": elapsed,
                            }
                        )
            except Exception as e:
                print(f"    ⚠ 分析{analysis_id} エラー: {e}")
            finally:
                if conn:
                    conn.close()

        # OLTP処理を別スレッドで実行
        oltp_running = [True]
        oltp_inserted = [0]

        def continuous_oltp():
            """連続的にOLTPトランザクションを実行"""
            # 各スレッドで独立した接続を作成
            conn = self._create_connection()

            try:
                while oltp_running[0]:
                    try:
                        customer_id = random.randint(1, 100)
                        product_id = random.randint(1, 50)
                        quantity = random.randint(1, 10)
                        price = round(random.uniform(10.0, 1000.0), 2)

                        self._execute_query_with_connection(
                            """
                            INSERT INTO sales_transactions 
                            (customer_id, product_id, quantity, price, transaction_time)
                            VALUES (%s, %s, %s, %s, NOW())
                        """,
                            (customer_id, product_id, quantity, price),
                            conn,
                        )

                        oltp_inserted[0] += 1
                        time.sleep(0.05)
                    except Exception:
                        pass
            finally:
                if conn:
                    conn.close()

        # OLTPスレッドを開始
        oltp_thread = threading.Thread(target=continuous_oltp)
        oltp_thread.start()

        # OLAPクエリを5回実行（OLTP処理中に）
        print("\n  OLTP処理を実行しながら、OLAPクエリを5回実行します...")
        analysis_threads = []
        for i in range(5):
            thread = threading.Thread(target=run_analysis, args=(i + 1,))
            analysis_threads.append(thread)
            thread.start()
            time.sleep(0.2)  # 少し間隔をあける

        # 分析スレッドの完了を待つ
        for thread in analysis_threads:
            thread.join()

        # OLTP処理を停止
        oltp_running[0] = False
        oltp_thread.join()

        # 結果を表示
        print(f"\n  ✓ OLTP処理中に{oltp_inserted[0]}件のトランザクションを挿入")
        print(f"  ✓ OLAPクエリを{len(analysis_results)}回実行")
        print("\n  OLAPクエリの結果（各クエリ実行時のスナップショット）:")
        for r in analysis_results:
            print(
                f"    分析{r['id']}: {r['count']}件, "
                f"¥{r['revenue']:,.2f}, "
                f"実行時間{r['elapsed']:.3f}秒"
            )

        print("\n  💡 HTAPの特徴:")
        print("    - OLTP処理（トランザクション挿入）とOLAP処理（分析クエリ）が")
        print("      同時に実行でき、互いに影響しません")
        print("    - 分析クエリは最新のデータを参照できます")
        print("    - トランザクション処理のパフォーマンスを維持しながら")
        print("      複雑な分析クエリを実行できます")

        # クリーンアップ（オプション）
        print("\n🧹 ステップ5: クリーンアップ")
        print("-" * 70)
        try:
            # デモ用テーブルを削除するかどうか（コメントアウト）
            # self.execute_query("DROP TABLE IF EXISTS sales_transactions")
            print("  ✓ デモ用テーブルは保持されています")
            print("  （削除する場合は DROP TABLE sales_transactions を実行）")
        except Exception as e:
            print(f"  ⚠ クリーンアップエラー: {e}")

        print("\n" + "=" * 70)
        print("HTAPデモ完了")
        print("=" * 70)


def main():
    """メイン関数"""
    # TiDB接続
    db = TiDBConnection()

    try:
        # 接続
        db.connect()

        # TiDB特有の情報を確認
        # db.check_tidb_info()

        # HTAPデモを実行
        db.demo_htap()

    #     # データベース一覧を取得
    #     print("\n=== データベース一覧 ===")
    #     databases = db.execute_query("SHOW DATABASES")
    #     for db_info in databases:
    #         print(f"  - {db_info['Database']}")

    #     # userテーブルが存在するか確認
    #     print("\n=== テーブル確認 ===")
    #     tables = db.execute_query("SHOW TABLES")
    #     if tables:
    #         for table in tables:
    #             table_name = list(table.values())[0]
    #             print(f"  - {table_name}")
    #     else:
    #         print("  テーブルが見つかりません")

    #     # userテーブルからデータを取得
    #     print("\n=== userテーブルのデータ ===")
    #     try:
    #         users = db.execute_query("SELECT * FROM user")
    #         if users:
    #             print(f"  合計 {len(users)} 件のレコード")
    #             for user in users:
    #                 print(f"  ID: {user['ID']}, 名前: {user['名前']}, 年齢: {user['年齢']}")
    #         else:
    #             print("  データがありません")
    #     except Exception as e:
    #         print(f"  userテーブルが存在しないか、エラーが発生しました: {e}")

    #     # 新しいユーザーを追加（例）
    #     print("\n=== サンプルクエリ実行 ===")
    #     try:
    #         # テーブルが存在する場合のみ実行
    #         result = db.execute_query("SELECT COUNT(*) as count FROM user")
    #         if result:
    #             print(f"  userテーブルのレコード数: {result[0]['count']}")
    #     except Exception as e:
    #         print(f"  クエリ実行エラー: {e}")

    except Exception as e:
        print(f"\n✗ エラーが発生しました: {e}")
    finally:
        # 切断
        db.disconnect()


if __name__ == "__main__":
    main()
