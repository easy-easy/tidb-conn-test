-- userテーブルの作成
CREATE TABLE IF NOT EXISTS user (
    ID INT AUTO_INCREMENT PRIMARY KEY,
    名前 VARCHAR(100) NOT NULL,
    年齢 INT NOT NULL
);

-- サンプルデータの挿入
INSERT INTO user (名前, 年齢) VALUES
('山田太郎', 25),
('佐藤花子', 30),
('鈴木一郎', 28),
('田中次郎', 35),
('伊藤三郎', 22);

