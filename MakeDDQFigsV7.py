"""MakeDDQFigsV7.py: errDDQ histograms of Fig. S13-S18 (Model A, periodic A = 110, configurations a-f, local DDQ /
dataspace-enabled DDQ eq. (14) / weighted eq. (16)) and Fig. S20 (Model B, configuration f, eq. (14)), V7.
Output: results_V7/figs_ddq/*.png, produced by SupplyChain.simple_ddq_histogram as in the earlier figures."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import RerunAll_V7 as R, SupplyChain as SCm
OUT = os.path.join(HERE, 'results_V7', 'figs_ddq'); os.makedirs(OUT, exist_ok=True)
name = {'v': None}
SCm.plt.show = lambda: plt.savefig(os.path.join(OUT, name['v']), dpi=300)
for c in 'abcdef':
    for m in ('Local', 'DS_eq14', 'DS_eq16'):
        name['v'] = f'A_periodic_{c}_{m}.png'; R.run('A', 'periodic', c, m)
name['v'] = 'B_periodic_f_DS_eq14.png'; R.run('B', 'periodic', 'f', 'DS_eq14')
print(sorted(os.listdir(OUT)))
