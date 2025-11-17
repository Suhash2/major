# scraper.py
import requests
from bs4 import BeautifulSoup

def scrape_remote_jobs(keyword="python", max_jobs=20, fallback=True):
    """
    Fetch remote jobs from Remotive API by search keyword.
    Returns a list of job dicts: {title, company, description}.
    If the API fails and fallback=True, returns a small static list (useful for testing).
    """
    url = "https://remotive.com/api/remote-jobs"
    params = {"search": keyword}
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        if resp.status_code != 200:
            # API didn't return OK
            print(f"Remotive returned status {resp.status_code}")
            raise Exception("Bad response")
        data = resp.json()
        jobs = []
        for job in data.get("jobs", [])[:max_jobs]:
            title = job.get("title", "No title")
            company = job.get("company_name", "No company")
            raw_desc = job.get("description", "") or ""
            # Strip HTML tags from description
            desc = BeautifulSoup(raw_desc, "html.parser").get_text(separator=" ", strip=True)
            jobs.append({
                "title": title,
                "company": company,
                "description": desc
            })

        return jobs

    except Exception as e:
        print("Error fetching Remotive jobs:", e)
        if fallback:
            # Lightweight static fallback so your app can still show jobs for testing
            return [
                {"title": "Python Backend Intern", "company": "ExampleCorp", "description": "Work on APIs, Flask/Django, SQL."},
                {"title": "Frontend Engineer", "company": "WebStudio", "description": "React, HTML, CSS, VS Code."},
                {"title": "Data Analyst (Intern)", "company": "DataWiz", "description": "Pandas, SQL, data cleaning."},
            ]
        return []
