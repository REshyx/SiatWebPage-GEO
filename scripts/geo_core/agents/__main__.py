"""Run from scripts with python3 -m geo_core.agents to print the definition catalog."""
import json

from .routes import catalog_data

if __name__ == '__main__':
    print(json.dumps(catalog_data(), ensure_ascii=False, indent=2))
