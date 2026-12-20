
import unittest

from weight_validation import validate_weight


class TestWeightValidation(unittest.TestCase):

    def validate(self, **changes):

        params = {
            "action": "BORROW",
            "expected_weight": 450.0,
            "weight_before": 1200.0,
            "weight_after": 750.0,
            "stable": True
        }

        params.update(changes)

        return validate_weight(**params)

    def test_successful_borrow(self):

        self.assertEqual(
            self.validate(),
            "WEIGHT_VERIFIED"
        )

    def test_successful_return(self):

        self.assertEqual(
            self.validate(
                action="RETURN",
                weight_before=750,
                weight_after=1200
            ),
            "WEIGHT_VERIFIED"
        )

    def test_acceptable_tolerance(self):

        for after in (730, 770):

            with self.subTest(after=after):

                self.assertEqual(
                    self.validate(weight_after=after),
                    "WEIGHT_VERIFIED"
                )

    def test_weight_mismatch(self):

        self.assertEqual(
            self.validate(weight_after=950),
            "WEIGHT_MISMATCH"
        )

    def test_wrong_weight_direction(self):

        self.assertEqual(
            self.validate(weight_after=1650),
            "WRONG_WEIGHT_DIRECTION"
        )

        self.assertEqual(
            self.validate(action="RETURN"),
            "WRONG_WEIGHT_DIRECTION"
        )

    def test_no_weight_change(self):

        self.assertEqual(
            self.validate(weight_after=1200),
            "NO_WEIGHT_CHANGE"
        )

    def test_invalid_sensor_values(self):

        invalid_values = (
            None,
            "450",
            float("nan"),
            float("inf"),
            -10,
            True
        )

        for value in invalid_values:

            with self.subTest(value=value):

                self.assertEqual(
                    self.validate(weight_before=value),
                    "INVALID_WEIGHT_READING"
                )

                self.assertEqual(
                    self.validate(weight_after=value),
                    "INVALID_WEIGHT_READING"
                )

    def test_invalid_expected_weight(self):

        for value in (0, -450, None, float("nan")):

            with self.subTest(value=value):

                self.assertEqual(
                    self.validate(expected_weight=value),
                    "INVALID_EXPECTED_WEIGHT"
                )

    def test_unstable_weight(self):

        self.assertEqual(
            self.validate(stable=False),
            "UNSTABLE_WEIGHT"
        )

    def test_invalid_action(self):

        self.assertEqual(
            self.validate(action="DELETE"),
            "INVALID_ACTION"
        )

    def test_small_equipment_tolerance(self):

        self.assertEqual(
            self.validate(
                expected_weight=50,
                weight_before=500,
                weight_after=440
            ),
            "WEIGHT_MISMATCH"
        )

        self.assertEqual(
            self.validate(
                expected_weight=50,
                weight_before=500,
                weight_after=445
            ),
            "WEIGHT_VERIFIED"
        )

    def test_invalid_stability_value(self):

        self.assertEqual(
            self.validate(stable="true"),
            "UNSTABLE_WEIGHT"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
