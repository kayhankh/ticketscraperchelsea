#!/usr/bin/env python3
"""
View price history from the ticket monitor database.

Usage:
    python view_history.py [db_path]
"""

import sqlite3
import sys
from datetime import datetime


def view_history(db_path="prices.db"):
    """Display price history from the database."""
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("=" * 70)
        print("TICKET PRICE HISTORY")
        print("=" * 70)
        
        # Get summary stats
        cursor.execute("SELECT COUNT(*), MIN(price), MAX(price), AVG(price) FROM prices")
        count, min_price, max_price, avg_price = cursor.fetchone()
        
        if count == 0:
            print("\nNo price data found yet.")
            return
        
        print(f"\nTotal records: {count}")
        print(f"Price range: £{min_price:.2f} - £{max_price:.2f}")
        print(f"Average price: £{avg_price:.2f}")
        
        # Get cheapest ever
        cursor.execute("""
            SELECT timestamp, section, price 
            FROM prices 
            ORDER BY price ASC 
            LIMIT 1
        """)
        row = cursor.fetchone()
        if row:
            print(f"\n🏆 CHEAPEST EVER: £{row[2]:.2f}")
            print(f"   Section: {row[1]}")
            print(f"   Date: {row[0]}")
        
        # Get recent prices
        print("\n" + "-" * 70)
        print("RECENT PRICE CHECKS (last 20)")
        print("-" * 70)
        
        cursor.execute("""
            SELECT timestamp, MIN(price) as cheapest, COUNT(*) as options
            FROM prices 
            GROUP BY DATE(timestamp), TIME(timestamp)
            ORDER BY timestamp DESC 
            LIMIT 20
        """)
        
        rows = cursor.fetchall()
        print(f"{'Date/Time':<25} {'Cheapest':<12} {'Options'}")
        print("-" * 45)
        for row in rows:
            ts = row[0][:19].replace('T', ' ')
            print(f"{ts:<25} £{row[1]:<10.2f} {row[2]}")
        
        # Get alerts
        print("\n" + "-" * 70)
        print("PRICE DROP ALERTS")
        print("-" * 70)
        
        cursor.execute("""
            SELECT timestamp, old_price, new_price, section, message 
            FROM alerts 
            ORDER BY timestamp DESC 
            LIMIT 10
        """)
        
        alerts = cursor.fetchall()
        if not alerts:
            print("No price drop alerts yet.")
        else:
            for alert in alerts:
                ts = alert[0][:19].replace('T', ' ')
                old = f"£{alert[1]:.2f}" if alert[1] else "N/A"
                new = f"£{alert[2]:.2f}" if alert[2] else "N/A"
                print(f"\n{ts}")
                print(f"  {old} → {new}")
                print(f"  {alert[4]}")
        
        conn.close()
        
    except sqlite3.OperationalError as e:
        print(f"Database error: {e}")
        print(f"Make sure {db_path} exists and is a valid SQLite database.")


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else "prices.db"
    view_history(db_path)


if __name__ == "__main__":
    main()
