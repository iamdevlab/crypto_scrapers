# Crypto Price Scraper (with GUI)

**Author:** DevLab Studios\
**Version:** 1.0\
**License:** MIT + Commercial Use Notice

Crypto Price Scraper is a Python + PyQt5 desktop application that
fetches live cryptocurrency data and visualizes it with interactive
charts.\
It is designed for traders, analysts, and developers who want a
lightweight crypto tracking tool they can run locally.

------------------------------------------------------------------------

## ✨ Features

-   Real-time crypto price fetching using the CoinGecko API.
-   Multiple chart types (Line, Bar, Candle, Performance).
-   Auto-refresh support for continuous monitoring.
-   Clean PyQt5 GUI with DPI scaling for HiDPI/4K screens.
-   Cross-platform (Windows, Linux, macOS).
-   Lightweight, no bloated dependencies.

------------------------------------------------------------------------

## � Screenshots

![Main Application Window](screenshots/01.png)
![Chart View](screenshots/02.png)
![Data Export](screenshots/03.png)

------------------------------------------------------------------------

## �📖 How to Use

1.  **Open the app**: Double-click `CryptoScraper.exe` 
2.  **Select a cryptocurrency** from the dropdown menu.
3.  **Choose a chart type** (Line, Bar, Candle, Performance).
4.  **Enable auto-refresh** if you want live updates.
5.  **Export data**: Use the built-in export option to save as `.csv`.
6.  **Open in Excel**: Just double-click the `.csv` file or import it
    through Excel's **Data \> From Text/CSV** menu.

------------------------------------------------------------------------

## 🖥️ Installation (Step by Step)

### For Windows Users (Recommended)

1.  Download and unzip the provided package.
2.  Inside the folder, locate `CryptoScraper.exe`.
3.  Double-click to launch the application.
4.  That's it --- no setup required.

### For Developers (Run from Source)

1.  Install Python (3.9 or higher) from
    [python.org/downloads](https://www.python.org/downloads/).

2.  Clone or extract the project files.

3.  Create a virtual environment:

    ``` bash
    python -m venv .venv
    .venv\Scripts\activate      # Windows
    source .venv/bin/activate   # Linux/macOS
    ```

4.  Install dependencies:

    ``` bash
    pip install -r requirements.txt
    ```

5.  Run the app:

    ``` bash
    python main.py
    ```

------------------------------------------------------------------------

## 📊 Requirements

-   **For `.exe` users**: None. Just open `CryptoScraper.exe`.
-   **For source users**:
    -   Python 3.9+\
    -   Internet connection (for fetching crypto data)\
    -   Dependencies listed in `requirements.txt`

------------------------------------------------------------------------

## 🔧 Build (For Developers)

To package into a standalone executable:

``` bash
pyinstaller --name "CryptoScraper" --windowed --onefile --icon=assets/logo.ico main.py
```

The executable will be created in `dist/CryptoScraper.exe`.
------------------------------------------------------------------------

## 🖥️ Cross-Platform Usage

### Windows Users
- Simply double-click **CryptoScraper.exe** — no Python required.

### macOS / Linux Users
- This package includes full source code.  
- Install [Python 3.9+](https://www.python.org/downloads/)  
- Open a terminal in the project folder and run:
  ```bash
  pip install -r requirements.txt
  python main.py

A standalone .app (macOS) or binary (Linux) can be built using PyInstaller if desired:
simply run the command:
``` bash
    pyinstaller --onefile --windowed main.py
```

------------------------------------------------------------------------

## 📜 License

This project is licensed under the **MIT License** with an additional
commercial usage condition:

-   ✅ Free to use in **personal** or **commercial projects**.\
-   ❌ Not permitted to **resell, redistribute, or repackage** this code
    as your own product.\
-   ✅ You may integrate it into your own software or trading tools.

------------------------------------------------------------------------

## 💡 Notes

-   Default API: [CoinGecko API](https://www.coingecko.com/en/api).
-   Exported `.csv` files are fully Excel-compatible.

© 2025 DevLab Studios. All rights reserved.