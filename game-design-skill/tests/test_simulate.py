import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "game-design"
script = root / "scripts/simulate.py"
spec = importlib.util.spec_from_file_location("simulation", script)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class Cases(unittest.TestCase):
    def test_collection(self):
        for p, e in [(0,3),(.1,2.81),(.3,2.49),(.5,2.25),(1,2)]:
            self.assertEqual(s.collection(3,p)["expected_successes"], e)
        self.assertEqual(s.collection(3,.5,3)["expected_successes"],0)
        self.assertEqual(s.collection(3,1,2)["expected_successes"],1)

    def test_combat(self):
        self.assertEqual(s.combat(20,20,.3,.5)["seconds"],.5)
        self.assertEqual(s.combat(21,20,.3,.5)["seconds"],.8)

    def test_pity(self):
        self.assertEqual(s.pity(0,50,4,45)["chance"],0)
        self.assertEqual(s.pity(0,50,5,45)["chance"],1)
        self.assertEqual(s.pity(1,50,0)["chance"],0)
        self.assertAlmostEqual(s.pity(.5,3,2)["expected_draws"],1.75)
        self.assertAlmostEqual(s.pity(.5,3,2)["chance"],.75)

    def test_economy(self):
        r=s.economy(5,10,[dict(income=8,cost=7),dict(income=2,cost=6)])
        self.assertEqual([(x["available"],x["paid"]) for x in r["rows"]],[(10,True),(5,False)])
        self.assertEqual((r["end"],r["rows"][0]["overflow"],r["rows"][1]["shortage"]),(5,3,1))

    def test_route(self):
        r=s.route(8,100,[dict(loss=8,heal=20,reward=9)]*2)
        self.assertEqual((r["health"],r["reward"]),([0],0))

    def test_invalid(self):
        for p in [True,1.5,-.1,float("nan")]:
            with self.assertRaises(ValueError): s.collection(3,p)
        c=dict(name="a",model="collection",params=dict(capacity=3,bonus_rate=.5))
        for x in [[c,c],[dict(c,model="bad")],[dict(c,params={})],[]]:
            with self.assertRaises(ValueError): s.run(x)

    def test_collection_custom_yields(self):
        self.assertEqual(s.collection(12,1,start=2,normal=2,bonus=5)["expected_successes"],2)

    def test_exact_balance(self):
        r=s.economy(.3,1,[dict(income=0,cost=.1),dict(income=0,cost=.2)])
        self.assertTrue(r["rows"][1]["paid"])
        self.assertEqual(r["end"],0)

    def test_brief(self):
        params=dict(start=0,cap=5,steps=[dict(income=6,cost=6)])
        case=s.run([dict(name="a",model="economy",params=params)])[0]
        report=s.brief(case)
        self.assertEqual(report["unpaid_steps"],[1])
        self.assertEqual(report["overflow"],1)
        self.assertNotIn("rows",report)
        self.assertIn("rows",case["result"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"out.json"
            args=[sys.executable,"-X","utf8",str(script),str(root/"assets/推演示例.json"),"--out",str(path)]
            subprocess.run(args,check=True)
            before=path.read_bytes()
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)
            self.assertEqual(path.read_bytes(),before)
