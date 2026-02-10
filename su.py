import requests
import csv
import time
import os

API_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
URL = "https://api.data.gov.in/resource/4dbe5667-7b6b-41d7-82af-211562424d9a"

LIMIT = 5000
SLEEP_SECONDS = 1

STATES = [
    "andhra pradesh",
    "arunachal pradesh",
    "assam",
    "bihar",
    "chhattisgarh",
    "goa",
    "gujarat",
    "haryana",
    "himachal pradesh",
    "jharkhand",
    "karnataka",
    "kerala",
    "madhya pradesh",
    "maharashtra",
    "manipur",
    "meghalaya",
    "mizoram",
    "nagaland",
    "odisha",
    "punjab",
    "rajasthan",
    "sikkim",
    "tamil nadu",
    "telangana",
    "tripura",
    "uttar pradesh",
    "uttarakhand",
    "west bengal",
    "andaman and nicobar islands",
    "chandigarh",
    "dadra and nagar haveli and daman and diu",
    "delhi",
    "jammu and kashmir",
    "ladakh",
    "lakshadweep",
    "puducherry",
]

OUTPUT_DIR = "state_csvs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

for state in STATES:
    safe_name = state.replace(" ", "_")
    csv_file = os.path.join(OUTPUT_DIR, f"{safe_name}_companies.csv")

    print(f"\n{'='*60}")
    print(f"Starting: {state.upper()}")
    print(f"Output  : {csv_file}")
    print(f"{'='*60}")

    offset = 0
    first_write = not os.path.exists(csv_file)
    total_records = 0

    while True:
        print(f"  [{state}] Fetching offset {offset} ...")

        params = {
            "api-key": API_KEY,
            "format": "json",
            "limit": LIMIT,
            "offset": offset,
            "filters[CompanyStateCode]": state,
        }

        try:
            r = requests.get(URL, params=params, timeout=1200)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            print(f"  ERROR for {state} at offset {offset}: {e}")
            print("  Retrying in 5 seconds ...")
            time.sleep(10)
            continue

        records = data.get("records", [])
        if not records:
            print(f"  No more records for {state}. Total fetched: {total_records}")
            break

        with open(csv_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=records[0].keys())
            if first_write:
                writer.writeheader()
                first_write = False
            writer.writerows(records)

        total_records += len(records)
        offset += LIMIT
        time.sleep(SLEEP_SECONDS)

    print(f"  Done: {state} -> {total_records} records saved to {csv_file}")

print("\n\nAll states completed!")
