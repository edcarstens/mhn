import unittest

import calculator as calculator_module
import mhn
import server


def build_matrix(rows, cols, mux_max):
    return mhn.MHNCalculator(rows, cols, mux_max).matrix


def _apply_matrix_operation(matrix, method_name, operation, locked_coordinates=None):
    calculator = mhn.MHNCalculator(
        len(matrix),
        len(matrix[0]),
        len(matrix[0][0]),
    )
    calculator.matrix = matrix
    return getattr(calculator, method_name)(operation, locked_coordinates)


def apply_row_translation(matrix, operation, locked_coordinates=None):
    return _apply_matrix_operation(
        matrix, "apply_row_translation", operation, locked_coordinates
    )


def apply_local_translation(matrix, operation, locked_coordinates=None):
    return _apply_matrix_operation(
        matrix, "apply_local_translation", operation, locked_coordinates
    )


def apply_permutation_cycle(matrix, operation, locked_coordinates=None):
    return _apply_matrix_operation(
        matrix, "apply_permutation_cycle", operation, locked_coordinates
    )


class DirectOperationTests(unittest.TestCase):
    def test_cyclic_operation_updates_instance_matrix(self):
        calculator = mhn.MHNCalculator(rows=1, cols=3, muxMax=1)
        calculator.matrix[0] = [[[0, 1]], [[0, 2]], [[0, 3]]]
        original = calculator.matrix

        matrix = calculator.apply_cyclic({"row": 0, "shift": 1})

        self.assertIs(matrix, calculator.matrix)
        self.assertEqual(
            [cell[0] for cell in calculator.matrix[0]],
            [[0, 3], [0, 1], [0, 2]],
        )
        self.assertEqual(
            [cell[0] for cell in original[0]],
            [[0, 1], [0, 2], [0, 3]],
        )

    def test_global_translation_updates_instance_matrix(self):
        calculator = mhn.MHNCalculator(rows=1, cols=2, muxMax=1)
        calculator.matrix[0][0][0] = [0, 2]
        calculator.matrix[0][1][0] = [0, 3]
        original = calculator.matrix

        matrix = calculator.apply_global_translation(4)

        self.assertIs(matrix, calculator.matrix)
        self.assertEqual(
            [cell[0] for cell in calculator.matrix[0]],
            [[0, 6], [0, 7]],
        )
        self.assertEqual([cell[0] for cell in original[0]], [[0, 2], [0, 3]])


