# test_scraper.py
from scraper import scrape_remote_jobs

jobs = scrape_remote_jobs("python")
print("Jobs found:", len(jobs))
for j in jobs[:5]:
    print("-----")
    print(j["title"])
    print(j["company"])
    print(j["description"][:150], "...")
