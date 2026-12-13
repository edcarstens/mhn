"""Request and payload calculator for MHN patterns."""

import copy
import json
from urllib.parse import parse_qs

from mhn import (
    HELP_DOCUMENTATION,
    MHN,
    as_index,
    as_number,
    is_non_negative_integer,
    lcm,
    read_destination,
)


def coordinate_key(point):
    if (
        not isinstance(point, list)
        or len(point) not in (2, 3)
        or not all(is_non_negative_integer(value) for value in point)
    ):
        raise ValueError(
            "Permutation coordinates must contain non-negative integer indices."
        )
    return tuple(point + [0] * (3 - len(point)))


def analyze_state_sequence(state_sequence):
    """Classify states using the project's ground-state definition."""
    if state_sequence is None:
        return None

    ground_state_indices = []
    for state_index, state in enumerate(state_sequence):
        if state.is_ground_state():
            ground_state_indices.append(state_index)

    return {
        "groundStateIndices": ground_state_indices,
        "groundStateLabels": [
            "S0'" if index == len(state_sequence) - 1 else f"S{index}"
            for index in ground_state_indices
        ],
        "isExcitedStatePattern": not ground_state_indices,
    }


def expand_row_translation(operation, cols, mux_max, locked_coordinates):
    row = as_index(operation.get("row", operation.get("r", 0)), 0)
    delta = as_number(operation.get("delta", operation.get("amount", 1)), 1)
    if not float(delta).is_integer():
        raise ValueError("Row translation delta must be an integer.")
    if row < 0:
        raise ValueError(f"Row translation row is out of range: {row}.")

    direction = 1 if delta > 0 else -1
    steps = abs(int(delta))
    expanded = []
    for slot in range(mux_max):
        columns = [
            column
            for column in range(cols)
            if (row, column, slot) not in locked_coordinates
        ]
        if not columns:
            continue
        complete_cycles, remaining_steps = divmod(steps, len(columns))
        if complete_cycles:
            expanded.extend(
                {
                    "op": "local",
                    "row": row,
                    "col": column,
                    "slot": slot,
                    "delta": direction * complete_cycles,
                }
                for column in columns
            )
        for _ in range(remaining_steps):
            cycle = [
                [row, column, slot]
                for column in sorted(columns, reverse=direction > 0)
            ]
            expanded.append({"op": "permute", "cycles": [cycle]})
            expanded.append({
                "op": "local",
                "row": row,
                "col": max(columns) if direction > 0 else min(columns),
                "slot": slot,
                "delta": direction,
            })
    return expanded


