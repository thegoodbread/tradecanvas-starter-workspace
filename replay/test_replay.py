from pathlib import Path
import unittest
from csv_tape import read
from engine import snapshot

class TapeTest(unittest.TestCase):
    def test_prefixes_and_execution(self):
        root=Path(__file__).resolve().parents[1]/"fixtures"
        bars=read(root/"bars.csv","SPY")
        quotes=read(root/"quotes.csv","SPY")
        for i,b in enumerate(bars):
            t=b["time"]
            self.assertEqual(t,bars[0]["time"]+60*i)
            frame=snapshot(bars,quotes,i,"2025-02-04",30)
            prefix=snapshot(bars[:i+1],[q for q in quotes if q["time"]<=t],i,"2025-02-04",30)
            self.assertEqual(frame|{"last":i},prefix)
            self.assertTrue(all(q["time"]==t for q in frame["chain"]))
            for setup in frame["setups"]:
                for path in setup["paths"]:
                    self.assertTrue(all(setup["time"]<e["time"]<=t for e in path["events"]))
        partial,short,retest,_,passed=frame["setups"][0]["paths"]
        self.assertEqual(len(frame["setups"]),1)
        self.assertEqual([e["time"] for e in partial["events"]],[bars[i]["time"] for i in [125,139,152,155]])
        self.assertIn("10R",partial["events"][2]["label"])
        self.assertTrue(partial["retained"] and short["retained"])
        self.assertEqual((retest["missed"],passed["missed"]),(1,0))
        self.assertEqual(short["events"][-1]["label"],"Buy back 1 short")
