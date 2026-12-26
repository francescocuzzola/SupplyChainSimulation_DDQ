"""MakeStockFigsV8.py: stock level figures of the Supplementary Material (Fig. S1-S12: Model A, periodic A = 90 and
step A = 70, configurations a-f; Fig. S19: Model B, configuration f, periodic), drawn by
SupplyChain.plot_stock_history as the earlier figures, and Fig. 6 of the main text (summary of the KPIs).
Output: results_V8/figs_stock/*.png, results_V8/figs_stock/Fig6.(png|pdf|svg)"""
import os, sys, io, json, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
import RerunAll_V8 as R, SupplyChain as SCm
OUT = os.path.join(HERE, 'results_V8', 'figs_stock'); os.makedirs(OUT, exist_ok=True)
cur = {}
_build = R.build
def build(model):
    cur['sc'] = _build(model); return cur['sc']
R.build = build
def stock_fig(fname, *args):
    SCm.plt.show = lambda: None  # run() draws the errDDQ histogram: not saved here
    plt.close('all')
    R.run(*args)
    plt.close('all')
    SCm.plt.show = lambda: plt.savefig(os.path.join(OUT, fname), dpi=510)
    with contextlib.redirect_stdout(io.StringIO()):
        cur['sc'].plot_stock_history()
    plt.close('all')
k = 0
for scen in ('periodic', 'step'):
    for c in 'abcdef':
        k += 1; stock_fig(f'FigS{k}.png', 'A', scen, c)
stock_fig('FigS19.png', 'B', 'periodic', 'f')

# Fig. 6: same layout as the V6 figure (Articolo/Figures/HiRes_V6/fig6_v6.py), V8 results
res = json.load(open(os.path.join(HERE, 'results_V8', 'results_V8.json')))
C = 'abcdef'
def get(sc):
    m = res['modelA']
    return ([round(m[f'{sc}|{c}']['nodes']['R']['ltTOR']) for c in C],
            [round(m[f'{sc}|{c}']['nodes']['S']['SO']) for c in C],
            [m[f'{sc}|{c}']['delay_FC'] for c in C])
dmax = max(max(get(s)[2]) for s in ('periodic', 'step'))
fig, axes = plt.subplots(1, 2, figsize=(7.57, 3.44), sharey=True)
x = np.arange(6); w = 0.38
for ax, sc, title in zip(axes, ('periodic', 'step'), ('Periodic demand (eq. 4)', 'Step demand (eq. 5)')):
    lt, so, dl = get(sc)
    b1 = ax.bar(x - w/2, lt, w, color='#4c72a6', edgecolor='black', linewidth=0.6, label='ltTOR%(R)  Retailer')
    b2 = ax.bar(x + w/2, so, w, color='#f28e2b', edgecolor='black', linewidth=0.6, hatch='//', label='SO%(S)  Raw Material Supplier')
    for b, v in list(zip(b1, lt)) + list(zip(b2, so)):
        ax.text(b.get_x() + b.get_width()/2, v + 1.2, f'{v}', ha='center', va='bottom', fontsize=6)
    ax.set_ylim(0, 106); ax.set_xticks(x); ax.set_xticklabels(C, fontsize=10)
    ax.set_xlabel('Control configuration', fontsize=8); ax.set_title(title, fontsize=10)
    ax.yaxis.grid(True, linestyle=':', linewidth=0.6, alpha=0.6); ax.set_axisbelow(True)
    ax2 = ax.twinx(); ax2.set_ylim(0, dmax * 1.19)
    l, = ax2.plot(x, dl, 'D--', color='#222222', markersize=5, linewidth=1, label='Delay(FC)  Final customer, cycles')
    for xi, v in zip(x, dl):
        ax2.text(xi, v + dmax * 0.03, f'{v:.2f}', ha='center', va='bottom', fontsize=6,
                 bbox=dict(boxstyle='round,pad=0.1', fc='white', ec='none', alpha=0.7))
    if ax is axes[0]: ax2.set_yticklabels([])
    else: ax2.set_ylabel('Delay(FC), cycles', fontsize=8); ax2.tick_params(labelsize=7)
axes[0].set_ylabel('% of simulation time', fontsize=8); axes[0].tick_params(axis='y', labelsize=9)
fig.legend([b1, b2, l], [b1.get_label(), b2.get_label(), l.get_label()], loc='upper center', ncol=3, fontsize=7, frameon=False)
fig.tight_layout(rect=(0, 0, 1, 0.9))
for ext in ('png', 'pdf', 'svg'):
    fig.savefig(os.path.join(OUT, f'Fig6.{ext}'), dpi=600)
print(sorted(os.listdir(OUT)))
