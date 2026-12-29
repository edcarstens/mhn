"""MHN calculation engine and pattern operations."""

import copy
import math
from bisect import bisect_right
from mhn_state import mhn_state

HELP_DOCUMENTATION = {
    "service": "MHN Calculator",
    "endpoint": {
        "url": "/api",
        "methods": ["GET", "POST"],
        "post": "Send a JSON object. A help request returns this documentation.",
        "get": "Use the data, json, or payload query parameter with a JSON object. Help is supported with op=help.",
    },
    "payload": {
        "rows": "Number of matrix rows (positive integer, default 1).",
        "cols": "Number of matrix columns (positive integer, default 1).",
        "muxMax": "Maximum slots per matrix cell (positive integer, default 1).",
        "ops": "Operations applied in order to a fresh matrix.",
    },
    "gui": {
        "getting_started": [
            "Edit the JSON payload in the text box, or load a sample.",
            "Click Calculate MHN to send the payload and display the matrix.",
            "The state sequence is displayed below the matrix operation buttons when state analysis is supported.",
            "The Result panel shows the complete server response.",
        ],
        "matrix": [
            "Click a matrix entry to select or deselect it.",
            "When exactly one entry is selected, the controls in its row show +N and -N for the matrix period in columns and apply a local translation to that entry.",
            "When lockNoThrows is enabled on slowFast or MHN_Rhythm, its no-throw tuples are locked and cannot be selected, translated, or permuted.",
            "Permute cycles two or more unlocked selected entries in their selection order.",
            "Otherwise, the row +1 and -1 buttons rotate unlocked tuples within each multiplex slot and adjust the wrapped tuple by one period.",
            "Clear selection removes all selected entries.",
        ],
        "workflow": [
            "Undo and Redo restore changes made through the matrix controls.",
            "Compact combines local translations and simplifies supported permutations, including row translations.",
            "Load Pattern and Load Template let you choose an MHN file and calculate it.",
            "Open in Viewer opens the displayed matrix in JP; the viewer does not support multiplex throws, negative heights, or zero-height cross-row entries.",
        ],
        "notation": [
            "A matrix entry is [destination row, relative throw-height].",
            "The destination row is where the throw lands; the relative throw-height is the number of beats from the source column to its landing column.",
            "The displayed shorthand 0 means no throw and expands to [source row, 0]; [other row, 0] is an intermediate zero-height cross-row entry, not a no-throw entry.",
            "Negative relative throw-heights are valid intermediate MHN values, often produced by permutations; they represent algebraic backward-time or antiball notation, not a physically backward-traveling ball.",
            "Rows are labeled A, B, C, and so on unless a slowFast operation supplies names.",
        ],
    },
    "operations": {
        "help": {
            "request": {"op": "help"},
            "description": "Return this documentation dictionary.",
        },
        "MHN_Rhythm": {
            "request": {
                "op": "MHN_Rhythm",
                "mhn": [3, 3, 4, 4, 1, 3, 3, 3, 4, 4, 1],
                "rhythm": [2, 2, 1, 1, 1, 2, 2, 2, 1, 1, 1],
            },
            "description": "Convert an MHN expressed in rhythm-catch indices into a raw-beat MHN, inserting no-throw entries at beats without catches. Accepts one rhythm sequence shared by all rows or one sequence per row; lockNoThrows optionally locks generated no-throw entries.",
            "fields": ["mhn", "rhythm", "lockNoThrows"],
            "aliases": ["mhnRhythm", "mhn_rhythm"],
        },
        "cyclic": {
            "request": {"op": "cyclic", "shift": 1, "direction": "right"},
            "description": "Cyclically shift a row, or all rows when row is omitted.",
            "fields": ["row", "shift", "direction"],
            "constraint": "Cannot shift a row containing locked tuples.",
            "alias": "phaseShift",
        },
        "global": {
            "request": {"op": "global", "delta": 1},
            "description": "Add delta to every throw height; rejected when locked tuples exist.",
            "fields": ["delta"],
        },
        "local": {
            "request": {"op": "local", "row": 0, "col": 0, "slot": 0, "delta": 1},
            "description": "Add an integer number of periods to one selected throw.",
            "fields": ["row", "col", "slot", "delta"],
            "constraint": "delta must be an integer and the tuple must not be locked.",
        },
        "rowTranslation": {
            "request": {"op": "rowTranslation", "row": 0, "delta": 1},
            "description": "Rotate unlocked tuples within each multiplex slot and adjust the wrapped tuple by one period per delta.",
            "fields": ["row", "delta"],
            "alias": "rowTranslate",
            "constraint": "delta must be an integer; locked tuples are excluded from the rotation.",
        },
        "permute": {
            "request": {"op": "permute", "cycles": [[0, 0], [1, 0]]},
            "description": "Permute unlocked matrix coordinates while preserving absolute landing beats.",
            "fields": ["cycles"],
            "constraint": "A cycle cannot include a locked tuple.",
            "aliases": ["permutation", "permuteCycle", "permutationCycle"],
        },
        "slowFast": {
            "request": {
                "op": "slowFast",
                "rows": [{"name": "A", "count": 4}, {"name": "B", "count": 5}],
                "objects": 3,
                "lockNoThrows": True,
            },
            "description": "Build a slow-fast pattern. Each row specifies count, syncBeat, name, and objects. Optionally lock no-throw tuples.",
            "fields": ["rows", "objects", "aCount", "bCount", "syncBeat", "lockNoThrows"],
            "constraint": "The requested column count must be a positive multiple of the row-count LCM.",
        },
        "compact": {
            "request": {"compact": True},
            "description": "Compact repeated local translations and supported permutations, then verify equivalence.",
            "fields": ["compact"],
            "constraint": "At most one setup operation plus translations and permutations can be compacted; row translations are expanded into equivalent permutations and local translations.",
        },
    },
    "response": {
        "calculation": "Returns matrix, period, totals, row balance, operations, row names, and state sequence/analysis when throw heights support state analysis.",
        "errors": "Invalid requests return HTTP 400 with an error string.",
        "matrix": "matrix[row][column][slot] is [destination_row, relative_throw_height], where destination_row is the landing row and relative_throw_height is the number of beats from the source column to the landing column.",
        "stateSequence": "An array of states, each containing one ball-count vector per row, followed by S0' after one full period. It is null for non-integral object counts, unbalanced rows, negative/non-integer throw heights, or out-of-range destinations.",
        "stateAnalysis": "For supported state sequences, reports the indices and labels of ground states and whether the pattern is excited (it never transitions through a ground state).",
        "stateBalls": "For supported state sequences, an array parallel to stateSequence that lists stable zero-based ball IDs in each row/time bucket, including their permuted positions at S0'. It is null when individual balls cannot be matched to the pattern's throws.",
        "lockedTuples": "Coordinates [row, column, slot] of no-throw tuples locked by slowFast or MHN_Rhythm operations with lockNoThrows enabled.",
    },
}


