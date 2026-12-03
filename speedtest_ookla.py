from playwright.sync_api import sync_playwright
import time
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates


def get_speed_in_mbps(page, aria_label):
    # Locate the exact card using the icon's aria-label ("Receiving Time" or "Sending Time")
    card = page.locator(f'div:has(> svg[aria-label="{aria_label}"])')
    
    # Extract the numeric speed from the <h3> tag
    raw_value = float(card.locator("h3").inner_text().strip())
    
    # Extract the unit ("Mbps", "Kbps", "Gbps") from the <span> inside <p>
    unit = card.locator("p > span").inner_text().strip().lower()
    
    if unit == "kbps":
        return round(raw_value / 1000, 4)  # Convert Kbps -> Mbps
    elif unit == "gbps":
        return round(raw_value * 1000, 2)  # Convert Gbps -> Mbps
    
    return raw_value  # Already in Mbps


run_time = int(input("Enter how long to run the test in minutes : "))

with sync_playwright() as p:

    speed_dict = {
        'Date Time': [],
        'Day': [],
        'Download Speed': [],
        'Upload Speed': [],
        'Idle Ping': [],
        'Download Ping': [],
        'Upload Ping': []
    }

    start_loop = time.perf_counter()
    while time.perf_counter() - start_loop < run_time*60:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        # Open speedtest
        page.goto("https://speedtest.net")

        # Locate and click the GO button
        go_button = page.get_by_role("heading", name="GO")
        go_button.click()

        # Wait until /result/ appears in the URL (max 60 seconds)
        page.wait_for_url("**/result/**", timeout=60000)

        # Extract speeds (automatically normalized to Mbps)
        download_speed = get_speed_in_mbps(page, "Receiving Time")
        upload_speed = get_speed_in_mbps(page, "Sending Time")

        # Extract ping metrics
        idle_ping = page.locator('div:has(svg[aria-label="Idle Latency"]) > span').inner_text()
        download_ping = page.locator('div:has(svg[aria-label="Download Latency"]) > span').inner_text()
        upload_ping = page.locator('div:has(svg[aria-label="Upload Latency"]) > span').inner_text()

        print(f"Download: {download_speed} Mbps | Upload: {upload_speed} Mbps")
        print(f"Ping -> Idle: {idle_ping} ms | Download: {download_ping} ms | Upload: {upload_ping} ms")

        browser.close()

        speed_dict['Date Time'].append(datetime.now())
        speed_dict['Day'].append(datetime.now().strftime("%A"))
        speed_dict['Download Speed'].append(download_speed)
        speed_dict['Upload Speed'].append(upload_speed)
        speed_dict['Idle Ping'].append(idle_ping)
        speed_dict['Download Ping'].append(download_ping)
        speed_dict['Upload Ping'].append(upload_ping)

        df = pd.DataFrame(speed_dict)
        print(df)
        df.to_csv("internet_speeds.csv", header=False)

        # ==========================================
        # READ CSV & GENERATE TWO SEPARATE PDF REPORTS
        # ==========================================
        columns = [
            "Index", "Date Time", "Day",
            "Download Speed", "Upload Speed",
            "Idle Ping", "Download Ping", "Upload Ping"
        ]
        df_plot = pd.read_csv("internet_speeds.csv", names=columns)

        df_plot["Date Time"] = pd.to_datetime(df_plot["Date Time"], errors="coerce")
        numeric_cols = ["Download Speed", "Upload Speed", "Idle Ping", "Download Ping", "Upload Ping"]
        df_plot[numeric_cols] = df_plot[numeric_cols].apply(pd.to_numeric, errors="coerce")
        df_plot = df_plot.dropna(subset=["Date Time"]).sort_values("Date Time")

        # Hide dot markers when >30 points so 100+ timestamps stay crisp
        use_markers = "o" if len(df_plot) <= 30 else None
        fig_width = max(12, min(24, len(df_plot) * 0.12))

        # --- PDF 1: Download & Upload Speeds ---
        fig1, ax1 = plt.subplots(figsize=(fig_width, 6))

        ax1.plot(
            df_plot["Date Time"], df_plot["Download Speed"],
            marker=use_markers, markersize=4, linewidth=1.8,
            color="#0077b6", label="Download Speed (Mbps)"
        )
        ax1.plot(
            df_plot["Date Time"], df_plot["Upload Speed"],
            marker=use_markers, markersize=4, linewidth=1.8,
            color="#7209b7", label="Upload Speed (Mbps)"
        )

        if df_plot["Download Speed"].notna().any():
            avg_dl = df_plot["Download Speed"].mean()
            ax1.axhline(avg_dl, color="#0077b6", linestyle=":", alpha=0.7, label=f"Avg Download ({avg_dl:.1f} Mbps)")

        if df_plot["Upload Speed"].notna().any():
            avg_ul = df_plot["Upload Speed"].mean()
            ax1.axhline(avg_ul, color="#7209b7", linestyle=":", alpha=0.7, label=f"Avg Upload ({avg_ul:.1f} Mbps)")

        ax1.set_title("Download & Upload Speeds Over Time", fontsize=14, fontweight="bold", pad=12)
        ax1.set_ylabel("Speed (Mbps)", fontsize=11)
        ax1.set_xlabel("Date & Time", fontsize=11)
        ax1.grid(True, linestyle="--", alpha=0.5)
        ax1.legend(loc="upper right")

        locator1 = mdates.AutoDateLocator(minticks=8, maxticks=15)
        ax1.xaxis.set_major_locator(locator1)
        ax1.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator1))

        fig1.tight_layout()
        fig1.savefig("speed_report.pdf", format="pdf", bbox_inches="tight")
        plt.close(fig1)

        # --- PDF 2: Ping / Latency Metrics ---
        fig2, ax2 = plt.subplots(figsize=(fig_width, 6))

        ax2.plot(
            df_plot["Date Time"], df_plot["Idle Ping"],
            marker=use_markers, markersize=4, linewidth=2,
            color="#f77f00", label="Idle Ping (ms)"
        )
        ax2.plot(
            df_plot["Date Time"], df_plot["Download Ping"],
            marker=use_markers, markersize=4, linewidth=1.5, linestyle="--",
            color="#2a9d8f", label="Download Latency (ms)"
        )
        ax2.plot(
            df_plot["Date Time"], df_plot["Upload Ping"],
            marker=use_markers, markersize=4, linewidth=1.5, linestyle="--",
            color="#d62828", label="Upload Latency (ms)"
        )

        ax2.set_title("Network Latency (Ping) Over Time", fontsize=14, fontweight="bold", pad=12)
        ax2.set_ylabel("Latency (ms)", fontsize=11)
        ax2.set_xlabel("Date & Time", fontsize=11)
        ax2.grid(True, linestyle="--", alpha=0.5)
        ax2.legend(loc="upper right")

        locator2 = mdates.AutoDateLocator(minticks=8, maxticks=15)
        ax2.xaxis.set_major_locator(locator2)
        ax2.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator2))

        fig2.tight_layout()
        fig2.savefig("ping_report.pdf", format="pdf", bbox_inches="tight")
        plt.close(fig2)

        print("Saved speed_report.pdf and ping_report.pdf successfully!")
