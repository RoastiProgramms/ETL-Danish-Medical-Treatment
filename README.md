Extract

The script paginates over all result pages by incrementing the page query parameter until no more decision cards are found.
For each page, it parses the HTML using BeautifulSoup and selects all medicine cards (div.database-item.theme-medication).
For each card:
Reads the displayed status (div.database-item-status).
Keeps only cards whose status matches one of the positive / approved statuses (using is_positive_status).
Extracts the URL of the decision details page from the “See details” link.
The result of this step is a list of decision references, each containing:
url – the details page URL
status – the raw status label from the card

Transform

For each details page, the script:
Fetches the page with requests and parses it with BeautifulSoup.
Active ingredient & trade name
Reads the main page title (h1.ui.header)
Uses parse_title_for_drug to:
Take everything before the first ( as the active ingredient (generic name).
Take the text inside the first (...) as the trade name (brand name), if present.
ATC code
Extracted from the master‑data section as the value whose label is "ATC-kode".
Decision date
Extracted from the master‑data section as the value whose label is "Sidst opdateret" (last updated).
