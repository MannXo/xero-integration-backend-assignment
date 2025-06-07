from datetime import datetime
import os
import json
from pathlib import Path
from app.models.schemas import FileStatus

UPLOAD_DIR = "uploads"
EXTRACTED_DIR = Path("extracted")


def load_extracted_data(filename: str) -> dict:
    filename = filename.split(".")[0] + ".json"
    extracted_path = EXTRACTED_DIR / f"{filename}"
    if not extracted_path.exists():
        raise FileNotFoundError(f"No extracted data for: {filename}")
    with open(extracted_path, "r", encoding="utf-8") as f:
        return json.load(f)