class RowTranslationTests(unittest.TestCase):
    def test_mhn_object_owns_row_translation_operation(self):
        matrix = build_matrix(1, 3, 1)
        matrix[0][0][0] = [0, 3]
        matrix[0][1][0] = [0, 2]
        matrix[0][2][0] = [0, 4]
        mhn_object = mhn.MHN(matrix=matrix)

        result = mhn_object.apply_row_translation(
            {"row": 0, "delta": 1}
        )

        self.assertIs(result, mhn_object.matrix)
        self.assertEqual(
            [cell[0] for cell in mhn_object.matrix[0]],
            [[0, 3], [0, 5], [0, 4]],
        )

    def test_instance_operation_updates_its_matrix(self):
        calculator = mhn.MHNCalculator(rows=1, cols=3, muxMax=1)
        calculator.matrix[0][0][0] = [0, 3]
        calculator.matrix[0][1][0] = [0, 2]
        calculator.matrix[0][2][0] = [0, 4]

        matrix = calculator.apply_row_translation(
            {"row": 0, "delta": 1}
        )

        self.assertIs(matrix, calculator.matrix)
        self.assertEqual(
            [entry[0] for entry in calculator.matrix[0]],
            [[0, 3], [0, 5], [0, 4]],
        )

    def test_matrix_placeholders_target_their_source_row(self):
        matrix = build_matrix(2, 1, 1)

        self.assertEqual(matrix[0][0][0], [0, 0])
        self.assertEqual(matrix[1][0][0], [1, 0])

    def test_positive_translation_updates_zero_entries_and_keeps_row_destination(self):
        matrix = build_matrix(3, 2, 2)
        matrix[2][0][0] = [2, 4]
        matrix[2][1][1] = [2, 0]

        translated = apply_row_translation(
            matrix, {"row": 2, "delta": 1}
        )

        self.assertEqual(translated[2][0][0], [2, 1])
        self.assertEqual(translated[2][0][1], [2, 1])
        self.assertEqual(translated[2][1][0], [2, 5])
        self.assertEqual(translated[2][1][1], [2, 1])
        self.assertEqual(matrix[2][0][0], [2, 4])

    def test_translation_preserves_cross_row_destinations(self):
        matrix = build_matrix(2, 2, 1)
        matrix[0][0][0] = [1, 6]

        translated = apply_row_translation(
            matrix, {"row": 0, "delta": 1}
        )

        self.assertEqual(translated[0][1][0], [1, 7])

    def test_negative_translation_is_inverse_on_a_fully_unlocked_row(self):
        matrix = build_matrix(1, 3, 1)
        matrix[0][0][0] = [0, 3]
        matrix[0][1][0] = [0, 2]
        matrix[0][2][0] = [0, 4]

        translated = apply_row_translation(matrix, {"row": 0, "delta": 1})
        restored = apply_row_translation(
            translated, {"row": 0, "delta": -1}
        )

        self.assertEqual([entry[0] for entry in translated[0]], [[0, 3], [0, 5], [0, 4]])
        self.assertEqual(restored, matrix)

    def test_large_delta_matches_repeated_single_steps_with_locked_columns(self):
        matrix = build_matrix(1, 4, 1)
        matrix[0][0][0] = [0, 7]
        matrix[0][2][0] = [0, 5]
        locks = {(0, 1, 0), (0, 3, 0)}

        repeated = matrix
        for _ in range(5):
            repeated = apply_row_translation(
                repeated, {"row": 0, "delta": 1}, locks
            )
        combined = apply_row_translation(
            matrix, {"row": 0, "delta": 5}, locks
        )

        self.assertEqual(combined, repeated)

    def test_translation_requires_integer_delta(self):
        matrix = build_matrix(1, 1, 1)

        with self.assertRaisesRegex(ValueError, "must be an integer"):
            apply_row_translation(matrix, {"row": 0, "delta": 0.5})

    def test_local_translation_requires_integer_delta(self):
        matrix = build_matrix(1, 1, 1)

        with self.assertRaisesRegex(ValueError, "must be an integer"):
            apply_local_translation(matrix, {"row": 0, "delta": 0.5})


