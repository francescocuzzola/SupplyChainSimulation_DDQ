import copy
import networkx as nx
from networkx.drawing.nx_pydot import graphviz_layout
from networkx.drawing.nx_pydot import write_dot
import matplotlib.pyplot as plt
from SupplyChainNode import SupplyChainNode
import math
import random
import Configuration as conf
import DataSpace
from collections import deque
import numpy as np
from scipy import stats

## RETAILER used in SupplyChain 
class Retailer:
    def __init__(self):
        self.retailer_orders = deque()
        self.satisfied_retailer_orders = deque()
        
        # Loacal DDQ
        self.firstTimeDDQ = True
        self.min_orderAmount = 0
        self.max_orderAmount = 0
        self.min_orderAmount_satisfactionTime = 0
        self.max_orderAmount_satisfactionTime = 0
        self.min_satisfactionTime = 0
        self.max_satisfactionTime = 0 

    def simple_ddq_histogram(self,ddq_deviations):
        """
        Versione semplificata: solo istogramma con fit normale
        """
        deviations = np.array(ddq_deviations)
        
        mean = np.mean(deviations)
        std = np.std(deviations)
        
        plt.figure(figsize=(10, 6))
        
        # Istogramma
        plt.hist(deviations, bins=30, density=True, alpha=0.7, 
                color='steelblue', edgecolor='black', label='Observed Data')
        
        # Fit normale
        x = np.linspace(deviations.min(), deviations.max(), 100)
        plt.plot(x, stats.norm.pdf(x, mean, std), 'r-', linewidth=2,
                label=f'Normal Distribution\nμ={mean:.2f}, σ={std:.2f}')
        
        # Linee di riferimento
        plt.axvline(mean, color='red', linestyle='--', linewidth=2, label=f'Mean: {mean:.2f}')
        plt.axvline(0, color='black', linestyle='-', linewidth=1, label='Target (0)')
        
        plt.xlabel('DDQ Deviation - errDDQ (cycles)', fontsize=12)
        plt.ylabel('Probability Density', fontsize=12)
        plt.title('DDQ Deviations Distribution', fontsize=14, fontweight='bold')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        # Statistiche
        on_time_pct = np.sum(deviations >= 0) / len(deviations) * 100  # V8 FIX B4
        stats_text = f'Num Orders={len(deviations)}\nOn-Time: {on_time_pct:.1f}%\n'
        plt.text(0.01, 0.98, stats_text, transform=plt.gca().transAxes,
                fontsize=11, verticalalignment='top',
                bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.4))
        
        plt.tight_layout()
        plt.show()

    def SatisfiedOrdersStats(self):
        if not self.satisfied_retailer_orders:
            print("No satisfied orders to analyze")
            return None
        
        delays = [o['delay'] for o in self.satisfied_retailer_orders]        
        actual_lead_times = [(o['cycle_closed'] - o['cycle_created']) 
                            for o in self.satisfied_retailer_orders]
        ddq_estimates = [o['DDQ'] for o in self.satisfied_retailer_orders]
        # V8 FIX B4: errDDQ = DDQ - actual fulfilment time, as eq. (6): positive = conservative, negative = late
        ddq_deviations = [o['DDQ'] - (o['cycle_closed'] - o['cycle_created'])
                            for o in self.satisfied_retailer_orders]
        amounts = [o['amount'] for o in self.satisfied_retailer_orders]

        # Metrics calculation
        self.simple_ddq_histogram(ddq_deviations)
        total_orders = len(self.satisfied_retailer_orders)
        on_time = len([ddqd for ddqd in ddq_deviations if ddqd >= 0])
        early = len([ddqd for ddqd in ddq_deviations if ddqd > 0])
        late = len([ddqd for ddqd in ddq_deviations if ddqd < 0])
        total_delay_absolute = sum(np.abs(delays)) 
        
        metrics = {
            'total_orders': total_orders,
            'mean_delay': np.mean(delays),
            'std_delay': np.std(delays),
            'max_delay': np.max(delays),
            'min_delay': np.min(delays),
            'median_delay': np.median(delays),
            'mae_ddq': np.mean(np.abs(ddq_deviations)),  # Mean Absolute Error
            'rmse_ddq': np.sqrt(np.mean(np.square(ddq_deviations))),  # Root Mean Square Error
            'on_time_count': on_time,
            'on_time_percentage': (on_time / total_orders) * 100,
            'early_count': early,
            'early_percentage': (early / total_orders) * 100,
            'late_count': late,
            'late_percentage': (late / total_orders) * 100,
            'mean_actual_lead_time': np.mean(actual_lead_times),
            'mean_ddq_estimate': np.mean(ddq_estimates),
            'total_volume': sum(amounts),
            'mean_order_size': np.mean(amounts),
            'total_delay_absolute': total_delay_absolute
        }
        
        return metrics        

    def Calculate_Ratailer_Order(self, retailer_forcast, time):
        # V7 stochastic tests: one normal draw per cycle from the stream of the replication (common random numbers)
        noise = 0
        if getattr(conf, 'CDemandNoiseSigma', 0) > 0:
            noise = int(round(self.rng_demand.normal(0.0, conf.CDemandNoiseSigma)))
        k=(2.0*math.pi)/conf.CRetDemanPeriodPeriod
        random_fluctuation = conf.CRetDemanRandComp*int(random.randint(-5, 5))  # Random variability
        random_fluctuation = 0
        cyclical_variation = 0
        anomaly_variation = 0
        if (conf.ScenarioCaseSelection == 1):
            cyclical_variation = int(conf.CRetDemanPeriodComp*math.sin(k*time))  # Cyclical demand      
        elif (conf.ScenarioCaseSelection == 2):
            if (time >= conf.CRetDemanCostAnomalyStart) & (time < conf.CRetDemanCostAnomalyStop):  # V8 FIX A3: T1 <= t < T2 (eq. (5)); V7 used t <= T2, 21 cycles
                anomaly_variation = conf.CRetDemanCostCompAnomalyVar
        amount = retailer_forcast + random_fluctuation + cyclical_variation + anomaly_variation + noise
        if (conf.CEnableRetDemandConst):
            amount = conf.CRetDemanCostComp + random_fluctuation + cyclical_variation + anomaly_variation + noise
        if (amount < 0):
            amount = 0
        return amount
        
    def AppendRetailerOrder(self, amount, retailer_order_id, time, retailerDDQ):    
        if (amount<=0):
            return    
        self.retailer_orders.append({
            'order_id': retailer_order_id,
            'cycle': time,
            'original_amount': amount,
            'amount': amount,
            'DDQ': retailerDDQ
        })
        print("Retailer added order: " + str(retailer_order_id))

    def forecast_demand_exponential(self, forecast_horizon=7, alpha=0.3):
        orders = self.retailer_orders
        if len(orders) == 0:
            return 0
        iterator = reversed(orders)
        first_order = next(iterator)
        forecast = first_order['amount']
        if (forecast_horizon==1):
            return forecast
        
        for order in iterator:
            forecast = alpha * order['amount'] + (1 - alpha) * forecast
        
        return (forecast / forecast_horizon)

    def due_amount(self, time, retailer_lead_time):
        # V5 FIX: total residual quantity of the customer orders whose lead time has elapsed
        return sum(o['amount'] for o in self.retailer_orders if time >= o['cycle'] + retailer_lead_time)

    def PeekNextRetailerOrder(self,time,retailer_lead_time):
        n = len(self.retailer_orders) 
        min_time_order = None
        min_time = float('inf')
        if (n>0):
            for i in range(1, n+1):
                order = self.retailer_orders[n-i]
                if (order['cycle']<min_time):
                    min_time = order['cycle']
                    min_time_order = order
        if (min_time_order):
            if (time>=min_time_order['cycle']+retailer_lead_time):
                return min_time_order
        return None     
       
    def SatisfyRetailerOrder(self,time,order_id,from_node_variation_request,retailer_lead_time):
        toDequeue = from_node_variation_request
        n = len(self.retailer_orders)
        satisfied_order_id = -1 
        while (toDequeue>0) and (n>0):
            curr_order_original_amount = (self.retailer_orders[0])['original_amount']
            curr_order_amount = (self.retailer_orders[0])['amount']
            curr_order_time = (self.retailer_orders[0])['cycle']
            curr_order_id = (self.retailer_orders[0])['order_id']
            curr_order_DDQ = (self.retailer_orders[0])['DDQ']
            if (time>=curr_order_time+retailer_lead_time):
                if (curr_order_amount<=toDequeue):
                    satisfied_order_id = curr_order_id
                    self.retailer_orders.remove(self.retailer_orders[0])
                    n = len(self.retailer_orders)
                    toDequeue = toDequeue-curr_order_amount
                    orderDuration = (time-curr_order_time)
                    if (orderDuration > curr_order_DDQ):
                        delay = (orderDuration - curr_order_DDQ)
                        print('RETAILER order delay: '+str(delay))
                        #input("Strike a button...")
                    else:
                        delay = 0
                    self.satisfied_retailer_orders.append({
                        'order_id': curr_order_id,
                        'cycle_created': curr_order_time,
                        'cycle_closed': time,
                        'original_amount': curr_order_original_amount,
                        'amount': curr_order_amount,
                        'DDQ': curr_order_DDQ,
                        'delay': delay
                        })
                    # print("Retailer satisfied order: " + str(curr_order_id)+ " / Original amount: "+str(curr_order_original_amount))
                    # print('COMPLETED ORDER '+str(curr_order_id))
                    # print('Staisfied now: '+str(curr_order_amount))
                    # input('Original amount: '+str(curr_order_original_amount))
                else:
                    (self.retailer_orders[0])['amount'] = (curr_order_amount-toDequeue)
                    # print('PARTIAL ORDER '+str(curr_order_id))
                    # print('Staisfied now: '+str(toDequeue))         
                    # print('Remaining: '+str(curr_order_amount-toDequeue))           
                    toDequeue = 0
            else:
                return satisfied_order_id
        return satisfied_order_id
    
    def get_retailer_qualified_demand(self):
        """
        Returns qualified demand at the retailer (i.e. orders recived but not yet shipped)
        """
        # Sum the amounts for the pending orders of this node
        committed = 0
        for order in self.retailer_orders:
            committed += order['amount']
        return committed

    def _LocalDDQLearn(self):
        n = len(self.satisfied_retailer_orders)
        if (n == 0):
            return [self.min_orderAmount, self.max_orderAmount, self.min_orderAmount_satisfactionTime, self.max_orderAmount_satisfactionTime, self.min_satisfactionTime, self.max_satisfactionTime]
        else:
            if (self.firstTimeDDQ):
                self.firstTimeDDQ = False
                self.min_orderAmount = (self.satisfied_retailer_orders[0])['original_amount']  # V7 FIX local DDQ: amount ordered by the end customer, not the residual after partial deliveries
                self.max_orderAmount = (self.satisfied_retailer_orders[0])['original_amount']  # V7 FIX local DDQ
                self.min_satisfactionTime = (self.satisfied_retailer_orders[0])['cycle_closed']-(self.satisfied_retailer_orders[0])['cycle_created']
                self.max_satisfactionTime = (self.satisfied_retailer_orders[0])['cycle_closed']-(self.satisfied_retailer_orders[0])['cycle_created']
                self.min_orderAmount_satisfactionTime = self.min_satisfactionTime
                self.max_orderAmount_satisfactionTime = self.max_satisfactionTime
                print('*** new max_satisfactionTime: '+str(self.max_satisfactionTime))
            for i in range(1, n+1):
                satsfiedOrderAmount = self.satisfied_retailer_orders[i-1]['original_amount']  # V7 FIX local DDQ
                satsfiedSatisfactionTime = (self.satisfied_retailer_orders[i-1])['cycle_closed']-(self.satisfied_retailer_orders[i-1])['cycle_created']
                if (self.min_orderAmount>satsfiedOrderAmount):
                    self.min_orderAmount=satsfiedOrderAmount
                    self.min_orderAmount_satisfactionTime = satsfiedSatisfactionTime
                if (self.max_orderAmount<satsfiedOrderAmount):
                    self.max_orderAmount=satsfiedOrderAmount
                    self.max_orderAmount_satisfactionTime = satsfiedSatisfactionTime                
                if (self.min_satisfactionTime>satsfiedSatisfactionTime):
                    self.min_satisfactionTime=satsfiedSatisfactionTime
                if (self.max_satisfactionTime<satsfiedSatisfactionTime):
                    self.max_satisfactionTime=satsfiedSatisfactionTime
                    print('*** new max_satisfactionTime: '+str(self.max_satisfactionTime))
        return [self.min_orderAmount, self.max_orderAmount, self.min_orderAmount_satisfactionTime, self.max_orderAmount_satisfactionTime, self.min_satisfactionTime, self.max_satisfactionTime]

    def LocalDDQ(self, amount, retailer_lead_time):
        # V8 FIX A6: the quote is the interpolated fulfilment time plus m, rounded down to an integer cycle, so that with
        # m = 0.5 it is rounded to the nearest cycle as stated in the paper (V7 kept T + m, an MAE shifted by 0.5).
        # V8 FIX B1: before the first fulfilled order the quote is the nominal lead time of the retailer (V7 quoted m).
        if len(self.satisfied_retailer_orders) == 0:
            return math.floor(retailer_lead_time + conf.CLTDDQSafteyMargin)
        return math.floor(self._LocalDDQ_raw(amount) + 1e-9)

    def _LocalDDQ_raw(self, amount):
        DDQ = conf.CLTDDQSafteyMargin
        [min_orderAmount, max_orderAmount, min_orderAmount_satisfactionTime, max_orderAmount_satisfactionTime, min_satisfactionTime, max_satisfactionTime] = self._LocalDDQLearn()
        if (min_orderAmount==max_orderAmount):
            DDQ += min_orderAmount_satisfactionTime
            return DDQ
        if (amount<=min_orderAmount):
            DDQ += min_orderAmount_satisfactionTime
        elif (amount>=max_orderAmount):
            DDQ += max_orderAmount_satisfactionTime
        else:
            lamda = (amount-min_orderAmount) / (max_orderAmount-min_orderAmount) 
            satisfactionTime = min_orderAmount_satisfactionTime*(1.0-lamda)+max_orderAmount_satisfactionTime*lamda
            DDQ += satisfactionTime
        return DDQ

