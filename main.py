import requests
from bs4 import BeautifulSoup
import pandas as pd
import datetime as dt

BASE_URL = "https://medicinraadet.dk"
LISTING_URL = f"{BASE_URL}/anbefalinger-og-vejledninger"


def extract_decisions():

    #Extracts all relevant decision URLs and basic metadata from ALL listing pages.
    #Returns a list of dicts: [{url, status, ...}, ...]
    session = requests.Session()
    decisions = []
    page = 1

    while True:
        params = {
            "page": page,
            "order": "updated desc",
            "recommendation": ["1", "2", "8", "10"],
        }

        try:
            resp = session.get(LISTING_URL, params=params, timeout=15)
            resp.raise_for_status()
        except Exception as e:
            print(f"Failed to fetch listing page {page}: {e}")
            break

        soup = BeautifulSoup(resp.text, "html.parser")

        cards = soup.select("div.database-item.theme-medication")
        print(f"Found {len(cards)} cards on page {page}")

        if not cards:
            break

        for card in cards:
            status_el = card.select_one("div.database-item-status")
            raw_status = status_el.get_text(strip=True) if status_el else ""

            if not is_positive_status(raw_status):
                continue

            link = card.select_one("a.ui.button.primary.hide-for-mobile")
            if not link or not link.get("href"):
                continue

            url = BASE_URL + link["href"]

            decisions.append({
                "url": url,
                "status": raw_status,
            })

        page += 1

    return decisions
        
def is_positive_status(raw_status: str) -> bool:
    s = raw_status.strip().lower()
    # Danish
    if s.startswith("anbefalet"):
        return True
    if s.startswith("delvist anbefalet"):
        return True
    if s.startswith("direkte placering"):
        return True
    if s.startswith("placeret direkte i behandlingsvejledning"):
        return True
    # English (if the HTML ever uses English)
    if s.startswith("recommended"):
        return True
    if s.startswith("partially recommended"):
        return True
    if s.startswith("direct placement"):
        return True
    if s.startswith("placed directly in treatment guidelines"):
        return True
    return False

def parse_title_for_drug(title: str) -> tuple[str, str]:
    title = " ".join(title.split())  

    if "(" in title and ")" in title and title.index("(") > 0:
        before = title.split("(", 1)[0].strip()
        inside = title.split("(", 1)[1].split(")", 1)[0].strip()
        return before, inside

    lower = title.lower()
    for marker in [" in combination", " i kombination"]:
        pos = lower.find(marker)
        if pos > 0:
            return title[:pos].strip(), ""


    return title.strip(), ""  
       
def get_detail_value(soup, title_text):

    #Helper function to extract the value corresponding to a title in the details page.
    for row in soup.select("div.product-detail"):
        title_el = row.select_one("div.product-detail-title")
        if not title_el:
            continue
        if title_el.get_text(strip=True) == title_text:
            info_el = row.select_one("div.product-detail-info")
            if info_el:
                return info_el.get_text(" ", strip=True)
    return ""

def parse_decision_page(url, status):

    #Given a decision details page URL, extract the required fields. Returns a dict with the extracted data.
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"Failed to fetch details page {url}: {e}")
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    title_el = soup.select_one("h1.ui.header")
    title = title_el.get_text(" ", strip=True) if title_el else ""
    
    active_ingredient = ""
    trade_name = ""
    if title:
        active_ingredient, trade_name = parse_title_for_drug(title)


    atc_code = get_detail_value(soup, "ATC-kode")
    decision_date = get_detail_value(soup, "Sidst opdateret")
    indication = ""
    if status in ["Direkte placering", "Placeret direkte i behandlingsvejledning"]:
        indication = get_detail_value(soup, "Anvendelse")
    # For recommended/partially recommended
    elif status in ["Anbefalet", "Delvist anbefalet"]:
        # Try to find text in parentheses after the active ingredient
        paragraphs = soup.select("main p")
        for p in paragraphs:
            text = p.get_text(" ", strip=True)
            if "anbefaler" in text.lower() and "anbefaler ikke" not in text.lower():
                indication = text
                break
    if not indication:
        indication = get_detail_value(soup, "Anvendelse")
    if not indication:
        indication = ""

    return {
        "active_ingredient": active_ingredient,
        "trade_name": trade_name,
        "atc_code": atc_code,
        "decision_date": decision_date,
        "indication": indication,
        "status": status,
        "url": url,
    }

def transform_decisions(raw_decisions):
    transformed = []
    for dec in raw_decisions:
        if not dec or not dec["indication"]:
            continue
        if not is_positive_status(dec["status"]):
            continue

        transformed.append({
            "active_ingredient": dec["active_ingredient"].strip(),
            "trade_name": dec["trade_name"].strip(),
            "atc_code": dec["atc_code"].strip(),
            "decision_date": dec["decision_date"].strip(),
            "indication": dec["indication"].strip(),
            "status": dec["status"].strip(),
            "url": dec["url"].strip(),
        })
    return transformed
# We load and save the data as both CSV and Excel.
def load_to_dataframe_and_csv(decisions, base_name="danish_medicines_council_approved_decisions"):
    df = pd.DataFrame(decisions)

    # Timestamped base to avoid conflicts
    timestamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name_ts = f"{base_name}_{timestamp}"

    csv_name  = base_name_ts + ".csv"
    xlsx_name = base_name_ts + ".xlsx"

    df.to_csv(csv_name, index=False, encoding="utf-8-sig")
    print(f"Saved {len(df)} records to {csv_name}")

    with pd.ExcelWriter(xlsx_name, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="Decisions")
        workbook  = writer.book
        worksheet = writer.sheets["Decisions"]
        worksheet.set_column("A:A", 20)
        worksheet.set_column("B:B", 33)
        worksheet.set_column("C:C", 12)
        worksheet.set_column("D:D", 18)
        wrap = workbook.add_format({"text_wrap": True, "valign": "top"})
        worksheet.set_column("E:E", 80, wrap)
        worksheet.set_column("F:F", 25)
        worksheet.set_column("G:G", 167, wrap)

    print(f"Saved {len(df)} records to {xlsx_name}")
    return df

def main():
    print("Extracting decision URLs...")
    decision_refs = extract_decisions()
    print(f"Found {len(decision_refs)} candidate decisions.")

    print("Parsing decision detail pages...")
    raw_decisions = []
    for i, ref in enumerate(decision_refs, 1):
        print(f"  [{i}/{len(decision_refs)}] {ref['url']}")
        data = parse_decision_page(ref["url"], ref["status"])
        if data:
            raw_decisions.append(data)

    print("Transforming and filtering decisions...")
    final_decisions = transform_decisions(raw_decisions)

    print("Loading to DataFrame and CSV...")
    df = load_to_dataframe_and_csv(final_decisions)

if __name__ == "__main__":
    main()