class PermutationTests(unittest.TestCase):
    def test_mhn_object_owns_permutation_operation(self):
        matrix = build_matrix(1, 3, 1)
        matrix[0][0][0] = [0, 2]
        matrix[0][1][0] = [0, 3]
        matrix[0][2][0] = [0, 4]
        mhn_object = mhn.MHN(matrix=matrix)

        result = mhn_object.apply_permutation_cycle(
            {"cycles": [[0, 0], [0, 1], [0, 2]]}
        )

        self.assertIs(result, mhn_object.matrix)
        self.assertEqual(
            [cell[0] for cell in mhn_object.matrix[0]],
            [[0, 6], [0, 1], [0, 2]],
        )

    def test_permutation_indices_must_be_non_negative_integers(self):
        for invalid_index in (0.0, -1, True):
            with self.subTest(invalid_index=invalid_index):
                calculator = mhn.MHN(rows=1, cols=2, muxMax=1)
                with self.assertRaisesRegex(ValueError, "non-negative integer"):
                    calculator.apply_permutation_cycle(
                        {
                            "cycles": [
                                [invalid_index, 0],
                                [0, 1],
                            ]
                        }
                    )

                with self.assertRaisesRegex(ValueError, "non-negative integer"):
                    mhn.MHNCalculator.compact_payload(
                        {
                            "rows": 1,
                            "cols": 2,
                            "ops": [
                                {
                                    "op": "permute",
                                    "cycles": [
                                        [invalid_index, 0],
                                        [0, 1],
                                    ],
                                }
                            ],
                        }
                    )

    def test_permutation_preserves_absolute_landing_time(self):
        matrix = build_matrix(2, 4, 1)
        matrix[0][1][0] = [0, 5]
        matrix[1][3][0] = [1, 2]

        permuted = apply_permutation_cycle(
            matrix,
            {"cycles": [[0, 1], [1, 3]]},
        )

        self.assertEqual(permuted[0][1][0], [1, 4])
        self.assertEqual(permuted[1][3][0], [0, 3])

    def test_three_entry_cycle_moves_values_in_cycle_order(self):
        matrix = build_matrix(1, 3, 1)
        matrix[0][0][0] = [0, 2]
        matrix[0][1][0] = [0, 3]
        matrix[0][2][0] = [0, 4]

        permuted = apply_permutation_cycle(
            matrix,
            {"cycles": [[0, 0], [0, 1], [0, 2]]},
        )

        self.assertEqual(permuted[0][0][0], [0, 6])
        self.assertEqual(permuted[0][1][0], [0, 1])
        self.assertEqual(permuted[0][2][0], [0, 2])

    def test_simplification_preserves_result(self):
        payload = {
            "rows": 2,
            "cols": 4,
            "muxMax": 1,
            "ops": [
                {
                    "op": "slowFast",
                    "rows": [
                        {"row": 0, "count": 2, "objects": 1},
                        {"row": 1, "count": 2, "objects": 1},
                    ],
                    "objects": 2,
                },
                {"op": "permute", "cycles": [[0, 0], [1, 2]]},
                {"op": "local", "row": 1, "col": 2, "delta": 1},
            ],
        }

        response = mhn.MHNCalculator().calculate(
            {**payload, "compact": True}
        )

        self.assertEqual(
            response["matrix"], mhn.MHNCalculator().calculate(payload)["matrix"]
        )
        self.assertIn("compactedPayload", response)
        self.assertEqual(
            response["compactedPayload"]["ops"][0]["op"], "slowFast"
        )

    def test_compaction_expands_and_combines_row_translation_sequence(self):
        payload = {
            "rows": 1,
            "cols": 3,
            "muxMax": 1,
            "ops": [
                {
                    "op": "slowFast",
                    "rows": [{"count": 3, "objects": 1}],
                    "objects": 1,
                },
                {"op": "rowTranslation", "row": 0, "delta": 1},
                {"op": "rowTranslate", "row": 0, "delta": 2},
            ],
        }

        response = mhn.MHNCalculator().calculate(
            {**payload, "compact": True}
        )

        expected = mhn.MHNCalculator().calculate(payload)
        self.assertEqual(response["matrix"], expected["matrix"])
        self.assertFalse(
            any(
                operation.get("op") in ("rowTranslation", "rowTranslate")
                for operation in response["compactedPayload"]["ops"]
            )
        )

    def test_compaction_expands_row_translations_without_setup(self):
        payload = {
            "rows": 1,
            "cols": 3,
            "muxMax": 1,
            "ops": [
                {"op": "rowTranslation", "row": 0, "delta": 1},
                {"op": "rowTranslation", "row": 0, "delta": 1},
            ],
        }
        response = mhn.MHNCalculator().calculate(
            {**payload, "compact": True}
        )

        expected = mhn.MHNCalculator().calculate(payload)
        self.assertEqual(response["matrix"], expected["matrix"])
        self.assertFalse(
            any(
                operation.get("op") in ("rowTranslation", "rowTranslate")
                for operation in response["compactedPayload"]["ops"]
            )
        )

    def test_compaction_expands_row_translation_around_locked_tuples(self):
        payload = {
            "rows": 1,
            "cols": 4,
            "muxMax": 1,
            "ops": [
                {
                    "op": "slowFast",
                    "rows": [{"count": 2, "objects": 1}],
                    "objects": 1,
                    "lockNoThrows": True,
                },
                {"op": "rowTranslation", "row": 0, "delta": 1},
                {"op": "rowTranslation", "row": 0, "delta": 1},
            ],
        }
        response = mhn.MHNCalculator().calculate(
            {**payload, "compact": True}
        )
        expected = mhn.MHNCalculator().calculate(payload)

        self.assertEqual(response["matrix"], expected["matrix"])
        self.assertEqual(response["lockedTuples"], [[0, 1, 0], [0, 3, 0]])
        self.assertFalse(
            any(
                operation.get("op") in ("rowTranslation", "rowTranslate")
                for operation in response["compactedPayload"]["ops"]
            )
        )
        self.assertTrue(
            all(
                coordinate not in ([0, 1, 0], [0, 3, 0])
                for operation in response["compactedPayload"]["ops"]
                if operation.get("op") == "permute"
                for cycle in operation["cycles"]
                for coordinate in cycle
            )
        )

    def test_local_translation_from_empty_row_keeps_source_destination(self):
        response = mhn.MHNCalculator().calculate(
            {
                "rows": 2,
                "cols": 2,
                "ops": [{"op": "local", "row": 1, "col": 0, "delta": 1}],
            }
        )

        self.assertEqual(response["matrix"][1][0][0], [1, 2])


