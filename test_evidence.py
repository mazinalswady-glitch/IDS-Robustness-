import contextlib
import csv
import io
import itertools
import tempfile
import unittest
from pathlib import Path
import evidence_audit as ea


class TestAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, ea, "OUT", ea.OUT)
        ea.OUT = Path(tmp.name)

    def test_tables(self):
        with contextlib.redirect_stdout(io.StringIO()):
            ea.audit(ea.extract())
        with (ea.OUT/"interaction_bounds.csv").open() as f:
            a = [row for row in csv.DictReader(f) if row["metric"]=="macro_f1"]
        self.assertEqual(len(a),24)
        self.assertEqual(sum(float(r["holm_upper"])<.05 for r in a),7)
        self.assertEqual(sum(float(r["p_upper"])<.05/192 for r in a),4)
        self.assertTrue(all(float(r["lower_outer"])<=float(r["D"])<=float(r["upper_outer"]) for r in a))
        with (ea.OUT/"operating_audit.csv").open() as f:
            rows={r["condition"]:r for r in csv.DictReader(f)}
        self.assertEqual(rows["interarrival"]["sum_tp"],"3")
        self.assertEqual(rows["flags"]["all_benign"],"12")

    def test_tail(self):
        for t,p in [(0,1),(ea.T,.05),(3.10580651553928,.01)]:
            self.assertAlmostEqual(ea.p11(t),p,places=8)

    def test_holm(self):
        a=[[p,None] for p in [.0001,.001,.001]+[1.]*21]
        ea.holm(a)
        self.assertAlmostEqual(a[0][-1],.0024)
        self.assertAlmostEqual(a[2][-1],.023)
        self.assertEqual(a[-1][-1],1.)

    def test_synthetic_pairing_and_rejection(self):
        file=ea.OUT/"fixture.csv"
        with file.open("w",newline="") as f:
            w=csv.writer(f)
            w.writerow("component method family control metric seed semantic comparator difference".split())
            for d,m,g,c,i in itertools.product(["expanded_RT","Thursday"],ea.MODELS,
                      ["activity","flags","payload","interarrival"],["uniform","importance","importance_correlation"],range(12)):
                x=(i+1)/100 if m==ea.MODELS[0] else .01
                w.writerow([d,m,g,c,"macro_f1",i,.5+x,.5,x])
        ea.by_seed(file)
        with (ea.OUT/"interaction_paired.csv").open() as f:
            a=list(csv.DictReader(f))
        self.assertEqual(len(a),24)
        self.assertAlmostEqual(float(a[0]["D"]),.055)
        lines=file.read_text().splitlines()
        for bad in [lines[:-1],lines+[lines[1]]]:
            file.write_text("\n".join(bad))
            with self.assertRaises(ValueError):ea.by_seed(file)


if __name__=="__main__":unittest.main()
