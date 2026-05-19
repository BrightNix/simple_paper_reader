import fitz
from PyQt5.QtWidgets import (QMainWindow, QGraphicsView, QGraphicsScene, QVBoxLayout,
                             QWidget, QLabel, QToolBar, QAction, QSlider, QHBoxLayout,
                             QScrollBar, QTextEdit, QSplitter, QFrame, QGraphicsRectItem,
                             QMessageBox, QApplication)
from PyQt5.QtCore import Qt, QRectF, QPointF, QTimer
from PyQt5.QtGui import QPixmap, QPainter, QWheelEvent, QFont, QCursor, QColor, QBrush, QPen

from translator import translate_word
from vocab_db import VocabDB


class PDFGraphicsView(QGraphicsView):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent

        self.setAcceptDrops(True)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.current_mode = 'arrow'
        self.selection_start = None
        self.selection_end = None
        self.drag_start_pos = None
        self.drag_start_scroll = None
        self.highlight_items = []
        self.highlight_timer = QTimer()
        self.highlight_timer.setSingleShot(True)
        self.highlight_timer.timeout.connect(self.clear_highlight)
        self.scroll_step = 30

        self.set_mode('arrow')

    def set_mode(self, mode):
        self.current_mode = mode

        if mode == 'hand':
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.setCursor(QCursor(Qt.OpenHandCursor))
            self.setInteractive(True)
            if hasattr(self.parent, 'status_label'):
                self.parent.status_label.setText("✋ 手型模式 | 按住左键拖拽平移 | 滚轮翻页 | Ctrl+滚轮缩放")

        elif mode == 'ibeam':
            self.setDragMode(QGraphicsView.NoDrag)
            self.setCursor(QCursor(Qt.IBeamCursor))
            self.setInteractive(True)
            if hasattr(self.parent, 'status_label'):
                self.parent.status_label.setText("📝 I型模式 | 按住左键框选文字翻译 | 滚轮翻页 | Ctrl+滚轮缩放")

        elif mode == 'arrow':
            self.setDragMode(QGraphicsView.NoDrag)
            self.setCursor(QCursor(Qt.ArrowCursor))
            self.setInteractive(True)
            if hasattr(self.parent, 'status_label'):
                self.parent.status_label.setText("➡️ 箭头模式 | 双击单词翻译并高亮 | 按住左键拖拽平移 | Ctrl+滚轮缩放")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.current_mode == 'ibeam':
                self.selection_start = event.pos()
                self.selection_end = None
                self.setDragMode(QGraphicsView.RubberBandDrag)

            elif self.current_mode == 'arrow':
                self.drag_start_pos = event.pos()
                self.drag_start_scroll = (self.horizontalScrollBar().value(), self.verticalScrollBar().value())
                self.setCursor(QCursor(Qt.ClosedHandCursor))

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.current_mode == 'ibeam' and self.selection_start:
            self.selection_end = event.pos()

        elif self.current_mode == 'arrow' and self.drag_start_pos and event.buttons() & Qt.LeftButton:
            delta = event.pos() - self.drag_start_pos
            self.horizontalScrollBar().setValue(self.drag_start_scroll[0] - delta.x())
            self.verticalScrollBar().setValue(self.drag_start_scroll[1] - delta.y())

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.current_mode == 'ibeam' and self.selection_start and self.selection_end:
                start_pos = self.selection_start
                end_pos = self.selection_end
                distance = (end_pos.x() - start_pos.x()) ** 2 + (end_pos.y() - start_pos.y()) ** 2
                if distance > 25:
                    selected_text = self.get_selected_text(start_pos, end_pos)
                    if selected_text:
                        self.parent.on_word_selected(selected_text)

                self.selection_start = None
                self.selection_end = None
                self.setDragMode(QGraphicsView.NoDrag)

            elif self.current_mode == 'arrow':
                self.drag_start_pos = None
                self.drag_start_scroll = None
                self.setCursor(QCursor(Qt.ArrowCursor))

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.current_mode == 'arrow':
            self.clear_highlight()
            word = self.get_word_at_pos(event.pos())
            if word:
                self.parent.on_word_selected(word)
                self.highlight_timer.start(1500)
        super().mouseDoubleClickEvent(event)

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
                        rect_x0 = x0 / page_rect.width * img_width
                        rect_y0 = y0 / page_rect.height * img_height
                        rect_x1 = x1 / page_rect.width * img_width
                        rect_y1 = y1 / page_rect.height * img_height
                        rect = QRectF(rect_x0, rect_y0, rect_x1 - rect_x0, rect_y1 - rect_y0)
                        self.add_highlight(rect)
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

    def add_highlight(self, rect):
        try:
            if rect.width() <= 0 or rect.height() <= 0:
                return
            color = QColor(144, 238, 144, 180)
            brush = QBrush(color)
            pen = QPen(QColor(100, 200, 100), 1)
            item = QGraphicsRectItem(rect)
            item.setBrush(brush)
            item.setPen(pen)
            item.setZValue(1000)
            self.scene().addItem(item)
            self.highlight_items.append(item)
        except Exception:
            pass

    def clear_highlight(self):
        for item in self.highlight_items:
            try:
                self.scene().removeItem(item)
            except:
                pass
        self.highlight_items = []

    def get_selected_text(self, start_pos, end_pos):
        if not self.parent.doc:
            return None

        start_scene = self.mapToScene(start_pos)
        end_scene = self.mapToScene(end_pos)

        page = self.parent.doc[self.parent.current_page]
        page_rect = page.rect
        img_width = self.parent.scene.sceneRect().width()
        img_height = self.parent.scene.sceneRect().height()

        if img_width == 0 or img_height == 0:
            return None

        start_x = start_scene.x() / img_width * page_rect.width
        start_y = start_scene.y() / img_height * page_rect.height
        end_x = end_scene.x() / img_width * page_rect.width
        end_y = end_scene.y() / img_height * page_rect.height

        rect = fitz.Rect(min(start_x, end_x), min(start_y, end_y),
                         max(start_x, end_x), max(start_y, end_y))

        full_text = page.get_text("text", clip=rect)

        if not full_text:
            return None

        full_text = ' '.join(full_text.strip().split())
        words = full_text.split()

        if len(words) == 1 and len(full_text) < 20:
            word = words[0].strip('.,!?;:()[]{}"\'')
            if word.isalpha() and len(word) > 1:
                return word
            else:
                return f"[句子] {full_text}"
        else:
            return f"[句子] {full_text}"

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
        self.setWindowTitle("PDF Reader with LLM Translation")
        self.resize(1100, 700)

        self.doc = None
        self.current_page = 0
        self.total_pages = 0
        self.zoom_percent = 150
        self.db = VocabDB()
        self.page_scroll_cache = {}

        self.main_splitter = QSplitter(Qt.Horizontal)

        self.left_widget = QWidget()
        self.left_layout = QVBoxLayout(self.left_widget)
        self.left_layout.setContentsMargins(0, 0, 0, 0)

        self.view = PDFGraphicsView(self)
        self.scene = QGraphicsScene()
        self.view.setScene(self.scene)

        self.page_scrollbar = QScrollBar(Qt.Vertical, self)
        self.page_scrollbar.setMinimum(1)
        self.page_scrollbar.valueChanged.connect(self.on_page_scrollbar_changed)

        pdf_container = QWidget()
        pdf_layout = QHBoxLayout(pdf_container)
        pdf_layout.addWidget(self.view, 1)
        pdf_layout.addWidget(self.page_scrollbar, 0)
        pdf_layout.setContentsMargins(0, 0, 0, 0)
        self.left_layout.addWidget(pdf_container)

        self.right_widget = QWidget()
        self.right_widget.setFixedWidth(300)
        self.right_layout = QVBoxLayout(self.right_widget)

        self.translate_title = QLabel("📖 翻译")
        self.translate_title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.translate_title.setAlignment(Qt.AlignCenter)
        self.translate_title.setStyleSheet("padding: 10px; background-color: #f0f0f0; border-radius: 5px;")
        self.right_layout.addWidget(self.translate_title)

        self.word_label = QLabel("当前单词：")
        self.word_label.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        self.word_label.setStyleSheet("padding: 5px; color: #2196F3;")
        self.word_label.setWordWrap(True)
        self.right_layout.addWidget(self.word_label)

        self.translation_text = QTextEdit()
        self.translation_text.setReadOnly(True)
        self.translation_text.setFont(QFont("Microsoft YaHei", 10))
        self.translation_text.setStyleSheet("border: 1px solid #ddd; border-radius: 5px; padding: 10px;")
        self.right_layout.addWidget(self.translation_text, 1)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        self.right_layout.addWidget(line)

        self.vocab_title = QLabel("📚 生词本 (最近10个)")
        self.vocab_title.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        self.vocab_title.setAlignment(Qt.AlignCenter)
        self.vocab_title.setStyleSheet("padding: 10px; background-color: #f0f0f0; border-radius: 5px;")
        self.right_layout.addWidget(self.vocab_title)

        self.vocab_list = QTextEdit()
        self.vocab_list.setReadOnly(True)
        self.vocab_list.setFont(QFont("Microsoft YaHei", 9))
        self.vocab_list.setMaximumHeight(200)
        self.vocab_list.setStyleSheet("border: 1px solid #ddd; border-radius: 5px; padding: 8px;")
        self.right_layout.addWidget(self.vocab_list)

        self.main_splitter.addWidget(self.left_widget)
        self.main_splitter.addWidget(self.right_widget)
        self.main_splitter.setSizes([700, 300])

        self.setup_toolbar()

        self.status_label = QLabel("➡️ 箭头模式 | 双击单词翻译并高亮 | 按住左键拖拽平移 | 滚轮翻页 | Ctrl+滚轮缩放")
        self.statusBar().addWidget(self.status_label)

        self.setCentralWidget(self.main_splitter)
        self.setAcceptDrops(True)

        self.translation_text.setPlainText("➡️ 箭头模式\n\n双击PDF中的英文单词即可翻译\n\n单词会被浅绿色高亮显示")
        self.vocab_list.setPlainText("暂无生词记录")

    def setup_toolbar(self):
        toolbar = QToolBar("导航")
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

        spacer = QWidget()
        spacer.setSizePolicy(QWidget().sizePolicy().Expanding, QWidget().sizePolicy().Preferred)
        toolbar.addWidget(spacer)

        toolbar.addSeparator()

        self.mode_hand_btn = QAction("✋ 手型 (拖拽)", self)
        self.mode_hand_btn.triggered.connect(lambda: self.set_mode('hand'))
        toolbar.addAction(self.mode_hand_btn)

        self.mode_ibeam_btn = QAction("📝 I型 (框选)", self)
        self.mode_ibeam_btn.triggered.connect(lambda: self.set_mode('ibeam'))
        toolbar.addAction(self.mode_ibeam_btn)

        self.mode_arrow_btn = QAction("➡️ 箭头 (双击)", self)
        self.mode_arrow_btn.triggered.connect(lambda: self.set_mode('arrow'))
        toolbar.addAction(self.mode_arrow_btn)

        toolbar.addSeparator()

        self.wordbook_btn = QAction("📚 生词本", self)
        self.wordbook_btn.triggered.connect(self.open_wordbook)
        toolbar.addAction(self.wordbook_btn)

        toolbar.addSeparator()

        self.zoom_label = QLabel("缩放: 150%")
        toolbar.addWidget(self.zoom_label)

        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_slider.setMinimum(20)
        self.zoom_slider.setMaximum(300)
        self.zoom_slider.setValue(150)
        self.zoom_slider.setFixedWidth(150)
        self.zoom_slider.valueChanged.connect(self.on_zoom_changed)
        toolbar.addWidget(self.zoom_slider)

        zoom_out_btn = QAction("－", self)
        zoom_out_btn.triggered.connect(lambda: self.set_zoom(self.zoom_percent - 10))
        toolbar.addAction(zoom_out_btn)

        zoom_in_btn = QAction("＋", self)
        zoom_in_btn.triggered.connect(lambda: self.set_zoom(self.zoom_percent + 10))
        toolbar.addAction(zoom_in_btn)

    def set_mode(self, mode):
        self.view.set_mode(mode)
        if mode == 'hand':
            self.translation_text.setPlainText("✋ 手型模式\n\n只能拖拽平移页面\n没有翻译功能")
        elif mode == 'ibeam':
            self.translation_text.setPlainText("📝 I型模式\n\n用鼠标框选英文单词\n自动翻译框选的第一个单词")
        elif mode == 'arrow':
            self.translation_text.setPlainText("➡️ 箭头模式\n\n双击英文单词即可翻译\n单词会被浅绿色高亮显示")

    def open_wordbook(self):
        from wordbook import WordBookDialog
        self.wordbook_dialog = WordBookDialog(self.db.conn, self)
        self.wordbook_dialog.exec_()
        self.update_vocab_list()

    def update_vocab_list(self):
        try:
            cursor = self.db.conn.execute(
                "SELECT word, meaning, timestamp FROM vocabulary ORDER BY timestamp DESC LIMIT 10"
            )
            words = cursor.fetchall()
            if words:
                text = ""
                for i, (word, meaning, timestamp) in enumerate(words, 1):
                    date_str = timestamp[:10] if timestamp else "未知"
                    text += f"{i}. <b>{word}</b><br>   {meaning}<br>   <span style='color:gray; font-size:8pt;'>{date_str}</span><br><br>"
                self.vocab_list.setHtml(text)
            else:
                self.vocab_list.setPlainText("暂无生词记录")
        except Exception as e:
            self.vocab_list.setPlainText(f"加载失败: {e}")

    def update_page_scrollbar(self):
        if self.doc:
            self.page_scrollbar.blockSignals(True)
            self.page_scrollbar.setMinimum(1)
            self.page_scrollbar.setMaximum(self.total_pages)
            self.page_scrollbar.setValue(self.current_page + 1)
            self.page_scrollbar.blockSignals(False)

    def on_page_scrollbar_changed(self, value):
        if not self.doc:
            return
        target_page = value - 1
        if target_page != self.current_page and 0 <= target_page < self.total_pages:
            self.page_scroll_cache[self.current_page] = self.view.verticalScrollBar().value()
            self.current_page = target_page
            self.render_page()
            if self.current_page in self.page_scroll_cache:
                QTimer.singleShot(50, lambda: self.view.verticalScrollBar().setValue(
                    self.page_scroll_cache[self.current_page]
                ))
            self.update_page_display()

    def set_zoom(self, percent):
        percent = max(20, min(300, percent))
        if percent == self.zoom_percent:
            return
        current_scroll = self.view.verticalScrollBar().value()
        self.zoom_percent = percent
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(percent)
        self.zoom_slider.blockSignals(False)
        self.zoom_label.setText(f"缩放: {percent}%")
        self.render_page()
        QTimer.singleShot(50, lambda: self.view.verticalScrollBar().setValue(current_scroll))

    def on_zoom_changed(self, value):
        self.set_zoom(value)

    def update_page_display(self):
        if self.doc:
            self.page_label.setText(f"第 {self.current_page + 1} / {self.total_pages} 页")
            self.prev_btn.setEnabled(self.current_page > 0)
            self.next_btn.setEnabled(self.current_page < self.total_pages - 1)
            self.update_page_scrollbar()

    def next_page(self):
        if self.doc and self.current_page < self.total_pages - 1:
            self.page_scroll_cache[self.current_page] = self.view.verticalScrollBar().value()
            self.current_page += 1
            self.render_page()
            if self.current_page in self.page_scroll_cache:
                self.view.verticalScrollBar().setValue(self.page_scroll_cache[self.current_page])
            else:
                self.view.verticalScrollBar().setValue(0)
            self.update_page_display()

    def prev_page(self):
        if self.doc and self.current_page > 0:
            self.page_scroll_cache[self.current_page] = self.view.verticalScrollBar().value()
            self.current_page -= 1
            self.render_page()
            if self.current_page in self.page_scroll_cache:
                self.view.verticalScrollBar().setValue(self.page_scroll_cache[self.current_page])
            else:
                self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
            self.update_page_display()

    def next_page_smooth(self):
        if self.doc and self.current_page < self.total_pages - 1:
            self.page_scroll_cache[self.current_page] = self.view.verticalScrollBar().value()
            self.current_page += 1
            self.render_page()
            self.update_page_display()
            return True
        return False

    def prev_page_smooth(self):
        if self.doc and self.current_page > 0:
            self.page_scroll_cache[self.current_page] = self.view.verticalScrollBar().value()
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
            self.page_scroll_cache = {}
            self.zoom_percent = 150
            self.zoom_slider.blockSignals(True)
            self.zoom_slider.setValue(150)
            self.zoom_slider.blockSignals(False)
            self.zoom_label.setText("缩放: 150%")
            self.render_page()
            self.update_page_display()
            self.view.verticalScrollBar().setValue(0)
            self.update_vocab_list()
            self.status_label.setText(f"已加载: {path} (共{self.total_pages}页)")
        except Exception as e:
            self.status_label.setText(f"加载失败: {e}")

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
            self.status_label.setText(f"渲染失败: {e}")

    def on_word_selected(self, text):
        if not text:
            self.translation_text.setPlainText("未识别到内容\n\n请框选或双击英文单词")
            return

        is_sentence = text.startswith("[句子] ")
        if is_sentence:
            text = text[7:]

        self.word_label.setText(f"当前内容：{text[:50]}..." if len(text) > 50 else f"当前内容：{text}")
        self.translation_text.setPlainText("正在翻译中...")

        meaning = translate_word(text)

        translation_html = f"""
        <div style='font-size:11pt;'>
            <p><b style='color:#2196F3;'>📖 翻译结果</b></p>
            <p>{meaning}</p>
        </div>
        """

        if not is_sentence and len(text.split()) == 1:
            word = text.lower()
            translation_html += """
            <hr>
            <p style='color:gray; font-size:9pt;'>✅ 已保存到生词本</p>
            """
            self.db.add_word(word, meaning, context="")
            self.update_vocab_list()
            self.status_label.setText(f"翻译: {word} -> {meaning[:50]}...")
        else:
            self.status_label.setText("翻译完成（未保存到生词本）")

        self.translation_text.setHtml(translation_html)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                path = urls[0].toLocalFile()
                if path.lower().endswith('.pdf'):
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