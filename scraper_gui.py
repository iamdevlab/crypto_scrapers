#!/usr/bin/env python3
"""
Crypto Price Scraper GUI - PyQt5 Graphical Interface

A modern GUI application for tracking real-time cryptocurrency prices
using the CoinGecko API.

Author: Your Name
Version: 1.1
License: MIT
"""

import sys
import requests
import json
import csv
import numpy as np
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QTableWidget, QTableWidgetItem,
                             QHeaderView, QPushButton, QComboBox, QSpinBox,
                             QLabel, QMessageBox, QProgressBar, QTabWidget,
                             QGroupBox, QLineEdit, QCheckBox, QTextEdit, QFileDialog)
from PyQt5.QtCore import QTimer, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QColor, QBrush, QIcon
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter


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
                "per_page": min(self.top_n, 250),
                "page": 1,
                "sparkline": False,
                "price_change_percentage": "1h,24h,7d,30d"
            }

            if self.watchlist:
                params["ids"] = ",".join(self.watchlist)
                params["per_page"] = len(self.watchlist)

            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            # Add rank if not present
            for i, coin in enumerate(data):
                if "market_cap_rank" not in coin or coin["market_cap_rank"] is None:
                    coin["market_cap_rank"] = i + 1

            self.data_ready.emit(data)

        except Exception as e:
            self.error_occurred.emit(str(e))


class HistoricalDataThread(QThread):
    """Thread for fetching historical price data for charts"""
    data_ready = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, coin_id, currency="usd", days=30):
        super().__init__()
        self.coin_id = coin_id
        self.currency = currency
        self.days = days
        self.base_url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"

    def run(self):
        """Fetch historical data from CoinGecko API"""
        try:
            params = {
                "vs_currency": self.currency,
                "days": self.days,
                "interval": "daily" if self.days <= 90 else "daily"
            }

            response = requests.get(self.base_url, params=params, timeout=15)
            response.raise_for_status()

            data = response.json()
            self.data_ready.emit({self.coin_id: data})

        except Exception as e:
            self.error_occurred.emit(str(e))


