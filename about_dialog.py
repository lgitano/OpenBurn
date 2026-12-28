"""
OpenBurn - About Dialog
Displays version info, open-source license (GPLv3), repository link, and legal disclaimer.
"""

from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Qt
from i18n import tr

def show_about_dialog(parent=None) -> None:
    """Opens the modal About OpenBurn information dialog."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(tr("about_title"))
    dlg.setFixedWidth(440)
    layout = QVBoxLayout(dlg)

    info = QLabel(
        "<h2>OpenBurn 0.2.0</h2>"
        "<p><b>Open-Source Cross-Platform Laser CAM & Controller</b></p>"
        "<p>Built with Python, PySide6, Shapely, and PySerial for GRBL, FluidNC, and LinuxCNC.</p>"
        "<p><b>License:</b> GNU General Public License v3.0 (GPL-3.0)<br>"
        "<b>Repository:</b> <a href='https://github.com/lgitano/OpenBurn'>https://github.com/lgitano/OpenBurn</a></p>"
        "<hr>"
        "<p style='color:#999; font-size:11px;'>"
        "Disclaimer: OpenBurn is an independent open-source project and is not affiliated with, "
        "endorsed by, or connected to LightBurn Software LLC or any hardware manufacturer."
        "</p>"
    )
    info.setWordWrap(True)
    info.setOpenExternalLinks(True)
    info.setTextFormat(Qt.RichText)
    layout.addWidget(info)

    ok_btn = QPushButton("OK")
    ok_btn.clicked.connect(dlg.accept)
    layout.addWidget(ok_btn, alignment=Qt.AlignRight)
    dlg.exec()

