# setup_structure.py

import os
from zipfile import ZipFile
from pathlib import Path

# Structure definition
structure = {
    "osm": ["default", "river-based"],
    "path": ["all", "both", "undir"],
    "star": ["all", "both", "undir"]
}

root_dirs = ["instances", "results", "plots", "summaries"]
leaf_dirs = ["raw", "feas"]

def create_dir(path):
    os.makedirs(path, exist_ok=True)

def create_shared_tree(base_dir):
    # Create nested folders
    for main_cat, sub_cats in structure.items():
        for sub_cat in sub_cats:
            for leaf in leaf_dirs:
                if base_dir == "results":
                    path = os.path.join(base_dir, main_cat, sub_cat, leaf, "summaries")
                else:
                    path = os.path.join(base_dir, main_cat, sub_cat, leaf)
                create_dir(path)

def create_project_structure():
    # Create instances/ and results/ with shared nested structure
    create_dir("pics")
    create_dir("osm-models/river-based")
    for root in root_dirs:
        create_shared_tree(root)

    print("✅ Folder structure created.")

if __name__ == "__main__":
    create_project_structure()
