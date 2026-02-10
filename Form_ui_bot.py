import time
import os
import pandas as pd
import http.server
import socketserver
import urllib.parse
import traceback
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ---------------- CONFIG ---------------- #
FORM_URL = "https://forms.office.com/pages/responsepage.aspx?id=rPEcekspcU22-gBiTj1eEOc2mp0gWPxEmwEHaOGRBUJUNE9YSVlKWFRJVzNPNkI1UlVOT0dSQ1JNNS4u&route=shorturl"

YOUR_NAME = "Pavan Kumar Koda"
REPORTING_MANAGER = "Aradhana Pandey"
VERTICAL = "Software Dev"

DEBUG_PORT = 9222  # Port for attaching to existing Chrome
SERVER_PORT = 8000
CSV_FILE = "all_companies_contacts.csv"
# ---------------------------------------- #

# ---------------- AUTOMATION ---------------- #
def get_driver(use_existing):
    """Get Chrome driver - attach to existing browser or launch new one."""
    options = Options()
    options.add_argument("--start-maximized")

    if use_existing:
        # Attach to already running Chrome with remote debugging
        options.add_experimental_option("debuggerAddress", f"127.0.0.1:{DEBUG_PORT}")
        try:
            driver = webdriver.Chrome(options=options)
            return driver
        except Exception as e:
            raise Exception(
                f"Could not attach to Chrome. Make sure Chrome is running with:\n\n"
                f'chrome.exe --remote-debugging-port={DEBUG_PORT}\n\n'
                f"Close all Chrome windows first, then run that command.\n"
                f"Error: {e}"
            )
    else:
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )
        return driver


def start_automation(csv_path, company_filter, use_existing=True):
    df = pd.read_csv(csv_path)

    driver = get_driver(use_existing)
    wait = WebDriverWait(driver, 20)

    if use_existing:
        # Check if form is already open in any tab
        form_found = False
        for handle in driver.window_handles:
            driver.switch_to.window(handle)
            if "forms.office.com" in driver.current_url:
                form_found = True
                break
        if not form_found:
            # Open form in new tab
            driver.execute_script(f"window.open('{FORM_URL}', '_blank');")
            driver.switch_to.window(driver.window_handles[-1])
            time.sleep(3)
    else:
        driver.execute_script(f"window.open('{FORM_URL}', '_blank');")
        driver.switch_to.window(driver.window_handles[-1])
        time.sleep(3)

    # Function to fill any text field or textarea
    def fill_textbox(label_text, value):
        if not value or pd.isna(value):
            return
        field = wait.until(
            EC.presence_of_element_located((
                By.XPATH,
                f"""
                //div[@role='listitem'][.//span[contains(normalize-space(), '{label_text}')]]
                //input |
                //div[@role='listitem'][.//span[contains(normalize-space(), '{label_text}')]]
                //textarea
                """
            ))
        )
        field.send_keys(str(value))

    # Function to select a radio button by visible text
    def select_radio(option_text):
        radio = wait.until(
            EC.element_to_be_clickable((
                By.XPATH,
                f"//div[@role='radio']//span[text()='{option_text}']"
            ))
        )
        radio.click()

    # Loop through CSV rows
    for _, row in df.iterrows():
        if company_filter and row["Prospect Company Name"] != company_filter:
            continue

        # Open a new tab for each submission
        driver.execute_script(f"window.open('{FORM_URL}', '_blank');")
        driver.switch_to.window(driver.window_handles[-1])
        time.sleep(3)

        fill_textbox("Name", YOUR_NAME)
        fill_textbox("Your Reporting Manager", REPORTING_MANAGER)
        select_radio(VERTICAL)

        fill_textbox("Prospect Company Name", row["Prospect Company Name"])
        fill_textbox("Prospect Company Location", row["Prospect Company Location"])
        fill_textbox("Contact Person & Designation", row["Contact Person & Designation"])
        fill_textbox("Contact Number", row["Contact Number"])
        fill_textbox("Prospect Website", row["Prospect Website"])

        # If a specific company was filtered, we only want to fill that one and stop
        if company_filter:
            print(f"Done: Form filled for {company_filter}.")
            return

        # ===============================
        # NOTE: Submission is disabled
        # submit_btn = wait.until(
        #     EC.element_to_be_clickable((By.XPATH, "//span[text()='Submit']"))
        # )
        # submit_btn.click()
        # ===============================

        # Pause to allow manual review
        time.sleep(1)

    print("Done: Form filled (submission disabled).")

# ---------------- SERVER ---------------- #
class BotRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)
        if parsed_path.path == "/fill":
            query = urllib.parse.parse_qs(parsed_path.query)
            company = query.get("company", [None])[0]

            if company:
                try:
                    print(f"Received request to fill form for: {company}")
                    start_automation(CSV_FILE, company, use_existing=True)
                    self.send_response(200)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(b"Form filled successfully")
                except Exception as e:
                    print("!!! ERROR processing request !!!")
                    traceback.print_exc()
                    self.send_response(500)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(f"Error: {str(e)}".encode())
            else:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Missing company parameter")
        else:
            self.send_response(404)
            self.end_headers()

if __name__ == "__main__":
    if not os.path.exists(CSV_FILE):
        print(f"Warning: {CSV_FILE} not found. Make sure to run crawler.py first.")

    print(f"Bot Server running on port {SERVER_PORT}...")
    print(f"Make sure Chrome is running with: chrome.exe --remote-debugging-port={DEBUG_PORT}")

    with socketserver.TCPServer(("", SERVER_PORT), BotRequestHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping server.")
