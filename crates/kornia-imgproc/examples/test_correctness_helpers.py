import contextlib
import io
import unittest
from types import SimpleNamespace

import numpy as np
from correctness_helpers import FAIL, INFO, PASS, oracle_banner, ramp, report


class TestCorrectnessHelpers(unittest.TestCase):
    def test_oracle_banner_prints_each_module_name_and_version(self):
        cv2 = SimpleNamespace(__name__="cv2", __version__="4.10.0")
        numpy = SimpleNamespace(__name__="numpy", __version__="2.1.0")
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            oracle_banner(cv2, numpy)

        self.assertEqual(output.getvalue(), "Oracles: cv2 4.10.0, numpy 2.1.0\n")

    def test_ramp_is_deterministic_and_matches_expected_values(self):
        expected = np.array([0.0, 0.25, 0.5, 0.75, 1.0], dtype=np.float32)

        first = ramp(5)
        second = ramp(5)

        np.testing.assert_array_equal(first, expected)
        np.testing.assert_array_equal(first, second)
        self.assertEqual(first.dtype, np.float32)

    def test_ramp_for_single_element_keeps_existing_behavior(self):
        np.testing.assert_array_equal(
            ramp(1),
            np.array([0.0], dtype=np.float32),
        )

    def test_report_passes_at_tolerance_and_fails_above_tolerance(self):
        reference = np.zeros((2, 2), dtype=np.float32)
        within_tolerance = np.full((2, 2), 0.125, dtype=np.float32)
        beyond_tolerance = np.full((2, 2), 0.25, dtype=np.float32)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            passed = report("within", within_tolerance, reference, 0.125)
            failed = report("beyond", beyond_tolerance, reference, 0.125)

        self.assertTrue(passed)
        self.assertFalse(failed)
        self.assertIn(PASS, output.getvalue())
        self.assertIn(FAIL, output.getvalue())

    def test_report_only_does_not_fail(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            passed = report(
                "report only",
                np.ones((2, 2), dtype=np.float32),
                np.zeros((2, 2), dtype=np.float32),
                None,
            )

        self.assertTrue(passed)
        self.assertIn(INFO, output.getvalue())
        self.assertIn("(report only)", output.getvalue())

    def test_report_rejects_mismatched_shapes(self):
        with self.assertRaisesRegex(ValueError, "Shape mismatch"):
            report(
                "mismatched",
                np.zeros((2, 2), dtype=np.float32),
                np.zeros((4,), dtype=np.float32),
                0.0,
            )

    def test_report_rejects_empty_outputs(self):
        with self.assertRaisesRegex(ValueError, "Empty output"):
            report(
                "empty",
                np.zeros((0, 0), dtype=np.float32),
                np.zeros((0, 0), dtype=np.float32),
                0.0,
            )

    def test_interior_only_rejects_empty_interior(self):
        with self.assertRaisesRegex(ValueError, "Interior is empty"):
            report(
                "tiny",
                np.zeros((2, 2), dtype=np.float32),
                np.zeros((2, 2), dtype=np.float32),
                0.0,
                interior_only=True,
            )

    def test_interior_only_ignores_border_but_checks_interior(self):
        reference = np.zeros((10, 10), dtype=np.float32)
        border_difference = reference.copy()
        border_difference[0, :] = 1.0
        border_difference[-1, :] = 1.0
        border_difference[:, 0] = 1.0
        border_difference[:, -1] = 1.0

        interior_difference = border_difference.copy()
        interior_difference[5, 5] = 1.0

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            border_passed = report(
                "interior border",
                border_difference,
                reference,
                0.0,
                interior_only=True,
            )
            interior_passed = report(
                "interior pixel",
                interior_difference,
                reference,
                0.0,
                interior_only=True,
            )

        self.assertTrue(border_passed)
        self.assertFalse(interior_passed)
        self.assertIn("(interior)", output.getvalue())


if __name__ == "__main__":
    unittest.main()