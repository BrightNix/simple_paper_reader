import sqlite3


class VocabDB:
    def __init__(self, db_path="words.db"):
        self.conn = sqlite3.connect(db_path)
        self.create_table()

    def create_table(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS vocabulary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL UNIQUE,
                meaning TEXT NOT NULL,
                context TEXT,
                favorite INTEGER DEFAULT 0,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.commit()

    def add_word(self, word, meaning, context=""):
        """添加单词，如果已存在则更新释义和时间戳"""
        try:
            # 尝试插入，如果单词已存在则更新
            self.conn.execute(
                """INSERT INTO vocabulary (word, meaning, context, timestamp) 
                   VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(word) DO UPDATE SET 
                   meaning = excluded.meaning,
                   context = excluded.context,
                   timestamp = CURRENT_TIMESTAMP""",
                (word.lower(), meaning, context)
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            # 如果 ON CONFLICT 不支持（旧版SQLite），使用备用方法
            return self.add_word_fallback(word, meaning, context)

    def add_word_fallback(self, word, meaning, context=""):
        """备用添加方法（兼容旧版SQLite）"""
        word_lower = word.lower()
        # 检查单词是否已存在
        cursor = self.conn.execute(
            "SELECT id FROM vocabulary WHERE word = ?", (word_lower,)
        )
        existing = cursor.fetchone()

        if existing:
            # 更新已有单词
            self.conn.execute(
                "UPDATE vocabulary SET meaning = ?, context = ?, timestamp = CURRENT_TIMESTAMP WHERE word = ?",
                (meaning, context, word_lower)
            )
        else:
            # 插入新单词
            self.conn.execute(
                "INSERT INTO vocabulary (word, meaning, context) VALUES (?, ?, ?)",
                (word_lower, meaning, context)
            )
        self.conn.commit()

    def word_exists(self, word):
        """检查单词是否已存在"""
        cursor = self.conn.execute(
            "SELECT 1 FROM vocabulary WHERE word = ?", (word.lower(),)
        )
        return cursor.fetchone() is not None

    def get_word_count(self):
        """获取生词本中的单词数量"""
        cursor = self.conn.execute("SELECT COUNT(*) FROM vocabulary")
        return cursor.fetchone()[0]

    def close(self):
        self.conn.close()