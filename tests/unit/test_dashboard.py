"""Keep explanatory copy and the historical confusion table tied to the saved study."""

import json
import re
import unittest
from pathlib import Path


class DashboardStudy(unittest.TestCase):
    def test_committed_snapshot(self):
        study = json.loads(Path("experiments/verification-held-out.json").read_bytes())
        metrics = study["variants"]["hybrid"]
        page = Path("web/src/index.html").read_text("utf8")
        self.assertIn(f"in {metrics['totals']['correct']} cases", page)
        self.assertIn(f"abstained on {metrics['classes']['insufficient']['predicted']}", page)
        order = ["support", "contradiction", "insufficient", "conflict"]
        for reference in order[:3]:
            row = page.split(f'<th scope="row">{reference.title()}</th>')[1].split("</tr>")[0]
            self.assertEqual(
                [int(x) for x in re.findall(r"<td>(\d+)</td>", row)],
                [metrics["confusion"][reference][x] for x in order],
            )
        self.assertEqual(study["sample_count"], 300)
        self.assertEqual(
            study["experiment_id"],
            json.loads(Path("experiments/retrieval-held-out.json").read_bytes())["experiment_id"],
        )