def _compact_payload(payload):
    simplified = copy.deepcopy(payload)
    operations = simplified.get("ops", [])
    if not isinstance(operations, list):
        return simplified

    expanded_operations = []
    current_rows = max(as_index(simplified.get("rows", 1), 1), 1)
    current_cols = max(as_index(simplified.get("cols", 1), 1), 1)
    current_mux_max = max(as_index(simplified.get("muxMax", 1), 1), 1)
    locked_coordinates = set()
    for operation in operations:
        if not isinstance(operation, dict):
            expanded_operations.append(operation)
            continue
        operation_type = operation.get("op", operation.get("type", operation.get("kind")))
        if operation_type == "slowFast":
            setup = MHNCalculator(current_rows, current_cols, current_mux_max)
            setup.apply_slow_fast(operation)
            current_rows, current_cols, current_mux_max = (
                setup.rows,
                setup.cols,
                setup.muxMax,
            )
            locked_coordinates = (
                setup.locked_tuples()
                if operation.get("lockNoThrows", False)
                else set()
            )
            expanded_operations.append(operation)
        elif operation_type in ("MHN_Rhythm", "mhnRhythm", "mhn_rhythm"):
            setup = MHNCalculator(current_rows, current_cols, current_mux_max)
            setup.apply_mhn_rhythm(operation, simplified)
            current_rows, current_cols, current_mux_max = (
                setup.rows,
                setup.cols,
                setup.muxMax,
            )
            locked_coordinates = (
                setup.locked_tuples()
                if operation.get("lockNoThrows", False)
                else set()
            )
            expanded_operations.append(operation)
        elif operation_type in ("rowTranslation", "rowTranslate"):
            expanded_operations.extend(
                expand_row_translation(
                    operation,
                    current_cols,
                    current_mux_max,
                    locked_coordinates,
                )
            )
        else:
            expanded_operations.append(operation)

    original_at_current = {}
    local_operations = {}
    other_operations = []

    def ensure_coordinate(point):
        current = coordinate_key(point)
        original_at_current.setdefault(current, current)
        return current

    for operation in expanded_operations:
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

        if operation_type in (
            "permute",
            "permutation",
            "permuteCycle",
            "permutationCycle",
        ):
            cycles = operation.get("cycles", [])
            if not isinstance(cycles, list):
                raise ValueError("Cannot simplify a permutation without cycles.")
            if (
                len(cycles) >= 2
                and all(isinstance(point, list) and len(point) in (2, 3) for point in cycles)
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
                points = [ensure_coordinate(point) for point in cycle]
                values = [original_at_current[point] for point in points]
                for index, point in enumerate(points):
                    original_at_current[points[(index + 1) % len(points)]] = values[index]
            continue

        other_operations.append(operation)

    if len(other_operations) > 1:
        raise ValueError(
            "Compaction supports at most one setup operation plus "
            "local translations and permutations."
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

    combined_locals = [
        operation
        for operation in local_operations.values()
        if operation["delta"] != 0
    ]
    simplified["ops"] = other_operations + combined_locals
    if combined_cycles:
        simplified["ops"].append({"op": "permute", "cycles": combined_cycles})
    return simplified



class MHNCalculator:
    """Calculate MHN matrices from explicit JSON payloads.

    The calculator uses top-level ``rows``, ``cols``, ``muxMax``, and ``ops``
    fields. ``calculate`` starts with a fresh matrix; direct operation methods
    update the calculator's current matrix.
    """

    def __init__(self, rows=1, cols=3, muxMax=1):
        self.mhn = MHN(rows, cols, muxMax)

    @property
    def rows(self):
        return self.mhn.rows

    @rows.setter
    def rows(self, value):
        self.mhn.rows = value

    @property
    def cols(self):
        return self.mhn.cols

    @cols.setter
    def cols(self, value):
        self.mhn.cols = value

    @property
    def muxMax(self):
        return self.mhn.muxMax

    @muxMax.setter
    def muxMax(self, value):
        self.mhn.muxMax = value

    @property
    def matrix(self):
        return self.mhn.matrix

    @matrix.setter
    def matrix(self, value):
        self.mhn.matrix = value
        self.mhn.rows = len(value)
        self.mhn.cols = len(value[0]) if value else 0
        self.mhn.muxMax = max(
            (len(column) for row in value for column in row),
            default=0,
        )

    @property
    def locked_coordinates(self):
        return self.mhn.locked_coordinates

    @locked_coordinates.setter
    def locked_coordinates(self, value):
        self.mhn.locked_coordinates = value

    def build_matrix(self):
        return self.mhn.build_matrix()

    def clone_matrix(self, matrix=None):
        return copy.deepcopy(self.matrix if matrix is None else matrix)

    def sum_throws(self):
        total = 0
        for row in self.matrix:
            for column in row:
                for value in column:
                    pair = value if isinstance(value, list) else [0, value]
                    height = as_number(pair[1] if len(pair) > 1 else 0, 0)
                    if height != 0:
                        total += height
        return total

    def evaluate_validity(self, period):
        total = self.sum_throws()
        objects = total / period
        integer_count = objects.is_integer()
        outgoing = [0] * len(self.matrix)
        incoming = [0] * len(self.matrix)
        has_explicit_destinations = False

        for row_index, row in enumerate(self.matrix):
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
                        if 0 <= destination < len(self.matrix):
                            incoming[destination] += 1

        row_balance = (
            all(
                count == incoming[index]
                for index, count in enumerate(outgoing)
            )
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
                {
                    "outgoingByRow": outgoing,
                    "incomingByRow": incoming,
                    "balanced": row_balance,
                }
                if has_explicit_destinations
                else {
                    "note": (
                        "Explicit destination rows are not available for scalar-only entries; "
                        "only total-count validation is possible."
                    )
                }
            ),
        }

    def apply_cyclic(self, operation, locked_coordinates=None):
        if locked_coordinates is None:
            locked_coordinates = self.locked_coordinates
        result = self.clone_matrix()
        rows, cols = len(self.matrix), len(self.matrix[0])
        shift = int(
            as_number(operation.get("shift", operation.get("amount", 1)), 1)
        )
        shift %= cols
        row_value = operation.get("row")
        row_indices = (
            range(rows)
            if row_value is None or row_value == "all"
            else [as_index(row_value, 0)]
        )
        direction = operation.get("direction") == "left"
        for row_index in row_indices:
            if not 0 <= row_index < rows:
                continue
            if shift and any(
                point[0] == row_index for point in locked_coordinates
            ):
                raise ValueError(
                    f"Cyclic operation cannot change locked tuples in row {row_index}."
                )
            for column in range(cols):
                source = (column + shift if direction else column - shift) % cols
                result[row_index][column] = self.clone_matrix(
                    self.matrix[row_index][source]
                )
        self.matrix = result
        return self.matrix

    def apply_global_translation(self, delta, locked_coordinates=None):
        if locked_coordinates is None:
            locked_coordinates = self.locked_coordinates
        if delta and locked_coordinates:
            raise ValueError("Global translation cannot change locked tuples.")
        result = self.clone_matrix()
        for row_index, row in enumerate(result):
            for column in row:
                for slot, current in enumerate(column):
                    target = current[0] if isinstance(current, list) else row_index
                    height = current[1] if isinstance(current, list) else current
                    column[slot] = [target, as_number(height, 0) + delta]
        self.matrix = result
        return self.matrix

    def apply_permutation_cycle(self, operation, locked_coordinates=None):
        return self.mhn.apply_permutation_cycle(
            operation, locked_coordinates
        )

    def apply_local_translation(self, operation, locked_coordinates=None):
        return self.mhn.apply_local_translation(
            operation,
            locked_coordinates,
        )

    def apply_row_translation(self, operation, locked_coordinates=None):
        return self.mhn.apply_row_translation(
            operation,
            locked_coordinates,
        )

    def apply_mhn_rhythm(self, operation, payload=None):
        return self.mhn.apply_mhn_rhythm(operation, payload)

    def locked_tuples(self):
        return self.mhn.locked_tuples()

    def apply_slow_fast(self, operation):
        row_specs = operation.get("rows")
        legacy = not isinstance(row_specs, list) or not row_specs
        if legacy:
            row_specs = [
                {
                    "row": 0,
                    "name": "A",
                    "count": operation.get("aCount", 4),
                    "syncBeat": operation.get("syncBeat", 0),
                },
                {
                    "row": 1,
                    "name": "B",
                    "count": operation.get("bCount", 5),
                    "syncBeat": operation.get("syncBeat", 0),
                },
            ]
        normalized = []
        for index, spec in enumerate(row_specs):
            spec = spec if isinstance(spec, dict) else {}
            normalized.append({
                "row": as_index(spec.get("row", spec.get("index", index)), index),
                "count": as_index(
                    spec.get("count", spec.get("beats", spec.get("value", 1))),
                    1,
                ),
                "syncBeat": as_number(
                    spec.get("syncBeat", spec.get("phase", spec.get("startBeat", 0))),
                    0,
                ),
                "destination": as_index(
                    spec.get(
                        "destination",
                        spec.get("dest", spec.get("row", spec.get("index", index))),
                    ),
                    index,
                ),
                "objects": spec.get("objects", spec.get("total", spec.get("objectCount"))),
            })
        period = 1
        for spec in normalized:
            period = lcm(period, spec["count"] or 1)
        cols = self.cols or period
        if cols < period or cols % period != 0:
            raise ValueError(
                f"Column count must be a positive multiple of the slow-fast LCM ({period})."
            )
        rows = max(
            as_index(operation.get("rows", len(normalized)), len(normalized))
            if not isinstance(operation.get("rows"), list)
            else len(normalized),
            len(normalized),
        )
        self.rows, self.cols, self.muxMax = rows, cols, 1
        self.build_matrix()
        total_objects = as_number(
            operation.get("objects", operation.get("total", 3)), 3
        )
        default_row_objects = total_objects / len(normalized)
        for spec in normalized:
            row = spec["row"]
            if not 0 <= row < self.rows:
                continue
            count = spec["count"] or 1
            if self.cols % count != 0:
                raise ValueError(
                    "Column count must be divisible by each slow-fast count "
                    f"({count})."
                )
            interval = self.cols // count
            phase = as_index(spec["syncBeat"], 0) % interval
            row_objects = (
                as_number(spec["objects"], default_row_objects)
                if spec["objects"] is not None
                else (total_objects if legacy else default_row_objects)
            )
            height = interval * row_objects
            for beat in range(phase, self.cols, interval):
                self.matrix[row][beat][0] = [spec["destination"], height]
        return self.matrix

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

    def apply_operation(self, operation, locked_coordinates=None, payload=None):
        """Apply one operation to an MHN matrix.

        :param operation: Operation dictionary.
        :return: The transformed matrix.
        :raises ValueError: If the operation is unsupported or invalid.
        """
        operation = operation if isinstance(operation, dict) else {}
        op = operation.get("op", operation.get("type", operation.get("kind")))
        if op in ("cyclic", "phaseShift"):
            return self.apply_cyclic(operation, locked_coordinates)
        if op == "global":
            return self.apply_global_translation(
                as_number(operation.get("delta", operation.get("amount", 1)), 1),
                locked_coordinates,
            )
        if op == "local":
            return self.apply_local_translation(operation, locked_coordinates)
        if op in ("rowTranslation", "rowTranslate"):
            return self.apply_row_translation(operation, locked_coordinates)
        if op in ("permute", "permutation", "permuteCycle", "permutationCycle"):
            return self.apply_permutation_cycle(operation, locked_coordinates)
        if op in ("MHN_Rhythm", "mhnRhythm", "mhn_rhythm"):
            return self.apply_mhn_rhythm(operation, payload)
        if op == "compact":
            return self.matrix
        if op == "slowFast":
            matrix = self.apply_slow_fast(operation)
            self.locked_coordinates = (
                self.locked_tuples()
                if operation.get("lockNoThrows", False)
                else set()
            )
            return matrix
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
        self.rows, self.cols, self.muxMax = rows, cols, mux_max
        self.build_matrix()
        locked_coordinates = set()
        rhythm_details = None
        for operation in operations:
            operation_type = (
                operation.get("op", operation.get("type", operation.get("kind")))
                if isinstance(operation, dict)
                else None
            )
            operation_result = self.apply_operation(
                operation,
                None if operation_type == "slowFast" else locked_coordinates,
                payload,
            )
            if operation_type == "slowFast":
                locked_coordinates = (
                    self.locked_tuples()
                    if operation.get("lockNoThrows", False)
                    else set()
                )
            elif operation_type in ("MHN_Rhythm", "mhnRhythm", "mhn_rhythm"):
                rhythm_details = operation_result
                locked_coordinates = (
                    self.locked_tuples()
                    if operation.get("lockNoThrows", False)
                    else set()
                )
        self.locked_coordinates = locked_coordinates
        rows, cols, mux_max = self.rows, self.cols, self.muxMax
        matrix = self.matrix
        period = len(matrix[0]) if matrix else cols
        result = self.evaluate_validity(period)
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
                "totalThrows": self.sum_throws(),
                "objectCount": result["objects"],
            },
        }
        state_sequence_supported = (
            result["integerCount"] and result["rowBalance"] is not False
        )
        if state_sequence_supported:
            for row_index, row in enumerate(matrix):
                for column in row:
                    for value in column:
                        pair = value if isinstance(value, list) else [row_index, value]
                        height = as_number(pair[1] if len(pair) > 1 else 0, 0)
                        destination = read_destination(value, row_index)
                        if (
                            height < 0
                            or not height.is_integer()
                            or (
                                height != 0
                                and (
                                    not isinstance(destination, (int, float))
                                    or not float(destination).is_integer()
                                    or not 0 <= int(destination) < rows
                                )
                            )
                        ):
                            state_sequence_supported = False
                            break
                    if not state_sequence_supported:
                        break
                if not state_sequence_supported:
                    break
        state_sequence = (
            self.mhn.find_state_sequence() if state_sequence_supported else None
        )
        response["stateSequence"] = (
            [
                [
                    [
                        len(slot) if isinstance(slot, list) else slot
                        for slot in row
                    ]
                    for row in state.state
                ]
                for state in state_sequence
            ]
            if state_sequence is not None
            else None
        )
        response["stateAnalysis"] = analyze_state_sequence(state_sequence)
        response["stateBalls"] = (
            copy.deepcopy([state.state for state in state_sequence])
            if state_sequence is not None
            else None
        )
        response["rowNames"] = self.row_names_for_operations(operations, rows)
        response["lockedTuples"] = [
            list(point) for point in sorted(locked_coordinates)
        ]
        if rhythm_details is not None:
            response["rhythm"] = rhythm_details["rhythm"]
            response["rhythmEncoding"] = rhythm_details["rhythmEncoding"]
            response["mhnIn"] = rhythm_details["mhnIn"]
            response["mhnOut"] = rhythm_details["mhnOut"]
        if compact_requested:
            response["compactedPayload"] = payload
        return response
