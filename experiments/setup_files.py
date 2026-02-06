# setup_files.py

from zipfile import ZipFile
from pathlib import Path
import argparse

def ensure_unpacked(skip_existing: bool = True):
    DATA_DIR = Path("data")

    FOLDERS = [
        "instances/star/all/raw",
        "instances/path/all/raw",
        "instances/osm/river-based/raw",
        "osm-models/river-based"
    ]

    for path in FOLDERS:
        zip_name = path.replace("/", "_") + ".zip"
        zip_path = DATA_DIR / zip_name

        if not zip_path.exists():
            print(f"No archive found for {path}, skipping extraction.")
            continue

        print(f"Found {zip_path}. Extracting...")

        with ZipFile(zip_path, "r") as zip_ref:
            for member in zip_ref.namelist():
                target_path = Path(member)

                # directory entry
                if member.endswith("/"):
                    target_path.mkdir(parents=True, exist_ok=True)
                    continue

                if skip_existing and target_path.exists():
                    print(f"Skipping existing file: {target_path}")
                    continue

                target_path.parent.mkdir(parents=True, exist_ok=True)
                zip_ref.extract(member, ".")

        print(f"Finished extracting {zip_name}")

def main():
    parser = argparse.ArgumentParser(description="Unpack dataset archives")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing files instead of skipping them"
    )
    args = parser.parse_args()

    ensure_unpacked(skip_existing=not args.overwrite)

if __name__ == "__main__":
    main()
