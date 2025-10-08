import json
import os
from typing import Any, Dict
from dotenv import load_dotenv

import requests

# Load environment variables from .env file
load_dotenv()

# Configuration from environment variables
BASE_URL = os.getenv('N8N_BASE_URL')
API_KEY = os.getenv('N8N_API_KEY')
TIMEOUT = int(os.getenv('N8N_TIMEOUT', '10'))

if not API_KEY or not BASE_URL:
    raise ValueError("Missing required environment variables. Please check your .env file.")

HEADERS = {"X-N8N-API-KEY": API_KEY, "Accept": "application/json"}


def fetch_json(path: str) -> Dict[str, Any]:
    """Fetch a JSON response from the n8n API and raise on HTTP errors."""
    resp = requests.get(f"{BASE_URL}{path}", headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    try:
        workflows = fetch_json("/workflows").get("data", [])
        creds = fetch_json("/credentials").get("data", [])
    except requests.RequestException as exc:
        raise SystemExit(f"Failed to query n8n API: {exc}") from exc

    cred_ids = {str(c.get("id")) for c in creds if c.get("id") is not None}
    cred_names = {c.get("name") for c in creds if c.get("name")}

    broken_workflows = []

    for wf in workflows:
        if not wf.get("active"):
            continue

        try:
            full_wf = fetch_json(f"/workflows/{wf['id']}")
        except requests.RequestException as exc:
            raise SystemExit(f"Failed to fetch workflow {wf['id']}: {exc}") from exc

        broken_nodes = []
        for node in full_wf.get("nodes", []):
            credentials_map = node.get("credentials") or {}
            for cred_type, cred in credentials_map.items():
                if not isinstance(cred, dict):
                    continue

                ref_id = cred.get("id")
                ref_name = cred.get("name")

                missing_bits = []
                if ref_id and str(ref_id) not in cred_ids:
                    missing_bits.append(f"id {ref_id}")
                if ref_name and ref_name not in cred_names:
                    missing_bits.append(f"name '{ref_name}'")

                if missing_bits:
                    node_name = node.get("name", "<unnamed>")
                    missing_desc = ", ".join(missing_bits)
                    broken_nodes.append(
                        f"Node '{node_name}' ({cred_type}): missing {missing_desc}"
                    )

        if broken_nodes:
            broken_workflows.append(
                {
                    "name": full_wf.get("name"),
                    "id": full_wf.get("id"),
                    "broken_nodes": broken_nodes,
                }
            )

    print(json.dumps(broken_workflows, indent=2))


if __name__ == "__main__":
    main()
