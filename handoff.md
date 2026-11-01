# MHN Calculator Handoff

## Project

The Node.js MHN calculator was ported to Python 3 in
`C:\Users\edcar\mhn_python`. The client remains JavaScript/HTML and is served
by the Python standard-library HTTP server.

Main files:

- `server.py` - HTTP API and MHN operations.
- `index.html` - browser UI and matrix interaction.
- `README.md` - API and usage documentation.
- `export_slow_fast.py` - slow-fast example export script.
- `slow-fast_6ct_5ct_feed_ABC_10.mhn` - compact exported example.

## Implemented functionality

- Python server compatible with the existing `GET /api`, `POST /api`,
  `/hello`, and static-file behavior.
- Slow-fast MHN construction.
- Global translations.
- Period-based local translations with selectable matrix tuples/slots.
- Tuple swapping and arbitrary permutation cycles.
- Absolute-time-aware permutations:
  - A throw at source column `c` and relative height `h` lands at
    `c + h`.
  - Permutations preserve that absolute landing time and recompute the
    destination-relative height.
- Permutation simplification as a POST operation and browser button.
- Local-translation compaction after permutation simplification.
- Automatic equivalence verification between original and compact payloads.
- Undo and Redo in the browser; these are client-side state operations, not
  POST operations.
- Row translation POST operations:
  - Accepted names: `rowTranslation` and `rowTranslate`.
  - Applies an integer offset to every height in a selected row.
  - Every translated entry is assigned the selected row as its destination.
  - Therefore a row-C `+1` translation changes `0` to `C1` and `C18` to
    `C19`.
- Row `+1` and `-1` controls in the matrix view.
- Cross-row permutations disable row-translation controls for every row in
  the cycle.
- Undo restores the previous row-control state; Redo reapplies it.
- Matrix headers now read `row` and `row trans`.
- Export script and compact slow-fast 6-count/5-count A/B/C example.

## Important MHN model facts

The matrix shape is:

```text
matrix[row][column][slot] = [destination_row, relative_height]
```

The destination row is part of every entry, including zero-height
placeholders. A row translation is different from a local translation:

- Local translation adds or subtracts one full period from selected throws.
- Row translation adds a literal integer to every height in one row,
  including zero entries.
- Row translation rewrites the destination row to the source row.

## Row translation legality

A row is eligible for row translation only when all nonzero throws in that row
target the same row. Zero-height entries do not make a row non-self-contained.

For example, the slow-fast A/B/C payload includes a permutation between
`[0, 0]` and `[1, 0]`. This makes rows A and B non-self-contained, so their
row-translation controls are disabled or rejected. Row C remains eligible.

Swapping A0 and B0 later does not remove the earlier cross-row permutation from
the operation history. To restore A/B row translation, delete the original
cross-row permutation operation from the payload, or undo to a state before it.

## Validation completed

- Python compilation with `python -m py_compile server.py`.
- Focused runtime checks through the selected Python interpreter.
- Legal row translation checks.
- Rejection of non-self-contained rows.
- Browser verification of row controls.
- Browser verification of Undo/Redo state restoration.
- Browser verification that cross-row permutation disables only involved rows.
- Browser verification of the renamed matrix headers.
- Live API verification that a one-row `+1` translation returns `[row, 1.0]`
  for empty slots.

## Known operational detail

On Windows, multiple manually started Python servers can compete for port
3000. If browser results appear stale, identify the process listening on port
3000 and stop only that specific process before starting the current
`server.py`.

## Recommended next steps

- Add automated regression tests for row translations, especially:
  - zero entries becoming `[row, 1]` after `+1`;
  - nonzero entries preserving the row destination;
  - non-self-contained rows being rejected;
  - cross-row permutation disable behavior.
- Consider adding a UI affordance for editing/removing individual operations from
  the payload.
- Keep the server and browser behavior aligned when adding future operations.
