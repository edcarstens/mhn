# MHN Calculator (Python)

This is the Python 3 port of the MHN calculator. It uses a standard-library
HTTP server and keeps the browser client/API contract of the original Node.js
application.

## Run

```powershell
cd C:\Users\edcar\mhn_python
python server.py
```

Open <http://localhost:3000/>.

The API accepts `GET /api?data=...` and `POST /api` JSON requests. Payloads use
top-level `rows`, `cols`, `muxMax`, and `ops` fields. Supported operations are
`cyclic`/`phaseShift`, `global`, `local`, `rowTranslation`, `permute`, and
`slowFast`.

The calculation engine is exposed as `server.MHNCalculator` for Python
callers:

```python
from server import MHNCalculator

result = MHNCalculator().calculate(payload)
```

Its public methods use Sphinx-style docstrings. The HTTP handler owns one
calculator instance and calls `calculate` directly.

For `slowFast`, `cols` may be any positive multiple of the LCM of the row
counts. Throws are placed at `syncBeat`, then every `count` columns, and their
heights are `count * objects` for that row. Row `name` values are returned as
`rowNames` and used by the matrix view. A row may optionally specify
`destination` (defaulting to that row's index).

In the matrix view, click entries to select them. `+ Period` and `- Period`
apply a period-based local translation to every selected entry. `Swap` applies
a permutation only when exactly two entries are selected. Swapping preserves
absolute landing beats: each selected throw's source beat plus height is
recomputed as a relative height at its new source beat.

`Simplify permutations` tracks each tuple's coordinate through the permutation
sequence, remaps local translations to the tuple's original coordinate, and
replaces the sequence with one equivalent `permute` operation. It only rewrites
payloads containing one setup operation plus local translations and
permutations; payloads with other intervening operations return an error.

API clients can request the same transformation without using the browser:

```json
{
  "simplifyPermutations": true,
  "rows": 3,
  "cols": 30,
  "ops": [
    { "op": "slowFast", "rows": [], "objects": 9 },
    { "op": "permute", "cycles": [[0, 0], [1, 0]] }
  ]
}
```

The response includes the compact request as `simplifiedPayload`. A terminal
`{ "op": "simplifyPermutations" }` entry in `ops` is also accepted.
The server evaluates both the original and compact operation sequences and
returns an error if their matrices or periods differ.
After permutation simplification, local translations targeting the same
`(row, col, slot)` are combined by summing their deltas; zero-sum translations
are removed.

The matrix view also provides `+1` and `-1` controls for legal
`rowTranslation` operations. A row translation is rejected unless all
nonzero throws in that row target the same row. Cross-row permutations disable
the controls for the rows they involve. Undo and Redo restore the complete
client state without posting a new operation.

To export the example 10-object slow-fast pattern through the API, run:

```powershell
python export_slow_fast.py
```

This writes `slow-fast_6ct_5ct_feed_ABC_10.mhn`.

Run the dependency-free regression tests with:

```powershell
python -m unittest -v test_server.py
```
