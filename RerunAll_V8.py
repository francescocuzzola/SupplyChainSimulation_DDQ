"""
RerunAll_V6.py
V6 = V5 with the buffer thresholds relabelled (TOY = 0.7 S0 replenishment threshold, TOR = 0.5 S0 top of red,
indicator only; amplification k gated at the nominal level S0). Dynamics identical to V5, only ltTOR% changes.
Reproduce every simulation-based table of the manuscript and Supplementary Material with V6
(see CHANGES_V5.md and CHANGES_V6.md). Reference amplitudes: periodic A = 90 (mean demand 84% of capacity), step A = 70.
Results are written to results_V8/results_V8.json.

  Model A, constant / periodic / step demand, six configurations   -> Table 5, Tables S1-S12
  Model A, periodic demand, three DDQ methods                       -> Table S13
  Model B, periodic and step demand, six configurations, allocation of eq. (17) and static split -> Table S14
  Sensitivity to k (CForecastAmplif = 1 + k), periodic demand, A = 90 and A = 70 -> Table S15
  Node DT1 at the onset of the step, configurations "a" and "d"      -> Table S17

KPI definitions (as in V4): SO%(i) = share of stock history samples equal to 0;
ltTOR%(i) = share of samples with stock - TOR <= 0 (V6: TOR = 0.5 S0); ltTOY%(i) = same with TOY = 0.7 S0 (= ltTOR% of V5); satO/satA(R) = orders/units delivered to the
retailer; satO/satA(FC) = orders/units delivered to final customers; Delay(FC) = mean delay of
final customer orders beyond the retailer lead time [cycles]; On-time%(R) and MAE_DDQ from
Retailer.SatisfiedOrdersStats().
"""
import os, sys, io, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.show = lambda *a, **k: None
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import Configuration as conf
from SupplyChain import SupplyChain

N_STEPS = 400
A_PERIODIC = 90    # V8: reference amplitude of the periodic disturbance, mean demand 33.6 = 84% of capacity (V7: 110 = 100%)
A_STEP = 70        # amplitude of the step disturbance
CTRL = {
    'a': dict(CEnableUseForecast=False, CEnableDataSpaceControl=False, CEnableDataSpaceForecast=False),
    'b': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=False, CEnableDataSpaceForecast=False),
    'c': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=False, CEnableDataSpaceForecast=True),
    'd': dict(CEnableUseForecast=False, CEnableDataSpaceControl=True,  CEnableDataSpaceForecast=False),
    'e': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=True,  CEnableDataSpaceForecast=False),
    'f': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=True,  CEnableDataSpaceForecast=True)}
DDQ = {'Local': (False, False, False), 'DS_eq14': (True, False, False), 'DS_eq16': (True, True, False),
       'DS_proj': (True, False, True)}  # V7: third level, DDQ by forward projection of the chain
SHORT = {'Retailer': 'R', 'Distributor Tier1': 'DT1', 'Distributor Tier2': 'DT2', 'Manufacturer': 'M',
         'Manufacturer Big': 'M-B', 'Manufacturer Small': 'M-S', 'Supplier': 'S'}
DEFAULT_AMPLIF = conf.CForecastAmplif
SHARE_B = {'Manufacturer Big': 30 / 40, 'Manufacturer Small': 10 / 40}  # production shares in Model B


def set_scenario(name, amplitude=None):
    conf.CEnableRetDemandConst = True
    conf.CLeadTimeMismatch = 0
    if name == 'periodic':
        conf.ScenarioCaseSelection = 1; conf.CRetDemanPeriodPeriod = 20.0
        conf.CRetDemanPeriodComp = A_PERIODIC if amplitude is None else amplitude
    elif name == 'constant':
        conf.ScenarioCaseSelection = 1; conf.CRetDemanPeriodComp = 0; conf.CRetDemanPeriodPeriod = 20.0
    elif name == 'step':
        conf.ScenarioCaseSelection = 2; conf.CRetDemanPeriodComp = 0.0; conf.CRetDemanPeriodPeriod = 99999.0
        conf.CRetDemanCostCompAnomalyVar = float(A_STEP if amplitude is None else amplitude)
        conf.CRetDemanCostAnomalyStart = 50.0; conf.CRetDemanCostAnomalyStop = 70.0


