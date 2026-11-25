"""HTTP service for the Multi-Hand Notation calculator."""

import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from calculator import MHNCalculator


PORT = int(os.environ.get("PORT", "3000"))
ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)
calculator = MHNCalculator()


@app.route("/api", methods=["GET", "POST"])
def api():
    """Calculate an MHN payload from a query string or request body."""
    try:
        if request.method == "GET":
            raw = next(
                (
                    request.args[key]
                    for key in ("data", "json", "payload")
                    if key in request.args
                ),
                "",
            )
        else:
            raw = request.get_data(as_text=True)
        return jsonify(calculator.calculate(raw))
    except (TypeError, ValueError, ZeroDivisionError) as error:
        return jsonify({"error": str(error)}), 400


@app.get("/hello")
def hello():
    """Return a simple service health response."""
    return jsonify({"ok": True, "message": "MHN calculator is running."})


@app.get("/api/library/<kind>")
def library(kind):
    """List selectable pattern or template files."""
    directories = {
        "patterns": ROOT / "patterns",
        "templates": ROOT / "patterns" / "templates",
    }
    directory = directories.get(kind)
    if directory is None:
        return jsonify({"error": "Unknown library: " + kind}), 404
    files = sorted(
        file.name
        for file in directory.glob("*.mhn")
        if file.is_file()
    )
    return jsonify({"kind": kind, "files": files})


@app.route("/", defaults={"request_path": "index.html"})
@app.route("/<path:request_path>")
def static_file(request_path):
    """Serve the browser client and MHN data files from the project root."""
    return send_from_directory(ROOT, request_path)


def main():
    app.run(host="0.0.0.0", port=PORT)


if __name__ == "__main__":
    main()
