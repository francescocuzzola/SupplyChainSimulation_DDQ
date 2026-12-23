"""DDQDetailV7.py: mean quoted lead time, mean actual lead time, On-time% and MAE of every DDQ method, Model A,
periodic (A = 110) and step (A = 70) disturbance. Used for Section 6.2.3, Note 1 and Appendix F.
Output: results_V7/ddq_detail_V7.json"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import RerunAll_V7 as R, SupplyChain as SCm
cap = {}
orig = SCm.SupplyChain.SatisfiedOrdersStats if hasattr(SCm.SupplyChain, 'SatisfiedOrdersStats') else None
cls = [getattr(SCm, n) for n in dir(SCm) if isinstance(getattr(SCm, n), type) and hasattr(getattr(SCm, n), 'SatisfiedOrdersStats')][0]
orig = cls.SatisfiedOrdersStats
def wrap(self):
    o = self.satisfied_retailer_orders
    cap['q'] = float(np.mean([x['DDQ'] for x in o])); cap['a'] = float(np.mean([x['cycle_closed'] - x['cycle_created'] for x in o]))
    return orig(self)
cls.SatisfiedOrdersStats = wrap
out = {}
for scen in ('periodic', 'step'):
    for c in 'abcdef':
        for m in ('Local', 'DS_eq14', 'DS_eq16', 'DS_proj'):
            r = R.run('A', scen, c, m)
            out[f'{scen}|{c}|{m}'] = {'ontime': r['ontime'], 'mae': r['mae'], 'quoted': cap['q'], 'actual': cap['a']}
            print(scen, c, m, f"{r['ontime']:5.1f} {r['mae']:4.2f} quoted {cap['q']:4.2f} actual {cap['a']:4.2f}", flush=True)
json.dump(out, open(os.path.join(HERE, 'results_V7', 'ddq_detail_V7.json'), 'w'), indent=1)
