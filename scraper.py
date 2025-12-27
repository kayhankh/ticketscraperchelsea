#!/usr/bin/env python3
"""
Chelsea vs Man United Ticket Price Monitor
Scrapes livefootballtickets.com for price changes and sends email alerts.
"""

import os
import json
import sqlite3
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import time

# Configuration
URL = "https://www.livefootballtickets.com/fixtures/chelsea-v-manchester-united-tickets-english-premier-league.html?qty=2&seatedTogether=true"
DB_PATH = os.environ.get("DB_PATH", "prices.db")
EMAIL_SENDER = os.environ.get("EMAIL_SENDER", "")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")  # Gmail App Password
EMAIL_RECIPIENT = os.environ.get("EMAIL_RECIPIENT", "")


def init_db():
    """Initialize SQLite database for price history."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            section TEXT NOT NULL,
            price REAL NOT NULL,
            currency TEXT DEFAULT 'GBP',
            url TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            old_price REAL,
            new_price REAL,
            section TEXT,
            message TEXT
        )
    """)
    conn.commit()
    return conn


def get_driver():
    """Set up headless Chrome driver."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    # For GitHub Actions
    if os.environ.get("GITHUB_ACTIONS"):
        options.add_argument("--disable-extensions")
        service = Service("/usr/bin/chromedriver")
        return webdriver.Chrome(service=service, options=options)
    
    # Use webdriver-manager for local
    from webdriver_manager.chrome import ChromeDriverManager
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def scrape_prices():
    """Scrape ticket prices from the website."""
    driver = get_driver()
    tickets = []
    
    try:
        print(f"Fetching: {URL}")
        driver.get(URL)
        
        # Wait for page to load
        time.sleep(5)
        
        # Wait for ticket listings to appear
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "[class*='ticket'], [class*='listing'], [class*='price'], .product-card, .ticket-row"))
            )
        except TimeoutException:
            print("Timeout waiting for ticket elements, trying alternative selectors...")
        
        # Try multiple selector strategies
        selectors = [
            ".ticket-listing",
            ".ticket-row", 
            ".product-card",
            "[data-ticket]",
            ".listing-item",
            "div[class*='ticket']",
            "tr[class*='ticket']",
            ".availability-row",
        ]
        
        ticket_elements = []
        for selector in selectors:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            if elements:
                print(f"Found {len(elements)} elements with selector: {selector}")
                ticket_elements = elements
                break
        
        # If no specific ticket elements, try to find price patterns in page
        if not ticket_elements:
            print("No ticket elements found, searching for price patterns...")
            page_source = driver.page_source
            
            # Look for price patterns like £123 or €123
            import re
            price_pattern = r'[£€]\s*(\d+(?:,\d{3})*(?:\.\d{2})?)'
            prices_found = re.findall(price_pattern, page_source)
            
            if prices_found:
                print(f"Found {len(prices_found)} price patterns in page")
                # Get unique prices and convert to float
                unique_prices = set()
                for p in prices_found:
                    try:
                        price_val = float(p.replace(',', ''))
                        if 50 < price_val < 5000:  # Reasonable ticket price range
                            unique_prices.add(price_val)
                    except ValueError:
                        continue
                
                for price in sorted(unique_prices):
                    tickets.append({
                        "section": "Unknown Section",
                        "price": price,
                        "currency": "GBP"
                    })
        
        # Extract from ticket elements if found
        for elem in ticket_elements:
            try:
                # Try various ways to get section/category
                section = "Unknown"
                for sect_selector in [".section", ".category", ".seat-type", "[class*='section']", "[class*='category']"]:
                    try:
                        sect_elem = elem.find_element(By.CSS_SELECTOR, sect_selector)
                        section = sect_elem.text.strip()
                        if section:
                            break
                    except NoSuchElementException:
                        continue
                
                if section == "Unknown":
                    section = elem.text.split('\n')[0][:50] if elem.text else "Unknown"
                
                # Try various ways to get price
                price_text = ""
                for price_selector in [".price", "[class*='price']", ".cost", ".amount"]:
                    try:
                        price_elem = elem.find_element(By.CSS_SELECTOR, price_selector)
                        price_text = price_elem.text.strip()
                        if price_text:
                            break
                    except NoSuchElementException:
                        continue
                
                if not price_text:
                    # Extract price from element text
                    import re
                    match = re.search(r'[£€]\s*(\d+(?:,\d{3})*(?:\.\d{2})?)', elem.text)
                    if match:
                        price_text = match.group(0)
                
                if price_text:
                    # Parse price
                    price_clean = price_text.replace('£', '').replace('€', '').replace(',', '').strip()
                    try:
                        price = float(price_clean)
                        currency = "EUR" if "€" in price_text else "GBP"
                        tickets.append({
                            "section": section,
                            "price": price,
                            "currency": currency
                        })
                    except ValueError:
                        print(f"Could not parse price: {price_text}")
                        
            except Exception as e:
                print(f"Error extracting ticket info: {e}")
                continue
        
        # Save screenshot for debugging
        screenshot_path = os.environ.get("SCREENSHOT_PATH", "debug_screenshot.png")
        driver.save_screenshot(screenshot_path)
        print(f"Screenshot saved to {screenshot_path}")
        
        # Save page source for debugging
        with open("debug_page.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print("Page source saved to debug_page.html")
        
    except Exception as e:
        print(f"Error during scraping: {e}")
        raise
    finally:
        driver.quit()
    
    return tickets


def get_previous_lowest(conn):
    """Get the previous lowest price from the database."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT MIN(price), section, timestamp 
        FROM prices 
        WHERE timestamp < datetime('now', '-1 hour')
        GROUP BY section
        ORDER BY MIN(price) ASC
        LIMIT 1
    """)
    result = cursor.fetchone()
    if result:
        return {"price": result[0], "section": result[1], "timestamp": result[2]}
    return None


def get_all_time_lowest(conn):
    """Get the all-time lowest price."""
    cursor = conn.cursor()
    cursor.execute("SELECT MIN(price), section, timestamp FROM prices")
    result = cursor.fetchone()
    if result and result[0]:
        return {"price": result[0], "section": result[1], "timestamp": result[2]}
    return None


def save_prices(conn, tickets):
    """Save current prices to database."""
    cursor = conn.cursor()
    timestamp = datetime.utcnow().isoformat()
    
    for ticket in tickets:
        cursor.execute(
            "INSERT INTO prices (timestamp, section, price, currency, url) VALUES (?, ?, ?, ?, ?)",
            (timestamp, ticket["section"], ticket["price"], ticket.get("currency", "GBP"), URL)
        )
    
    conn.commit()
    print(f"Saved {len(tickets)} ticket prices to database")


def send_email_alert(subject, body):
    """Send email alert via Gmail SMTP."""
    if not all([EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT]):
        print("Email credentials not configured, skipping email alert")
        print(f"Alert: {subject}")
        print(body)
        return False
    
    try:
        msg = MIMEMultipart()
        msg["From"] = EMAIL_SENDER
        msg["To"] = EMAIL_RECIPIENT
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html"))
        
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.sendmail(EMAIL_SENDER, EMAIL_RECIPIENT, msg.as_string())
        
        print(f"Email alert sent: {subject}")
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False


def log_alert(conn, old_price, new_price, section, message):
    """Log alert to database."""
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO alerts (timestamp, old_price, new_price, section, message) VALUES (?, ?, ?, ?, ?)",
        (datetime.utcnow().isoformat(), old_price, new_price, section, message)
    )
    conn.commit()


def check_for_price_drop(conn, tickets):
    """Check if there's a price drop and send alert."""
    if not tickets:
        print("No tickets found to compare")
        return
    
    # Find cheapest current ticket
    cheapest = min(tickets, key=lambda x: x["price"])
    current_price = cheapest["price"]
    current_section = cheapest["section"]
    
    # Get previous lowest
    previous = get_previous_lowest(conn)
    all_time = get_all_time_lowest(conn)
    
    print(f"\nCurrent cheapest: £{current_price:.2f} ({current_section})")
    
    if previous:
        print(f"Previous lowest: £{previous['price']:.2f} ({previous['section']})")
    if all_time:
        print(f"All-time lowest: £{all_time['price']:.2f} ({all_time['section']})")
    
    # Check for price drop
    if previous and current_price < previous["price"]:
        drop_amount = previous["price"] - current_price
        drop_percent = (drop_amount / previous["price"]) * 100
        
        subject = f"🎫 PRICE DROP! Chelsea vs Man Utd Tickets: £{current_price:.2f}"
        
        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <h2 style="color: #1e3a5f;">🎫 Ticket Price Drop Alert!</h2>
            
            <div style="background: #e8f5e9; padding: 15px; border-radius: 8px; margin: 20px 0;">
                <h3 style="color: #2e7d32; margin: 0;">Chelsea vs Manchester United</h3>
                <p style="font-size: 24px; margin: 10px 0;">
                    <strong>New Price: £{current_price:.2f}</strong>
                </p>
                <p style="color: #666;">
                    Previous: £{previous['price']:.2f} | 
                    Drop: £{drop_amount:.2f} ({drop_percent:.1f}%)
                </p>
            </div>
            
            <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
                <tr style="background: #f5f5f5;">
                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>Section</strong></td>
                    <td style="padding: 10px; border: 1px solid #ddd;">{current_section}</td>
                </tr>
                <tr>
                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>Tickets</strong></td>
                    <td style="padding: 10px; border: 1px solid #ddd;">2 (Seated Together)</td>
                </tr>
                <tr style="background: #f5f5f5;">
                    <td style="padding: 10px; border: 1px solid #ddd;"><strong>All-Time Low</strong></td>
                    <td style="padding: 10px; border: 1px solid #ddd;">£{all_time['price']:.2f if all_time else 'N/A'}</td>
                </tr>
            </table>
            
            <p>
                <a href="{URL}" style="display: inline-block; background: #1e3a5f; color: white; padding: 12px 24px; text-decoration: none; border-radius: 4px;">
                    View Tickets →
                </a>
            </p>
            
            <p style="color: #999; font-size: 12px; margin-top: 30px;">
                Checked at: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}
            </p>
        </body>
        </html>
        """
        
        send_email_alert(subject, body)
        log_alert(conn, previous["price"], current_price, current_section, f"Price dropped by £{drop_amount:.2f}")
        
    elif not previous:
        # First run - send initial price notification
        subject = f"🎫 Ticket Monitor Started: Chelsea vs Man Utd @ £{current_price:.2f}"
        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <h2>Ticket Monitor Activated!</h2>
            <p>Now monitoring Chelsea vs Manchester United tickets.</p>
            <p><strong>Current cheapest price: £{current_price:.2f}</strong></p>
            <p>Section: {current_section}</p>
            <p><a href="{URL}">View Tickets</a></p>
        </body>
        </html>
        """
        send_email_alert(subject, body)
        log_alert(conn, None, current_price, current_section, "Initial price recorded")


def main():
    """Main function to run the price check."""
    print(f"\n{'='*50}")
    print(f"Ticket Price Check - {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*50}\n")
    
    # Initialize database
    conn = init_db()
    
    try:
        # Scrape current prices
        tickets = scrape_prices()
        
        if tickets:
            print(f"\nFound {len(tickets)} ticket options:")
            for t in sorted(tickets, key=lambda x: x["price"])[:10]:
                print(f"  £{t['price']:.2f} - {t['section']}")
            
            # Check for price drops
            check_for_price_drop(conn, tickets)
            
            # Save prices to database
            save_prices(conn, tickets)
        else:
            print("No tickets found - site may be blocking or page structure changed")
            # Send alert about scraping issue
            send_email_alert(
                "⚠️ Ticket Monitor: No prices found",
                f"<p>The ticket monitor couldn't find any prices on the page. The site may have changed or is blocking requests.</p><p>URL: {URL}</p>"
            )
    
    finally:
        conn.close()
    
    print(f"\n{'='*50}")
    print("Check complete!")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
