"""HTTP service and calculation engine for Multi-Hand Notation patterns."""

import copy
import json
import math
import os
from pathlib import Path
from urllib.parse import parse_qs

from flask import Flask, jsonify, request, send_from_directory


PORT = int(os.environ.get("PORT", "3000"))
ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)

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
            "The Result panel shows the complete server response.",
        ],
        "matrix": [
            "Click a matrix entry to select or deselect it.",
            "+ Period and - Period change the selected throw heights by one period; translation amounts must be integers.",
            "Permute cycles two or more selected entries in their selection order.",
            "When exactly one entry is selected, the controls in its row show +N and -N for the matrix period in columns and apply a local translation to that entry.",
            "Otherwise, the row +1 and -1 buttons apply an integer row translation when that row is eligible.",
            "Clear selection removes all selected entries.",
        ],
        "workflow": [
            "Undo and Redo restore changes made through the matrix controls.",
            "Compact combines repeated row and local translations and simplifies supported permutations.",
            "Load Pattern and Load Template let you choose an MHN file and calculate it.",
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
        "cyclic": {
            "request": {"op": "cyclic", "shift": 1, "direction": "right"},
            "description": "Cyclically shift a row, or all rows when row is omitted.",
            "fields": ["row", "shift", "direction"],
            "alias": "phaseShift",
        },
        "global": {
            "request": {"op": "global", "delta": 1},
            "description": "Add delta to every throw height.",
            "fields": ["delta"],
        },
        "local": {
            "request": {"op": "local", "row": 0, "col": 0, "slot": 0, "delta": 1},
            "description": "Add an integer number of periods to one selected throw.",
            "fields": ["row", "col", "slot", "delta"],
            "constraint": "delta must be an integer.",
        },
        "rowTranslation": {
            "request": {"op": "rowTranslation", "row": 0, "delta": 1},
            "description": "Translate every height in a self-contained row and set its destination to that row.",
            "fields": ["row", "delta"],
            "alias": "rowTranslate",
            "constraint": "delta must be an integer, and all nonzero throws in the row must target that same row.",
        },
        "permute": {
            "request": {"op": "permute", "cycles": [[0, 0], [1, 0]]},
            "description": "Permute matrix coordinates while preserving absolute landing beats.",
            "fields": ["cycles"],
            "aliases": ["permutation", "permuteCycle", "permutationCycle"],
        },
        "slowFast": {
            "request": {
                "op": "slowFast",
                "rows": [{"name": "A", "count": 4}, {"name": "B", "count": 5}],
                "objects": 3,
            },
            "description": "Build a slow-fast pattern. Each row specifies count, syncBeat, name, and objects.",
            "fields": ["rows", "objects", "aCount", "bCount", "syncBeat"],
            "constraint": "The requested column count must be a positive multiple of the row-count LCM.",
        },
        "compact": {
            "request": {"compact": True},
            "description": "Compact repeated row/local translations and supported permutations, then verify equivalence.",
            "fields": ["compact"],
            "constraint": "At most one setup operation plus row/local translations and permutations can be compacted.",
        },
    },
    "response": {
        "calculation": "Returns matrix, period, totals, row balance, operations, and row names.",
        "errors": "Invalid requests return HTTP 400 with an error string.",
        "matrix": "matrix[row][column][slot] is [destination_row, relative_throw_height], where destination_row is the landing row and relative_throw_height is the number of beats from the source column to the landing column.",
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


def gcd(a, b):
    return math.gcd(abs(int(a)), abs(int(b))) or 1


def lcm(a, b):
    return int(a * b / gcd(a, b))


def build_matrix(rows, cols, mux_max):
    return [
        [
            [[row, 0] for _ in range(mux_max)]
            for _ in range(cols)
        ]
        for row in range(rows)
    ]


def clone_matrix(matrix):
    return copy.deepcopy(matrix)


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


def sum_throws(matrix):
    total = 0
    for row in matrix:
        for column in row:
            for value in column:
                pair = value if isinstance(value, list) else [0, value]
                height = as_number(pair[1] if len(pair) > 1 else 0, 0)
                if height != 0:
                    total += height
    return total


def evaluate_validity(matrix, period):
    total = sum_throws(matrix)
    objects = total / period
    integer_count = objects.is_integer()
    outgoing = [0] * len(matrix)
    incoming = [0] * len(matrix)
    has_explicit_destinations = False

    for row_index, row in enumerate(matrix):
        for column in row:
            for value in column:
                pair = value if isinstance(value, list) else [row_index, value]
                height = as_number(pair[1] if len(pair) > 1 else 0, 0)
                if height == 0:
                    continue
                outgoing[row_index] += 1
                destination = read_destination(value, row_index)
                if destination != row_index or isinstance(destination, str):
                    has_explicit_destinations = True
                    if isinstance(destination, (int, float)):
                        destination = int(destination)
                        if 0 <= destination < len(matrix):
                            incoming[destination] += 1

    row_balance = (
        all(count == incoming[index] for index, count in enumerate(outgoing))
        if has_explicit_destinations
        else None
    )
    return {
        "total": total,
        "period": period,
        "objects": objects,
        "integerCount": integer_count,
        "rowBalance": row_balance,
        "valid": integer_count and (row_balance is None or row_balance),
        "flowCheck": (
            {"outgoingByRow": outgoing, "incomingByRow": incoming, "balanced": row_balance}
            if has_explicit_destinations
            else {
                "note": (
                    "Explicit destination rows are not available for scalar-only entries; "
                    "only total-count validation is possible."
                )
            }
        ),
    }


def apply_cyclic(matrix, operation):
    """Rotate matrix columns cyclically.

    :param matrix: MHN matrix to transform.
    :param operation: Operation containing optional ``shift``, ``direction``,
        and ``row`` fields.
    :return: A transformed matrix copy.
    """
    result = clone_matrix(matrix)
    rows, cols = len(matrix), len(matrix[0])
    shift = as_number(operation.get("shift", operation.get("amount", 1)), 1)
    row_value = operation.get("row")
    row_indices = range(rows) if row_value is None or row_value == "all" else [as_index(row_value, 0)]
    direction = operation.get("direction") == "left"
    for row_index in row_indices:
        if not 0 <= row_index < rows:
            continue
        for column in range(cols):
            source = (column + shift if direction else column - shift) % cols
            result[row_index][column] = clone_matrix([matrix[row_index][int(source)]])[0]
    return result


def apply_global_translation(matrix, delta):
    """Add a literal height delta to every matrix entry."""
    result = clone_matrix(matrix)
    for row_index, row in enumerate(result):
        for column in row:
            for slot, current in enumerate(column):
                target = current[0] if isinstance(current, list) else row_index
                height = current[1] if isinstance(current, list) else current
                column[slot] = [target, as_number(height, 0) + delta]
    return result


def coordinate(entry):
    values = entry if isinstance(entry, list) else [entry]
    values = [as_index(value, -1) for value in values]
    return (values + [0, 0])[:3]


def valid_coordinate(matrix, point):
    row, column, slot = point
    return (
        0 <= row < len(matrix)
        and 0 <= column < len(matrix[row])
        and 0 <= slot < len(matrix[row][column])
    )


def apply_permutation_cycle(matrix, operation):
    """Permute entries while preserving their absolute landing times."""
    cycles = operation.get("cycles", operation.get("permutation", []))
    result = clone_matrix(matrix)
    if not isinstance(cycles, list):
        return result
    if (
        len(cycles) >= 2
        and all(isinstance(point, list) and len(point) in (2, 3) for point in cycles)
        and all(isinstance(value, (int, float)) for point in cycles for value in point)
    ):
        cycles = [cycles]
    for cycle in cycles:
        if not isinstance(cycle, list) or len(cycle) < 2:
            continue
        points = [coordinate(entry) for entry in cycle]
        if not all(valid_coordinate(result, point) for point in points):
            continue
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
    return result


def apply_local_translation(matrix, operation):
    """Translate one throw by one matrix period per delta."""
    result = clone_matrix(matrix)
    row = as_index(operation.get("row", operation.get("r", 0)), 0)
    column = as_index(operation.get("col", operation.get("c", 0)), 0)
    slot = as_index(operation.get("slot", operation.get("s", 0)), 0)
    delta = as_number(operation.get("delta", operation.get("amount", 1)), 1)
    if not float(delta).is_integer():
        raise ValueError("Local translation delta must be an integer.")
    delta *= len(result[0])
    if 0 <= row < len(result) and 0 <= column < len(result[row]) and 0 <= slot < len(result[row][column]):
        target = result[row][column][slot]
        destination = target[0] if isinstance(target, list) else row
        height = target[1] if isinstance(target, list) else target
        result[row][column][slot] = [destination, as_number(height, 0) + delta]
    return result


def apply_row_translation(matrix, operation):
    """Translate every entry in a legal self-contained row.

    :raises ValueError: If the row or integer delta is invalid, or the row
        contains a throw targeting another row.
    """
    row = as_index(operation.get("row", operation.get("r", 0)), 0)
    delta = as_number(operation.get("delta", operation.get("amount", 1)), 1)
    if not float(delta).is_integer():
        raise ValueError("Row translation delta must be an integer.")
    if row < 0 or row >= len(matrix):
        raise ValueError(f"Row translation row is out of range: {row}.")

    result = clone_matrix(matrix)
    for column in result[row]:
        for value in column:
            pair = value if isinstance(value, list) else [row, value]
            height = as_number(pair[1] if len(pair) > 1 else 0, 0)
            if height != 0 and pair[0] != row:
                raise ValueError(
                    f"Row {row} is not self-contained; row translation is not legal."
                )
    for column in result[row]:
        for slot, value in enumerate(column):
            pair = value if isinstance(value, list) else [row, value]
            height = as_number(pair[1] if len(pair) > 1 else 0, 0)
            column[slot] = [row, height + delta]
    return result


def apply_slow_fast(operation, requested_cols=None):
    """Construct a slow-fast matrix from row specifications."""
    row_specs = operation.get("rows")
    legacy = not isinstance(row_specs, list) or not row_specs
    if legacy:
        row_specs = [
            {"row": 0, "name": "A", "count": operation.get("aCount", 4), "syncBeat": operation.get("syncBeat", 0)},
            {"row": 1, "name": "B", "count": operation.get("bCount", 5), "syncBeat": operation.get("syncBeat", 0)},
        ]
    normalized = []
    for index, spec in enumerate(row_specs):
        spec = spec if isinstance(spec, dict) else {}
        normalized.append({
            "row": as_index(spec.get("row", spec.get("index", index)), index),
            "count": as_index(spec.get("count", spec.get("beats", spec.get("value", 1))), 1),
            "syncBeat": as_number(spec.get("syncBeat", spec.get("phase", spec.get("startBeat", 0))), 0),
            "destination": as_index(
                spec.get("destination", spec.get("dest", spec.get("row", spec.get("index", index)))),
                index,
            ),
            "objects": spec.get("objects", spec.get("total", spec.get("objectCount"))),
        })
    period = 1
    for spec in normalized:
        period = lcm(period, spec["count"] or 1)
    cols = requested_cols or period
    if cols < period or cols % period != 0:
        raise ValueError(
            f"Column count must be a positive multiple of the slow-fast LCM ({period})."
        )
    effective_rows = max(
        as_index(operation.get("rows", len(normalized)), len(normalized))
        if not isinstance(operation.get("rows"), list)
        else len(normalized),
        len(normalized),
    )
    matrix = build_matrix(effective_rows, cols, 1)
    total_objects = as_number(operation.get("objects", operation.get("total", 3)), 3)
    default_row_objects = total_objects / len(normalized)
    for spec in normalized:
        row = spec["row"]
        if not 0 <= row < effective_rows:
            continue
        count = spec["count"] or 1
        if cols % count != 0:
            raise ValueError(
                f"Column count must be divisible by each slow-fast count ({count})."
            )
        interval = cols // count
        phase = as_index(spec["syncBeat"], 0) % interval
        row_objects = (
            as_number(spec["objects"], default_row_objects)
            if spec["objects"] is not None
            else (total_objects if legacy else default_row_objects)
        )
        height = interval * row_objects
        for beat in range(phase, cols, interval):
            matrix[row][beat][0] = [spec["destination"], height]
    return matrix, cols, total_objects


def coordinate_key(point):
    values = list(point) if isinstance(point, list) else [point]
    values += [0] * (3 - len(values))
    return tuple(as_index(value, 0) for value in values[:3])


def _compact_payload(payload):
    simplified = copy.deepcopy(payload)
    operations = simplified.get("ops", [])
    if not isinstance(operations, list):
        return simplified

    original_at_current = {}
    local_operations = {}
    row_operations = {}
    other_operations = []

    def ensure_coordinate(point):
        current = coordinate_key(point)
        original_at_current.setdefault(current, current)
        return current

    for operation in operations:
        if not isinstance(operation, dict):
            other_operations.append(operation)
            continue
        operation_type = operation.get("op", operation.get("type", operation.get("kind")))
        if operation_type == "local":
            current = [
                operation.get("row", operation.get("r", 0)),
                operation.get("col", operation.get("c", 0)),
                operation.get("slot", operation.get("s", 0)),
            ]
            original = original_at_current[ensure_coordinate(current)]
            delta = as_number(
                operation.get("delta", operation.get("amount", 1)),
                1,
            )
            if original not in local_operations:
                local = copy.deepcopy(operation)
                local["row"], local["col"], local["slot"] = original
                local["delta"] = 0
                local.pop("amount", None)
                local_operations[original] = local
            local_operations[original]["delta"] += delta
            continue

        if operation_type in ("rowTranslation", "rowTranslate"):
            row = as_index(operation.get("row", operation.get("r", 0)), 0)
            delta = as_number(
                operation.get("delta", operation.get("amount", 1)),
                1,
            )
            if row not in row_operations:
                row_operation = copy.deepcopy(operation)
                row_operation["op"] = "rowTranslation"
                row_operation["row"] = row
                row_operation["delta"] = 0
                row_operation.pop("r", None)
                row_operation.pop("amount", None)
                row_operations[row] = row_operation
            row_operations[row]["delta"] += delta
            continue

        if operation_type in (
            "permute",
            "permutation",
            "permuteCycle",
            "permutationCycle",
        ):
            cycles = operation.get("cycles", operation.get("permutation", []))
            if not isinstance(cycles, list):
                raise ValueError("Cannot simplify a permutation without cycles.")
            if (
                len(cycles) >= 2
                and all(isinstance(point, list) and len(point) in (2, 3) for point in cycles)
                and all(isinstance(value, (int, float)) for point in cycles for value in point)
            ):
                cycles = [cycles]
            for cycle in cycles:
                if not isinstance(cycle, list) or len(cycle) < 2:
                    continue
                points = [ensure_coordinate(point) for point in cycle]
                values = [original_at_current[point] for point in points]
                for index, point in enumerate(points):
                    original_at_current[points[(index + 1) % len(points)]] = values[index]
            continue

        other_operations.append(operation)

    if len(other_operations) > 1 or (
        operations and not original_at_current and not row_operations
    ):
        raise ValueError(
            "Compaction supports at most one setup operation plus "
            "row/local translations, and permutations."
        )

    current_at_original = {
        original: current for current, original in original_at_current.items()
    }
    visited = set()
    combined_cycles = []
    for original in current_at_original:
        if original in visited:
            continue
        cycle = []
        current = original
        while current not in visited and current in current_at_original:
            visited.add(current)
            cycle.append(list(current))
            current = current_at_original[current]
        if len(cycle) > 1 and current == original:
            combined_cycles.append(cycle)

    combined_rows = [
        operation
        for operation in row_operations.values()
        if operation["delta"] != 0
    ]
    combined_locals = [
        operation
        for operation in local_operations.values()
        if operation["delta"] != 0
    ]
    simplified["ops"] = other_operations + combined_rows + combined_locals
    if combined_cycles:
        simplified["ops"].append({"op": "permute", "cycles": combined_cycles})
    return simplified


class MHNCalculator:
    """Calculate MHN matrices from explicit JSON payloads.

    The calculator uses top-level ``rows``, ``cols``, ``muxMax``, and ``ops``
    fields. Each operation is applied in order to a fresh matrix.
    """

    @staticmethod
    def parse_input(value):
        """Parse a JSON object or URL-encoded request value.

        :param value: Request body, query value, or already-parsed mapping.
        :return: A dictionary payload; an empty dictionary for empty input.
        :rtype: dict
        """
        if not value:
            return {}
        if isinstance(value, dict):
            return value
        text = str(value).strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            values = parse_qs(text, keep_blank_values=True)
            return {key: items[-1] for key, items in values.items()}

    @staticmethod
    def canonicalize_payload(payload):
        """Normalize the calculator's top-level payload fields.

        :param payload: Parsed request payload.
        :type payload: dict
        :return: ``(rows, cols, mux_max, operations)``.
        :rtype: tuple[int, int, int, list]
        """
        rows = as_index(payload.get("rows", 1), 1)
        cols = as_index(payload.get("cols", 1), 1)
        mux_max = as_index(payload.get("muxMax", 1), 1)
        operations = payload.get("ops", [])
        return (
            max(rows, 1),
            max(cols, 1),
            max(mux_max, 1),
            operations if isinstance(operations, list) else [],
        )

    @staticmethod
    def compact_payload(payload):
        """Compact local translations and permutations in a payload.

        :param payload: Payload containing at most one setup operation and supported
            transformation operations.
        :type payload: dict
        :return: An equivalent compact payload.
        :raises ValueError: If unsupported operations are present.
        """
        return _compact_payload(payload)

    @staticmethod
    def help():
        """Return a copy of the complete API and operation documentation."""
        return copy.deepcopy(HELP_DOCUMENTATION)

    @staticmethod
    def apply_operation(matrix, operation):
        """Apply one operation to an MHN matrix.

        :param matrix: Current matrix.
        :param operation: Operation dictionary.
        :return: The transformed matrix.
        :raises ValueError: If the operation is unsupported or invalid.
        """
        operation = operation if isinstance(operation, dict) else {}
        op = operation.get("op", operation.get("type", operation.get("kind")))
        if op in ("cyclic", "phaseShift"):
            return apply_cyclic(matrix, operation)
        if op == "global":
            return apply_global_translation(
                matrix, as_number(operation.get("delta", operation.get("amount", 1)), 1)
            )
        if op == "local":
            return apply_local_translation(matrix, operation)
        if op in ("rowTranslation", "rowTranslate"):
            return apply_row_translation(matrix, operation)
        if op in ("permute", "permutation", "permuteCycle", "permutationCycle"):
            return apply_permutation_cycle(matrix, operation)
        if op == "compact":
            return matrix
        if op == "slowFast":
            return apply_slow_fast(operation, len(matrix[0]))[0]
        raise ValueError(f"Unsupported operation: {op}")

    @staticmethod
    def row_names_for_operations(operations, rows):
        """Extract display names from slow-fast row specifications."""
        names = [chr(65 + index) for index in range(rows)]
        for operation in operations:
            if not isinstance(operation, dict) or operation.get(
                "op", operation.get("type", operation.get("kind"))
            ) != "slowFast":
                continue
            specs = operation.get("rows")
            if not isinstance(specs, list):
                continue
            for index, spec in enumerate(specs):
                if not isinstance(spec, dict) or "name" not in spec:
                    continue
                row = as_index(spec.get("row", spec.get("index", index)), index)
                if 0 <= row < rows and str(spec["name"]).strip():
                    names[row] = str(spec["name"]).strip()
        return names

    def calculate(self, input_value):
        """Calculate an MHN response from a request payload.

        :param input_value: JSON text, query text, or parsed payload.
        :return: Matrix, validation, operation, and display metadata.
        :rtype: dict
        """
        payload = self.parse_input(input_value)
        if payload.get("op") == "help":
            return self.help()
        rows, cols, mux_max, operations = self.canonicalize_payload(payload)
        if any(
            isinstance(operation, dict)
            and operation.get("op", operation.get("type", operation.get("kind"))) == "help"
            for operation in operations
        ):
            return self.help()
        compact_requested = bool(payload.get("compact", False))
        if any(
            isinstance(operation, dict)
            and operation.get("op", operation.get("type", operation.get("kind")))
            == "compact"
            for operation in operations
        ):
            compact_requested = True
            operations = [
                operation
                for operation in operations
                if not (
                    isinstance(operation, dict)
                    and operation.get("op", operation.get("type", operation.get("kind")))
                    == "compact"
                )
            ]
        original_result = None
        if compact_requested:
            original_payload = copy.deepcopy(payload)
            original_payload["ops"] = operations
            original_payload.pop("compact", None)
            original_result = self.calculate(original_payload)
            payload = self.compact_payload({**payload, "ops": operations})
            payload.pop("compact", None)
            rows, cols, mux_max, operations = self.canonicalize_payload(payload)
        matrix = build_matrix(rows, cols, mux_max)
        for operation in operations:
            matrix = self.apply_operation(matrix, operation)
        period = len(matrix[0]) if matrix else cols
        result = evaluate_validity(matrix, period)
        if (
            original_result is not None
            and (
                original_result["matrix"] != matrix
                or original_result["period"] != period
            )
        ):
            raise ValueError(
                "Compaction failed equivalence verification; "
                "the original and compact matrices differ."
            )
        response = {
            "rows": rows,
            "cols": cols,
            "muxMax": mux_max,
            "matrix": matrix,
            "period": period,
            "total": result["total"],
            "objects": result["objects"],
            "integerCount": result["integerCount"],
            "rowBalance": result["rowBalance"],
            "operations": operations,
            "summary": {
                "mode": "MHN",
                "period": period,
                "totalThrows": sum_throws(matrix),
                "objectCount": result["objects"],
            },
        }
        response["rowNames"] = self.row_names_for_operations(operations, rows)
        if compact_requested:
            response["compactedPayload"] = payload
        return response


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