def build(model):
    """Same network as Simulation.py of V5 (capacities 40, Model B 30 + 10)."""
    sc = SupplyChain()
    sc.add_node("Retailer", stock=100, max_production_rate=0, initial_demand_forecast=10, lead_time=1)
    sc.add_node("Distributor Tier1", stock=200, max_production_rate=0, initial_demand_forecast=0, lead_time=2)
    sc.add_node("Distributor Tier2", stock=200, max_production_rate=0, initial_demand_forecast=0, lead_time=2)
    if model == 'B':
        sc.add_node("Manufacturer Big", stock=200, max_production_rate=30, initial_demand_forecast=0, lead_time=3)
        sc.add_node("Manufacturer Small", stock=100, max_production_rate=10, initial_demand_forecast=0, lead_time=2)
    else:
        sc.add_node("Manufacturer", stock=300, max_production_rate=40, initial_demand_forecast=0, lead_time=3)
    sc.add_node("Supplier", stock=500, max_production_rate=40, initial_demand_forecast=0, lead_time=4)
    sc.add_edge("Distributor Tier1", "Retailer", capacity=100)
    sc.add_edge("Distributor Tier2", "Distributor Tier1", capacity=100)
    if model == 'B':
        sc.add_edge("Manufacturer Small", "Distributor Tier2", capacity=100)
        sc.add_edge("Manufacturer Big", "Distributor Tier2", capacity=100)
        sc.add_edge("Supplier", "Manufacturer Big", capacity=100)
        sc.add_edge("Supplier", "Manufacturer Small", capacity=100)
    else:
        sc.add_edge("Manufacturer", "Distributor Tier2", capacity=100)
        sc.add_edge("Supplier", "Manufacturer", capacity=100)
    return sc


def run(model, scenario, ctrl, ddq='Local', k=None, trace_node=None, static_alloc=False, amplitude=None):
    conf.CEnableTwoManufacturer = (model == 'B')
    conf.CStaticAllocation = static_alloc
    set_scenario(scenario, amplitude)
    for key, val in CTRL[ctrl].items():
        setattr(conf, key, val)
    conf.CEnableDataSpaceDDQ, conf.CEnableDataSpaceDDQWeigth, conf.CEnableDDQProjection = DDQ[ddq]
    conf.CForecastAmplif = DEFAULT_AMPLIF if k is None else 1.0 + k
    sc = build(model)
    trace = []
    if trace_node:  # record S, oq, demand signal, NFP and RQ of the traced node at decision time (Table S17)
        original_place_order = sc.place_order
        def traced_place_order(time, from_node, to_node, all_from_nodes):
            if from_node.node_id != trace_node:
                return original_place_order(time, from_node, to_node, all_from_nodes)
            n_before = len(from_node.orders)
            out_po = original_place_order(time, from_node, to_node, all_from_nodes)
            rq = from_node.orders[-1]['amount'] if len(from_node.orders) > n_before else 0
            oq = from_node.get_qualified_demand() - rq
            D = getattr(conf, 'CInfoDelay', 0)
            qd = sc.retailer_qualified_demand if conf.CEnableDataSpaceControl else sum(o['amount'] for o in to_node.orders if o['cycle'] <= time - D)
            trace.append({'t': time, 'S': from_node.stock, 'oq': oq, 'qd': qd,
                          'NFP': from_node.stock + oq - qd, 'RQ': rq})
            return out_po
        sc.place_order = traced_place_order
    saved = sys.stdout
    sys.stdout = io.StringIO()
    try:
        for t in range(N_STEPS):
            sc.simulate_step(t)
        m = sc.Retailer.SatisfiedOrdersStats()
    finally:
        sys.stdout = saved
        plt.close('all')
    out = {'nodes': {}}
    for nid in sc.graph.nodes:
        nd = sc.graph.nodes[nid]['node']
        s = np.array(nd.stock_history); tor = np.array(nd.stock_TORdev_history); toy = np.array(nd.stock_TOYdev_history)
        out['nodes'][SHORT[nid]] = {
            'SO': float(np.sum(s == 0) / len(s) * 100),
            'ltTOR': float(np.sum(tor <= 0) / len(s) * 100),
            'ltTOY': float(np.sum(toy <= 0) / len(s) * 100),
            'mean_stock': float(s.mean())}
    rnode = sc.graph.nodes['Retailer']['node']
    fc = sc.Retailer.satisfied_retailer_orders
    out['satO_R'] = len(rnode.satisfied_orders)
    out['satA_R'] = float(sum(o['original_amount'] for o in rnode.satisfied_orders))
    out['satO_FC'] = len(fc)
    out['satA_FC'] = float(sum(o['original_amount'] for o in fc))
    out['demand_FC'] = out['satA_FC'] + float(sum(o['amount'] for o in sc.Retailer.retailer_orders))
    out['delay_FC'] = float(np.mean([o['cycle_closed'] - o['cycle_created'] - 1 for o in fc])) if fc else 0.0
    out['ontime'] = float(m['on_time_percentage'])
    out['mae'] = float(m['mae_ddq'])
    # bullwhip ratio of node i: variance of the orders it places / variance of the end customer demand
    h = getattr(sc, 'demand_hist', {})
    fc = np.array([h.get(sc.END_CUSTOMER_ID, {}).get(t, 0) for t in range(N_STEPS)])
    out['bullwhip'] = {}
    for nid in sc.graph.nodes:
        sups = [u for u, _ in sc.graph.in_edges(nid)]
        if sups and fc.var() > 0:
            # V8 FIX A4: orders placed by node i (V7 summed the demand recorded at its suppliers, which in Model B
            # duplicated the orders of DT2 and merged the orders of the two manufacturers at the Supplier)
            ph = getattr(sc, 'placed_hist', {}).get(nid, {})
            placed = np.array([ph.get(t, 0) for t in range(N_STEPS)])
            # V8 FIX A4: a manufacturer of Model B serves a share of the demand (its production share), so its ratio
            # is taken with respect to the variance of that share of the end customer demand
            share = SHARE_B.get(nid, 1.0) if model == 'B' else 1.0
            out['bullwhip'][SHORT[nid]] = float(placed.var() / (share ** 2 * fc.var()))
    if model == 'B' and fc.var() > 0:
        # manufacturing tier as a whole (orders of both manufacturers), comparable with BW(M) of Model A
        tot = np.array([sum(getattr(sc, 'placed_hist', {}).get(m, {}).get(t, 0) for m in SHARE_B) for t in range(N_STEPS)])
        out['bullwhip']['M'] = float(tot.var() / fc.var())
    if trace_node:
        out['trace'] = trace
    return out