## SupplyChain
class SupplyChain:
    def __init__(self):
        self.graph = nx.DiGraph()
        self.DataSpace = DataSpace.DataSpaceForSupplyChain()
        self.retailer_order_counter = 0
        self.Retailer = Retailer()
        seed = getattr(conf, 'CRandomSeed', 0)
        self.Retailer.rng_demand = np.random.default_rng([seed, 1])  # V7 stochastic tests: demand noise stream
        self.rng_slip = np.random.default_rng([seed, 2])            # V7 stochastic tests: delivery slip stream

        # Management of mutiple manufactures (simplified: assumes max 2 manufacturers)
        self.SplittedOrderDiff = 0  
        self.SplittedDemandDiff = 0  
        
        # Dataspace SCM
        self.retailer_qualified_demand = 0

    def add_node(self, node_id, stock=100, max_production_rate=10, initial_demand_forecast=10, lead_time=1):
        node = SupplyChainNode(node_id, stock, max_production_rate, initial_demand_forecast, lead_time)
        self.graph.add_node(node_id, node=node)
        self.DataSpace.add_node(node_id)
        self.DataSpace.live_graph = self.graph  # V8 FIX A2: the dataspace shows the current state of every node

    def add_edge(self, from_node, to_node, capacity=50):
        self.graph.add_edge(from_node, to_node, capacity=capacity, flow=0)
        to_node_obj = self.graph.nodes[to_node]['node']
        if (to_node_obj.production_rate > 0): # V5 FIX B: producing node with a supplier = transformation node
            to_node_obj.transforms = True
        self.DataSpace.add_edge(from_node, to_node, capacity)

    def ProjectionDDQ(self, amount):
        """V7: DDQ by forward projection. The chain is projected from its state at the start of the current cycle
        (the state shared in the dataspace), with the control rules of every node, the new end customer order and no
        further end customer demand; the DDQ is the number of cycles after which the projection delivers the order.
        Because the end customer orders are served first in first out, later demand cannot delay this order, so in a
        deterministic run the projection is exact: it is the upper bound of the accuracy of a promise."""
        time = self._t_now
        twin = copy.deepcopy(self._snapshot)
        twin._is_projection = True
        target = twin.retailer_order_counter + 1
        twin.Retailer.Calculate_Ratailer_Order = lambda forecast, t, a=amount, t0=time: a if t == t0 else 0
        horizon = getattr(conf, 'CDDQProjectionHorizon', 400)
        for s in range(time, time + horizon):
            twin.simulate_step(s)
            for o in twin.Retailer.satisfied_retailer_orders:
                if o['order_id'] == target:
                    return o['cycle_closed'] - o['cycle_created']
        return horizon

    def DataSpaceDDQ(self, amount, retailer_lead_time):
        if getattr(self, '_is_projection', False):
            return 0  # no promise is needed inside a projection
        if getattr(conf, 'CEnableDDQProjection', False):
            return self.ProjectionDDQ(amount)
        retailer_id = None
        for node_id in self.graph.nodes:
            if len(list(self.graph.out_edges(node_id))) == 0:
                retailer_id = node_id
                break
        
        if not retailer_id: # Error, cannot find the ratailer
            print('*** ERROR')
            input('Strike a button')
            return self.LocalDDQ(amount, retailer_lead_time)
        
        # V7 FIX DDQ: qd(R) = end customer orders received and not yet delivered (before the new order is appended)
        retailer_qd = self.Retailer.get_retailer_qualified_demand()
        ddq_mult = self.DataSpace.calculate_ddq_multiple_from_dataspace(
            amount_needed = amount,
            starting_node_id = retailer_id,
            retailer_lead_time = retailer_lead_time,
            supply_chain_graph = self.graph,
            retailer_qd = retailer_qd)

        ddq_linear = self.DataSpace.calculate_ddq_linear_from_dataspace(
            amount_needed = amount,
            retailer_node_id = retailer_id,
            retailer_lead_time = retailer_lead_time,
            supply_chain_graph = self.graph,
            retailer_qd = retailer_qd)

        if (conf.CEnableTwoManufacturer):
            ddq = ddq_mult
        else:
            ddq = ddq_linear

        return ddq

    def place_order_dual_supplier_cost(self,time,multi_path_analyses, raw_from_node_order):
        if (raw_from_node_order<=0):
            return 0

        L1 = float(multi_path_analyses[0]['starting_node_info']['lead_time_starting'])
        L2 = float(multi_path_analyses[1]['starting_node_info']['lead_time_starting'])
        # print(L1)
        # print(L2)        

        PR1 = float(multi_path_analyses[0]['starting_node_info']['capacity_starting'])
        PR2 = float(multi_path_analyses[1]['starting_node_info']['capacity_starting'])
        # print(PR1)
        # print(PR2)        

        S1 = float(multi_path_analyses[0]['starting_node_info']['stock_starting'])
        S2 = float(multi_path_analyses[1]['starting_node_info']['stock_starting'])   
        # print(S1)
        # print(S2)          

        DQ1 = float(multi_path_analyses[0]['starting_node_info']['qualified_demand_starting'])
        DQ2 = float(multi_path_analyses[1]['starting_node_info']['qualified_demand_starting'])
        # print(DQ1)
        # print(DQ2)          

        trymax = 100
        MinCost = float('inf')
        OptCase = -1

        for i in range(1, trymax+2):
            Q1 = min(raw_from_node_order, (raw_from_node_order)*(float(i-1)/float(trymax)))
            Q2 = max(0, raw_from_node_order-Q1)
            Delta1=max(0,(L1))
            Delta2=max(0,(L2))
            K1=1.+(DQ1+Q1)/(S1+PR1+0.1)
            K2=1.+(DQ2+Q2)/(S2+PR2+0.1)

            # print(Q1)
            # print(Q2)
            Cost = Delta1*K1*Q1+Delta2*K2*Q2 
            # print(Cost)

            if (OptCase<0):
                MinCost = Cost
                OptCase = i
                # print('QUI1')
                # print(Q1)
                # print(Q2)
                # input(Cost)
            else:
                if (Cost<MinCost):
                    MinCost = Cost
                    OptCase = i
                    # print('QUI2')                    
                    # input(Cost)

        #input(OptCase)
        Q1opt = min(raw_from_node_order, (raw_from_node_order)*(OptCase-1)/(trymax))
        #print(Q1opt)
        #print(raw_from_node_order)
        return Q1opt

    def place_order_dual_supplier(self, calltypedebug, time, raw_from_node_order, from_node, to_node, all_from_nodes):
        n = len(all_from_nodes)
        if (n<=1):
            return [raw_from_node_order]

        if (n>2):
            return [raw_from_node_order] # Error

        multi_path_analyses = []
        for cur_from_node in all_from_nodes:
            multi_path_analysis = self.DataSpace.multiple_sourcing_selection(raw_from_node_order, cur_from_node.node_id, supply_chain_graph = self.graph)
            # V5 FIX K: eq. (17.3) penalizes the backlog of supplier j, i.e. the qualified demand it still has
            # to serve (its due quantity left unserved, node debt), with respect to its current stock and
            # production rate. V4 used the quantity that supplier j had ordered upstream, which does not
            # reveal its overload.
            multi_path_analysis['starting_node_info']['qualified_demand_starting'] = max(0, cur_from_node.debt)
            multi_path_analysis['starting_node_info']['stock_starting'] = max(0, cur_from_node.stock)
            multi_path_analyses.append(multi_path_analysis)

        Q1opt = self.place_order_dual_supplier_cost(time,multi_path_analyses, raw_from_node_order)

        iout = -1
        for i in range(n):
            if (from_node.node_id == all_from_nodes[i].node_id):
                iout = i

        if (iout == 0):
            return [Q1opt]
        else:
            return [raw_from_node_order-Q1opt]


    def place_order_multiple_supplier(self, calltypedebug, time, raw_from_node_order, from_node, to_node, all_from_nodes):
        n = len(all_from_nodes)
        if (n<=1):
            return [raw_from_node_order]

        multi_path_analyses = []
        for cur_from_node in all_from_nodes:
            multi_path_analysis = self.DataSpace.multiple_sourcing_selection(raw_from_node_order, cur_from_node.node_id, supply_chain_graph = self.graph)
            multi_path_analyses.append(multi_path_analysis)

        lead_times_with_index = [
            (i, multi_path_analyses[i]['starting_node_info']['lead_time_starting']) 
            for i in range(n)
        ]
        sorted_suppliers = sorted(lead_times_with_index, key=lambda x: x[1])
        supplier_order = [idx for idx, lt in sorted_suppliers]

        # Give priority to the supplier with the lowest lead time, if it has the capability
        to_order = raw_from_node_order
        tmp_orders = []
        total_capacity = 0
        for i in range(n):
            idx = supplier_order[i]
            availability = (
                multi_path_analyses[idx]['starting_node_info']['stock_starting']+
                multi_path_analyses[idx]['starting_node_info']['capacity_starting']-
                multi_path_analyses[idx]['starting_node_info']['debt_starting']
            )
            capacity = multi_path_analyses[idx]['starting_node_info']['capacity_starting']
            total_capacity += capacity
            single_order = 0
            if (availability>0):
                single_order = min(availability,to_order)
                to_order -= single_order
            tmp_orders.append({'idx': idx, 'amount': single_order, 'capacity': capacity, 'node': all_from_nodes[idx]})
        
        if (to_order>0): # Still some amount is to be splitted
            for i in range(n):
                order = tmp_orders[i]
                trim = (to_order*order['capacity']/total_capacity)
                to_order -= trim
                order['amount'] += trim

        output = 0 
        for i in range(n):
            if (from_node.node_id == all_from_nodes[tmp_orders[i]['idx']].node_id):
                output = tmp_orders[i]['amount']
        
        return [output]

    # V5 FIX MB: allocation among several suppliers, computed once per (cycle, customer node)
    def _allocation(self, time, to_node, all_from_nodes, raw_order):
        key = (time, to_node.node_id)
        if getattr(self, '_alloc_key', None) != key and getattr(conf, 'CStaticAllocation', False):
            # V5: static baseline, split proportional to the production rate, no shared information used
            self._alloc_key = key
            total_rate = sum(n.nominal_production_rate for n in all_from_nodes)
            ratios = {n.node_id: n.nominal_production_rate / total_rate for n in all_from_nodes}
            self._alloc = {'order_ratio': ratios, 'due_total': to_node.due_amount(time),
                           'qd_share': lambda q, r=ratios: {k: q * v for k, v in r.items()}}
        if getattr(self, '_alloc_key', None) != key:
            self._alloc_key = key
            # V5 FIX ALLOC (a): eq. (17) is evaluated on the quantity that is actually split, i.e. the whole due
            # quantity of the customer node (all due orders, FIFO), not only on its oldest due order. Before this
            # fix the split ratio was computed on the oldest order (mean 48 units, periodic "a") and applied to
            # the whole due quantity (mean 199 units), so the congestion term K of eq. (17.3) was underestimated
            # and the lead time term favoured the Manufacturer Small.
            due_total = to_node.due_amount(time)
            q_alloc = due_total if due_total > 0 else raw_order
            ratios = {}
            for n in all_from_nodes:
                q = self.place_order_dual_supplier(1, time, q_alloc, n, to_node, all_from_nodes)[0]
                ratios[n.node_id] = (q / q_alloc) if q_alloc > 0 else 0.0
            # V5 FIX ALLOC (b): the qualified demand that each supplier uses for its own replenishment is split in
            # proportion to the production rates, consistently with the capacity that serves it. Before this fix
            # it was split by place_order_multiple_supplier (priority to the shortest lead time), a rule that was
            # independent of eq. (17) and loaded the Manufacturer Small beyond its capacity share.
            total_rate = sum(n.nominal_production_rate for n in all_from_nodes)
            qd_ratios = {n.node_id: n.nominal_production_rate / total_rate for n in all_from_nodes}
            def qd_share(total_qd, r=qd_ratios):
                return {k: total_qd * v for k, v in r.items()}
            self._alloc = {'order_ratio': ratios, 'due_total': due_total, 'qd_share': qd_share}
        return self._alloc

    # V5 FIX FC: demand history per node and forecast formula
    END_CUSTOMER_ID = '__END_CUSTOMER__'

    def record_demand(self, node_id, time, amount):
        if not hasattr(self, 'demand_hist'):
            self.demand_hist = {}
        h = self.demand_hist.setdefault(node_id, {})
        h[time] = h.get(time, 0) + amount

    def forecast_demand_history(self, node_id, time, alpha=0.3):
        # F_t = [sum_{j=0}^{H-1} alpha (1-alpha)^j d_{t-j}] / [1-(1-alpha)^H] / H
        # normalized exponential smoothing of the demand of the last H cycles, scaled by 1/H
        h = getattr(self, 'demand_hist', {}).get(node_id, {})
        H = conf.CForecastHorizon
        smoothed = sum(alpha * ((1 - alpha) ** j) * h.get(time - j, 0) for j in range(H))
        return smoothed / (1 - (1 - alpha) ** H) / H

    def place_order(self, time, from_node, to_node, all_from_nodes): # Calculate the order from upstream         
        FromNode_is_Retailer = (to_node is None)
        FromNode_is_Supplier = (from_node.node_id == "Supplier")

        ### Get last retailer order data to update forecasts
        if (FromNode_is_Retailer): 
            self.last_raw_order_retailer = self.DataSpace.get_last_demand(from_node.node_id)
            self.last_stock_retailer = self.DataSpace.get_last_stock(from_node.node_id)
            self.last_stockdeviation_retailer = self.DataSpace.get_last_stockdeviation(from_node.node_id)

        ### Get order information to be managed
        raw_from_node_order = 0 # Calculate here the order for the from_node
        order_id = -1
        if (FromNode_is_Retailer):
            ## Create a new order for the retailer
            amountRetailer = self.Retailer.Calculate_Ratailer_Order(from_node.demand_forecast, time)
            if (amountRetailer>0):
                if (conf.CEnableDataSpaceDDQ):
                    retailerDDQ = self.DataSpaceDDQ(amountRetailer, from_node.lead_time)
                else:
                    retailerDDQ = self.Retailer.LocalDDQ(amountRetailer, from_node.lead_time)
                self.record_demand(self.END_CUSTOMER_ID, time, amountRetailer) # V5 FIX FC
                self.retailer_order_counter += 1
                self.Retailer.AppendRetailerOrder(amountRetailer, self.retailer_order_counter, time, retailerDDQ)
            ## Get the first retailer order for which the lead time has been passed
            nextRetaileOrder = self.Retailer.PeekNextRetailerOrder(time,from_node.lead_time_actual)
            if (nextRetaileOrder):
                raw_from_node_order = nextRetaileOrder['amount']
                order_id = nextRetaileOrder['order_id']
        else:
            ## Get the first to_node order for which the lead time has been passed
            to_node_order = to_node.PeekNextOrder(time)
            if (to_node_order):
                raw_from_node_order = to_node_order['amount']
                order_id = to_node_order['order_id']

        ## Calculate the part of the order that can be satisfied by stock and the remaining part increase the debt
        # V5 FIX: deliver every due order (FIFO) up to the available stock, not only the oldest one.
        # The debt is the due quantity left unserved (state, not accumulated).
        # V5 FIX MB: with several suppliers the allocation of eq. (17) is computed once per customer node
        # and cycle, before any supplier delivers, and each supplier serves its share of the due quantity.
        # (V4 used a first/second supplier state variable, SplittedOrderDiff, replaced here.)
        multi_supplier = (to_node is not None) and (len(all_from_nodes) > 1)
        if multi_supplier:
            alloc = self._allocation(time, to_node, all_from_nodes, raw_from_node_order)
            split_ratio = alloc['order_ratio'][from_node.node_id]
            due_total = alloc['due_total']
        else:
            split_ratio = 1.0 if (raw_from_node_order > 0) else 0.0
            if (FromNode_is_Retailer):
                due_total = self.Retailer.due_amount(time, from_node.lead_time_actual)
            else:
                due_total = to_node.due_amount(time)
        due_share = due_total * split_ratio
        from_node_variation_request = min(due_share, max(0, from_node.stock))
        # V7 stochastic tests: a due delivery between nodes slips by one cycle with probability CDeliverySlipProb
        # (one draw per edge and cycle, so that every configuration sees the same random numbers; never in a projection,
        # which assumes nominal behaviour)
        if (not FromNode_is_Retailer) and getattr(conf, 'CDeliverySlipProb', 0) > 0 and not getattr(self, '_is_projection', False):
            if self.rng_slip.random() < conf.CDeliverySlipProb:
                from_node_variation_request = 0
        # V8 FIX B2: a node serving several customers (Supplier in Model B) accumulates its debt over them in the cycle
        if getattr(from_node, '_debt_time', None) == time:
            from_node.debt += due_share - from_node_variation_request
        else:
            from_node.debt = due_share - from_node_variation_request
        from_node._debt_time = time
        
        ## Update the stock levels for material transfer
        from_node.stock -= from_node_variation_request 

        satisfied_order_id = -1
        if (order_id>0):
            if (FromNode_is_Retailer): # The from_node is the retailer
                satisfied_order_id = self.Retailer.SatisfyRetailerOrder(time, order_id, from_node_variation_request, from_node.lead_time_actual)
            else:
                satisfied_order_id = to_node.SatisfyOrder(time, from_node_variation_request)
                if (to_node.transforms): # V5 FIX B: supplier deliveries are raw material for a transformation node
                    to_node.raw_stock += from_node_variation_request
                else:
                    to_node.stock += from_node_variation_request
        
        ## from_node - order generation
        # V8 FIX A1: oq(i) of eq. (1) = units requested from the suppliers and not yet received. V7 subtracted the
        # production of the cycle, a V4 leftover (then production added stock without consuming material); since V5
        # the raw material is already in the stock position, so the subtraction counted production twice.
        from_node_on_order_quantity = from_node.get_qualified_demand()
        if (from_node_on_order_quantity < 0):
            from_node_on_order_quantity = 0
        if (FromNode_is_Retailer):
            to_node_qualified_demand = self.Retailer.get_retailer_qualified_demand()
            self.retailer_qualified_demand = to_node_qualified_demand
        else:
            # V5 INFO DELAY: the supplier sees the orders of its customer only CInfoDelay cycles after they are
            # placed (material flows and lead times are unchanged); dataspace-shared data stay instantaneous
            D = getattr(conf, 'CInfoDelay', 0)
            to_node_qualified_demand = sum(o['amount'] for o in to_node.orders if o['cycle'] <= time - D)

        if (conf.CEnableDataSpaceControl):
            to_node_qualified_demand = self.retailer_qualified_demand

        # V5 FIX MB: V4 reset "SplittedDemandDif" (typo) instead of SplittedDemandDiff, so in Model B almost
        # every node used a stale split value as qualified demand. The split of the qualified demand among
        # several suppliers is now computed once per customer node and cycle (see _allocation).
        if multi_supplier:
            from_node_qualified_demand = alloc['qd_share'](to_node_qualified_demand)[from_node.node_id]
        else:
            from_node_qualified_demand = to_node_qualified_demand
        if (from_node_qualified_demand < 0):
            from_node_qualified_demand = 0

        ## Get the demand forecast
        # V5 FIX FC: same forecast formula for local and dataspace forecasting (see forecast_demand_history).
        # Dataspace forecast F(R): end customer demand history. Local forecast F(i): orders received by node i.
        retailer_forecast_demand = self.forecast_demand_history(self.END_CUSTOMER_ID, time)
        if (FromNode_is_Retailer):
            to_node_forecast_demand = retailer_forecast_demand
        else:
            to_node_forecast_demand = self.forecast_demand_history(from_node.node_id, time)
        demand_forecast = to_node_forecast_demand
        if (conf.CEnableDataSpaceForecast):
            demand_forecast = retailer_forecast_demand
            if multi_supplier:  # V8 FIX A4: share of F(R), as for the qualified demand (the local forecast already sees the share)
                demand_forecast = alloc['qd_share'](retailer_forecast_demand)[from_node.node_id]

        Amplification = conf.CForecastAmplif
        if (from_node.stock>=from_node.stock_limit_order_point):
            Amplification = 1.0

        # V5 FIX B: the stock position of a transformation node includes the raw material not yet processed
        from_node_position = from_node.stock + from_node.raw_stock
        if (conf.CEnableUseForecast):
            from_node_NFP = from_node_position+from_node_on_order_quantity-(from_node_qualified_demand + Amplification*demand_forecast)
        else:
            from_node_NFP = from_node_position+from_node_on_order_quantity-from_node_qualified_demand
        
        from_node_order = max(0, (from_node.stock_order_point-from_node_NFP))

        order_downstream = from_node_order

        if FromNode_is_Supplier:
            order_downstream = 0

        if (order_downstream>0):
            from_node_order_id = from_node.get_new_order_id()
            from_node.AppendOrder(order_downstream, from_node_order_id, time)
            # V5 FIX FC: the order placed by from_node is demand observed by its supplier(s)
            # V8 FIX A4: with several suppliers each one observes its share of the order (split as the qualified demand,
            # in proportion to the production rates); V7 recorded the whole order for every supplier, so that in Model B
            # each manufacturer forecast the whole demand and the bullwhip ratios were computed on duplicated orders.
            sups = [self.graph.nodes[u]['node'] for u, _ in self.graph.in_edges(from_node.node_id)]
            tot_rate = sum(s.nominal_production_rate for s in sups)
            for s in sups:
                share = (s.nominal_production_rate / tot_rate) if (len(sups) > 1 and tot_rate > 0) else 1.0
                self.record_demand(s.node_id, time + getattr(conf, 'CInfoDelay', 0), order_downstream * share)  # V5 INFO DELAY
            ph = self.__dict__.setdefault('placed_hist', {}).setdefault(from_node.node_id, {})
            ph[time] = ph.get(time, 0) + order_downstream

        # Update dataspace history
        self.DataSpace.demand_history_append(from_node.node_id, raw_from_node_order)
        self.DataSpace.stock_history_append(from_node.node_id, from_node.stock)
        self.DataSpace.qualified_demand_history_append(from_node.node_id, from_node.get_qualified_demand())
        self.DataSpace.debt_history_append(from_node.node_id, from_node.debt)        
        self.DataSpace.stockdeviation_history_append(from_node.node_id, (from_node.stock_order_point-from_node.stock))
 
        return from_node_variation_request

    def simulate_step(self, time):
        self._t_now = time
        if conf.CEnableDataSpaceDDQ and getattr(conf, 'CEnableDDQProjection', False) and not getattr(self, '_is_projection', False):
            self._snapshot = None
            self._snapshot = copy.deepcopy(self)  # V7: state at the start of cycle t, used by ProjectionDDQ

        ### INITIALISE DATASPACE
        if (time == 0):
            for node_id in self.graph.nodes:
                node = self.graph.nodes[node_id]['node']
                self.DataSpace.demand_history_append(node.node_id, 0)
                self.DataSpace.stock_history_append(node.node_id, node.stock)
                self.DataSpace.qualified_demand_history_append(node.node_id, node.get_qualified_demand())
                self.DataSpace.debt_history_append(node.node_id, node.debt)        
                self.DataSpace.stockdeviation_history_append(node.node_id, (node.stock_order_point-node.stock))

        ### Production for all nodes
        self.productionreport = {}
        for node_id in self.graph.nodes:
            node = self.graph.nodes[node_id]['node']
            production = node.produce()
            self.productionreport[node_id] = production

        ### Place orders between nodes
        # 1) - For the retailer
        for node_id in self.graph.nodes:
            node = self.graph.nodes[node_id]['node']
            outcoming_edges = self.graph.out_edges(node_id, data=True)
            incoming_edges = self.graph.in_edges(node_id, data=True)            
            if (len(outcoming_edges) == 0): # This is the retailer
                from_node = node
                to_node = None
                all_from_nodes = []
                for in_from_node, in_to_node, data in incoming_edges:
                    in_to_node = self.graph.nodes[in_to_node]['node']
                    in_from_node = self.graph.nodes[in_from_node]['node']
                    all_from_nodes.append(in_to_node)
                retailer_stock_variation_request = self.place_order(time, from_node, to_node, all_from_nodes)

        # 2) - All the other nodes
        for from_node_id, to_node_id, data in self.graph.edges(data=True):
            capacity = data['capacity']
            from_node_outcoming_edges = self.graph.out_edges(to_node_id, data=True)
            from_node_incoming_edges = self.graph.in_edges(to_node_id, data=True)    
            all_from_nodes = []
            for in_from_node_id, in_to_node_id, in_data in from_node_incoming_edges:
                in_to_node = self.graph.nodes[in_to_node_id]['node']
                in_from_node = self.graph.nodes[in_from_node_id]['node']
                all_from_nodes.append(in_from_node)
            to_node = self.graph.nodes[to_node_id]['node']
            from_node = self.graph.nodes[from_node_id]['node']
            if (len(all_from_nodes)==0):
                all_from_nodes.append(from_node)    
            from_node_variation_request = self.place_order(time, from_node, to_node, all_from_nodes)
        ### 

        for node_id in self.graph.nodes:
            node = self.graph.nodes[node_id]['node']
            node.stock_history_store()

    def display_status(self):
        print("Node Status:")
        for node_id in self.graph.nodes:
            node = self.graph.nodes[node_id]['node']
            if node.production_history:
                node_last_production = node.production_history[-1]
            else:
                node_last_production = 0
            print(f"Node {node_id}: Stock = {node.stock}, Demand Forecast = {node.demand_forecast}, Last production = {node_last_production}")

        print("\nEdge Flows:")
        for from_node, to_node, data in self.graph.edges(data=True):
            print(f"Edge {from_node} -> {to_node}: Flow = {data['flow']}")

    def visualize(self):
        pos = nx.spring_layout(self.graph)
        labels = {node: f"{node}\nStock: {self.graph.nodes[node]['node'].stock}\nForecast: {self.graph.nodes[node]['node'].demand_forecast}" for node in self.graph.nodes}
        edge_labels = {(u, v): f"Flow: {data['flow']}" for u, v, data in self.graph.edges(data=True)}

        plt.figure(figsize=(12, 8))
        nx.draw(self.graph, pos, with_labels=True, labels=labels, node_size=2000, node_color="lightblue")
        nx.draw_networkx_edge_labels(self.graph, pos, edge_labels=edge_labels)
        plt.title("Supply Chain Visualization")
        plt.show()

    def printnetwork(self):
        #pos = nx.spring_layout(self.graph, scale=10, seed=42)
        #pos = nx.planar_layout(self.graph)
        pos = nx.spring_layout(self.graph, k=100.0, iterations=10000, seed=42)
        #pos = {node: (i, 0) for i, node in enumerate(self.graph.nodes())} # Horizontally
        #pos = {node: (0, i) for i, node in enumerate(self.graph.nodes())} # Vertically
        node_labels = {
            node: f"{node}\nMax Prod. rate: {data['node'].production_rate}"
            for node, data in self.graph.nodes(data=True)
        }        
        # plt.figure(figsize=(10, 6))
        # nx.draw_networkx(self.graph, pos, with_labels=False, node_color="skyblue", node_size=3000, font_size=12, edge_color="gray")
        # nx.draw_networkx_labels(self.graph, pos, labels=node_labels, font_size=12, font_color="black")         
        # nx.draw_networkx_edge_labels(self.graph, pos, edge_labels={(u, v): d['capacity'] for u, v, d in self.graph.edges(data=True)}, font_color="red")    
        plt.figure(figsize=(12, 6))
        nx.draw_networkx_edges(self.graph, pos, arrowstyle='-|>', arrowsize=20, edge_color="gray")
        nx.draw_networkx_nodes(self.graph, pos, node_color="lightblue", node_size=2000)
        nx.draw_networkx_labels(self.graph, pos, labels=node_labels, font_size=10)        
        plt.title("Supply Chain Layout")
        plt.axis("off")  # Turn off axes
        plt.show()  

    def plot_stock_history(self):
        plt.figure(figsize=(10, 6))
        retailer_total_amount_satified = sum(o['original_amount'] for o in self.Retailer.satisfied_retailer_orders)
        retailer_num_orders_satisfied = len(self.Retailer.satisfied_retailer_orders)         
        print(f"Node Retailer: \n" 
                f"total amount satisfied = {retailer_total_amount_satified:.4f}, num orders satisfied = {retailer_num_orders_satisfied:.4f},\n")

        for node_id in self.graph.nodes:
            node = self.graph.nodes[node_id]['node']
            total_amount_satified = sum(o['original_amount'] for o in node.satisfied_orders)
            num_orders_satisfied = len(node.satisfied_orders)         
            stock_values = np.array(node.stock_history)
            stock_TOYdev_history = np.array(node.stock_TOYdev_history)
            stock_TORdev_history = np.array(node.stock_TORdev_history)
            demand_debt_history = np.array(node.debt_history) 
            variance = np.var(stock_values)
            std_dev = np.std(stock_values)
            stock_out_percentage = (np.sum(stock_values == 0) / len(stock_values)) * 100
            stock_underTOR_percentage = (np.sum(stock_TORdev_history <= 0) / len(stock_values)) * 100
            debt_status_percentage = (np.sum(demand_debt_history > 0) / len(stock_values)) * 100
            print(f"Node {node_id}: var = {variance:.4f}, std_dev = {std_dev:.4f}, stock_out % = {stock_out_percentage:.4f},\n" 
                  f"stock_under TOR % = {stock_underTOR_percentage:.4f}, debt % = {debt_status_percentage:.4f},\n"
                  f"total amount satisfied = {total_amount_satified:.4f}, num orders satisfied = {num_orders_satisfied:.4f},\n")
            plt.plot(node.stock_history, label=f"Node {node_id}")
        plt.xlabel("Simulation Step")
        plt.ylabel("Stock Level")
        plt.title("Historical Stock Levels")
        plt.legend()
        plt.grid()
        plt.show()

    def plot_debt_history(self):
        plt.figure(figsize=(10, 6))
        for node_id in self.graph.nodes:
            node = self.graph.nodes[node_id]['node']
            plt.plot(node.debt_history, label=f"Node {node_id}")
        plt.xlabel("Simulation Step")
        plt.ylabel("Debt Level")
        plt.title("Historical Debt Levels")
        plt.legend()
        plt.grid()
        plt.show()
