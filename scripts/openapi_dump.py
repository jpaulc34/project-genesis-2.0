"""Dump the FastAPI app OpenAPI schema to docs/openapi.json.
Run from project root: python -m scripts.openapi_dump  or  make openapi-json
"""
import json
import sys
from pathlib import Path

# Allow running as python -m scripts.openapi_dump
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"


def main() -> None:
    schema = app.openapi()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
