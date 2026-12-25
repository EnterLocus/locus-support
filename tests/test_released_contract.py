"""Fields added in Locus 2.0.2 that the public checks must accept."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import cloud_sea_contract  # noqa: E402


def require(condition, message):
    if not condition:
        raise ValueError(message)


class ReleasedContractTests(unittest.TestCase):
    def check(self, cumulus):
        cloud_sea_contract.validate_definition(
            {'version': 1, 'altitudeMeters': -40, 'reliefMeters': 30, 'windMetersPerSecond': 5,
             'windTowardDegrees': 0, 'cumulus': cumulus}, require)

    def test_storm_towers(self):
        self.check({'growthProgress': 0.4, 'growthSpeed': 1})
        for invalid in ({}, {'growthProgress': 0.4}, {'growthProgress': 2, 'growthSpeed': 1}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.check(invalid)


if __name__ == '__main__':
    unittest.main()