def main():
    res = {'modelA': {}, 'ddq': {}, 'modelB': {}, 'k': {}, 'dt1': {}}
    for scen in ['constant', 'periodic', 'step']:
        for c in CTRL:
            res['modelA'][f'{scen}|{c}'] = run('A', scen, c)
    for c in CTRL:
        for d in DDQ:
            r = run('A', 'periodic', c, d)
            res['ddq'][f'{c}|{d}'] = {'ontime': r['ontime'], 'mae': r['mae']}
    for scen in ['periodic', 'step']:
        for c in CTRL:
            res['modelB'][f'{scen}|{c}'] = run('B', scen, c)
            res.setdefault('modelB_static', {})[f'{scen}|{c}'] = run('B', scen, c, static_alloc=True)
    # sensitivity to k at the reference amplitude (res['k']) and at A = 70, where the chain has spare capacity (res['k70'])
    for key_k, amp in (('k', None), ('k70', 70)):
        for c in 'bcef':
            for d in DDQ:
                for k in (0.0, 0.1, 0.2, 0.3):
                    r = run('A', 'periodic', c, d, k=k, amplitude=amp)
                    res.setdefault(key_k, {})[f'{c}|{d}|{k}'] = {'ontime': r['ontime'], 'mae': r['mae'],
                                                                  'ltTOR_M': r['nodes']['M']['ltTOR'],
                                                                  'ltTOY_M': r['nodes']['M']['ltTOY'],
                                                                  'delay_FC': r['delay_FC'],
                                                                  'bullwhip': r['bullwhip']}
    # stress test of k beyond the range of Table S15 (bullwhip per node, Appendix D text)
    for c in 'bcef':
        for k in (0.0, 0.1, 0.3, 0.5, 1.0):
            r = run('A', 'periodic', c, k=k)
            res.setdefault('k_stress', {})[f'{c}|{k}'] = {'bullwhip': r['bullwhip'], 'delay_FC': r['delay_FC']}
    # amplitude sweep (Supplementary Material): all configurations, Model A, local and dataspace DDQ
    for scen, amps in [('periodic', (30, 50, 70, 90, 110, 130)), ('step', (70, 110, 150, 200))]:
        for amp in amps:
            for c in CTRL:
                x = run('A', scen, c, amplitude=amp)
                for dq in ('DS_eq14', 'DS_proj'):
                    y = run('A', scen, c, dq, amplitude=amp)
                    x['ontime_' + dq], x['mae_' + dq] = y['ontime'], y['mae']
                res.setdefault('sweep', {})[f'{scen}|{amp}|{c}'] = x
    for c in 'ad':
        r = run('A', 'step', c, trace_node='Distributor Tier1')
        res['dt1'][c] = [x for x in r['trace'] if 47 <= x['t'] <= 54]
    os.makedirs(os.path.join(HERE, 'results_V8'), exist_ok=True)
    with open(os.path.join(HERE, 'results_V8', 'results_V8.json'), 'w', encoding='utf8') as f:
        json.dump(res, f, indent=1)
    print('done')


if __name__ == '__main__':
    main()