class PriceChartWidget(FigureCanvas):
    """Widget for displaying price charts with better memory management"""

    def __init__(self, parent=None, width=5, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        super().__init__(self.fig)
        self.setParent(parent)
        # create a single axes on init
        self.axes = self.fig.add_subplot(111)
        self.fig.tight_layout()

    def safe_clear(self):
        """Safely clear the figure and recreate axes"""
        try:
            # clear the whole figure, then recreate the axes
            self.fig.clf()
            self.axes = self.fig.add_subplot(111)
            self.fig.tight_layout()
        except Exception as e:
            print(f"Error clearing chart: {e}")


class CryptoScraperGUI(QMainWindow):
    """Main GUI application window"""

    def __init__(self):
        super().__init__()
        self.data = []
        self.current_currency = "usd"
        self.historical_data = {}
        self.refresh_timer = QTimer()
        self.is_updating_chart = False
        self.chart_update_timer = QTimer()
        self.chart_update_timer.setSingleShot(True)
        self.pending_historical_requests = set()  # Track pending requests
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle("Crypto Price Scraper v1.1")
        self.setGeometry(100, 100, 1400, 900)

        # Set window icon (optional)
        try:
            self.setWindowIcon(QIcon("crypto_icon.png"))
        except:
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

        # Setup main tab
        self.setup_main_tab()
        # Setup charts tab
        self.setup_charts_tab()

        # Setup controls
        self.setup_controls(main_layout)  # Fixed: added main_layout parameter

        # Connect debounced chart updates
        self.chart_update_timer.timeout.connect(self.debounced_update_charts)

        # Status bar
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

        # Configure table appearance and behavior
        header = self.table_widget.horizontalHeader()

        # Set resize modes - make columns resizable and interactive
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # Name column stretches

        # Set initial column widths
        self.table_widget.setColumnWidth(0, 60)  # Rank
        self.table_widget.setColumnWidth(1, 200)  # Name
        self.table_widget.setColumnWidth(2, 80)  # Symbol
        self.table_widget.setColumnWidth(3, 120)  # Price
        self.table_widget.setColumnWidth(4, 80)  # 1h %
        self.table_widget.setColumnWidth(5, 80)  # 24h %
        self.table_widget.setColumnWidth(6, 80)  # 7d %
        self.table_widget.setColumnWidth(7, 150)  # Market Cap

        # Enable sorting
        self.table_widget.setSortingEnabled(True)

        # Enable alternating row colors and selection
        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_widget.setSelectionMode(QTableWidget.SingleSelection)

        # Make table sortable by clicking headers
        header.setSectionsClickable(True)
        header.sortIndicatorChanged.connect(self.on_sort_changed)

        layout.addWidget(self.table_widget)

    def on_sort_changed(self, logicalIndex, order):
        """Handle table sorting"""
        self.table_widget.sortItems(logicalIndex, order)

    def setup_charts_tab(self):
        """Setup the charts tab"""
        layout = QVBoxLayout(self.charts_tab)

        # Chart controls
        chart_controls = QHBoxLayout()

        # Chart type selection
        chart_controls.addWidget(QLabel("Chart Type:"))
        self.chart_type_combo = QComboBox()
        chart_types = [
            "Market Cap Top 10",
            "Price Comparison",
            "24h Performance",
            "Line Chart",
            "Volume Chart",
            "Market Cap Dominance",
            "Performance Heatmap"
        ]
        self.chart_type_combo.addItems(chart_types)
        self.chart_type_combo.currentTextChanged.connect(self.safe_update_charts)
        chart_controls.addWidget(self.chart_type_combo)

        # Coin selection for detailed charts
        chart_controls.addWidget(QLabel("Coin:"))
        self.coin_combo = QComboBox()
        self.coin_combo.currentTextChanged.connect(self.safe_update_charts)
        chart_controls.addWidget(self.coin_combo)

        # Time period for historical data
        chart_controls.addWidget(QLabel("Period:"))
        self.period_combo = QComboBox()
        self.period_combo.addItems(["7 days", "30 days", "90 days", "1 year"])
        self.period_combo.currentTextChanged.connect(self.safe_update_charts)
        chart_controls.addWidget(self.period_combo)

        chart_controls.addStretch()
        layout.addLayout(chart_controls)

        # Chart widget
        self.chart_widget = PriceChartWidget(self, width=10, height=6)
        layout.addWidget(self.chart_widget)

    def safe_update_charts(self):
        """Safely update charts with error handling"""
        try:
            self.update_charts()
        except Exception as e:
            print(f"Chart update error: {e}")
            try:
                self.chart_widget.safe_clear()
                self.chart_widget.axes.text(0.5, 0.5, f"Chart Error:\n{str(e)}",
                                            ha='center', va='center', transform=self.chart_widget.axes.transAxes)
                self.chart_widget.draw()
            except:
                pass

    def on_currency_changed(self, currency):
        """Handle currency change"""
        self.current_currency = currency
        self.fetch_data()

    def on_watchlist_changed(self, text):
        """Handle watchlist change"""
        if hasattr(self, 'watchlist_timer'):
            self.watchlist_timer.stop()
        else:
            self.watchlist_timer = QTimer()
            self.watchlist_timer.setSingleShot(True)
            self.watchlist_timer.timeout.connect(self.fetch_data)

        self.watchlist_timer.start(1000)

    def on_auto_refresh_toggled(self, checked):
        """Handle auto-refresh toggle"""
        if checked:
            interval = self.refresh_interval_spin.value() * 1000
            self.refresh_timer.start(interval)
            self.statusBar().showMessage(f"Auto-refresh enabled: {interval // 1000} seconds")
        else:
            self.refresh_timer.stop()
            self.statusBar().showMessage("Auto-refresh disabled")

    def fetch_data(self):
        """Start fetching cryptocurrency data"""
        self.progress_bar.setVisible(True)
        self.refresh_btn.setEnabled(False)
        self.statusBar().showMessage("Fetching data...")

        top_n = self.coins_spin.value()
        currency = self.currency_combo.currentText()

        watchlist = None
        watchlist_text = self.watchlist_edit.text().strip()
        if watchlist_text:
            watchlist = [coin.strip() for coin in watchlist_text.split(",")]

        self.fetch_thread = FetchThread(top_n, currency, watchlist)
        self.fetch_thread.data_ready.connect(self.on_data_ready)
        self.fetch_thread.error_occurred.connect(self.on_fetch_error)
        self.fetch_thread.start()

    def fetch_historical_data(self, coin_id, days=30):
        """Fetch historical data for a specific coin, keeping thread references per coin."""
        if coin_id in self.pending_historical_requests:
            return  # Avoid duplicate requests

        self.pending_historical_requests.add(coin_id)

        # Keep per-coin thread references so they are not garbage-collected
        if not hasattr(self, 'historical_threads'):
            self.historical_threads = {}

        thread = HistoricalDataThread(coin_id, self.current_currency, days)
        self.historical_threads[coin_id] = thread

        def cleanup():
            # remove stored reference when finished
            try:
                self.historical_threads.pop(coin_id, None)
            except Exception:
                pass

        thread.data_ready.connect(self.on_historical_data_ready)
        thread.error_occurred.connect(self.on_historical_data_error)
        thread.finished.connect(cleanup)
        thread.start()

        # --- Replace on_historical_data_ready with a safer version ---

    def on_historical_data_ready(self, data):
        """Handle historical data fetch completion"""
        coin_id = list(data.keys())[0]
        self.pending_historical_requests.discard(coin_id)
        self.historical_data[coin_id] = data[coin_id]
        # Update charts in the main thread (debounced path already connected)
        # Use draw_idle to be friendly to the event loop
        self.safe_update_charts()

    def on_historical_data_error(self, error_message):
        """Handle historical data fetch errors"""
        coin_id = getattr(self.historical_thread, 'coin_id', 'unknown')
        self.pending_historical_requests.discard(coin_id)
        print(f"Historical data error for {coin_id}: {error_message}")

    def on_data_ready(self, data):
        """Handle successful data fetch"""
        self.data = data
        self.progress_bar.setVisible(False)
        self.refresh_btn.setEnabled(True)

        # Update coin combo for charts
        self.coin_combo.clear()
        for coin in self.data[:20]:  # Limit to top 20 for performance
            self.coin_combo.addItem(f"{coin['name']} ({coin['symbol'].upper()})", coin['id'])

        self.update_table()
        self.safe_update_charts()

        self.statusBar().showMessage(
            f"Data updated: {datetime.now().strftime('%H:%M:%S')} | "
            f"Showing {len(data)} coins"
        )

    def on_fetch_error(self, error_message):
        """Handle fetch errors"""
        self.progress_bar.setVisible(False)
        self.refresh_btn.setEnabled(True)
        QMessageBox.warning(self, "Fetch Error", f"Failed to fetch data:\n{error_message}")
        self.statusBar().showMessage(f"Error: {error_message}")

    def update_table(self):
        """Update the table with new data"""
        # Disable sorting during update to prevent issues
        self.table_widget.setSortingEnabled(False)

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
            price_text = f"{symbol}{price:,.2f}" if price else "N/A"
            price_item = QTableWidgetItem(price_text)
            price_item.setData(Qt.UserRole, price)  # Store raw value for sorting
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
                    color = QColor(128, 128, 128)
                else:
                    change_text = f"{change:+.2f}%"
                    if change > 0:
                        color = QColor(0, 128, 0)
                    elif change < 0:
                        color = QColor(255, 0, 0)
                    else:
                        color = QColor(128, 128, 128)

                change_item = QTableWidgetItem(change_text)
                change_item.setForeground(QBrush(color))
                change_item.setData(Qt.UserRole, change)  # Store raw value for sorting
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

            market_cap_item = QTableWidgetItem(market_cap_text)
            market_cap_item.setData(Qt.UserRole, market_cap)
            self.table_widget.setItem(row, 7, market_cap_item)

        # Re-enable sorting
        self.table_widget.setSortingEnabled(True)

        # Sort by rank by default
        self.table_widget.sortItems(0, Qt.AscendingOrder)

    def update_charts(self):
        """Update the charts tab"""
        if not self.data:
            return

        chart_type = self.chart_type_combo.currentText()
        self.chart_widget.safe_clear()

        try:
            if chart_type == "Market Cap Top 10":
                self.plot_market_cap_chart()
            elif chart_type == "Price Comparison":
                self.plot_price_comparison()
            elif chart_type == "24h Performance":
                self.plot_performance_chart()
            elif chart_type == "Line Chart":
                self.plot_line_chart()
            elif chart_type == "Volume Chart":
                self.plot_volume_chart()
            elif chart_type == "Market Cap Dominance":
                self.plot_market_cap_dominance()
            elif chart_type == "Performance Heatmap":
                self.plot_performance_heatmap()

            # friendly draw call
            try:
                self.chart_widget.draw_idle()
            except Exception:
                self.chart_widget.draw()
        except Exception as e:
            self.chart_widget.safe_clear()
            self.chart_widget.axes.text(0.5, 0.5, f"Chart Error:\n{str(e)}",
                                        ha='center', va='center', transform=self.chart_widget.axes.transAxes)
            try:
                self.chart_widget.draw_idle()
            except Exception:
                self.chart_widget.draw()

    def plot_market_cap_chart(self):
        """Plot market cap comparison chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        market_caps = [coin['market_cap'] or 0 for coin in top_10]

        # generate colors safely without using plt global
        cmap = plt.get_cmap('viridis')
        colors = [cmap(i / max(1, len(names) - 1)) for i in range(len(names))]

        ax = self.chart_widget.axes
        bars = ax.bar(names, market_caps, color=colors)

        ax.ticklabel_format(style='scientific', axis='y', scilimits=(0, 0))
        ax.set_title('Top 10 Cryptocurrencies by Market Cap')
        ax.set_ylabel('Market Cap')

        for bar in bars:
            height = bar.get_height()
            if height:
                label = f'${height / 1e9:.1f}B' if height >= 1e9 else f'${height:,.0f}'
            else:
                label = 'N/A'
            ax.text(bar.get_x() + bar.get_width() / 2., height,
                    label, ha='center', va='bottom')

    def plot_price_comparison(self):
        """Plot price comparison chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        prices = [coin.get('current_price') or 0 for coin in top_10]

        cmap = plt.get_cmap('plasma')
        colors = [cmap(i / max(1, len(names) - 1)) for i in range(len(names))]

        ax = self.chart_widget.axes
        bars = ax.bar(names, prices, color=colors)

        ax.set_title('Cryptocurrency Price Comparison')
        ax.set_ylabel(f'Price ({self.current_currency.upper()})')

        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2., height,
                    f'{height:,.0f}', ha='center', va='bottom')

    def plot_performance_heatmap(self):
        """Plot performance heatmap"""
        top_10 = self.data[:10]
        symbols = [coin['symbol'].upper() for coin in top_10]

        # Get performance metrics
        metrics = ['1h %', '24h %', '7d %']
        performance_data = []

        for coin in top_10:
            row = [
                coin.get('price_change_percentage_1h_in_currency') or 0,
                coin.get('price_change_percentage_24h_in_currency') or 0,
                coin.get('price_change_percentage_7d_in_currency') or 0
            ]
            performance_data.append(row)

        ax = self.chart_widget.axes
        im = ax.imshow(performance_data, cmap='RdYlGn', aspect='auto')

        # Set ticks and labels
        ax.set_xticks(range(len(metrics)))
        ax.set_yticks(range(len(symbols)))
        ax.set_xticklabels(metrics)
        ax.set_yticklabels(symbols)

        # Add value annotations
        for i in range(len(symbols)):
            for j in range(len(metrics)):
                val = performance_data[i][j]
                text_color = "black" if abs(val) < 10 else "white"
                ax.text(j, i, f'{val:+.1f}%', ha="center", va="center", color=text_color)

        ax.set_title('Cryptocurrency Performance Heatmap')

        # Use the instance figure colorbar instead of plt.colorbar
        try:
            self.chart_widget.fig.colorbar(im, ax=ax, label='Percentage Change')
        except Exception as e:
            print("Failed to add colorbar:", e)

    def plot_performance_chart(self):
        """Plot 24h performance bar chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        changes = [coin.get('price_change_percentage_24h_in_currency') or 0 for coin in top_10]

        ax = self.chart_widget.axes
        bars = ax.bar(names, changes, color=['green' if c >= 0 else 'red' for c in changes])

        ax.set_title('24h Price Performance')
        ax.set_ylabel('Change (%)')

        # Annotate bars with values
        for bar, change in zip(bars, changes):
            ax.text(bar.get_x() + bar.get_width() / 2., bar.get_height(),
                    f'{change:+.2f}%', ha='center', va='bottom')

    def plot_line_chart(self):
        """Plot line chart for multiple coins - safer version"""
        top_3 = self.data[:3]  # reduced to 3 for performance
        ax = self.chart_widget.axes
        ax.clear()

        has_data = False
        days = self.get_days_from_period()

        for coin in top_3:
            coin_id = coin['id']
            if coin_id in self.historical_data:
                # historical_data[coin_id]['prices'] is [[timestamp_ms, price], ...]
                data = self.historical_data[coin_id].get('prices', [])
                if data:
                    dates = [datetime.fromtimestamp(p[0] / 1000) for p in data]
                    prices = [p[1] for p in data]
                    ax.plot(dates, prices, label=coin['symbol'].upper(), linewidth=2)
                    has_data = True
            else:
                # kick off fetch; fetch_historical_data keeps thread references
                self.fetch_historical_data(coin_id, days)

        if has_data:
            ax.set_title('Cryptocurrency Price Comparison')
            ax.set_ylabel(f'Price ({self.current_currency.upper()})')
            ax.legend()
            ax.grid(True, alpha=0.3)
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            self.chart_widget.fig.autofmt_xdate()  # safer than plt.setp
        else:
            ax.text(0.5, 0.5, "Loading historical data...\nThis may take a few seconds.",
                    ha='center', va='center', transform=ax.transAxes)


    def plot_volume_chart(self):
        """Plot trading volume chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        volumes = [coin['total_volume'] for coin in top_10]

        colors = plt.cm.coolwarm(range(len(names)))
        bars = self.chart_widget.axes.bar(names, volumes, color=colors)

        self.chart_widget.axes.set_title('24h Trading Volume')
        self.chart_widget.axes.set_ylabel('Volume')
        self.chart_widget.axes.ticklabel_format(style='scientific', axis='y', scilimits=(0, 0))

        for bar in bars:
            height = bar.get_height()
            self.chart_widget.axes.text(bar.get_x() + bar.get_width() / 2., height,
                                        f'${height / 1e6:.1f}M', ha='center', va='bottom')

    def plot_market_cap_dominance(self):
        """Plot market cap dominance pie chart"""
        top_10 = self.data[:10]
        names = [coin['symbol'].upper() for coin in top_10]
        market_caps = [coin['market_cap'] for coin in top_10]

        total_mcap = sum(market_caps)
        dominances = [mcap / total_mcap * 100 for mcap in market_caps]

        wedges, texts, autotexts = self.chart_widget.axes.pie(
            dominances, labels=names, autopct='%1.1f%%', startangle=90
        )
        self.chart_widget.axes.set_title('Market Cap Dominance - Top 10')

    def plot_performance_heatmap(self):
        """Plot performance heatmap"""
        top_10 = self.data[:10]
        symbols = [coin['symbol'].upper() for coin in top_10]

        # Get performance metrics
        metrics = ['1h %', '24h %', '7d %']
        performance_data = []

        for coin in top_10:
            row = [
                coin.get('price_change_percentage_1h_in_currency', 0),
                coin.get('price_change_percentage_24h_in_currency', 0),
                coin.get('price_change_percentage_7d_in_currency', 0)
            ]
            performance_data.append(row)

        im = self.chart_widget.axes.imshow(performance_data, cmap='RdYlGn', aspect='auto')

        # Set ticks and labels
        self.chart_widget.axes.set_xticks(range(len(metrics)))
        self.chart_widget.axes.set_yticks(range(len(symbols)))
        self.chart_widget.axes.set_xticklabels(metrics)
        self.chart_widget.axes.set_yticklabels(symbols)

        # Add value annotations
        for i in range(len(symbols)):
            for j in range(len(metrics)):
                text = self.chart_widget.axes.text(j, i, f'{performance_data[i][j]:+.1f}%',
                                                   ha="center", va="center",
                                                   color="black" if abs(performance_data[i][j]) < 10 else "white")

        self.chart_widget.axes.set_title('Cryptocurrency Performance Heatmap')
        plt.colorbar(im, ax=self.chart_widget.axes, label='Percentage Change')

    def get_days_from_period(self):
        """Convert period string to days integer"""
        period_map = {
            "7 days": 7,
            "30 days": 30,
            "90 days": 90,
            "1 year": 365
        }
        return period_map.get(self.period_combo.currentText(), 30)

    def debounced_update_charts(self):
        """Debounced chart update to prevent excessive updates"""
        self.safe_update_charts()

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
        self.refresh_timer.timeout.connect(self.fetch_data)

    def closeEvent(self, event):
        """Handle application closure"""
        self.refresh_timer.stop()
        # politely ask threads to quit/wait
        try:
            if hasattr(self, 'fetch_thread') and getattr(self.fetch_thread, 'isRunning', lambda: False)():
                self.fetch_thread.quit()
                self.fetch_thread.wait(2000)
        except Exception:
            pass

        # For historical threads, ask them to quit and wait briefly
        try:
            if hasattr(self, 'historical_threads'):
                for t in list(self.historical_threads.values()):
                    try:
                        t.quit()
                        t.wait(2000)
                    except Exception:
                        pass
        except Exception:
            pass

        event.accept()
