# Fetch Jobs

## Description

fetch-jobs` is a job offer aggregator designed to automate job searches across various websites (Leboncoin, Pôle emploi, OptionCarriere, Indeed, Adecco, Talent, Meteojob, etc.)[cite: 1]. It uses a hybrid combination of **requests**, **cloudscraper**, and **Selenium** to bypass anti-bot protections, with persistence of strategies by domain (`strategies.json`)[cite: 2]. The results are centralized in several formats (TXT, JSON, CSV, all-in-one CSV) so they can be used locally or directly on GitHub[cite: 3].

---

## Main Features
* Multi-site, multi-city search around a central point (default is Carnoules, Var).
* **Adaptive anti-bot management**:
    * `requests` with user-agent rotation 
    * `cloudscraper` to bypass Cloudflare 
    * `selenium` (with automatic WebDriver management) for dynamic pages
* Specialized parsers for each site (Leboncoin, Pôle emploi, OptionCarriere, Indeed).
* Persistent retrieval strategies per domain (`strategies.json`).
* Automatic link validation to avoid dead offers.
* **Results exported in several formats**:
    * `jobs_combined.txt`
    * `jobs_combined.json`
    * `strategies.json`
    * `jobs_all_combined.csv` (merged with strategies)

---

## Installation

### 1. Clone the project

git clone [https://github.com/](https://github.com/)<your-user>/fetch-jobs.git
cd fetch-jobs

### 2. Create a virtual environment


python3 -m venv venv
source venv/bin/activate

### 3. Install dependencies

pip install -r requirements.txt


### 4. Chrome/Chromium required for Selenium
You need to install Google Chrome or Chromium on your system. 

webdriver-manager automatically handles downloading the correct chromedriver.

## Usage

### Launch the search with:

python3 fetch-jobs.py


## Generated results

### After running the script, you will get:

jobs_combined.txt → a readable list of offers 


jobs_combined.json → structured data 


jobs_combined.csv → usable table (Excel, LibreOffice, etc.) 


jobs_all_combined.csv → usable table (Excel, LibreOffice, etc) enriched with all applied strategies 

## Customization

Modify the list of cities in :
SEARCH_CITIES (the default is Carnoules and surrounding areas).

Adjust the radius or manual URL for Leboncoin.

Add or remove sites in :
build_search_urls().

Adjust the  KEYWORDS_RE filter to target contract types other than part-time.

Limitations
Some websites regularly update their anti-bot systems, which can make retrieval unstable.

Leboncoin may block access after several rapid requests; while the script handles this by trying Selenium or changing the user-agent, the block may persist.

!! The search is centered on Carnoules by default, so it needs to be adapted for other areas !! 

## License

This is a personal project. It's free to use for automating job searches.

ENJOY!

Pi4Ducks