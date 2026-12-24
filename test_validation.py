"""Fabricated inputs only. No test fixture is part of the paper."""
import tempfile
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
import validate_ciciot as v


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.x=np.random.default_rng(8).normal(size=(400,len(v.FEATURES)))
        self.y=np.arange(400)%2

    def test_schema(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"test.csv"
            df=pd.DataFrame(self.x,columns=v.FEATURES)
            df["label"]=np.where(self.y,"Other","BenignTraffic")
            df["record_id"]=np.arange(len(df))
            pd.concat([df,df.iloc[:4]]).to_csv(f,index=False)
            x,y,cols,ids,labels=v.load_frame(f)
            self.assertEqual(x.shape,self.x.shape)
            self.assertNotIn("record_id",cols)
            np.testing.assert_array_equal(y,self.y)
            df.drop(columns="IAT").to_csv(f,index=False)
            with self.assertRaises(ValueError):v.load_frame(f)

    def test_update_budgets(self):
        a=self.x
        for m in v.METHODS[3:]:
            b=v.augment(a,np.median(a,axis=0),v.FEATURES,37,m)
            self.assertEqual(len(b),2*len(a))
            np.testing.assert_array_equal(b[:len(a)],a)
            self.assertEqual(np.array_equal(b[len(a):],a),m=="MLP_repeat")

    def test_groups_and_draws(self):
        a=self.x.copy()
        a[0]=a[1]
        tr,cal,te=v.partition(a,self.y,42,0)
        self.assertTrue(any(0 in k and 1 in k for k in (tr,cal,te)))
        trials=list(v.draw_sets(a[tr],self.y[tr],v.FEATURES,15,2))
        self.assertEqual(len(trials),1+3+8*2)
        for g,c,_,ix,_ in trials[1:]:
            self.assertEqual(len(ix),len(v.GROUPS[g]))
            if c!="semantic":self.assertNotEqual(set(ix),{v.FEATURES.index(k) for k in v.GROUPS[g]})


if __name__=="__main__":unittest.main()
