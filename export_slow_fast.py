import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SERVER_URL = "http://localhost:3000/api"
OUTPUT_PATH = Path(__file__).resolve().parent / "slow-fast_6ct_5ct_feed_ABC_10.mhn"

payload = {
    "rows": 3,
    "cols": 30,
    "muxMax": 1,
    "ops": [
        {
            "op": "slowFast",
            "rows": [
                {"name": "A", "count": 6, "syncBeat": 0, "objects": 3},
                {"name": "B", "count": 5, "syncBeat": 0, "objects": 3},
                {"name": "C", "count": 5, "syncBeat": 15, "objects": 3},
            ],
            "objects": 9,
        },
        {"op": "permute", "cycles": [[0, 0], [1, 0]]},
        {"op": "permute", "cycles": [[0, 5, 0], [1, 6, 0]]},
        {"op": "permute", "cycles": [[0, 5, 0], [1, 6, 0]]},
        {"op": "local", "row": 1, "col": 0, "slot": 0, "delta": 1},
        {"op": "permute", "cycles": [[0, 5, 0], [1, 0, 0]]},
        {"op": "permute", "cycles": [[0, 10, 0], [0, 5, 0]]},
        {"op": "permute", "cycles": [[0, 15, 0], [0, 10, 0]]},
        {"op": "permute", "cycles": [[0, 0, 0], [0, 15, 0]]},
        {"op": "local", "row": 0, "col": 0, "slot": 0, "delta": -1},
        {"op": "local", "row": 0, "col": 15, "slot": 0, "delta": 1},
        {"op": "permute", "cycles": [[0, 20, 0], [0, 15, 0]]},
        {"op": "permute", "cycles": [[0, 25, 0], [0, 20, 0]]},
        {"op": "permute", "cycles": [[2, 15, 0], [0, 15, 0]]},
        {"op": "permute", "cycles": [[0, 15, 0], [0, 10, 0]]},
        {"op": "simplifyPermutations"},
    ],
}


def main():
    request = Request(
        SERVER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request) as response:
            result = json.load(response)
    except (HTTPError, URLError) as error:
        raise SystemExit(f"MHN calculator request failed: {error}") from error

    compact_payload = result.get("simplifiedPayload")
    if not isinstance(compact_payload, dict):
        raise SystemExit("MHN calculator response did not contain simplifiedPayload")

    OUTPUT_PATH.write_text(
        json.dumps(compact_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
