#!/usr/bin/env python3
"""
Crypto Price Scraper GUI - PyQt5 Graphical Interface (cleaned & testable)

Author: Your Name
Version: 1.1
License: MIT
"""

import sys
import requests
import csv
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QHeaderView, QPushButton, QComboBox,
    QSpinBox, QLabel, QMessageBox, QProgressBar, QTabWidget, QGroupBox,
    QLineEdit, QCheckBox, QFileDialog
)
from PyQt5.QtCore import QTimer, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QBrush, QIcon

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np


class FetchThread(QThread):
    """Thread for fetching cryptocurrency data to avoid GUI freezing"""
    data_ready = pyqtSignal(list)
    error_occurred = pyqtSignal(str)

    def __init__(self, top_n=10, currency="usd", watchlist=None):
        super().__init__()
        self.top_n = top_n
        self.currency = currency
        self.watchlist = watchlist
        self.base_url = "https://api.coingecko.com/api/v3/coins/markets"

    def run(self):
        """Fetch data from CoinGecko API"""
        try:
            params = {
                "vs_currency": self.currency,
                "order": "market_cap_desc",
                "per_page": min(max(1, int(self.top_n)), 250),
                "page": 1,
                "sparkline": False,
                "price_change_percentage": "1h,24h,7d,30d"
            }

            if self.watchlist:
                # when watchlist provided, request exactly those ids
                params["ids"] = ",".join(self.watchlist)
                params["per_page"] = len(self.watchlist)

            response = requests.get(self.base_url, params=params, timeout=15)
            response.raise_for_status()

            data = response.json()

            # Add rank if not present
            for i, coin in enumerate(data):
                if "market_cap_rank" not in coin or coin["market_cap_rank"] is None:
                    coin["market_cap_rank"] = i + 1

            self.data_ready.emit(data)

        except Exception as e:
            self.error_occurred.emit(str(e))


