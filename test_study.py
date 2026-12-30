import tarfile
from pathlib import Path
import unittest

import numpy as np

import study


class AssignmentTests(unittest.TestCase):
    def test_primary_anchor_and_shift(self):
        neg, pos = dict(ci_low=-.5, ci_high=-.1), dict(ci_low=.1, ci_high=.5)
        self.assertEqual(study.verdict(neg, pos, pos), "Supported")
        self.assertEqual(study.verdict(neg, neg, pos), "Weakened")
        self.assertEqual(study.verdict(pos, pos, pos), "Inconclusive")
        self.assertEqual(study.verdict(neg, pos, dict(ci_low=0)), "Inconclusive")

    def test_repeated_or_reordered_public_labels(self):
        member = tarfile.TarInfo("GSM123_T1-RNA.txt.gz")
        with self.assertRaises(ValueError):
            study.roster([member, member], [])
        members = [tarfile.TarInfo(f"GSM{t * 100 + n}_{role}{n}-RNA.txt.gz")
                   for n in range(1, 73) for t, role in enumerate(study.TISSUES)]
        with self.assertRaisesRegex(ValueError, "sample order"):
            study.roster(members, [m.name.split("_")[0] for m in members[:95]])

    def test_assignment_uses_fixed_denominator(self):
        draws = np.tile(np.arange(3), (8, 1))
        counts = np.tile([[3., 3., 4.], [1., 1., 3.]], (3, 1))
        scales = np.tile([2e6, 1e6], 3)
        results, (a, b, c) = study.assignment(counts, scales, draws)
        self.assertEqual(results["effects"]["overlap"]["higher_to_lower"], 3)
        np.testing.assert_allclose(a, np.log2(2.5 / 2))
        np.testing.assert_equal(a, b)
        np.testing.assert_allclose(c, np.log2(3 / 4))
        self.assertEqual(results["verdict"], "Inconclusive")

    def test_frozen_count_shape(self):
        path = Path(__file__).parent / "inputs" / "counts.csv"
        counts = study.reconstructed_counts(path, 47)
        self.assertEqual(counts.shape, (94, 3))
        self.assertTrue((counts[:, 0] > 0).all())
        with self.assertRaises(ValueError):
            study.reconstructed_counts(path, 46)

    def test_tie_is_distinct_from_sign_change(self):
        x = np.array([-1., 0., 1.])
        summary = study.effect(x, np.array([1., 1., -1.]), np.array([[0, 1, 2], [2, 2, 1]]))
        self.assertEqual(summary["tied"], 1)
        self.assertEqual(summary["higher_to_lower"], 1)
        self.assertEqual(summary["lower_to_higher"], 1)
