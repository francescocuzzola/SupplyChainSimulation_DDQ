"""
StochasticV8.py
Exploratory stochastic replications of Model A (Appendix I, Table S20), rebuilt for V7 with the three DDQ levels, rerun with V8.
Settings:
  - demand noise: normal noise with standard deviation sigma added to the end customer demand, truncated at zero:
    sigma = 10, 20, 30 with the periodic disturbance (A = 90), sigma = 2, 5, 10 with the step disturbance (A = 70);
  - delivery slips: every due delivery between nodes slips by one cycle with probability p = 0.1, 0.2 (periodic A = 90).
First campaign (sigma = 2, 5, 10; p = 0.2) kept in results_V8/stochastic_V8_sigma2-10.json.
30 replications per setting; replication r uses seed r for every configuration and DDQ method (common random numbers).
The dynamics do not depend on the DDQ method, so Delay(FC) and BW(M) are taken from the run with the local DDQ.
The projection assumes nominal behaviour: it does not know the noise of the replication.
Output: results_V8/stochastic_V8.json (per replication values and summary).
"""
import os, sys, io, json, math
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
N_REP = 30
# Final design (Table S20): the noise is truncated at zero, which raises the mean demand; the levels are therefore
# proportioned to the demand of each scenario (V8 periodic reference A = 90: mean 33.6; at A = 110 the mean was 39.9 and 41.7 with sigma = 30;
# step: base demand 10, mean 13.7, with sigma = 10: 14.8).
SETTINGS = [('periodic', 'sigma', 10.0), ('periodic', 'sigma', 20.0), ('periodic', 'sigma', 30.0),
            ('step', 'sigma', 2.0), ('step', 'sigma', 5.0), ('step', 'sigma', 10.0),
            ('periodic', 'slip', 0.1), ('periodic', 'slip', 0.2)]
SETTINGS_FIRST = [('periodic', 'sigma', 2.0), ('periodic', 'sigma', 5.0), ('periodic', 'sigma', 10.0),
                  ('step', 'sigma', 2.0), ('step', 'sigma', 5.0), ('step', 'sigma', 10.0), ('periodic', 'slip', 0.2)]
OUT = 'stochastic_V8.json'
if len(sys.argv) > 1 and sys.argv[1] == 'first':   # python StochasticV8.py first -> first campaign, sigma = 2, 5, 10
    SETTINGS, OUT = SETTINGS_FIRST, 'stochastic_V8_sigma2-10.json'
CFGS = 'abcdef'
METHODS = ('Local', 'DS_eq14', 'DS_eq16', 'DS_proj')


def one(task):
    scen, kind, val, rep, cfg, method = task
    sys.path.insert(0, HERE)
    import RerunAll_V8 as R
    R.conf.CRandomSeed = rep
    R.conf.CDemandNoiseSigma = val if kind == 'sigma' else 0.0
    R.conf.CDeliverySlipProb = val if kind == 'slip' else 0.0
    r = R.run('A', scen, cfg, method)
    R.conf.CDemandNoiseSigma = 0.0; R.conf.CDeliverySlipProb = 0.0
    return task, {'delay_FC': r['delay_FC'], 'BW_M': r['bullwhip'].get('M'), 'ontime': r['ontime'], 'mae': r['mae']}


def half_width(x):
    x = np.asarray(x, float)
    return float(2.045 * x.std(ddof=1) / math.sqrt(len(x)))  # t(0.975, 29) = 2.045


def main():
    tasks = [(s, k, v, rep, c, m) for (s, k, v) in SETTINGS for rep in range(N_REP) for c in CFGS for m in METHODS]
    raw = {}
    with ProcessPoolExecutor(max_workers=min(18, os.cpu_count() or 1)) as ex:
        for i, (task, out) in enumerate(ex.map(one, tasks, chunksize=4)):
            raw['|'.join(map(str, task))] = out
            if (i + 1) % 500 == 0:
                print(f'{i + 1}/{len(tasks)}', flush=True)
    summary = {}
    for (s, k, v) in SETTINGS:
        key = f'{s}|{k}|{v}'
        get = lambda rep, c, m, f: raw[f'{s}|{k}|{v}|{rep}|{c}|{m}'][f]
        row = {}
        for c in CFGS:
            d = [get(r, c, 'Local', 'delay_FC') for r in range(N_REP)]
            b = [get(r, c, 'Local', 'BW_M') for r in range(N_REP)]
            row[c] = {'delay_FC': float(np.mean(d)), 'delay_FC_hw': half_width(d),
                      'BW_M': float(np.mean(b)), 'BW_M_hw': half_width(b)}
            for m in METHODS:
                o = [get(r, c, m, 'ontime') for r in range(N_REP)]
                a = [get(r, c, m, 'mae') for r in range(N_REP)]
                row[c][f'ontime_{m}'] = float(np.mean(o)); row[c][f'ontime_{m}_hw'] = half_width(o)
                row[c][f'mae_{m}'] = float(np.mean(a))
        # replications in which every configuration with dataspace-enabled refill control (d, e, f) has a lower
        # mean customer delay than every configuration without it (a, b, c)
        wins = sum(max(get(r, c, 'Local', 'delay_FC') for c in 'def') < min(get(r, c, 'Local', 'delay_FC') for c in 'abc')
                   for r in range(N_REP))
        row['ranking_holds_in'] = int(wins)
        summary[key] = row
    os.makedirs(os.path.join(HERE, 'results_V8'), exist_ok=True)
    with open(os.path.join(HERE, 'results_V8', OUT), 'w', encoding='utf8') as f:
        json.dump({'settings': [list(x) for x in SETTINGS], 'n_rep': N_REP, 'summary': summary, 'raw': raw}, f, indent=1)
    print('done')


if __name__ == '__main__':
    main()