class PriceChartWidget(FigureCanvas):
    """Widget for displaying price charts"""

    def __init__(self, parent=None, width=5, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        super().__init__(self.fig)
        self.setParent(parent)
        self.axes = self.fig.add_subplot(111)
        self.fig.tight_layout()


class CryptoScraperGUI(QMainWindow):
    """Main GUI application window"""

    def __init__(self):
        super().__init__()
        self.data = []
        self.current_currency = "usd"
        self.refresh_timer = QTimer()
        self.fetch_thread = None
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle("Crypto Price Scraper")
        self.setGeometry(100, 100, 1200, 800)

        # Set window icon (optional)
        try:
            self.setWindowIcon(QIcon("crypto_icon.png"))
        except Exception:
            pass

        # Create central widget and main layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Create tabs
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # Main tab
        self.main_tab = QWidget()
        self.tabs.addTab(self.main_tab, "Price Table")

        # Charts tab
        self.charts_tab = QWidget()
        self.tabs.addTab(self.charts_tab, "Charts")

        # Setup main tab and charts tab
        self.setup_main_tab()
        self.setup_charts_tab()

        # Setup controls
        self.setup_controls(main_layout)

        # Status bar & progress
        self.statusBar().showMessage("Ready")
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.setVisible(False)
        self.statusBar().addPermanentWidget(self.progress_bar)

        # Start initial data fetch
        QTimer.singleShot(100, self.fetch_data)

    def setup_controls(self, main_layout):
        """Setup control buttons and options"""
        controls_group = QGroupBox("Controls")
        controls_layout = QHBoxLayout(controls_group)

        # Currency selection
        controls_layout.addWidget(QLabel("Currency:"))
        self.currency_combo = QComboBox()
        self.currency_combo.addItems(["usd", "eur", "gbp", "jpy", "cad", "aud", "chf"])
        self.currency_combo.currentTextChanged.connect(self.on_currency_changed)
        controls_layout.addWidget(self.currency_combo)

        # Number of coins
        controls_layout.addWidget(QLabel("Top N Coins:"))
        self.coins_spin = QSpinBox()
        self.coins_spin.setRange(1, 250)
        self.coins_spin.setValue(20)
        controls_layout.addWidget(self.coins_spin)

        # Watchlist
        controls_layout.addWidget(QLabel("Watchlist:"))
        self.watchlist_edit = QLineEdit()
        self.watchlist_edit.setPlaceholderText("bitcoin,ethereum,cardano (comma separated)")
        self.watchlist_edit.textChanged.connect(self.on_watchlist_changed)
        controls_layout.addWidget(self.watchlist_edit)

        # Auto-refresh
        self.auto_refresh_check = QCheckBox("Auto-refresh every")
        self.auto_refresh_check.toggled.connect(self.on_auto_refresh_toggled)
        controls_layout.addWidget(self.auto_refresh_check)

        self.refresh_interval_spin = QSpinBox()
        self.refresh_interval_spin.setRange(30, 3600)
        self.refresh_interval_spin.setValue(60)
        self.refresh_interval_spin.setSuffix(" seconds")
        # when changing interval while enabled, apply immediately
        self.refresh_interval_spin.valueChanged.connect(self.on_refresh_interval_changed)
        controls_layout.addWidget(self.refresh_interval_spin)

        # Buttons
        self.refresh_btn = QPushButton("Refresh Now")
        self.refresh_btn.clicked.connect(self.fetch_data)
        controls_layout.addWidget(self.refresh_btn)

        self.export_btn = QPushButton("Export to CSV")
        self.export_btn.clicked.connect(self.export_to_csv)
        controls_layout.addWidget(self.export_btn)

        main_layout.addWidget(controls_group)

    def setup_main_tab(self):
        """Setup the main price table tab"""
        layout = QVBoxLayout(self.main_tab)

        # Create table
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(8)
        self.table_widget.setHorizontalHeaderLabels([
            "Rank", "Name", "Symbol", "Price", "1h %", "24h %", "7d %", "Market Cap"
        ])

        # Configure table appearance
        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # Name column stretches

        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.setSelectionBehavior(QTableWidget.SelectRows)

        layout.addWidget(self.table_widget)

    def setup_charts_tab(self):
        """Setup the charts tab"""
        layout = QVBoxLayout(self.charts_tab)

        # Chart selection
        chart_controls = QHBoxLayout()
        chart_controls.addWidget(QLabel("Chart Type:"))
        self.chart_type_combo = QComboBox()
        self.chart_type_combo.addItems(["Market Cap Top 10", "Price Comparison", "24h Performance"])
        self.chart_type_combo.currentTextChanged.connect(self.update_charts)
        chart_controls.addWidget(self.chart_type_combo)
        chart_controls.addStretch()
        layout.addLayout(chart_controls)

        # Chart widget
        self.chart_widget = PriceChartWidget(self, width=10, height=6)
        layout.addWidget(self.chart_widget)

    def on_currency_changed(self, currency):
        """Handle currency change"""
        self.current_currency = currency
        self.fetch_data()

    def on_watchlist_changed(self, text):
        """Handle watchlist change (debounced)"""
        if hasattr(self, 'watchlist_timer'):
            self.watchlist_timer.stop()
        else:
            self.watchlist_timer = QTimer()
            self.watchlist_timer.setSingleShot(True)
            self.watchlist_timer.timeout.connect(self.fetch_data)

        self.watchlist_timer.start(800)  # Wait 0.8 second after typing stops

    def on_auto_refresh_toggled(self, checked):
        """Handle auto-refresh toggle"""
        if checked:
            interval = self.refresh_interval_spin.value() * 1000  # ms
            self.refresh_timer.start(interval)
            self.statusBar().showMessage(f"Auto-refresh enabled: {interval // 1000} seconds")
        else:
            self.refresh_timer.stop()
            self.statusBar().showMessage("Auto-refresh disabled")

    def on_refresh_interval_changed(self, value):
        """If auto-refresh is enabled, restart timer with new value immediately"""
        if self.auto_refresh_check.isChecked():
            self.refresh_timer.start(value * 1000)
            self.statusBar().showMessage(f"Auto-refresh interval updated: {value} seconds")

    def fetch_data(self):
        """Start fetching cryptocurrency data"""
        # Avoid launching multiple concurrent threads
        if self.fetch_thread and self.fetch_thread.isRunning():
            return

        self.progress_bar.setVisible(True)
        self.refresh_btn.setEnabled(False)
        self.statusBar().showMessage("Fetching data...")

        # Parameters
        top_n = self.coins_spin.value()
        currency = self.currency_combo.currentText()

        watchlist = None
        watchlist_text = self.watchlist_edit.text().strip()
        if watchlist_text:
            watchlist = [coin.strip() for coin in watchlist_text.split(",") if coin.strip()]

        # Start fetch thread
        self.fetch_thread = FetchThread(top_n, currency, watchlist)
        self.fetch_thread.data_ready.connect(self.on_data_ready)
        self.fetch_thread.error_occurred.connect(self.on_fetch_error)
        self.fetch_thread.start()

    def on_data_ready(self, data):
        """Handle successful data fetch"""
        self.data = data
        self.progress_bar.setVisible(False)
        self.refresh_btn.setEnabled(True)

        # Update table and charts
        self.update_table()
        self.update_charts()

        # Update status
        self.statusBar().showMessage(
            f"Data updated: {datetime.now().strftime('%H:%M:%S')} | Showing {len(data)} coins"
        )

    def on_fetch_error(self, error_message):
        """Handle fetch errors"""
        self.progress_bar.setVisible(False)
        self.refresh_btn.setEnabled(True)

        QMessageBox.warning(self, "Fetch Error", f"Failed to fetch data:\n{error_message}")
        self.statusBar().showMessage(f"Error: {error_message}")

    def update_table(self):
        """Update the table with new data"""
        self.table_widget.setRowCount(len(self.data))

        currency_symbols = {
            'usd': '$', 'eur': '€', 'gbp': '£', 'jpy': '¥',
            'cad': 'C$', 'aud': 'A$', 'chf': 'CHF'
        }
        symbol = currency_symbols.get(self.current_currency, self.current_currency.upper())

        for row, coin in enumerate(self.data):
            # Rank
            self.table_widget.setItem(row, 0, QTableWidgetItem(str(coin.get('market_cap_rank', 'N/A'))))

            # Name
            name_item = QTableWidgetItem(coin.get('name', 'Unknown'))
            self.table_widget.setItem(row, 1, name_item)

            # Symbol
            self.table_widget.setItem(row, 2, QTableWidgetItem(coin.get('symbol', '').upper()))

            # Price
            price = coin.get('current_price')
            if price is None:
                price_text = "N/A"
            else:
                price_text = f"{symbol}{price:,.2f}"
            price_item = QTableWidgetItem(price_text)
            self.table_widget.setItem(row, 3, price_item)

            # Percentage changes with color coding
            changes = [
                coin.get('price_change_percentage_1h_in_currency'),
                coin.get('price_change_percentage_24h_in_currency'),
                coin.get('price_change_percentage_7d_in_currency')
            ]

            for col, change in enumerate(changes, 4):
                if change is None:
                    change_text = "N/A"
                    color = QColor(128, 128, 128)  # Gray
                else:
                    change_text = f"{change:+.2f}%"
                    if change > 0:
                        color = QColor(0, 128, 0)  # Green
                    elif change < 0:
                        color = QColor(255, 0, 0)  # Red
                    else:
                        color = QColor(128, 128, 128)  # Gray

                change_item = QTableWidgetItem(change_text)
                change_item.setForeground(QBrush(color))
                self.table_widget.setItem(row, col, change_item)

            # Market Cap
            market_cap = coin.get('market_cap')
            if market_cap:
                if market_cap >= 1e9:
                    market_cap_text = f"{symbol}{market_cap / 1e9:.2f}B"
                elif market_cap >= 1e6:
                    market_cap_text = f"{symbol}{market_cap / 1e6:.2f}M"
                else:
                    market_cap_text = f"{symbol}{market_cap:,.0f}"
            else:
                market_cap_text = "N/A"

            self.table_widget.setItem(row, 7, QTableWidgetItem(market_cap_text))

        # Sort by rank column (0)
        try:
            self.table_widget.sortItems(0)
        except Exception:
            pass

    def update_charts(self):
        """Update the charts tab"""
        if not self.data:
            self.chart_widget.axes.clear()
            self.chart_widget.draw()
            return

        chart_type = self.chart_type_combo.currentText()
        self.chart_widget.axes.clear()

        if chart_type == "Market Cap Top 10":
            self.plot_market_cap_chart()
        elif chart_type == "Price Comparison":
            self.plot_price_comparison()
        elif chart_type == "24h Performance":
            self.plot_performance_chart()

        self.chart_widget.draw()

    def plot_market_cap_chart(self):
        """Plot market cap comparison chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        market_caps = [coin['market_cap'] or 0 for coin in top_10]

        colors = plt.cm.viridis(np.linspace(0, 1, len(names)))
        bars = self.chart_widget.axes.bar(names, market_caps, color=colors)

        # Format y-axis in human readable
        self.chart_widget.axes.set_title('Top 10 Cryptocurrencies by Market Cap')
        self.chart_widget.axes.set_ylabel('Market Cap (USD)')

        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            label = f'${height / 1e9:.1f}B' if height >= 1e9 else (f'${height / 1e6:.1f}M' if height >= 1e6 else f'${height:,.0f}')
            self.chart_widget.axes.text(bar.get_x() + bar.get_width() / 2., height,
                                        label, ha='center', va='bottom', fontsize=8)

    def plot_price_comparison(self):
        """Plot price comparison chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        prices = [coin.get('current_price') or 0 for coin in top_10]

        colors = plt.cm.plasma(np.linspace(0, 1, len(names)))
        bars = self.chart_widget.axes.bar(names, prices, color=colors)

        self.chart_widget.axes.set_title('Cryptocurrency Price Comparison')
        self.chart_widget.axes.set_ylabel(f'Price ({self.current_currency.upper()})')

        for bar in bars:
            height = bar.get_height()
            self.chart_widget.axes.text(bar.get_x() + bar.get_width() / 2., height,
                                        f'{height:,.0f}', ha='center', va='bottom', fontsize=8)

    def plot_performance_chart(self):
        """Plot 24h performance chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        changes = [coin.get('price_change_percentage_24h_in_currency') or 0 for coin in top_10]

        colors = ['green' if x >= 0 else 'red' for x in changes]
        bars = self.chart_widget.axes.bar(names, changes, color=colors)

        self.chart_widget.axes.set_title('24h Price Change Percentage')
        self.chart_widget.axes.set_ylabel('24h Change (%)')
        self.chart_widget.axes.axhline(y=0, color='black', linestyle='-', alpha=0.3)

        for bar in bars:
            height = bar.get_height()
            va = 'bottom' if height >= 0 else 'top'
            self.chart_widget.axes.text(bar.get_x() + bar.get_width() / 2., height,
                                        f'{height:+.1f}%', ha='center', va=va, fontsize=8)

    def export_to_csv(self):
        """Export data to CSV file"""
        if not self.data:
            QMessageBox.warning(self, "Export Error", "No data to export")
            return

        filename, _ = QFileDialog.getSaveFileName(
            self, "Export to CSV",
            f"crypto_data_{self.current_currency}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV Files (*.csv)"
        )

        if filename:
            try:
                with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                    fieldnames = ['rank', 'name', 'symbol', 'price', 'change_1h', 'change_24h',
                                  'change_7d', 'market_cap', 'volume', 'circulating_supply']
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                    writer.writeheader()
                    for coin in self.data:
                        writer.writerow({
                            'rank': coin.get('market_cap_rank'),
                            'name': coin.get('name'),
                            'symbol': coin.get('symbol'),
                            'price': coin.get('current_price'),
                            'change_1h': coin.get('price_change_percentage_1h_in_currency'),
                            'change_24h': coin.get('price_change_percentage_24h_in_currency'),
                            'change_7d': coin.get('price_change_percentage_7d_in_currency'),
                            'market_cap': coin.get('market_cap'),
                            'volume': coin.get('total_volume'),
                            'circulating_supply': coin.get('circulating_supply')
                        })

                QMessageBox.information(self, "Export Successful", f"Data exported to {filename}")

            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"Failed to export data:\n{str(e)}")

    def load_settings(self):
        """Load application settings"""
        # Setup auto-refresh timer
        self.refresh_timer.timeout.connect(self.fetch_data)

    def closeEvent(self, event):
        """Handle application closure"""
        try:
            self.refresh_timer.stop()
            if self.fetch_thread and self.fetch_thread.isRunning():
                self.fetch_thread.terminate()
        except Exception:
            pass
        event.accept()
