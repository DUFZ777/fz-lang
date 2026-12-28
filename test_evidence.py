# SPDX-License-Identifier: Apache-2.0
"""Check that the published tables, outputs and replay corpus stay consistent."""
import hashlib
import json
import statistics
import unittest

from benchmark import HERE, reference_inputs


class Evidence(unittest.TestCase):
    def test_native_records(self):
        intel, amd = [json.loads((HERE / f).read_text()) for f in ("measurements.json","amd.json")]
        self.assertEqual(list(intel["cases"]), list(amd["cases"]))
        for work, base, size, steps, seeds in reference_inputs():
            key = work + "_" + str(base)
            ref, other = intel["cases"][key], amd["cases"][key]
            self.assertEqual(ref["outputs_sha256"], other["outputs_sha256"], key)
            self.assertEqual(hashlib.sha256(bytes(steps)+bytes(seeds)).hexdigest(), other["inputs_sha256"])
            for case in (ref, other):
                self.assertEqual(size, case["queries"])
                self.assertEqual(len(case["order"]),21)
                for order in case["order"]:
                    self.assertCountEqual(order,case["samples_ns"].keys())
                for fn, raw in case["samples_ns"].items():
                    self.assertEqual(len(raw),21)
                    self.assertGreater(min(raw),0)
                    median = statistics.median(raw)/(size*case["passes"][fn])
                    self.assertEqual(round(median,4),case["median_ns_per_query"][fn])

    def test_bank_records(self):
        a,b = [json.loads((HERE / f).read_text()) for f in ("batch.json","batch-amd.json")]
        for field in ("seeds","results","words_per_round","rounds_per_query"):
            self.assertEqual(a[field],b[field])
        for record in (a,b):
            times = record["median_ns_per_query"]
            for fn, samples in record["samples_ns"].items():
                self.assertEqual(len(samples),21)
                self.assertEqual(statistics.median(samples)/(len(record["seeds"])*record["passes"][fn]),
                                 times[fn])
            self.assertAlmostEqual(times["scalar"]/times["batch"],record["ratio"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