class SlowFastTests(unittest.TestCase):
    def test_instance_slow_fast_updates_matrix_and_dimensions(self):
        calculator = mhn.MHNCalculator(rows=1, cols=6, muxMax=2)

        matrix = calculator.apply_slow_fast(
            {
                "rows": [{"row": 0, "count": 2, "objects": 1}],
                "objects": 1,
            }
        )

        self.assertIs(matrix, calculator.matrix)
        self.assertEqual((calculator.rows, calculator.cols, calculator.muxMax), (1, 6, 1))
        self.assertEqual(
            [cell[0] for cell in calculator.matrix[0]],
            [[0, 3], [0, 0], [0, 0], [0, 3], [0, 0], [0, 0]],
        )

    def test_instance_slow_fast_operation_tracks_locked_tuples(self):
        calculator = mhn.MHNCalculator(rows=1, cols=4, muxMax=1)
        calculator.apply_operation(
            {
                "op": "slowFast",
                "rows": [{"row": 0, "count": 2, "objects": 1}],
                "objects": 1,
                "lockNoThrows": True,
            }
        )

        with self.assertRaisesRegex(ValueError, "locked"):
            calculator.apply_operation(
                {"op": "local", "row": 0, "col": 1, "delta": 1}
            )

    def test_slow_fast_leaves_no_throw_tuples_unlocked_by_default(self):
        response = mhn.MHNCalculator().calculate(
            {
                "rows": 1,
                "cols": 4,
                "ops": [
                    {
                        "op": "slowFast",
                        "rows": [{"count": 2, "objects": 1}],
                        "objects": 1,
                    },
                    {"op": "permute", "cycles": [[0, 0], [0, 1]]},
                ],
            }
        )

        self.assertEqual(response["lockedTuples"], [])

    def test_slow_fast_locks_no_throw_tuples(self):
        response = mhn.MHNCalculator().calculate(
            {
                "rows": 1,
                "cols": 4,
                "ops": [
                    {
                        "op": "slowFast",
                        "rows": [{"count": 2, "objects": 1}],
                        "objects": 1,
                        "lockNoThrows": True,
                    }
                ],
            }
        )

        self.assertEqual(response["lockedTuples"], [[0, 1, 0], [0, 3, 0]])

    def test_locked_tuples_reject_translations_and_permutations(self):
        setup = {
            "op": "slowFast",
            "rows": [{"count": 2, "objects": 1}],
            "objects": 1,
            "lockNoThrows": True,
        }
        operations = [
            {"op": "local", "row": 0, "col": 1, "delta": 1},
            {"op": "global", "delta": 1},
            {"op": "permute", "cycles": [[0, 0], [0, 1]]},
            {"op": "cyclic", "row": 0, "shift": 1},
        ]
        for operation in operations:
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(ValueError, "locked"):
                    mhn.MHNCalculator().calculate(
                        {
                            "rows": 1,
                            "cols": 4,
                            "ops": [setup, operation],
                        }
                    )

    def test_row_translation_skips_locked_tuples_and_keeps_cross_row_destination(self):
        response = mhn.MHNCalculator().calculate(
            {
                "rows": 2,
                "cols": 4,
                "ops": [
                    {
                        "op": "slowFast",
                        "rows": [
                            {"row": 0, "count": 2, "objects": 1, "destination": 1},
                            {"row": 1, "count": 2, "objects": 1},
                        ],
                        "lockNoThrows": True,
                    },
                    {"op": "rowTranslation", "row": 0, "delta": 1},
                ],
            }
        )

        matrix = response["matrix"]
        self.assertEqual(matrix[0][1][0], [0, 0])
        self.assertEqual(matrix[0][3][0], [0, 0])
        self.assertEqual([matrix[0][column][0] for column in (0, 2)], [[1, 4], [1, 4]])

    def test_row_translation_inverse_restores_slow_fast_active_throws(self):
        setup = {
            "op": "slowFast",
            "rows": [{"count": 2, "objects": 1}],
            "objects": 1,
            "lockNoThrows": True,
        }
        original = mhn.MHNCalculator().calculate(
            {"rows": 1, "cols": 4, "ops": [setup]}
        )["matrix"]
        response = mhn.MHNCalculator().calculate(
            {
                "rows": 1,
                "cols": 4,
                "ops": [
                    setup,
                    {"op": "rowTranslation", "row": 0, "delta": 1},
                    {"op": "rowTranslation", "row": 0, "delta": -1},
                ],
            }
        )

        self.assertEqual(response["matrix"], original)

    def test_payload_uses_only_top_level_dimensions_and_operations(self):
        payload = {
            "size": {"rows": 9, "cols": 9, "muxMax": 9},
            "mhn": {"rows": 8, "cols": 8, "muxMax": 8},
            "rows": 2,
            "cols": 6,
            "muxMax": 1,
            "ops": [],
            "instructions": [
                {"op": "global", "delta": 99},
            ],
        }

        rows, cols, mux_max, operations = mhn.MHNCalculator().canonicalize_payload(payload)

        self.assertEqual((rows, cols, mux_max), (2, 6, 1))
        self.assertEqual(operations, [])

    def test_requested_multiple_of_lcm_preserves_columns_names_and_sync_beats(self):
        payload = {
            "rows": 2,
            "cols": 6,
            "muxMax": 1,
            "ops": [
                {
                    "op": "slowFast",
                    "rows": [
                        {"name": "AL", "count": 2, "syncBeat": 0, "objects": 1},
                        {"name": "AR", "count": 2, "syncBeat": 1, "objects": 2},
                    ],
                    "objects": 3,
                }
            ],
        }

        response = mhn.MHNCalculator().calculate(payload)

        self.assertEqual(response["period"], 6)
        self.assertEqual(response["rowNames"], ["AL", "AR"])
        self.assertEqual(
            [entry[0][1] for entry in response["matrix"][0]],
            [3, 0, 0, 3, 0, 0],
        )
        self.assertEqual(
            [entry[0][1] for entry in response["matrix"][1]],
            [0, 6, 0, 0, 6, 0],
        )
        self.assertEqual(
            [entry[0][0] for entry in response["matrix"][1]],
            [1, 1, 1, 1, 1, 1],
        )
        self.assertEqual(response["matrix"][1][1][0][0], 1)

    def test_slow_fast_counts_are_throws_per_period(self):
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
                }
            ],
        }

        matrix = mhn.MHNCalculator().calculate(payload)["matrix"]

        self.assertEqual(
            [entry[0][1] for entry in matrix[0]],
            [15, 0, 0, 0, 0, 15, 0, 0, 0, 0, 15, 0, 0, 0, 0, 15, 0, 0, 0, 0, 15, 0, 0, 0, 0, 15, 0, 0, 0, 0],
        )
        self.assertEqual(
            [entry[0][1] for entry in matrix[1]],
            [18, 0, 0, 0, 0, 0, 18, 0, 0, 0, 0, 0, 18, 0, 0, 0, 0, 0, 18, 0, 0, 0, 0, 0, 18, 0, 0, 0, 0, 0],
        )
        self.assertEqual(
            [beat for beat, cell in enumerate(matrix[2]) if cell[0][1] != 0],
            [3, 9, 15, 21, 27],
        )
        self.assertTrue(all(matrix[2][beat][0] == [2, 18] for beat in [3, 9, 15, 21, 27]))

    def test_requested_columns_must_be_multiple_of_lcm(self):
        payload = {
            "rows": 2,
            "cols": 3,
            "ops": [
                {
                    "op": "slowFast",
                    "rows": [
                        {"count": 2, "objects": 1},
                        {"count": 2, "objects": 1},
                    ],
                }
            ],
        }

        with self.assertRaisesRegex(ValueError, "multiple of the slow-fast LCM"):
            mhn.MHNCalculator().calculate(payload)


