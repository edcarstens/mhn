import unittest

import server


class RowTranslationTests(unittest.TestCase):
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

        response = server.normalize_request(
            {**payload, "simplifyPermutations": True}
        )

        self.assertEqual(response["matrix"], server.normalize_request(payload)["matrix"])
        self.assertIn("simplifiedPayload", response)
        self.assertEqual(
            response["simplifiedPayload"]["ops"][0]["op"], "slowFast"
        )


class SlowFastTests(unittest.TestCase):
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

        response = server.normalize_request(payload)

        self.assertEqual(response["period"], 6)
        self.assertEqual(response["rowNames"], ["AL", "AR"])
        self.assertEqual(
            [entry[0][1] for entry in response["matrix"][0]],
            [2, 0, 2, 0, 2, 0],
        )
        self.assertEqual(
            [entry[0][1] for entry in response["matrix"][1]],
            [0, 4, 0, 4, 0, 4],
        )
        self.assertEqual(
            [entry[0][0] for entry in response["matrix"][1]],
            [1, 1, 1, 1, 1, 1],
        )
        self.assertEqual(response["matrix"][1][1][0][0], 1)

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
            server.normalize_request(payload)


if __name__ == "__main__":
    unittest.main()
