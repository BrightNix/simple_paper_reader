import fitz
from PyQt5.QtWidgets import (QMainWindow, QGraphicsView, QGraphicsScene, QVBoxLayout,
                             QWidget, QLabel, QToolBar, QAction, QHBoxLayout,
                             QScrollBar, QTextEdit, QFrame)
from PyQt5.QtCore import Qt, QRectF, QPointF, QTimer
from PyQt5.QtGui import QPixmap, QPainter, QWheelEvent, QFont

from translator import translate_word
from vocab_db import VocabDB


class PDFGraphicsView(QGraphicsView):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent

        self.setAcceptDrops(True)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setCursor(Qt.ArrowCursor)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.scroll_step = 30

    def mouseDoubleClickEvent(self, event):
        word = self.get_word_at_pos(event.pos())
        if word:
            self.parent.on_word_selected(word)

    def get_word_at_pos(self, view_pos):
        if not self.parent.doc:
            return None

        try:
            scene_pos = self.mapToScene(view_pos)
            page = self.parent.doc[self.parent.current_page]
            page_rect = page.rect
            img_width = self.parent.scene.sceneRect().width()
            img_height = self.parent.scene.sceneRect().height()

            if img_width == 0 or img_height == 0:
                return None

            pdf_x = scene_pos.x() / img_width * page_rect.width
            pdf_y = scene_pos.y() / img_height * page_rect.height

            words = page.get_text("words")
            for w in words:
                x0, y0, x1, y1, word = w[:5]
                if x0 <= pdf_x <= x1 and y0 <= pdf_y <= y1:
                    cleaned = self.clean_word(word)
                    if cleaned and len(cleaned) >= 2:
                        return cleaned
            return None
        except Exception:
            return None

    def clean_word(self, word):
        import re
        if not word:
            return ""
        pattern = r'^[^a-zA-Z0-9\-\']*([a-zA-Z0-9\-\']+)[^a-zA-Z0-9\-\']*$'
        match = re.match(pattern, word)
        if match:
            cleaned = match.group(1)
        else:
            cleaned = re.sub(r'[^a-zA-Z0-9\-\']', '', word)
        cleaned = cleaned.strip('-\'')
        if cleaned and any(c.isalpha() for c in cleaned):
            return cleaned.lower()
        return ""

    def wheelEvent(self, event: QWheelEvent):
        delta_y = event.angleDelta().y()

        if event.modifiers() & Qt.ControlModifier:
            current_zoom = self.parent.zoom_percent
            if delta_y > 0:
                new_zoom = min(300, current_zoom + 10)
            else:
                new_zoom = max(20, current_zoom - 10)
            self.parent.set_zoom(new_zoom)
            event.accept()
            return

        scrollbar = self.verticalScrollBar()
        current_value = scrollbar.value()
        maximum = scrollbar.maximum()
        step = self.scroll_step

        if delta_y > 0:
            new_value = current_value - step
        else:
            new_value = current_value + step

        if new_value < 0:
            if self.parent.prev_page_smooth():
                QTimer.singleShot(50, lambda: scrollbar.setValue(scrollbar.maximum()))
            else:
                scrollbar.setValue(0)
        elif new_value > maximum:
            if self.parent.next_page_smooth():
                QTimer.singleShot(50, lambda: scrollbar.setValue(0))
            else:
                scrollbar.setValue(maximum)
        else:
            scrollbar.setValue(new_value)

        event.accept()

    def dragEnterEvent(self, event):
        self.parent.dragEnterEvent(event)

    def dragMoveEvent(self, event):
        self.parent.dragMoveEvent(event)

    def dropEvent(self, event):
        self.parent.dropEvent(event)


class PDFViewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Reader")
        self.resize(1000, 700)

        self.doc = None
        self.current_page = 0
        self.total_pages = 0
        self.zoom_percent = 150
        self.db = VocabDB()

        # 主布局
        main_widget = QWidget()
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # 左侧：PDF视图
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.view = PDFGraphicsView(self)
        self.scene = QGraphicsScene()
        self.view.setScene(self.scene)

        left_layout.addWidget(self.view)
        main_layout.addWidget(left_widget, 2)

        # 右侧：翻译面板
        right_widget = QWidget()
        right_widget.setFixedWidth(280)
        right_layout = QVBoxLayout(right_widget)

        self.translate_title = QLabel("📖 翻译")
        self.translate_title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.translate_title.setAlignment(Qt.AlignCenter)
        self.translate_title.setStyleSheet("padding: 10px; background-color: #f0f0f0;")
        right_layout.addWidget(self.translate_title)

        self.translation_text = QTextEdit()
        self.translation_text.setReadOnly(True)
        self.translation_text.setFont(QFont("Microsoft YaHei", 10))
        self.translation_text.setPlaceholderText("双击单词翻译")
        right_layout.addWidget(self.translation_text, 1)

        line = QLabel()
        line.setFrameShape(QFrame.HLine)
        right_layout.addWidget(line)

        self.vocab_title = QLabel("📚 生词本")
        self.vocab_title.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        self.vocab_title.setAlignment(Qt.AlignCenter)
        self.vocab_title.setStyleSheet("padding: 10px; background-color: #f0f0f0;")
        right_layout.addWidget(self.vocab_title)

        self.vocab_list = QTextEdit()
        self.vocab_list.setReadOnly(True)
        self.vocab_list.setFont(QFont("Microsoft YaHei", 9))
        self.vocab_list.setMaximumHeight(200)
        self.vocab_list.setPlaceholderText("暂无生词")
        right_layout.addWidget(self.vocab_list)

        main_layout.addWidget(right_widget)

        self.setCentralWidget(main_widget)

        # 工具栏
        self.setup_toolbar()

        self.statusBar().showMessage("双击单词翻译 | 滚轮翻页 | Ctrl+滚轮缩放")
        self.setAcceptDrops(True)

    def setup_toolbar(self):
        toolbar = QToolBar()
        self.addToolBar(toolbar)

        self.prev_btn = QAction("◀ 上一页", self)
        self.prev_btn.triggered.connect(self.prev_page)
        self.prev_btn.setEnabled(False)
        toolbar.addAction(self.prev_btn)

        self.next_btn = QAction("下一页 ▶", self)
        self.next_btn.triggered.connect(self.next_page)
        self.next_btn.setEnabled(False)
        toolbar.addAction(self.next_btn)

        toolbar.addSeparator()

        self.page_label = QLabel("第 0 / 0 页")
        toolbar.addWidget(self.page_label)

    def update_vocab_list(self):
        try:
            cursor = self.db.conn.execute(
                "SELECT word, meaning FROM vocabulary ORDER BY timestamp DESC LIMIT 10"
            )
            words = cursor.fetchall()
            if words:
                text = ""
                for i, (word, meaning) in enumerate(words, 1):
                    text += f"{i}. <b>{word}</b><br>   {meaning}<br><br>"
                self.vocab_list.setHtml(text)
            else:
                self.vocab_list.setPlainText("暂无生词")
        except Exception as e:
            self.vocab_list.setPlainText(f"加载失败")

    def set_zoom(self, percent):
        percent = max(20, min(300, percent))
        if percent == self.zoom_percent:
            return
        self.zoom_percent = percent
        self.render_page()

    def update_page_display(self):
        if self.doc:
            self.page_label.setText(f"第 {self.current_page + 1} / {self.total_pages} 页")
            self.prev_btn.setEnabled(self.current_page > 0)
            self.next_btn.setEnabled(self.current_page < self.total_pages - 1)

    def next_page(self):
        if self.doc and self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.render_page()
            self.update_page_display()
            self.view.verticalScrollBar().setValue(0)

    def prev_page(self):
        if self.doc and self.current_page > 0:
            self.current_page -= 1
            self.render_page()
            self.update_page_display()
            self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def next_page_smooth(self):
        if self.doc and self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.render_page()
            self.update_page_display()
            return True
        return False

    def prev_page_smooth(self):
        if self.doc and self.current_page > 0:
            self.current_page -= 1
            self.render_page()
            self.update_page_display()
            return True
        return False

    def load_pdf(self, path: str):
        try:
            self.doc = fitz.open(path)
            self.total_pages = len(self.doc)
            self.current_page = 0
            self.zoom_percent = 150
            self.render_page()
            self.update_page_display()
            self.view.verticalScrollBar().setValue(0)
            self.update_vocab_list()
            self.statusBar().showMessage(f"已加载: {path} ({self.total_pages}页)")
        except Exception as e:
            self.statusBar().showMessage(f"加载失败: {e}")

    def render_page(self):
        if not self.doc:
            return
        try:
            zoom_factor = self.zoom_percent / 100.0
            page = self.doc[self.current_page]
            mat = fitz.Matrix(zoom_factor, zoom_factor)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = pix.tobytes("png")
            qpix = QPixmap()
            qpix.loadFromData(img)
            self.scene.clear()
            self.scene.addPixmap(qpix)
            self.scene.setSceneRect(QRectF(0, 0, qpix.width(), qpix.height()))
            self.view.update()
        except Exception as e:
            self.statusBar().showMessage(f"渲染失败: {e}")

    def on_word_selected(self, word):
        if not word or len(word) < 2:
            return

        self.translation_text.setPlainText("翻译中...")
        meaning = translate_word(word)

        translation_html = f"""
        <div style='font-size:11pt;'>
            <p><b style='color:#2196F3;'>{word}</b></p>
            <p>{meaning}</p>
            <hr>
            <p style='color:gray;'>✅ 已保存到生词本</p>
        </div>
        """
        self.translation_text.setHtml(translation_html)

        self.db.add_word(word, meaning)
        self.update_vocab_list()
        self.statusBar().showMessage(f"翻译: {word} -> {meaning[:50]}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and urls[0].toLocalFile().lower().endswith('.pdf'):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path.lower().endswith('.pdf'):
                self.load_pdf(path)
        event.accept()