class MHNCalculatorTests(unittest.TestCase):
    def test_calculator_class_matches_module_api(self):
        self.assertIs(calculator_module.MHNCalculator, mhn.MHNCalculator)
        self.assertIs(server.MHNCalculator, mhn.MHNCalculator)
        self.assertIsInstance(calculator_module.MHNCalculator().mhn, mhn.MHN)
        payload = {
            "rows": 1,
            "cols": 2,
            "muxMax": 1,
            "ops": [{"op": "local", "row": 0, "col": 0, "delta": 1}],
        }

        calculator = mhn.MHNCalculator()

        self.assertEqual(calculator.calculate(payload), mhn.MHNCalculator().calculate(payload))

    def test_flask_api_and_static_routes(self):
        client = server.app.test_client()

        health = client.get("/hello")
        page = client.get("/")
        mhn_file = client.get("/test.mhn")
        result = client.post(
            "/api",
            json={"rows": 1, "cols": 2, "muxMax": 1, "ops": []},
        )

        self.assertEqual(health.status_code, 200)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(mhn_file.status_code, 200)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.get_json()["period"], 2)

    def test_pattern_and_template_library_routes(self):
        client = server.app.test_client()

        patterns = client.get("/api/library/patterns")
        templates = client.get("/api/library/templates")
        unknown = client.get("/api/library/unknown")

        self.assertEqual(patterns.status_code, 200)
        self.assertIn("ABC_2ct_3ct_feed.mhn", patterns.get_json()["files"])
        self.assertEqual(templates.status_code, 200)
        self.assertLessEqual(
            {
                "ABC_6.2.mhn",
                "ABC_6.mhn",
                "slow-fast_3ct_4ct_AB_6.mhn",
            },
            set(templates.get_json()["files"]),
        )
        self.assertEqual(unknown.status_code, 404)

    def test_help_post_operation_returns_documentation_dict(self):
        client = server.app.test_client()

        direct = client.post("/api", json={"op": "help"})
        nested = client.post("/api", json={"ops": [{"op": "help"}]})

        self.assertEqual(direct.status_code, 200)
        self.assertEqual(nested.status_code, 200)
        self.assertEqual(direct.get_json(), nested.get_json())
        self.assertEqual(direct.get_json()["service"], "MHN Calculator")
        self.assertIn("slowFast", direct.get_json()["operations"])


if __name__ == "__main__":
    unittest.main()
