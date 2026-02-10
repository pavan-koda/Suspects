import tkinter as tk
from tkinter import filedialog
import threading
import json
import os
import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ---------------- CONFIG ---------------- #
CONFIG_FILE = "bot_ui_config.json"
DEFAULT_CSV = "all_companies_contacts.csv"
DEFAULT_FORM_URL = ""
# ---------------------------------------- #

# Load config
if os.path.exists(CONFIG_FILE):
    with open(CONFIG_FILE, "r") as f:
        config = json.load(f)
else:
    config = {"last_csv": DEFAULT_CSV, "last_company": "", "last_url": DEFAULT_FORM_URL}

# Global driver reference so we reuse the same browser window
_driver = None


# --------- SELENIUM DRIVER ---------
def get_driver():
    """Launch a new Chrome browser or reuse existing one."""
    global _driver
    if _driver is not None:
        try:
            _driver.title  # Check if still alive
            return _driver
        except:
            _driver = None

    options = Options()
    options.add_argument("--start-maximized")
    try:
        driver = webdriver.Chrome(options=options)
        _driver = driver
        return driver
    except Exception as e:
        raise Exception(f"Could not launch Chrome: {e}")


def fill_textbox(driver, wait, label_text, value):
    """Fill a Microsoft Forms text field by its question label."""
    if not value or pd.isna(value):
        return
    # Microsoft Forms: question text is in a span inside the question container,
    # and the input/textarea is a sibling or descendant
    xpath = (
        f"//div[contains(@class,'office-form-question')]"
        f"[.//span[contains(normalize-space(),'{label_text}')]]"
        f"//input | "
        f"//div[contains(@class,'office-form-question')]"
        f"[.//span[contains(normalize-space(),'{label_text}')]]"
        f"//textarea"
    )
    try:
        field = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
    except:
        # Fallback: try aria-label match
        xpath2 = (
            f"//input[contains(@aria-label,'{label_text}')] | "
            f"//textarea[contains(@aria-label,'{label_text}')]"
        )
        try:
            field = wait.until(EC.presence_of_element_located((By.XPATH, xpath2)))
        except:
            # Last fallback: try placeholder match
            xpath3 = (
                f"//input[contains(@placeholder,'{label_text}')] | "
                f"//textarea[contains(@placeholder,'{label_text}')]"
            )
            field = wait.until(EC.presence_of_element_located((By.XPATH, xpath3)))

    field.click()
    field.clear()
    field.send_keys(str(value))


def select_radio(_driver, wait, option_text):
    """Click a radio/choice option in Microsoft Forms."""
    xpath = (
        f"//div[contains(@class,'office-form-question')]"
        f"//span[contains(normalize-space(),'{option_text}')]"
    )
    try:
        radio = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
    except:
        # Fallback: try input with label
        xpath2 = f"//*[contains(@aria-label,'{option_text}')]"
        radio = wait.until(EC.element_to_be_clickable((By.XPATH, xpath2)))
    radio.click()


def fill_form(form_url, csv_path, company_name):
    """Open form URL and fill fields for a specific company."""
    if not os.path.exists(csv_path):
        raise Exception(f"CSV file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    row = df[df["Prospect Company Name"] == company_name]
    if row.empty:
        raise Exception(f"Company '{company_name}' not found in CSV.")

    row = row.iloc[0]

    driver = get_driver()
    driver.get(form_url)
    time.sleep(3)  # Wait for Microsoft Forms to fully load

    wait = WebDriverWait(driver, 15)

    # ----------- Fill form fields -----------
    fill_textbox(driver, wait, "Name", "Pavan Kumar Koda")
    fill_textbox(driver, wait, "Your Reporting Manager", "Aradhana Pandey")
    select_radio(driver, wait, "Software Dev")

    fill_textbox(driver, wait, "Prospect Company Name", row.get("Prospect Company Name", ""))
    fill_textbox(driver, wait, "Prospect Company Location", row.get("Prospect Company Location", ""))
    fill_textbox(driver, wait, "Contact Person & Designation", row.get("Contact Person & Designation", ""))
    fill_textbox(driver, wait, "Contact Number", row.get("Contact Number", ""))
    fill_textbox(driver, wait, "Prospect Website", row.get("Prospect Website", ""))


# ---------------- UI ---------------- #
root = tk.Tk()
root.title("Form Bot Floating UI")
root.geometry("420x400")
root.attributes("-topmost", True)
root.resizable(False, False)


def save_config():
    config["last_csv"] = csv_entry.get()
    config["last_company"] = company_entry.get()
    config["last_url"] = url_entry.get()
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f)


def browse_file():
    path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
    if path:
        csv_entry.delete(0, tk.END)
        csv_entry.insert(0, path)


def on_fill_click():
    company = company_entry.get().strip()
    csv_path = csv_entry.get().strip()
    form_url = url_entry.get().strip()

    if not form_url:
        status_label.config(text="Please enter the form URL")
        return
    if not company:
        status_label.config(text="Please enter a company name")
        return
    if not os.path.exists(csv_path):
        status_label.config(text="CSV file not found")
        return

    save_config()
    status_label.config(text=f"Filling form for {company}...")

    def worker():
        try:
            fill_form(form_url, csv_path, company)
            print(f"Done filling form for {company}")
            status_label.config(text=f"Done filling form for {company}")
        except Exception as e:
            print(f"Error: {e}")
            status_label.config(text=f"Error: {e}")

    threading.Thread(target=worker, daemon=True).start()


# --------- Widgets ---------
tk.Label(root, text="Form URL:").pack(pady=(10, 0))
url_entry = tk.Entry(root, width=55)
url_entry.pack()
url_entry.insert(0, config.get("last_url", DEFAULT_FORM_URL))

tk.Label(root, text="Company Name:").pack(pady=(8, 0))
company_entry = tk.Entry(root, width=55)
company_entry.pack()
company_entry.insert(0, config.get("last_company", ""))

tk.Label(root, text="CSV File Path:").pack(pady=(8, 0))
csv_entry = tk.Entry(root, width=55)
csv_entry.pack()
csv_entry.insert(0, config.get("last_csv", DEFAULT_CSV))

tk.Button(root, text="Browse CSV", command=browse_file).pack(pady=(5, 0))
tk.Button(
    root,
    text="Fill Form",
    command=on_fill_click,
    bg="green",
    fg="white",
    height=2,
    font=("Arial", 14, "bold"),
).pack(pady=(15, 0))

status_label = tk.Label(root, text="", wraplength=400)
status_label.pack(pady=(10, 0))

root.mainloop()
