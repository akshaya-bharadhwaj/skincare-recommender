"""Gather only what the live app needs: code, style, and the three built data files.

    python scripts/09_make_app_folder.py ../skincare-app

The data files hold Amazon review text, so the folder belongs in a private repository.
"""
import shutil
import sys
from pathlib import Path

DATA = ["products_index.parquet", "reviews_index.parquet", "vectors.npz"]

target = Path(sys.argv[1])
for name in ["app.py", ".streamlit/config.toml", *(f"data/processed/{d}" for d in DATA)]:
    (target / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(name, target / name)
for folder in ["src/recommender", "static"]:
    shutil.copytree(folder, target / folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copy("requirements-app.txt", target / "requirements.txt")
(target / ".gitignore").write_text(".streamlit/secrets.toml\n__pycache__/\n")
print(f"{sum(f.stat().st_size for f in target.rglob('*') if f.is_file() and '.git/' not in str(f)) / 1e6:.0f} MB in {target}")
