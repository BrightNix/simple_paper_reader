import sqlite3
import re
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QWidget,
                             QListWidget, QListWidgetItem, QLabel, QPushButton,
                             QTextEdit, QSplitter, QMessageBox, QAbstractItemView)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor


class WordBookDialog(QDialog):
    """生词本管理窗口"""

    def __init__(self, db_conn, parent=None):
        super().__init__(parent)
        self.db_conn = db_conn
        self.parent = parent
        self.current_word = None
        self.current_context = None

        self.setWindowTitle("📚 生词本管理")
        self.resize(900, 700)
        self.setMinimumSize(700, 500)

        self.setup_ui()
        self.load_words()

    def setup_ui(self):
        """设置界面"""
        main_layout = QVBoxLayout(self)

        # 标题栏
        title_label = QLabel("📚 我的生词本")
        title_label.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("padding: 15px; background-color: #f5f5f5; border-radius: 5px;")
        main_layout.addWidget(title_label)

        # 统计信息栏
        self.stats_label = QLabel("共 0 个单词 | 收藏 0 个")
        self.stats_label.setFont(QFont("Microsoft YaHei", 10))
        self.stats_label.setAlignment(Qt.AlignCenter)
        self.stats_label.setStyleSheet("padding: 5px; color: #666;")
        main_layout.addWidget(self.stats_label)

        # 分割器
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：单词列表
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # 搜索框
        search_layout = QHBoxLayout()
        search_label = QLabel("🔍 搜索:")
        search_label.setFont(QFont("Microsoft YaHei", 9))
        self.search_input = QTextEdit()
        self.search_input.setMaximumHeight(30)
        self.search_input.setPlaceholderText("输入单词过滤...")
        self.search_input.textChanged.connect(self.filter_words)
        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_input)
        left_layout.addLayout(search_layout)

        # 单词列表
        self.word_list = QListWidget()
        self.word_list.setFont(QFont("Microsoft YaHei", 11))
        self.word_list.setStyleSheet("""
            QListWidget { border: 1px solid #ddd; border-radius: 5px; padding: 5px; }
            QListWidget::item { padding: 8px; border-bottom: 1px solid #eee; }
            QListWidget::item:selected { background-color: #e3f2fd; color: #1565c0; }
        """)
        self.word_list.itemClicked.connect(self.on_word_selected)
        self.word_list.setSelectionMode(QAbstractItemView.SingleSelection)
        left_layout.addWidget(self.word_list)

        # 右侧：单词详情
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        # 当前单词
        self.current_word_label = QLabel("当前单词")
        self.current_word_label.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        self.current_word_label.setStyleSheet("padding: 10px; background-color: #e8f5e9; border-radius: 5px;")
        right_layout.addWidget(self.current_word_label)

        # 释义
        meaning_label = QLabel("📖 释义")
        meaning_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        meaning_label.setStyleSheet("margin-top: 10px;")
        right_layout.addWidget(meaning_label)

        self.meaning_text = QTextEdit()
        self.meaning_text.setReadOnly(True)
        self.meaning_text.setFont(QFont("Microsoft YaHei", 10))
        self.meaning_text.setMaximumHeight(100)
        self.meaning_text.setStyleSheet(
            "border: 1px solid #ddd; border-radius: 5px; padding: 10px; background-color: #fafafa;")
        right_layout.addWidget(self.meaning_text)

        # 添加时间
        time_label = QLabel("📅 添加时间")
        time_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        time_label.setStyleSheet("margin-top: 5px;")
        right_layout.addWidget(time_label)

        self.time_text = QTextEdit()
        self.time_text.setReadOnly(True)
        self.time_text.setMaximumHeight(50)
        self.time_text.setFont(QFont("Microsoft YaHei", 9))
        self.time_text.setStyleSheet(
            "border: 1px solid #ddd; border-radius: 5px; padding: 8px; background-color: #fafafa;")
        right_layout.addWidget(self.time_text)

        # 操作按钮
        button_layout = QHBoxLayout()

        self.favorite_btn = QPushButton("❤️ 收藏")
        self.favorite_btn.clicked.connect(self.toggle_favorite)
        button_layout.addWidget(self.favorite_btn)

        self.delete_btn = QPushButton("🗑️ 删除")
        self.delete_btn.clicked.connect(self.delete_word)
        button_layout.addWidget(self.delete_btn)

        self.deep_btn = QPushButton("🔍 深度解析")
        self.deep_btn.clicked.connect(self.deep_analysis)
        button_layout.addWidget(self.deep_btn)

        button_layout.addStretch()

        self.export_btn = QPushButton("📤 导出")
        self.export_btn.clicked.connect(self.export_words)
        button_layout.addWidget(self.export_btn)

        self.refresh_btn = QPushButton("🔄 刷新")
        self.refresh_btn.clicked.connect(self.load_words)
        button_layout.addWidget(self.refresh_btn)

        right_layout.addLayout(button_layout)

        # 深度解析结果
        analysis_label = QLabel("🔍 深度解析")
        analysis_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        analysis_label.setStyleSheet("margin-top: 10px;")
        right_layout.addWidget(analysis_label)

        self.analysis_text = QTextEdit()
        self.analysis_text.setReadOnly(True)
        self.analysis_text.setFont(QFont("Microsoft YaHei", 9))
        self.analysis_text.setMinimumHeight(250)
        self.analysis_text.setStyleSheet("""
            QTextEdit {
                border: 1px solid #ddd;
                border-radius: 5px;
                padding: 10px;
                background-color: #fafafa;
            }
        """)
        right_layout.addWidget(self.analysis_text)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([350, 550])

        main_layout.addWidget(splitter)

        # 设置按钮样式
        self.set_button_styles()

    def set_button_styles(self):
        """设置按钮样式"""
        button_style = """
            QPushButton {
                border: none;
                border-radius: 5px;
                padding: 8px 15px;
                font-size: 10pt;
            }
        """

        self.favorite_btn.setStyleSheet(button_style + "background-color: #ff9800; color: white;")
        self.delete_btn.setStyleSheet(button_style + "background-color: #f44336; color: white;")
        self.deep_btn.setStyleSheet(button_style + "background-color: #9c27b0; color: white;")
        self.export_btn.setStyleSheet(button_style + "background-color: #2196f3; color: white;")
        self.refresh_btn.setStyleSheet(button_style + "background-color: #4caf50; color: white;")

    def load_words(self):
        """加载所有生词"""
        try:
            cursor = self.db_conn.execute(
                "SELECT word, meaning, timestamp, favorite FROM vocabulary ORDER BY favorite DESC, timestamp DESC"
            )
            self.all_words = cursor.fetchall()
            self.filter_words()
            self.update_stats()
        except sqlite3.OperationalError:
            self.add_favorite_column()
            self.load_words()

    def add_favorite_column(self):
        try:
            self.db_conn.execute("ALTER TABLE vocabulary ADD COLUMN favorite INTEGER DEFAULT 0")
            self.db_conn.commit()
        except sqlite3.OperationalError:
            pass

    def filter_words(self):
        search_text = self.search_input.toPlainText().strip().lower()
        self.word_list.clear()

        for word_data in self.all_words:
            word = word_data[0]
            meaning = word_data[1]
            favorite = word_data[3] if len(word_data) > 3 else 0

            if search_text and search_text not in word.lower() and search_text not in meaning.lower():
                continue

            display_text = f"{'❤️ ' if favorite else ''}{word}"
            item = QListWidgetItem(display_text)
            item.setData(Qt.UserRole, word_data)

            if favorite:
                item.setForeground(QColor(255, 87, 34))
                font = item.font()
                font.setBold(True)
                item.setFont(font)

            self.word_list.addItem(item)

        if self.word_list.count() > 0:
            self.word_list.setCurrentRow(0)
            self.on_word_selected(self.word_list.currentItem())

    def on_word_selected(self, item):
        if not item:
            return

        word_data = item.data(Qt.UserRole)
        if not word_data:
            return

        word = word_data[0]
        meaning = word_data[1]
        timestamp = word_data[2]
        favorite = word_data[3] if len(word_data) > 3 else 0

        self.current_word = word
        self.current_word_label.setText(f"📖 {word}")
        self.meaning_text.setPlainText(meaning)
        self.time_text.setPlainText(timestamp if timestamp else "未知")

        # 清空之前的分析结果
        self.analysis_text.clear()

        if favorite:
            self.favorite_btn.setText("💔 取消收藏")
            self.favorite_btn.setStyleSheet(
                "background-color: #9e9e9e; color: white; border: none; border-radius: 5px; padding: 8px 15px;")
        else:
            self.favorite_btn.setText("❤️ 收藏")
            self.favorite_btn.setStyleSheet(
                "background-color: #ff9800; color: white; border: none; border-radius: 5px; padding: 8px 15px;")

    def toggle_favorite(self):
        if not self.current_word:
            return

        cursor = self.db_conn.execute(
            "SELECT favorite FROM vocabulary WHERE word = ?", (self.current_word,)
        )
        result = cursor.fetchone()
        if result:
            current_favorite = result[0] if result[0] else 0
            new_favorite = 1 if current_favorite == 0 else 0

            self.db_conn.execute(
                "UPDATE vocabulary SET favorite = ? WHERE word = ?",
                (new_favorite, self.current_word)
            )
            self.db_conn.commit()
            self.load_words()

            if self.parent:
                self.parent.update_vocab_list()

    def delete_word(self):
        if not self.current_word:
            return

        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除单词 \"{self.current_word}\" 吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.db_conn.execute(
                "DELETE FROM vocabulary WHERE word = ?", (self.current_word,)
            )
            self.db_conn.commit()

            if self.parent:
                self.parent.update_vocab_list()

            self.load_words()
            self.current_word = None
            self.current_word_label.setText("当前单词")
            self.meaning_text.clear()
            self.time_text.clear()
            self.analysis_text.clear()

    def export_words(self):
        from PyQt5.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出生词本", "vocabulary.csv", "CSV Files (*.csv)"
        )

        if file_path:
            try:
                cursor = self.db_conn.execute(
                    "SELECT word, meaning, timestamp FROM vocabulary ORDER BY timestamp DESC"
                )
                words = cursor.fetchall()

                import csv
                with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.writer(f)
                    writer.writerow(['单词', '释义', '添加时间'])
                    for word in words:
                        writer.writerow([word[0], word[1], word[2]])

                QMessageBox.information(self, "导出成功", f"已导出 {len(words)} 个单词")
            except Exception as e:
                QMessageBox.warning(self, "导出失败", f"导出失败: {e}")

    def update_stats(self):
        cursor = self.db_conn.execute(
            "SELECT COUNT(*), SUM(favorite) FROM vocabulary"
        )
        result = cursor.fetchone()
        total = result[0] if result[0] else 0
        favorite_count = result[1] if result[1] else 0
        self.stats_label.setText(f"📚 共 {total} 个单词 | ❤️ 收藏 {favorite_count} 个")

    def get_word_context(self, word, context_chars=300):
        """从PDF中获取单词的上下文"""
        if not self.parent or not self.parent.doc:
            return "未找到上下文（请先打开PDF文件）"

        try:
            doc = self.parent.doc
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text()

                pattern = re.compile(rf'\b{re.escape(word)}\b', re.IGNORECASE)
                match = pattern.search(text)

                if match:
                    start = max(0, match.start() - context_chars)
                    end = min(len(text), match.end() + context_chars)
                    context = text[start:end]
                    context = ' '.join(context.split())
                    return f"[第{page_num + 1}页] ...{context}..."

            return f"在PDF中未找到单词 '{word}' 的上下文"
        except Exception as e:
            return f"获取上下文失败: {e}"

    def deep_analysis(self):
        """深度解析单词"""
        if not self.current_word:
            QMessageBox.warning(self, "提示", "请先选择一个单词")
            return

        word = self.current_word

        # 获取释义
        cursor = self.db_conn.execute(
            "SELECT meaning FROM vocabulary WHERE word = ?", (word,)
        )
        result = cursor.fetchone()
        meaning = result[0] if result else ""

        # 获取上下文
        context = self.get_word_context(word)

        self.analysis_text.setPlainText("🤔 正在生成深度解析...\n\n请稍候，这可能需要几秒钟...")

        # 调用LLM
        analysis = self.get_deep_analysis(word, meaning, context)
        self.analysis_text.setHtml(analysis)

    def get_deep_analysis(self, word, meaning, context):
        """调用Ollama进行深度解析"""
        prompt = f"""请对英文单词 "{word}" 进行深度解析，生成HTML格式的学习笔记。

已知信息：
- 基本释义：{meaning}
- 原文上下文：{context}

请生成包含以下内容的解析（用HTML格式）：

1. **📖 基本释义**（列出主要2-3个释义）
2. **🎯 上下文解析**（结合上下文解释单词的具体含义）
3. **📝 例句**（提供2个典型例句）
4. **🔊 发音**（KK音标或IPA音标）
5. **🔗 词根词缀**（如果有）
6. **🔄 同义词/反义词**（各1-2个）
7. **💡 记忆技巧**

输出格式示例：
<div style='font-family: "Microsoft YaHei", sans-serif; line-height: 1.6;'>
    <h4 style='color: #9c27b0;'>{word.upper()}</h4>
    <div style='margin: 8px 0;'><b>📖 基本释义</b><br>内容</div>
    <div style='margin: 8px 0;'><b>🎯 上下文解析</b><br>内容</div>
    ...
</div>

只输出HTML内容，不要其他说明。"""

        try:
            import ollama
            response = ollama.chat(
                model="qwen2.5:7b",
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0.5, "num_predict": 1500}
            )
            return response["message"]["content"].strip()
        except Exception as e:
            return f"""
            <div style='color: #c62828; padding: 15px; background: #ffebee; border-radius: 5px;'>
                <b>⚠️ 解析失败</b><br><br>
                错误信息: {e}<br><br>
                请确保：
                <ul>
                    <li>Ollama 服务正在运行</li>
                    <li>已安装合适的模型（如 qwen2.5:7b）</li>
                    <li>网络连接正常（如果是远程服务）</li>
                </ul>
            </div>
            """