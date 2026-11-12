"""
VerifyTableS13.py
Replicate the 18-case DDQ simulation results of Table S13 in the
Supplementary Material (3 DDQ estimation methods x 6 inventory
control strategies, ScenarioCaseSelection=1, Model A - single
manufacturer, 400 steps) and compare with the published values.

Table S13 reference values (On-time % at Retailer):
                        a     b     c     d     e     f
Local DDQ              87    99    80    87    99    80
Dataspace DDQ eq.(15) 100   100   100   100   100   100
Dataspace DDQ eq.(17)  72   100   100    63   100   100

DDQ methods (TecnicheStimaDDQ.docx):
  Local     : CEnableDataSpaceDDQ=False, CEnableDataSpaceDDQWeigth=False
  DS eq.(15): CEnableDataSpaceDDQ=True,  CEnableDataSpaceDDQWeigth=False
  DS eq.(17): CEnableDataSpaceDDQ=True,  CEnableDataSpaceDDQWeigth=True

Controllers (InventoryControlStrategies_ConfigurationPY.docx):
  a: no forecast,  no DS control,  no DS forecast
  b: local fcst,   no DS control,  no DS forecast
  c: DS forecast,  no DS control,  DS forecast
  d: no forecast,  DS control,     no DS forecast
  e: local fcst,   DS control,     no DS forecast
  f: DS forecast,  DS control,     DS forecast
"""

import os, sys, io
import matplotlib
matplotlib.use('Agg')

_SIM_DIR = os.path.dirname(os.path.abspath(__file__))
if _SIM_DIR not in sys.path:
    sys.path.insert(0, _SIM_DIR)

import Configuration as conf
from SupplyChain import SupplyChain


# ─── Reference values from Table S13 ─────────────────────────────────────────

TABLE_S13 = {
    'Local':    {'a': 87,  'b': 99,  'c': 80,  'd': 87,  'e': 99,  'f': 80},
    'DS_eq15':  {'a': 100, 'b': 100, 'c': 100, 'd': 100, 'e': 100, 'f': 100},
    'DS_eq17':  {'a': 72,  'b': 100, 'c': 100, 'd': 63,  'e': 100, 'f': 100},
}

# ─── Controller configurations ────────────────────────────────────────────────

CONTROLLERS = {
    'a': dict(CEnableUseForecast=False, CEnableDataSpaceControl=False, CEnableDataSpaceForecast=False),
    'b': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=False, CEnableDataSpaceForecast=False),
    'c': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=False, CEnableDataSpaceForecast=True),
    'd': dict(CEnableUseForecast=False, CEnableDataSpaceControl=True,  CEnableDataSpaceForecast=False),
    'e': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=True,  CEnableDataSpaceForecast=False),
    'f': dict(CEnableUseForecast=True,  CEnableDataSpaceControl=True,  CEnableDataSpaceForecast=True),
}

# ─── DDQ method configurations ────────────────────────────────────────────────

DDQ_METHODS = {
    'Local':   dict(CEnableDataSpaceDDQ=False, CEnableDataSpaceDDQWeigth=False),
    'DS_eq15': dict(CEnableDataSpaceDDQ=True,  CEnableDataSpaceDDQWeigth=False),
    'DS_eq17': dict(CEnableDataSpaceDDQ=True,  CEnableDataSpaceDDQWeigth=True),
}

DDQ_LABELS = {
    'Local':   'Local DDQ              ',
    'DS_eq15': 'Dataspace DDQ eq.(15)  ',
    'DS_eq17': 'Dataspace DDQ eq.(17)  ',
}


# ─── Simulation helper ────────────────────────────────────────────────────────

