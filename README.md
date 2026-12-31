# MHN Calculator (Python)

This is the Python 3 port of the MHN calculator. The MHN engine lives in
`mhn.py`; `server.py` provides the Flask HTTP and static-file service. The
browser client/API contract of the original Node.js application is preserved.

## Run

```powershell
cd C:\Users\edcar\mhn_python
python server.py
```

Open <http://localhost:3000/>.

See [MHN_DWELL.md](./MHN_DWELL.md) for the conceptual design of dwell windows
and repeating row hand cycles.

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
`cyclic`/`phaseShift`, `global`, `local`, `rowTranslation`, `permute`,
`slowFast`, and `MHN_Rhythm`. `slowFast` and `MHN_Rhythm` operations can opt in
to locking their no-throw tuples with `"lockNoThrows": true`; locked tuples
cannot be translated or permuted.
A `POST /api` request with
`{"op": "help"}` (or an `ops` entry with `{"op": "help"}`) returns the
complete API documentation as a dictionary.
GET also supports help through a URL-encoded `data` payload. The browser's
Help button displays human-readable GUI instructions and API usage.
The Load Pattern and Load Template buttons list `.mhn` files from `patterns`
and `patterns/templates`, respectively.

After calculating a pattern, **Open in Viewer** opens the displayed matrix in
the [JP viewer](https://edcarstens.github.io/jp/) in a new tab. It uses the
displayed row names and, by default, the viewer's hand sequences. **Viewer URL
parameters** provides JP's optional parameters, including `hands` for custom
hand sequences. The MHN pattern always comes from the calculated matrix.
Parameters supplied in the calculator page's URL prefill these fields, and
nonempty fields are sent to the viewer. Refer to the
[JP documentation](https://github.com/edcarstens/jp#readme)
for their formats and validation. Calculate again after editing the payload to
send the new result. Fixed-choice settings use dropdowns. Nested Bounce and
Club sections appear for their respective props. Their values are retained
when switching props and sent only with the corresponding prop. The viewer does not support
multiplex throws, negative or non-integer heights, or zero-height cross-row
entries. Row names must be unique, start with a letter, contain only letters
and digits, and identify a juggler (a lone `L` or `R` is not valid). The
button also rejects row names that make a throw destination ambiguous to the
viewer. The viewer may reject other patterns that cannot be played.

Bounce matrix entries support one or two bounces and can specify `"direction"`
and `"catchDirection"` as `"up"` or `"down"`; omit `catchDirection` to keep
the viewer's automatic selection.

The JSON result is hidden initially. Use **Show Results** and **Hide Results**
to toggle it; errors remain visible when the result is hidden.

After calculating a pattern, expand **State sequence** in the matrix panel to
see its per-row time-bucket vectors. Each ball receives a distinct color and stable
label across states; click a ball to highlight that ball's path through the
sequence. The final `S0'` row shows ball positions after one full period, making
the permutation from the initial state visible. The API response's
`stateAnalysis` field identifies ground states and whether the pattern is
excited (it never transitions through a ground state). State analysis is unavailable
when object counts are non-integral,
row flows are unbalanced, or throws have negative/non-integer heights or
invalid destinations. A state sequence may still be shown without ball
identities if the throws cannot be matched to the state transitions.

## AI pattern analysis

The browser includes an MHN expert chat panel. It sends questions, bounded chat
history, and the current payload to `POST /ai/analyze`; the server recalculates
the payload and provides the resulting pattern data to the configured OpenAI
model. It also provides `MHN.md`, `MHN_STATE.md`, and this README as background
reference documentation on every request. Configure both values in
`secrets/.env`, located in the parent directory of `server.py`:

```dotenv
OPENAI_API_KEY=your-api-key
OPENAI_MODEL=your-model-name
```

Keep that `.env` file private and untracked. The API key is used only by the
server and is never sent to the browser. The AI endpoint is public and does not
require authentication. It limits request bodies to 64 KiB, questions to
2,000 characters, history to 20 messages, and analyzed matrices to 50,000
slots. These input limits do not replace provider-side spending limits or
deployment-level rate limiting. AI settings are read from the parent-level
`secrets/.env` for each analysis request; non-empty environment variables set
by the hosting platform take precedence. Completion generation is capped at
8,000 tokens to allow more difficult questions; actual usage depends on the
model's reasoning and answer length.

The calculation engine is exposed as `calculator.MHNCalculator` for Python callers:

```python
from calculator import MHNCalculator

payload = {"rows": 2, "cols": 6, "muxMax": 1, "ops": []}
calculator = MHNCalculator()
result = calculator.calculate(payload)

# Direct matrix operations update calculator.matrix.
calculator = MHNCalculator(rows=2, cols=6, muxMax=1)
calculator.apply_operation({"op": "local", "row": 0, "col": 0, "delta": 1})
matrix = calculator.matrix
```

`mhn.MHNCalculator` and `server.MHNCalculator` remain available for
compatibility. The calculator owns an `MHN` object (`calculator.mhn`) for matrix state.
Permutation is delegated to that object; other operations remain on the
calculator during the ongoing refactor. The engine's
matrix operations act on the instance's `matrix`; `calculate` resets the
instance to the dimensions in its payload before applying the operations.
The HTTP handler calls `calculate` directly.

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
optionally specify `destination` (defaulting to that row's index). Set
`"lockNoThrows": true` on the `slowFast` operation to lock its remaining
no-throw tuples; locking is disabled by default to preserve existing patterns.

`MHN_Rhythm` encodes an MHN that uses rhythm-catch indices as raw-beat throw
heights. Its `mhn` value is the input throw-height sequence (or matrix), with
one entry per rhythm value, and `rhythm` gives the positive-integer duration
of each catch interval. For multiple MHN rows, provide either one rhythm
sequence to share across all rows or a list of rhythm sequences in row order.
Cross-row throws land at the requested future catch in the destination row.
If row rhythms have different total durations, the output period is their
least common multiple. The operation fills beats without catches with
no-throws:

```json
{
  "rows": 1,
  "cols": 16,
  "ops": [
    {
      "op": "MHN_Rhythm",
      "mhn": [3, 3, 4, 4, 1, 3, 3, 3, 4, 4, 1],
      "rhythm": [2, 2, 1, 1, 1, 2, 2, 2, 1, 1, 1]
    }
  ]
}
```

The response includes the input as `mhnIn`, the complete encoded raw-beat
matrix (including no-throws) as `mhnOut`, and raw-beat throw heights including
zeros as `rhythmEncoding`. For different rhythms per row, set `rhythm` to a
list of sequences, for example `"rhythm": [[2, 1], [1, 1]]`. `mhn` and
`rhythm` may also be supplied as top-level payload fields. Set
`"lockNoThrows": true` on the operation to lock all no-throw matrix entries;
the resulting coordinates are returned in `lockedTuples`.

In the matrix view, click entries to select them. When exactly one entry is
selected, the `+N` and `-N` controls in its row apply a local translation by
one period. `Permute` applies a cycle permutation to two or more entries in
their selection order. Permuting preserves
absolute landing beats: each selected throw's source beat plus height is
recomputed as a relative height at its new source beat. If `lockNoThrows` is
enabled on `slowFast` or `MHN_Rhythm`, no-throw tuples are locked, and
permutations involving a locked tuple are rejected.

`Compact` combines local translations and simplifies permutation sequences.
Row translations are expanded into equivalent permutations over unlocked
tuples plus local translations, so locked tuples remain untouched while the
result can still be compacted. Compaction rewrites payloads containing at most
one setup operation plus translations and permutations; payloads with other
intervening operations return an error.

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

The matrix view provides `+1` and `-1` controls for row translations. When
exactly one tuple is selected, the controls in its row instead show `+N` and
`-N`, where `N` is the matrix period in columns; they apply a local translation
to that tuple. The row operation cycles unlocked tuples within each row and
multiplex slot: `+1` cycles in descending column order and adds one period to
the tuple that wraps into the highest unlocked column; `-1` performs the
inverse ascending cycle and subtracts one period from the tuple that wraps into
the lowest unlocked column. With every column unlocked, each tuple's height is
adjusted by one as it cycles to the neighboring column, matching the former
per-throw height change. Slow-fast and rhythm no-throw tuples are locked at
their matrix coordinates when `lockNoThrows` is enabled, displayed as locked,
and excluded from selection. Direct
API local translations, permutations, global translations, and cyclic shifts
that would change a locked tuple are rejected. Cross-row throws do not disable
row translations. Translation deltas must be integers. Undo and Redo restore
the complete client state without posting a new operation.

To export the example 10-object slow-fast pattern through the API, run:

```powershell
python export_slow_fast.py
```

This writes `slow-fast_6ct_5ct_feed_ABC_10.mhn`.

Run the dependency-free regression tests with:

```powershell
python -m unittest -v test_server.py
```

Run the GUI integration tests with `node --test test_viewer.cjs`.