def as_number(value, fallback):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return number if math.isfinite(number) else fallback


def as_index(value, fallback):
    return int(as_number(value, fallback))


def is_non_negative_integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def gcd(a, b):
    return math.gcd(abs(int(a)), abs(int(b))) or 1


def lcm(a, b):
    return int(a * b / gcd(a, b))


def normalize_entry(dest_row, value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [dest_row if math.isfinite(dest_row) else 0, value]
    if isinstance(value, list):
        dest = value[0] if value and isinstance(value[0], (int, float)) else dest_row
        height = as_number(value[1] if len(value) > 1 else 0, 0)
        return [dest, height]
    if isinstance(value, dict):
        dest = next(
            (value[key] for key in ("dest", "destination", "to", "row") if key in value),
            dest_row,
        )
        height = next(
            (value[key] for key in ("height", "throw", "value", "amount") if key in value),
            0,
        )
        return [as_number(dest, 0), as_number(height, 0)]
    return [dest_row, 0]


def read_destination(value, fallback_row):
    if isinstance(value, list) and value:
        return value[0] if isinstance(value[0], (int, float, str)) else fallback_row
    if isinstance(value, dict):
        for key in ("dest", "destination", "to", "row", "site"):
            if key in value:
                candidate = value[key]
                try:
                    return float(candidate)
                except (TypeError, ValueError):
                    return candidate
    return fallback_row


def coordinate(entry):
    if (
        not isinstance(entry, list)
        or len(entry) not in (2, 3)
        or not all(is_non_negative_integer(value) for value in entry)
    ):
        raise ValueError(
            "Permutation coordinates must contain non-negative integer indices."
        )
    values = entry
    return (values + [0, 0])[:3]


class MHN:
    """Stateful MHN matrix with operations that transform its entries."""

    def __init__(
        self,
        rows=1,
        cols=3,
        muxMax=1,
        matrix=None,
        locked_coordinates=None,
    ):
        self.rows = max(as_index(rows, 1), 1)
        self.cols = max(as_index(cols, 3), 1)
        self.muxMax = max(as_index(muxMax, 1), 1)
        self.locked_coordinates = set(locked_coordinates or ())
        if matrix is None:
            self.build_matrix()
        else:
            self.matrix = copy.deepcopy(matrix)
            self.rows = len(self.matrix)
            self.cols = len(self.matrix[0]) if self.matrix else 0
            self.muxMax = max(
                (len(column) for row in self.matrix for column in row),
                default=0,
            )

    def sum_throws(self):
        total = 0
        for row in self.matrix:
            for column in row:
                for value in column:
                    pair = value if isinstance(value, list) else [0, value]
                    height = as_number(pair[1] if len(pair) > 1 else 0, 0)
                    #print(f"height={height}")
                    total += height
        return total

    def find_state_sequence(self):
        """
        Find the state sequence for MHN.
        """
        #print(self.cols)
        total = self.sum_throws()
        #print(f"total={total}")
        nballs = int(total+0.1)//self.cols
        #print(f"nballs={nballs}")
        seq = []
        state = mhn_state(rows=self.rows, muxMax=self.muxMax)
        col = 0
        seq_en = False
        while (len(seq) < self.cols+1):
            #print(f"col={col}")
            #print(state.state)
            throws = []
            for row_index, row in enumerate(self.matrix):
                row_throws = []
                for entry in row[col]:
                    pair = entry if isinstance(entry, list) else [row_index, entry]
                    row_throws.append((int(pair[0]), int(pair[1])))
                throws.append(row_throws)
            state = state.make_throws(throws)
            #print(f"state={state.state}")
            col += 1
            if col >= self.cols:
                col = 0
            if seq_en or (state.nballs() >= nballs) and (col == 0):
                seq.append(state)
                seq_en = True
        return seq

    def build_matrix(self):
        self.matrix = [
            [
                [[row, 0] for _ in range(self.muxMax)]
                for _ in range(self.cols)
            ]
            for row in range(self.rows)
        ]
        return self.matrix

    def apply_mhn_rhythm(self, operation, payload=None):
        """Encode a rhythm-aware MHN using raw-beat throw heights."""
        payload = payload if isinstance(payload, dict) else {}
        mhn_value = operation.get(
            "mhn",
            operation.get("MHN", operation.get(
                "mhnIn",
                operation.get("MHN_In", operation.get("input", payload.get("mhn"))),
            )),
        )
        rhythm = operation.get(
            "rhythm",
            operation.get("rhythms", operation.get(
                "rhythmIn",
                operation.get("sequence", payload.get("rhythm")),
            )),
        )

        if isinstance(mhn_value, dict):
            if "matrix" in mhn_value:
                mhn_value = mhn_value["matrix"]
            elif "sequence" in mhn_value:
                mhn_value = mhn_value["sequence"]
        if isinstance(rhythm, dict):
            rhythm = rhythm.get(
                "sequence",
                rhythm.get("rhythm", rhythm.get("values")),
            )

        if not isinstance(rhythm, list) or not rhythm:
            raise ValueError("MHN_Rhythm requires a non-empty rhythm array.")
        rhythm_sequences = (
            rhythm
            if all(isinstance(sequence, list) for sequence in rhythm)
            else [rhythm]
        )
        normalized_rhythms = []
        for sequence in rhythm_sequences:
            if not sequence:
                raise ValueError("Each MHN_Rhythm sequence must be non-empty.")
            normalized_sequence = []
            for value in sequence:
                number = as_number(value, None)
                if (
                    number is None
                    or not number.is_integer()
                    or number <= 0
                ):
                    raise ValueError(
                        "MHN_Rhythm rhythm values must be positive integers."
                    )
                normalized_sequence.append(int(number))
            normalized_rhythms.append(normalized_sequence)

        if isinstance(mhn_value, (int, float)):
            mhn_value = [[mhn_value]]
        if not isinstance(mhn_value, list) or not mhn_value:
            raise ValueError("MHN_Rhythm requires a non-empty MHN array.")

        normalized_matrix = []
        if mhn_value and all(isinstance(entry, (int, float)) for entry in mhn_value):
            normalized_matrix = [[
                [0, as_number(entry, 0)]
                for entry in mhn_value
            ]]
        else:
            for row_index, row in enumerate(mhn_value):
                if not isinstance(row, list):
                    row = [row]
                normalized_row = []
                for entry in row:
                    if isinstance(entry, list) and len(entry) >= 2:
                        destination = as_number(entry[0], None)
                        height = as_number(entry[1], 0)
                    elif isinstance(entry, (int, float)):
                        destination = row_index
                        height = as_number(entry, 0)
                    else:
                        raise ValueError(
                            "MHN_Rhythm MHN entries must be numbers or [destination, height] pairs."
                        )
                    if (
                        destination is None
                        or not float(destination).is_integer()
                    ):
                        raise ValueError(
                            "MHN_Rhythm destination rows must be integers."
                        )
                    normalized_row.append([int(destination), height])
                normalized_matrix.append(normalized_row)

        if len(normalized_rhythms) == 1:
            normalized_rhythms *= len(normalized_matrix)
        elif len(normalized_rhythms) != len(normalized_matrix):
            raise ValueError(
                "MHN_Rhythm requires one rhythm sequence or one sequence per MHN row."
            )

        rhythm_starts = []
        rhythm_periods = []
        for row_index, (row, row_rhythm) in enumerate(
            zip(normalized_matrix, normalized_rhythms)
        ):
            if len(row) != len(row_rhythm):
                raise ValueError(
                    "Each MHN row must contain one entry per rhythm value."
                )
            starts = []
            row_period = 0
            for duration in row_rhythm:
                starts.append(row_period)
                row_period += duration
            rhythm_starts.append(starts)
            rhythm_periods.append(row_period)

        raw_period = 1
        for row_period in rhythm_periods:
            raw_period = lcm(raw_period, row_period)

        encoded_matrix = []
        for row_index, row in enumerate(normalized_matrix):
            encoded_row = [[row_index, 0] for _ in range(raw_period)]
            row_rhythm = normalized_rhythms[row_index]
            row_starts = rhythm_starts[row_index]
            row_period = rhythm_periods[row_index]
            for column_index, entry in enumerate(row):
                destination = entry[0]
                height = as_number(entry[1], 0)
                if not height.is_integer() or height < 0:
                    raise ValueError(
                        "MHN_Rhythm MHN heights must be non-negative integers."
                    )
                height = int(height)
                if height == 0:
                    continue
                if not 0 <= destination < len(normalized_matrix):
                    raise ValueError(
                        "MHN_Rhythm destination row is out of range."
                    )

                destination_starts = rhythm_starts[destination]
                destination_period = rhythm_periods[destination]
                destination_event_count = len(destination_starts)
                source_start = row_starts[column_index]
                for source_cycle in range(raw_period // row_period):
                    source_time = source_cycle * row_period + source_start
                    destination_cycle, destination_offset = divmod(
                        source_time,
                        destination_period,
                    )
                    events_before = (
                        destination_cycle * destination_event_count
                        + bisect_right(destination_starts, destination_offset)
                    )
                    landing_event = events_before + height - 1
                    landing_cycle, landing_index = divmod(
                        landing_event,
                        destination_event_count,
                    )
                    landing_time = (
                        landing_cycle * destination_period
                        + destination_starts[landing_index]
                    )
                    encoded_row[source_time][0] = destination
                    encoded_row[source_time][1] = landing_time - source_time
            encoded_matrix.append(encoded_row)

        self.rows = len(encoded_matrix)
        self.cols = raw_period
        self.muxMax = 1
        self.build_matrix()
        for row_index, row in enumerate(encoded_matrix):
            for column_index, entry in enumerate(row):
                if column_index < self.cols:
                    self.matrix[row_index][column_index][0] = entry

        self.locked_coordinates = (
            self.locked_tuples()
            if operation.get("lockNoThrows", False)
            else set()
        )
        rhythm_encoding = [
            [entry[1] for entry in row]
            for row in encoded_matrix
        ]
        return {
            "matrix": self.matrix,
            "rhythm": normalized_rhythms,
            "rhythmEncoding": rhythm_encoding,
            "mhnIn": copy.deepcopy(normalized_matrix),
            "mhnOut": copy.deepcopy(encoded_matrix),
        }

    def clone_matrix(self):
        return copy.deepcopy(self.matrix)

    def valid_coordinate(self, point):
        row, column, slot = point
        return (
            0 <= row < len(self.matrix)
            and 0 <= column < len(self.matrix[row])
            and 0 <= slot < len(self.matrix[row][column])
        )

    def locked_tuples(self):
        """Return coordinates of source-row zero-height entries."""
        return {
            (row, column, slot)
            for row, row_values in enumerate(self.matrix)
            for column, entries in enumerate(row_values)
            for slot, entry in enumerate(entries)
            if isinstance(entry, list)
            and len(entry) >= 2
            and entry[0] == row
            and as_number(entry[1], 0) == 0
        }

    def apply_local_translation(self, operation, locked_coordinates=None):
        """Translate one throw by one matrix period per delta."""
        locks = (
            self.locked_coordinates
            if locked_coordinates is None
            else locked_coordinates
        )
        result = self.clone_matrix()
        row = as_index(operation.get("row", operation.get("r", 0)), 0)
        column = as_index(operation.get("col", operation.get("c", 0)), 0)
        slot = as_index(operation.get("slot", operation.get("s", 0)), 0)
        delta = as_number(operation.get("delta", operation.get("amount", 1)), 1)
        if not float(delta).is_integer():
            raise ValueError("Local translation delta must be an integer.")
        delta *= len(result[0])
        if (
            0 <= row < len(result)
            and 0 <= column < len(result[row])
            and 0 <= slot < len(result[row][column])
        ):
            if (row, column, slot) in locks:
                raise ValueError("Local translation cannot change a locked tuple.")
            target = result[row][column][slot]
            destination = target[0] if isinstance(target, list) else row
            height = target[1] if isinstance(target, list) else target
            result[row][column][slot] = [
                destination,
                as_number(height, 0) + delta,
            ]
        self.matrix = result
        return self.matrix

    def apply_permutation_cycle(self, operation, locked_coordinates=None):
        """Permute entries while preserving their absolute landing times."""
        locks = (
            self.locked_coordinates
            if locked_coordinates is None
            else locked_coordinates
        )
        cycles = operation.get("cycles", [])
        result = self.clone_matrix()
        if not isinstance(cycles, list):
            return self.matrix
        # If cycles is really 1 cycle, convert it to cycles
        if (
            len(cycles) >= 2
            and all(
                isinstance(point, list) and len(point) in (2, 3)
                for point in cycles
            )
            and all(
                is_non_negative_integer(value)
                for point in cycles
                for value in point
            )
        ):
            cycles = [cycles]
        for cycle in cycles:
            if not isinstance(cycle, list) or len(cycle) < 2:
                continue
            points = [coordinate(entry) for entry in cycle]
            if not all(self.valid_coordinate(point) for point in points):
                continue
            if any(tuple(point) in locks for point in points):
                raise ValueError("Permutation cannot involve locked tuples.")
            values = []
            for point in points:
                value = copy.deepcopy(result[point[0]][point[1]][point[2]])
                if not isinstance(value, list) or len(value) < 2:
                    value = [point[0], as_number(value, 0)]
                values.append({
                    "destination": value[0],
                    "absolute_time": point[1] + as_number(value[1], 0),
                })
            for index, point in enumerate(points):
                target = points[(index + 1) % len(points)]
                value = values[index]
                result[target[0]][target[1]][target[2]] = [
                    value["destination"],
                    value["absolute_time"] - target[1],
                ]
        self.matrix = result
        return self.matrix

    def apply_row_translation(self, operation, locked_coordinates=None):
        """Rotate unlocked tuples in a row and adjust each wrapped tuple by a period."""
        locks = (
            self.locked_coordinates
            if locked_coordinates is None
            else locked_coordinates
        )
        row = as_index(operation.get("row", operation.get("r", 0)), 0)
        delta = as_number(operation.get("delta", operation.get("amount", 1)), 1)
        if not float(delta).is_integer():
            raise ValueError("Row translation delta must be an integer.")
        if row < 0 or row >= len(self.matrix):
            raise ValueError(f"Row translation row is out of range: {row}.")

        result = self.clone_matrix()
        translation = MHN(matrix=result, locked_coordinates=locks)
        direction = 1 if delta > 0 else -1
        steps = abs(int(delta))
        for slot in range(
            max((len(column) for column in result[row]), default=0)
        ):
            columns = [
                column
                for column in range(len(result[row]))
                if slot < len(result[row][column])
                and (row, column, slot) not in locks
            ]
            if not columns:
                continue
            complete_cycles, remaining_steps = divmod(steps, len(columns))
            if complete_cycles:
                for column in columns:
                    result = translation.apply_local_translation(
                        {
                            "row": row,
                            "col": column,
                            "slot": slot,
                            "delta": direction * complete_cycles,
                        }
                    )
                    translation.matrix = result
            for _ in range(remaining_steps):
                cycle = [
                    [row, column, slot]
                    for column in sorted(
                        columns,
                        reverse=direction > 0,
                    )
                ]
                translation.matrix = result
                result = translation.apply_permutation_cycle({"cycles": [cycle]})
                wrapped_column = (
                    max(columns) if direction > 0 else min(columns)
                )
                result = translation.apply_local_translation(
                    {
                        "row": row,
                        "col": wrapped_column,
                        "slot": slot,
                        "delta": direction,
                    }
                )
                translation.matrix = result
        self.matrix = result
        return self.matrix




def __getattr__(name):
    if name == "MHNCalculator":
        from calculator import MHNCalculator

        return MHNCalculator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
