
"""
Crypto Price Scraper - Main Application Entry Point

Author: DevLab Studios
Version: 1.0
License: MIT
"""

import sys
from scraper_gui import CryptoScraperGUI
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt


def main():
    """Main application entry point"""
    # Enable high DPI scaling for better appearance on high-resolution displays
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)

    # Set application attributes for better performance
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    # Set a simple style to reduce memory usage
    app.setStyle('Fusion')

    # Create and show the main window
    window = CryptoScraperGUI()
    window.show()

    # Start the application event loop
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()