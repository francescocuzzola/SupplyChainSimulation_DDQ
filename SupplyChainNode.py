import Configuration as conf
from collections import deque
import numpy as np

class SupplyChainNode:

    def __init__(self, node_id, initial_stock=100, max_production_rate=10, initial_demand_forecast=10, lead_time = 1):
        # Characteristics
        self.node_id = node_id
        self.max_stock = conf.CStockMaxLevelPU*initial_stock
        self.production_rate = max_production_rate
        self.nominal_production_rate = max_production_rate # V5: nominal rate, used by the static allocation baseline
        self.stock_limit_order_point = conf.CStockLimitOrderPointPU*initial_stock # V6: nominal level S0, gate of the amplification k
        self.stock_order_point = conf.CStockOrderPointPU*initial_stock # V6: TOY, replenishment threshold (was TOR in V5)
        self.stock_red_point = conf.CStockRedPU*initial_stock # V6: TOR, top of red zone, indicator only
        self.lead_time = lead_time
        _MISMATCH_NODES = {"Manufacturer", "Manufacturer Big", "Manufacturer Small", "Supplier"}
        self.lead_time_actual = lead_time + (conf.CLeadTimeMismatch if node_id in _MISMATCH_NODES else 0)

        # Status
        self.stock = initial_stock
        self.demand_forecast = initial_demand_forecast # Initial demand forecast set to last production
        self.next_demand_forecast = initial_demand_forecast
        self.order = 0
        self.next_order = 0        
        self.debt = 0
        # V5 FIX B: a producing node with an upstream supplier transforms the received material 1:1.
        # raw_stock is the material received and not yet processed (set in SupplyChain.add_edge).
        self.transforms = False
        self.raw_stock = 0
        self.order_id = 0
        self.orders = deque() # Generated orders
        self.satisfied_orders = deque() # Generated orders

        # self.satisfied_retailer_orders.append({
        #     'order_id': curr_order_id,
        #     'cycle_created': curr_order_time,
        #     'cycle_closed': time,
        #     'original_amount': curr_order_original_amount,
        #     'amount': curr_order_amount,
        #     'DDQ': curr_order_DDQ,
        #     'delay': delay
        #     })

        # self.retailer_orders.append({
        #     'order_id': retailer_order_id,
        #     'cycle': time,
        #     'original_amount': amount,
        #     'amount': amount,
        #     'DDQ': retailerDDQ
        # })

        # History
        self.stock_history = [self.stock]  # Track historical stock levels
        self.stock_TOYdev_history = [self.stock-self.stock_order_point]  # V6: deviation from TOY (replenishment threshold)
        self.stock_TORdev_history = [self.stock-self.stock_red_point]  # V6: deviation from TOR (top of red)
        self.production_history = [int(max_production_rate/2)] # Set production hostory to half the production rate
        self.debt_history = [0]

    def get_new_order_id(self):
        self.order_id += 1
        return self.order_id

    def AppendOrder(self, amount, order_id, time):
        if (amount<=0):
            return        
        self.orders.append({
            'order_id': order_id,
            'cycle': time,
            'amount': amount,
            'original_amount': amount
        })

    def forecast_demand_exponential(self, forecast_horizon=7, alpha=0.3):
        orders = self.orders
        if len(orders) == 0:
            return 0
        iterator = reversed(orders)
        first_order = next(iterator)
        forecast = first_order['original_amount']
        if (forecast_horizon==1):
            return forecast

        for order in iterator:
            forecast = alpha * order['original_amount'] + (1 - alpha) * forecast
        
        return (forecast)

    def due_amount(self, time):
        # V5 FIX: total residual quantity of the orders of this node whose lead time has elapsed
        return sum(o['amount'] for o in self.orders if time >= o['cycle'] + self.lead_time_actual)

    def PeekNextOrder(self,time):
        n = len(self.orders) 
        min_time_order = None
        min_time = float('inf')
        if (n>0):
            for i in range(1, n+1):
                order = self.orders[n-i]
                if (order['cycle']<min_time):
                    min_time = order['cycle']
                    min_time_order = order    
        if (min_time_order):
            if (time>=min_time_order['cycle']+self.lead_time_actual):
                return min_time_order      
        return None     
       
    def UpdateDebt(self, is_retailer, raw_from_node_order):
        from_node_order = raw_from_node_order + self.debt
        from_node_availability = self.stock
        from_node_variation_request = from_node_order
        if (from_node_variation_request > from_node_availability):
            from_node_variation_request = from_node_availability
        # Update debt
        if (raw_from_node_order > from_node_availability): 
            new_debt = (raw_from_node_order - from_node_availability)
            self.debt += new_debt
        elif ((self.debt > 0) & (from_node_variation_request > raw_from_node_order)):
            debt_reduction = (from_node_variation_request-raw_from_node_order)
            self.debt -= debt_reduction
            if (self.debt < 0): # Error
                print("Simulation error on node")
                self.debt = 0
        return from_node_variation_request

    def SatisfyOrder(self,time,from_node_variation_request):
        retailer = False
        if (self.node_id=="Retailer"):
            retailer = True
        toDequeue = from_node_variation_request
        n = len(self.orders)
        satisfied_order_id = -1 
        while (toDequeue>0) and (n>0):       
            curr_order_original_amount = (self.orders[0])['original_amount']
            curr_order_amount = (self.orders[0])['amount']
            curr_order_time = (self.orders[0])['cycle']
            curr_order_id = (self.orders[0])['order_id']   
            if (time>=curr_order_time+self.lead_time_actual):
                if (curr_order_amount<=toDequeue):
                    satisfied_order_id = curr_order_id
                    #order=self.orders.popleft()
                    self.orders.remove(self.orders[0])
                    n = len(self.orders)
                    toDequeue = toDequeue-curr_order_amount
                    self.satisfied_orders.append({
                        'order_id': curr_order_id,
                        'cycle_created': curr_order_time,
                        'cycle_closed': time,
                        'amount': curr_order_amount,
                        'original_amount': curr_order_original_amount
                        })
                    #if (retailer):
                        # print("Retailer satisfied order: " + str(curr_order_id)+ " / Original amount: "+str(curr_order_original_amount))
                        # print('COMPLETED ORDER '+str(curr_order_id))
                        # print('Staisfied now: '+str(curr_order_amount))
                        # input('Original amount: '+str(curr_order_original_amount))                        
                else:   
                    (self.orders[0])['amount'] = (curr_order_amount-toDequeue)
                    #if (retailer):
                        # print('PARTIAL ORDER '+str(curr_order_id))
                        # print('Staisfied now: '+str(toDequeue))         
                        #input('Remaining: '+str(curr_order_amount-toDequeue))   
                    toDequeue = 0
            else:
                return satisfied_order_id
        return satisfied_order_id
    
    def get_qualified_demand(self):
        """
        Returns qualified demand (i.e. orders recived but not yet shipped)
        """
        # Sum the amounts for the pending orders of this node
        committed = 0
        for order in self.orders:
            committed += order['amount']
        return committed

    def update_node_demand_forecast(self, forecast): # Update the demand foreact for the next iteration
        self.demand_forecast = forecast # self.next_demand_forecast
        self.next_demand_forecast = forecast

    def produce(self):
        ThisIsSupplierNode = (self.node_id=="Supplier")
        limit_production_amount = (self.max_stock-self.stock)
        toProduce = self.debt
        if (toProduce < 0):
            toProduce = 0        
        if (self.stock_order_point>self.stock):
            toProduce += (self.stock_order_point-self.stock)
        production_amount = min(self.production_rate, toProduce, limit_production_amount)
        if (self.transforms): # V5 FIX B: production consumes the material received from the supplier
            production_amount = max(0, min(production_amount, self.raw_stock))
            self.raw_stock -= production_amount
        self.stock += production_amount
        self.production_history.append(production_amount)
        return production_amount

    def stock_history_store(self):
        self.stock_history.append(self.stock)
        self.stock_TOYdev_history.append(self.stock-self.stock_order_point)  # V6: deviation from TOY (replenishment threshold)
        self.stock_TORdev_history.append(self.stock-self.stock_red_point)  # V6: deviation from TOR (top of red)
        self.debt_history.append(self.debt)