def run_simulation(n_steps=400):
    sc = SupplyChain()
    sc.add_node("Retailer",          stock=100, max_production_rate=0,  initial_demand_forecast=10, lead_time=1)
    sc.add_node("Distributor Tier1", stock=200, max_production_rate=0,  initial_demand_forecast=0,  lead_time=2)
    sc.add_node("Distributor Tier2", stock=200, max_production_rate=0,  initial_demand_forecast=0,  lead_time=2)
    # Model A: single manufacturer
    sc.add_node("Manufacturer", stock=300, max_production_rate=40, initial_demand_forecast=0, lead_time=3)
    sc.add_node("Supplier",     stock=500, max_production_rate=40, initial_demand_forecast=0, lead_time=4)

    sc.add_edge("Distributor Tier1", "Retailer",          capacity=100)
    sc.add_edge("Distributor Tier2", "Distributor Tier1", capacity=100)
    sc.add_edge("Manufacturer",      "Distributor Tier2", capacity=100)
    sc.add_edge("Supplier",          "Manufacturer",      capacity=100)

    _saved_stdout = sys.stdout
    sys.stdout = io.StringIO()
    for t in range(n_steps):
        sc.simulate_step(t)
    sys.stdout = _saved_stdout

    metrics = sc.Retailer.SatisfiedOrdersStats()
    return round(metrics['on_time_percentage'], 1)


# ─── Save / restore conf state ────────────────────────────────────────────────

def _save_conf():
    return {k: getattr(conf, k) for k in (
        'CEnableRetDemandConst', 'CEnableUseForecast',
        'CEnableDataSpaceControl', 'CEnableDataSpaceForecast',
        'CEnableDataSpaceDDQ', 'CEnableDataSpaceDDQWeigth',
        'CEnableTwoManufacturer', 'ScenarioCaseSelection',
    )}

def _restore_conf(saved):
    for k, v in saved.items():
        setattr(conf, k, v)


# ─── Run all 18 cases ─────────────────────────────────────────────────────────

saved = _save_conf()

# Fixed settings for all cases
conf.CEnableRetDemandConst  = True
conf.CEnableTwoManufacturer = False
conf.ScenarioCaseSelection  = 1
conf.CLeadTimeMismatch      = 0

results = {}   # results[ddq_key][ctrl_key] = on_time_pct

for ddq_key, ddq_cfg in DDQ_METHODS.items():
    results[ddq_key] = {}
    for ctrl_key, ctrl_cfg in CONTROLLERS.items():
        # Apply controller flags
        for k, v in ctrl_cfg.items():
            setattr(conf, k, v)
        # Apply DDQ flags
        for k, v in ddq_cfg.items():
            setattr(conf, k, v)

        tag = f"{DDQ_LABELS[ddq_key].strip()} / ctrl-{ctrl_key}"
        print(f"Running {tag} ...", end="  ")
        ot = run_simulation(n_steps=400)
        results[ddq_key][ctrl_key] = ot
        ref = TABLE_S13[ddq_key][ctrl_key]
        match = "OK" if ot == ref else f"MISMATCH (ref={ref})"
        print(f"On-time%(R) = {ot:.1f}%   {match}")

_restore_conf(saved)


# ─── Summary table ────────────────────────────────────────────────────────────

ctrl_keys = ['a', 'b', 'c', 'd', 'e', 'f']
hdr  = f"{'DDQ Method':<26}  " + "  ".join(f"ctrl-{k:>1}" for k in ctrl_keys)
sep  = "-" * len(hdr)

print()
print("=" * len(hdr))
print("TABLE S13 VERIFICATION  (On-time % at Retailer, periodic demand, Model A)")
print("=" * len(hdr))
print(hdr)
print(sep)

for ddq_key in DDQ_METHODS:
    sim_row = "  ".join(f"{results[ddq_key][k]:>6.1f}" for k in ctrl_keys)
    ref_row = "  ".join(f"{TABLE_S13[ddq_key][k]:>6}"   for k in ctrl_keys)
    print(f"{DDQ_LABELS[ddq_key]}  {sim_row}   <- simulated")
    print(f"{'(reference S13)' :<26}  {ref_row}   <- Table S13")
    print(sep)

# Mismatch summary
print()
mismatches = []
for ddq_key in DDQ_METHODS:
    for ctrl_key in ctrl_keys:
        sim = results[ddq_key][ctrl_key]
        ref = TABLE_S13[ddq_key][ctrl_key]
        if round(sim) != ref:
            mismatches.append((ddq_key, ctrl_key, sim, ref))

if mismatches:
    print(f"MISMATCHES FOUND: {len(mismatches)}")
    for ddq_key, ctrl_key, sim, ref in mismatches:
        print(f"  {DDQ_LABELS[ddq_key].strip()} / ctrl-{ctrl_key}: simulated={sim:.1f}%  reference={ref}%  delta={sim-ref:+.1f}%")
else:
    print("All 18 cases match Table S13.")
