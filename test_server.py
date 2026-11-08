import unittest

import server


class RowTranslationTests(unittest.TestCase):
    def test_matrix_placeholders_target_their_source_row(self):
        matrix = server.build_matrix(2, 1, 1)

        self.assertEqual(matrix[0][0][0], [0, 0])
        self.assertEqual(matrix[1][0][0], [1, 0])

    def test_positive_translation_updates_zero_entries_and_keeps_row_destination(self):
        matrix = server.build_matrix(3, 2, 2)
        matrix[2][0][0] = [2, 4]
        matrix[2][1][1] = [2, 0]

        translated = server.apply_row_translation(
            matrix, {"row": 2, "delta": 1}
        )

        self.assertEqual(translated[2][0][0], [2, 5])
        self.assertEqual(translated[2][0][1], [2, 1])
        self.assertEqual(translated[2][1][0], [2, 1])
        self.assertEqual(translated[2][1][1], [2, 1])
        self.assertEqual(matrix[2][0][0], [2, 4])

    def test_translation_rewrites_destination_for_nonzero_entries(self):
        matrix = server.build_matrix(2, 1, 1)
        matrix[0][0][0] = [0, 6]

        translated = server.apply_row_translation(
            matrix, {"row": 0, "delta": -1}
        )

        self.assertEqual(translated[0][0][0], [0, 5])

    def test_translation_rejects_non_self_contained_row(self):
        matrix = server.build_matrix(2, 1, 1)
        matrix[0][0][0] = [1, 6]

        with self.assertRaisesRegex(ValueError, "not self-contained"):
            server.apply_row_translation(matrix, {"row": 0, "delta": 1})

    def test_translation_requires_integer_delta(self):
        matrix = server.build_matrix(1, 1, 1)

        with self.assertRaisesRegex(ValueError, "must be an integer"):
            server.apply_row_translation(matrix, {"row": 0, "delta": 0.5})

    def test_local_translation_requires_integer_delta(self):
        matrix = server.build_matrix(1, 1, 1)

        with self.assertRaisesRegex(ValueError, "must be an integer"):
            server.apply_local_translation(matrix, {"row": 0, "delta": 0.5})


class PermutationTests(unittest.TestCase):
    def test_permutation_preserves_absolute_landing_time(self):
        matrix = server.build_matrix(2, 4, 1)
        matrix[0][1][0] = [0, 5]
        matrix[1][3][0] = [1, 2]

        permuted = server.apply_permutation_cycle(
            matrix,
            {"cycles": [[0, 1], [1, 3]]},
        )

        self.assertEqual(permuted[0][1][0], [1, 4])
        self.assertEqual(permuted[1][3][0], [0, 3])

    def test_three_entry_cycle_moves_values_in_cycle_order(self):
        matrix = server.build_matrix(1, 3, 1)
        matrix[0][0][0] = [0, 2]
        matrix[0][1][0] = [0, 3]
        matrix[0][2][0] = [0, 4]

        permuted = server.apply_permutation_cycle(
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
                {"op": "permute", "cycles": [[0, 0], [1, 1]]},
                {"op": "local", "row": 1, "col": 1, "delta": 1},
            ],
        }

        response = server.MHNCalculator().calculate(
            {**payload, "compact": True}
        )

        self.assertEqual(
            response["matrix"], server.MHNCalculator().calculate(payload)["matrix"]
        )
        self.assertIn("compactedPayload", response)
        self.assertEqual(
            response["compactedPayload"]["ops"][0]["op"], "slowFast"
        )

    def test_compaction_combines_row_translation_deltas(self):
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

        response = server.MHNCalculator().calculate(
            {**payload, "compact": True}
        )

        compact_operations = response["compactedPayload"]["ops"]
        row_translations = [
            operation
            for operation in compact_operations
            if operation.get("op") == "rowTranslation"
        ]
        self.assertEqual(len(row_translations), 1)
        self.assertEqual(row_translations[0]["delta"], 3)

    def test_compaction_allows_no_setup_operation(self):
        response = server.MHNCalculator().calculate(
            {
                "rows": 1,
                "cols": 3,
                "muxMax": 1,
                "ops": [
                    {"op": "rowTranslation", "row": 0, "delta": 1},
                    {"op": "rowTranslation", "row": 0, "delta": 1},
                ],
                "compact": True,
            }
        )

        self.assertEqual(
            response["compactedPayload"]["ops"],
            [{"op": "rowTranslation", "row": 0, "delta": 2}],
        )

    def test_local_translation_from_empty_row_keeps_source_destination(self):
        response = server.MHNCalculator().calculate(
            {
                "rows": 2,
                "cols": 2,
                "ops": [{"op": "local", "row": 1, "col": 0, "delta": 1}],
            }
        )

        self.assertEqual(response["matrix"][1][0][0], [1, 2])


class SlowFastTests(unittest.TestCase):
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

        rows, cols, mux_max, operations = server.MHNCalculator().canonicalize_payload(payload)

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

        response = server.MHNCalculator().calculate(payload)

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

        matrix = server.MHNCalculator().calculate(payload)["matrix"]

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
            server.MHNCalculator().calculate(payload)


class MHNCalculatorTests(unittest.TestCase):
    def test_calculator_class_matches_module_api(self):
        payload = {
            "rows": 1,
            "cols": 2,
            "muxMax": 1,
            "ops": [{"op": "local", "row": 0, "col": 0, "delta": 1}],
        }

        calculator = server.MHNCalculator()

        self.assertEqual(calculator.calculate(payload), server.MHNCalculator().calculate(payload))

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
        self.assertEqual(templates.get_json()["files"], ["ABC6.mhn"])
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
