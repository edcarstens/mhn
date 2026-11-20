# MHN Calculator (Python)

This is the Python 3 port of the MHN calculator. It uses Flask and keeps the
browser client/API contract of the original Node.js application.

## Run

```powershell
cd C:\Users\edcar\mhn_python
python server.py
```

Open <http://localhost:3000/>.

Install the web dependency first if needed:

```powershell
python -m pip install -r requirements.txt
```

The requirements pin Flask and Werkzeug below 3.1 because some hosted
Python environments include Dash, which requires Werkzeug below 3.1.

For PythonAnywhere, configure the WSGI file with:

```python
from server import app as application
```

Do not call `app.run()` from the WSGI file; PythonAnywhere supplies the web
server and public port.

The API accepts `GET /api?data=...` and `POST /api` JSON requests. Payloads use
top-level `rows`, `cols`, `muxMax`, and `ops` fields. Supported operations are
`cyclic`/`phaseShift`, `global`, `local`, `rowTranslation`, `permute`, and
`slowFast`. A `POST /api` request with `{"op": "help"}` (or an `ops` entry
with `{"op": "help"}`) returns the complete API documentation as a dictionary.
GET also supports help through a URL-encoded `data` payload. The browser's
Help button displays human-readable GUI instructions and API usage.
The Load Pattern and Load Template buttons list `.mhn` files from `patterns`
and `patterns/templates`, respectively.

The calculation engine is exposed as `server.MHNCalculator` for Python
callers:

```python
from server import MHNCalculator

result = MHNCalculator().calculate(payload)
```

Its public methods use Sphinx-style docstrings. The HTTP handler owns one
calculator instance and calls `calculate` directly.

Each matrix entry has the form `[destination row, relative throw-height]`.
The destination row identifies the row where the throw lands. The relative
throw-height is the number of beats from the entry's source column to its
landing column. The displayed shorthand `0` means no throw and expands to
`[row, 0]`, using the source row. For example, `0` in row 0 is `[0, 0]`.
A zero-height entry targeting another row, such as `[1, 0]` in row 0, is a
cross-row entry landing at the same beat. Such entries are not physically
possible throws, but may occur in an intermediate MHN before later operations
produce the final physically possible MHN. Negative relative throw-heights are
also valid intermediate values, often produced by permutations. They are
algebraic backward-time or antiball notation, not a ball physically traveling
backward in time. For example, `[1, -1]` can represent a forward-time ball
and a backward-time antiball whose effects cancel.

For `slowFast`, `cols` may be any positive multiple of the LCM of the row
counts. Each row's `count` is the number of throws per period, so throws are
spaced by `cols / count` columns. They are placed at `syncBeat`, then at that
interval, and their heights are `(cols / count) * objects` for that row. Row
`name` values are returned as `rowNames` and used by the matrix view. A row may
optionally specify `destination` (defaulting to that row's index).

In the matrix view, click entries to select them. `+ Period` and `- Period`
apply an integer number of periods as a local translation to every selected
entry. `Permute` applies a cycle permutation to two or more entries in their
selection order. Permuting preserves
absolute landing beats: each selected throw's source beat plus height is
recomputed as a relative height at its new source beat.

`Compact` combines row translations for the same row by summing their
`delta` values. It also tracks each tuple's coordinate through the permutation
sequence, remaps local translations to the tuple's original coordinate, and
replaces the sequence with one equivalent `permute` operation. It only rewrites
payloads containing at most one setup operation plus translations and permutations;
payloads with other intervening operations return an error.

API clients can request the same transformation without using the browser:

```json
{
  "compact": true,
  "rows": 3,
  "cols": 30,
  "ops": [
    { "op": "slowFast", "rows": [], "objects": 9 },
    { "op": "permute", "cycles": [[0, 0], [1, 0]] }
  ]
}
```

The response includes the compact request as `compactedPayload`. A terminal
`{ "op": "compact" }` entry in `ops` is also accepted.
The server evaluates both the original and compact operation sequences and
returns an error if their matrices or periods differ.
After compaction, row translations targeting the same row and local
translations targeting the same `(row, col, slot)` are combined by summing
their deltas; zero-sum translations are removed.

The matrix view provides `+1` and `-1` controls for legal `rowTranslation`
operations. When exactly one tuple is selected, the controls in its row instead
show `+N` and `-N`, where `N` is the matrix period in columns; they apply a
local translation to that tuple. Local and row translation deltas must be
integers. A row translation is rejected unless all nonzero throws in that row
target the same row. Cross-row permutations disable row-translation controls
for the rows they involve, but do not prevent local translation of a selected
tuple. Undo and Redo restore the complete client state without posting a new
operation.

To export the example 10-object slow-fast pattern through the API, run:

```powershell
python export_slow_fast.py
```

This writes `slow-fast_6ct_5ct_feed_ABC_10.mhn`.

Run the dependency-free regression tests with:

```powershell
python -m unittest -v test_server.py
```
