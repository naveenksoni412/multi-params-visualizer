"""
fetch_mychart.py — MyChart lab-results downloader
===================================================

Two modes
---------
1. **Automated login** (--username / --password)
   Opens a real Chrome window, logs you in, navigates to lab results,
   and downloads the XML file.

2. **Manual login** (default / --manual)
   Opens Chrome at the MyChart login page, waits for you to log in
   yourself (handles MFA, passkeys, etc.), then takes over to download.

Usage
-----
  # Manual login (recommended — works with MFA/Sso):
  python fetch_mychart.py --portal https://mychart.yourhospital.org

  # Automated login (only works for username+password portals):
  python fetch_mychart.py --portal https://mychart.yourhospital.org \
      --username myuser --password mypass

  # After download, also run extractdata.py automatically:
  python fetch_mychart.py --portal https://mychart.yourhospital.org --auto-extract

Requirements
------------
  pip install selenium webdriver-manager
  Chrome must be installed on your system.

How it works
------------
  1. Opens Chrome (visible window so you can log in manually if needed).
  2. Navigates to the lab-results page.
  3. Clicks "Download" / "Export" to trigger XML download.
  4. Moves the downloaded file to the configured path and runs
     extractdata.py if --auto-extract is passed.

Notes on portal URLs
--------------------
  MyChart portals vary by health system.  Common patterns:
    https://mychart.HOSPITALNAME.org
    https://mychart.HOSPITALNAME.com/mychart
  Check your browser address bar after logging in manually once.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
import glob
import tempfile
import csv
import zipfile
from pathlib import Path
from datetime import datetime, timedelta

try:
    import config
except ImportError:
    config = None

# ---------------------------------------------------------------------------
# Try to import selenium; give a clear message if not installed
# ---------------------------------------------------------------------------
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, NoSuchElementException, SessionNotCreatedException, ElementClickInterceptedException
except ImportError:
    print(
        "\n[ERROR] selenium is not installed.\n"
        "Run:  pip install selenium webdriver-manager\n"
    )
    sys.exit(1)

try:
    from webdriver_manager.chrome import ChromeDriverManager
    USE_WDM = True
except ImportError:
    USE_WDM = False

# ---------------------------------------------------------------------------
# Known MyChart URL patterns for common lab-download pages
# These are tried in order; the script stops at the first one that loads.
# Adjust or extend for your specific health system.
# ---------------------------------------------------------------------------
LAB_URL_SUFFIXES = [
    "/MyChart/inside.asp?mode=labs",
    "/mychart/inside.asp?mode=labs",
    "/MyChart/Labs",
    "/mychart/Labs",
    "/MyChart/TestResults",
    "/mychart/TestResults",
]

# XPath / CSS selectors for the "Download" or "Export" button.
# MyChart UI varies by version; we try several.
DOWNLOAD_BUTTON_SELECTORS = [
    "//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'download')]",
    "//a[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'download')]",
    "//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'export')]",
    "//a[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'), 'export')]",
    "//*[@id='downloadLabsBtn']",
    "//*[@id='btnDownload']",
    "//*[contains(@class,'download')][@role='button']",
    "//button[contains(., 'Download summary for date range')]",
    "//a[contains(., 'Download summary for date range')]"
]

# ---------------------------------------------------------------------------

def build_driver(download_dir: str, log_path: str, profile_path: str = None) -> webdriver.Chrome:
    """Build a Chrome WebDriver that saves downloads to *download_dir*."""
    opts = Options()
    opts.add_experimental_option("prefs", {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
    })
    if profile_path:
        opts.add_argument(f"--user-data-dir={os.path.expanduser(profile_path)}")
    # Keep the window visible so the user can log in manually
    opts.add_argument("--start-maximized")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    # Add arguments to prevent Chrome from crashing in some environments
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")

    if USE_WDM:
        service = Service(ChromeDriverManager().install(), log_path=log_path, verbose=True)
        driver = webdriver.Chrome(service=service, options=opts)
    else:
        # Fall back to PATH chromedriver
        service = Service(log_path=log_path, verbose=True)
        driver = webdriver.Chrome(service=service, options=opts)

    # Mask navigator.webdriver to reduce bot-detection
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"}
    )
    return driver


def wait_for_login(driver, portal_url: str, timeout: int = 300):
    """
    Open the portal and wait until the user is logged in.
    Detection: URL no longer contains login/signin keywords.
    """
    login_keywords = ["login", "signin", "sign-in", "auth", "sso", "logon"]
    print(f"\n[INFO] Opening browser at {portal_url}")
    print("[INFO] Please log in.  The script will continue automatically once you're in.\n")
    driver.get(portal_url)

    deadline = time.time() + timeout
    while time.time() < deadline:
        cur = driver.current_url.lower()
        if not any(k in cur for k in login_keywords) and portal_url.split("//")[1].split("/")[0] in cur:
            print("[INFO] Login detected ✓")
            return True
        time.sleep(2)

    print("[WARN] Timed out waiting for login.  Proceeding anyway …")
    return False


def automated_login(driver, portal_url: str, username: str, password: str):
    """Attempt username+password login.  May fail on MFA portals."""
    login_url = portal_url.rstrip("/") + "/MyChart/Authentication/Login"
    print(f"[INFO] Navigating to {login_url}")
    driver.get(login_url)
    time.sleep(2)

    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='text'], input[name*='user'], input[id*='user']"))
        )
        user_field = driver.find_element(By.CSS_SELECTOR,
            "input[type='text'], input[name*='user'], input[id*='user']")
        pass_field = driver.find_element(By.CSS_SELECTOR,
            "input[type='password'], input[name*='pass'], input[id*='pass']")
        user_field.clear()
        user_field.send_keys(username)
        pass_field.clear()
        pass_field.send_keys(password)
        # Try to find a submit button
        submit = driver.find_element(By.CSS_SELECTOR,
            "button[type='submit'], input[type='submit'], button[id*='login'], button[id*='sign']")
        submit.click()
        print("[INFO] Login form submitted.")
        time.sleep(3)
    except Exception as e:
        print(f"[WARN] Automated login encountered an issue: {e}")
        print("[INFO] Falling back to manual login — please complete in the browser.")
        wait_for_login(driver, portal_url)


def navigate_to_labs(driver, portal_url: str) -> bool:
    """Try known lab-result URL suffixes until one loads."""
    base = portal_url.rstrip("/")
    for suffix in LAB_URL_SUFFIXES:
        url = base + suffix
        print(f"[INFO] Trying labs URL: {url}")
        driver.get(url)
        time.sleep(3)
        cur = driver.current_url.lower()
        # If we got redirected back to login, skip
        if "login" in cur or "signin" in cur or "auth" in cur:
            continue
        # Check page has some content resembling labs
        page_src = driver.page_source.lower()
        if any(kw in page_src for kw in ["lab", "result", "test", "value", "component"]):
            print(f"[INFO] Found labs page at {url} ✓")
            return True
    print("[WARN] Could not automatically find the labs page.")
    print("[INFO] Please navigate to your lab results manually in the browser,")
    print("       then press ENTER here to continue …")
    input()
    return True


def navigate_to_document_center(driver, portal_url: str, start_date: str, end_date: str) -> bool:
    """Navigate directly to the document center with specific date ranges."""
    base = portal_url.rstrip("/")
    if not base.lower().endswith("/mychart"):
        base += "/MyChart"
    
    url = f"{base}/app/record-download/document-preview?selectionType=dateRange&startDate={start_date}&endDate={end_date}"
    print(f"[INFO] Navigating directly to Document Center:")
    print(f"       {url}")
    driver.get(url)
    time.sleep(5)
    return True


def click_download(driver, download_dir: str, wait_sec: int = 240) -> str | None:
    """
    Find and click the download/export button.
    Returns the path of the downloaded file, or None on failure.
    """
    # Record files already in download_dir
    before = set(glob.glob(os.path.join(download_dir, "*.[xX][mM][lL]"))
                 + glob.glob(os.path.join(download_dir, "*.[zZ][iI][pP]")))

    clicked = False
    for xpath in DOWNLOAD_BUTTON_SELECTORS:
        try:
            btn = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, xpath)))
            try:
                btn.click()
            except ElementClickInterceptedException:
                # If an invisible overlay or shield blocks the click, force click via JS
                driver.execute_script("arguments[0].click();", btn)
            print(f"[INFO] Clicked download button ✓")
            clicked = True
            break
        except (TimeoutException, NoSuchElementException):
            continue

    if not clicked:
        print("[WARN] Could not find a download button automatically.")
        print("[INFO] Please click the Download / Export button in the browser,")
        print("       then press ENTER here once the download starts …")
        input()

    # Wait for a new file to appear
    print(f"[INFO] Waiting up to {wait_sec}s for download …")
    deadline = time.time() + wait_sec
    while time.time() < deadline:
        after = set(glob.glob(os.path.join(download_dir, "*.[xX][mM][lL]"))
                    + glob.glob(os.path.join(download_dir, "*.[zZ][iI][pP]")))
        new = after - before
        if new:
            fpath = sorted(new, key=os.path.getmtime)[-1]
            print(f"[INFO] Downloaded: {fpath} ✓")
            return fpath
        time.sleep(1)

    print("[WARN] No file appeared in download directory.")
    # Last-resort: look for newest .xml or .zip anywhere in Downloads
    candidates = sorted(
        glob.glob(os.path.expanduser("~/Downloads/*.[xX][mM][lL]")) +
        glob.glob(os.path.expanduser("~/Downloads/*.[zZ][iI][pP]")),
        key=os.path.getmtime,
        reverse=True,
    )
    if candidates:
        print(f"[INFO] Found in ~/Downloads: {candidates[0]}")
        return candidates[0]
    return None


def run_extract(xml_path: str, prepend_manual: bool = False):
    """Run extractdata.py on the downloaded XML."""
    script = Path(__file__).parent / "extractdata.py"
    cmd = [sys.executable, str(script), xml_path]
    if prepend_manual:
        cmd.append("--prepend-manual")
    print(f"\n[INFO] Running: {' '.join(cmd)}\n")
    result = subprocess.run(cmd)
    if result.returncode == 0:
        print("\n[INFO] Data extraction completed successfully ✓")
    else:
        print(f"\n[ERROR] extractdata.py exited with code {result.returncode}")


def get_latest_date_from_csv(csv_path: str) -> str | None:
    latest = None
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                d_str = row.get('Date', '').strip()
                if d_str:
                    try:
                        d = datetime.strptime(d_str, '%m/%d/%Y')
                        if latest is None or d > latest:
                            latest = d
                    except ValueError:
                        pass
    except Exception as e:
        print(f"[WARN] Could not read latest date from {csv_path}: {e}")
    
    if latest:
        next_day = latest + timedelta(days=1)
        return next_day.strftime('%Y-%m-%d')
    return None


# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Download MyChart lab results XML and (optionally) update stored data."
    )
    parser.add_argument("--portal", required=True,
                        help="Base URL of your MyChart portal, e.g. https://mychart.hospital.org")
    parser.add_argument("--username", default=None,
                        help="MyChart username (omit to use manual login)")
    parser.add_argument("--password", default=None,
                        help="MyChart password (omit to use manual login)")
    parser.add_argument("--manual", action="store_true",
                        help="Force manual login even if --username/--password provided")
    parser.add_argument("--auto-extract", action="store_true",
                        help="Automatically run extractdata.py after download")
    parser.add_argument("--prepend-manual", action="store_true",
                        help="Pass --prepend-manual flag to extractdata.py")
    parser.add_argument("--document-center", action="store_true",
                        help="Force the Document Center workflow for downloading.")
    parser.add_argument("--use-profile", default=None,
                        help="Path to Chrome user data directory (e.g. ~/.config/google-chrome) to use stored passwords.")
    parser.add_argument("--start-date", default=None,
                        help="Start date for document center download (YYYY-MM-DD). If omitted, automatically calculated from stored_data.csv.")
    parser.add_argument("--end-date", default=datetime.today().strftime('%Y-%m-%d'),
                        help="End date for document center download (YYYY-MM-DD). Default is today.")
    parser.add_argument("--output-dir", default=None,
                        help="Directory to save downloaded XML (default: script directory)")
    parser.add_argument("--login-timeout", type=int, default=300,
                        help="Seconds to wait for manual login (default: 300)")
    args = parser.parse_args()

    # Where to save the XML
    output_dir = args.output_dir or str(Path(__file__).parent)
    download_dir = tempfile.mkdtemp(prefix="mychart_dl_")
    
    # Create a temporary file for ChromeDriver logs
    chromedriver_log_file = tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8')
    chromedriver_log_path = chromedriver_log_file.name
    chromedriver_log_file.close() # Close to allow other processes (ChromeDriver) to write to it

    driver = None
    xml_path = None

    try:
        print(f"[INFO] Temporary download directory: {download_dir}")
        print(f"[INFO] ChromeDriver log file: {chromedriver_log_path}")
        driver = build_driver(download_dir, chromedriver_log_path, args.use_profile)

        # ── Login ──────────────────────────────────────────────────────────
        if args.username and args.password and not args.manual:
            automated_login(driver, args.portal, args.username, args.password)
        else:
            wait_for_login(driver, args.portal, timeout=args.login_timeout)

        # ── Navigate to labs ───────────────────────────────────────────────
        use_doc_center = args.document_center or args.start_date
        if use_doc_center:
            final_start_date = args.start_date
            if not final_start_date:
                # Calculate from CSV
                csv_path = config.data_file if config else "data/stored_data.csv"
                full_csv_path = os.path.join(str(Path(__file__).parent), csv_path)
                final_start_date = get_latest_date_from_csv(full_csv_path)
                if not final_start_date:
                    print("[WARN] Could not calculate start date from CSV. Defaulting to 1 year ago.")
                    final_start_date = (datetime.today() - timedelta(days=365)).strftime('%Y-%m-%d')
                print(f"[INFO] Auto-calculated start date: {final_start_date}")

            print("\n[INFO] Document Center workflow selected.")
            print("[INFO] Please ensure you have switched to the correct patient profile in the browser.")
            print("       Press ENTER here once you are ready...")
            input()
            navigate_to_document_center(driver, args.portal, final_start_date, args.end_date)
        else:
            navigate_to_labs(driver, args.portal)

        # ── Download ───────────────────────────────────────────────────────
        xml_path = click_download(driver, download_dir, wait_sec=240)
        
        if not xml_path:
            raise Exception("No file was downloaded.")

        if xml_path.lower().endswith(".zip"):
            print(f"[INFO] Downloaded a ZIP file: {xml_path}")
            print("[INFO] Extracting ZIP file...")
            extract_dir = os.path.join(download_dir, "extracted_zip")
            os.makedirs(extract_dir, exist_ok=True)
            with zipfile.ZipFile(xml_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            # Find the XML file inside the extracted folder (skip METADATA.XML)
            extracted_xmls = []
            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file.lower().endswith('.xml') and not file.upper().startswith('METADATA'):
                        extracted_xmls.append(os.path.join(root, file))
            
            if not extracted_xmls:
                raise Exception("Could not find any data XML files inside the downloaded ZIP.")
            
            # Sort to ensure we pick DOC0001.XML if there are multiple
            extracted_xmls.sort()
            xml_path = extracted_xmls[0]
            print(f"[INFO] Found XML inside ZIP: {xml_path}")

        # Move to output directory with a timestamped name
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_name = f"mychart_labs_{timestamp}.xml"
        dest_path = os.path.join(output_dir, dest_name)
        shutil.move(xml_path, dest_path)
        print(f"[INFO] XML saved to: {dest_path}")
        
        # We can update xml_path to dest_path so that auto-extract works
        xml_path = dest_path

    except SessionNotCreatedException as e:
        print(f"\n[ERROR] SessionNotCreatedException: {e}")
        print(f"[ERROR] Failed to start Chrome browser. Check ChromeDriver log for details:")
        if os.path.exists(chromedriver_log_path):
            with open(chromedriver_log_path, 'r', encoding='utf-8') as f:
                print(f.read())
        print(f"[INFO] ChromeDriver log file retained for inspection: {chromedriver_log_path}")
        sys.exit(1) # Exit immediately after printing log
    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}")
        print(f"[INFO] ChromeDriver log file retained for inspection: {chromedriver_log_path}")
        sys.exit(1) # Exit immediately
    finally:
        if driver:
            driver.quit()
            print("[INFO] Browser closed.")
        # Always clean up download_dir
        shutil.rmtree(download_dir, ignore_errors=True)
        print(f"[INFO] Cleaned up temporary download directory: {download_dir}")

    if not xml_path:
        print("[ERROR] No XML file was processed.  Exiting.")
        if os.path.exists(chromedriver_log_path):
            os.remove(chromedriver_log_path)
            print(f"[INFO] Cleaned up ChromeDriver log file: {chromedriver_log_path}")
        sys.exit(1)

    if os.path.exists(chromedriver_log_path):
        os.remove(chromedriver_log_path)
        print(f"[INFO] Cleaned up ChromeDriver log file: {chromedriver_log_path}")

    # ── Optionally run extraction ──────────────────────────────────────────
    if args.auto_extract:
        run_extract(xml_path, prepend_manual=args.prepend_manual)
    else:
        print(f"\n[INFO] To update your data, run:")
        print(f"  python extractdata.py \"{xml_path}\"\n")


if __name__ == "__main__":
    main()