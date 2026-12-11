import unittest
from eevee_rng import battle,distance,jump,locate_result,name_plan,name_tick,starter,targets

class XDTests(unittest.TestCase):
    def test_published_frame(self):
        s=0x1B4A7A9C
        for _ in range(1999+607):s=name_tick(s)
        result=starter(s)
        self.assertEqual((result["tid"],result["sid"],result["stats"]),(57443,59151,[33,17,15,14,18,16]))
        self.assertEqual(locate_result(0x1B4A7A9C,2607,57443,result["stats"])[0][0],2606)
        self.assertFalse(locate_result(0x1B4A7A9C,2607,57443,[33]*6))
    def test_targets(self):
        self.assertEqual({e["sid"] for e in targets()},{12780,27469,36968,37217,44055,24544,33603,54007})
        for e in targets():
            self.assertTrue(e["shiny"])
            self.assertLess((e["tid"]^e["sid"]^(e["pid"]>>16)^(e["pid"]&65535)),8)
            # A name tick advances several steps, so some start points skip a target; try a few.
            plans=[(jump(e["seed"],-4000-k),name_plan(jump(e["seed"],-4000-k),4100)) for k in range(0,40,3)]
            plans=[(s,p) for s,p in plans if p]
            self.assertTrue(plans)
            s,(f,out)=plans[0]
            for _ in range(f):s=name_tick(s)
            self.assertEqual(starter(s),out)
    def test_distance_wrap(self):
        for n in (0,1,127,123456789,4294967295):
            self.assertEqual(distance(0x12345678,jump(0x12345678,n)),n)

if __name__=='__main__':unittest.main()
