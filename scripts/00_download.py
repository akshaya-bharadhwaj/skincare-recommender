"""Download the three raw files (about 3.7 GB) into data/raw. Skips files already there."""
import urllib.request
from pathlib import Path

AMAZON = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw"
FILES = {
    "meta.jsonl.gz": f"{AMAZON}/meta_categories/meta_Beauty_and_Personal_Care.jsonl.gz",
    "reviews.jsonl.gz": f"{AMAZON}/review_categories/Beauty_and_Personal_Care.jsonl.gz",
    "open_beauty_facts.csv.gz": "https://static.openbeautyfacts.org/data/en.openbeautyfacts.org.products.csv.gz",
}

raw = Path("data/raw")
raw.mkdir(parents=True, exist_ok=True)
for name, url in FILES.items():
    if (raw / name).exists():
        print(f"{name}: already downloaded")
        continue
    print(f"{name}: downloading")
    part = raw / f"{name}.part"
    urllib.request.urlretrieve(url, part)
    part.rename(raw / name)
