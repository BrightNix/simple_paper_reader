import sys
from PyQt5.QtWidgets import QApplication
from pdf_viewer import PDFViewer

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PDFViewer()
    window.show()
    sys.exit(app.exec_())