"""ForecastWeightV8.py: Table S19, effect of the weight w of the forecast in eq. (3) (the factor 1/H of Appendix E3 is
replaced by w), Model A, periodic disturbance at the reference amplitude, configurations b, c, e, f.
Output: results_V8/forecast_weight_V8.json"""
import os, sys, json, warnings; warnings.filterwarnings('ignore')
from fractions import Fraction
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import RerunAll_V8 as RA, SupplyChain as SCm, Configuration as conf
cls = SCm.SupplyChain
W = None
def fdh(self, node_id, time, alpha=0.3):
    h = getattr(self, 'demand_hist', {}).get(node_id, {}); H = conf.CForecastHorizon
    sm = sum(alpha * ((1 - alpha) ** j) * h.get(time - j, 0) for j in range(H))
    return sm / (1 - (1 - alpha) ** H) * W
cls.forecast_demand_history = fdh
out = {}
for w in ['1/7', '1/3', '1/2', '3/4', '1']:
    W = float(Fraction(w))
    for c in 'bcef':
        r = RA.run('A', 'periodic', c)
        out[f'{w}|{c}'] = {'delay_FC': r['delay_FC'], 'BW_M': r['bullwhip']['M'], 'SO_S': r['nodes']['S']['SO']}
        print(w, c, f"{r['delay_FC']:.2f}/{r['bullwhip']['M']:.2f}/{r['nodes']['S']['SO']:.0f}", flush=True)
json.dump(out, open(os.path.join(HERE, 'results_V8', 'forecast_weight_V8.json'), 'w'), indent=1)
