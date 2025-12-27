#!/usr/bin/env python3
"""
Local test runner for the ticket scraper.
Run this on your local machine to test before deploying to GitHub Actions.

Usage:
    python test_local.py
"""

import subprocess
import sys
import os

def check_requirements():
    """Check if required packages are installed."""
    try:
        import selenium
        print("✓ selenium installed")
    except ImportError:
        print("✗ selenium not installed")
        print("  Run: pip install selenium")
        return False
    
    try:
        from webdriver_manager.chrome import ChromeDriverManager
        print("✓ webdriver-manager installed")
    except ImportError:
        print("✗ webdriver-manager not installed")
        print("  Run: pip install webdriver-manager")
        return False
    
    # Check for Chrome
    chrome_paths = [
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    ]
    
    chrome_found = False
    for path in chrome_paths:
        if os.path.exists(path):
            print(f"✓ Chrome found at: {path}")
            chrome_found = True
            break
    
    if not chrome_found:
        # Try running chrome --version
        try:
            result = subprocess.run(["google-chrome", "--version"], capture_output=True, text=True)
            if result.returncode == 0:
                print(f"✓ Chrome found: {result.stdout.strip()}")
                chrome_found = True
        except FileNotFoundError:
            pass
    
    if not chrome_found:
        print("✗ Chrome not found")
        print("  Please install Google Chrome")
        return False
    
    return True


def main():
    print("=" * 50)
    print("Ticket Scraper - Local Test")
    print("=" * 50)
    print()
    
    print("Checking requirements...")
    if not check_requirements():
        print("\nPlease install missing requirements and try again.")
        sys.exit(1)
    
    print()
    print("Running scraper...")
    print("-" * 50)
    
    # Run the scraper
    result = subprocess.run(
        [sys.executable, "scraper.py"],
        cwd=os.path.dirname(os.path.abspath(__file__)),
        env={**os.environ, "DB_PATH": "test_prices.db"}
    )
    
    print("-" * 50)
    
    if result.returncode == 0:
        print("\n✓ Scraper completed successfully!")
        print("\nCheck these files:")
        print("  - test_prices.db (price history)")
        print("  - debug_screenshot.png (page screenshot)")
        print("  - debug_page.html (page source)")
    else:
        print("\n✗ Scraper encountered an error")
        print("Check debug_screenshot.png and debug_page.html for clues")
    
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
