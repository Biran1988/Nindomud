"""Write the current generated stock help catalogue to the source directory."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import commands
import help_system

def main():
    directory = ROOT / "helpfiles"
    directory.mkdir(exist_ok=True)
    for entry in help_system.DEFAULT_HELP_ENTRIES:
        path = directory / (help_system._slug(entry["primary_keyword"]) + ".json")
        path.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
