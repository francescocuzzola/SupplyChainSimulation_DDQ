import networkx as nx
import Configuration as conf
import math

class DataSpaceForSupplyChainNode:

    def __init__(self, node_id):
        self.node_id = node_id
        self.demand_history = []
        self.stock_history = []
        self.debt_history = []
        self.qualified_demand_history = []
        self.stockdeviation_history = []        

class DataSpaceForSupplyChain:
    def __init__(self):
        self.graph = nx.DiGraph()

    def add_node(self, node_id):
        node = DataSpaceForSupplyChainNode(node_id)
        self.graph.add_node(node_id, node=node)

    def add_edge(self, from_node, to_node, capacity=100):
        self.graph.add_edge(from_node, to_node, capacity=capacity)

    def demand_history_append(self,node_id,demand):
        node = self.graph.nodes[node_id]['node']
        node.demand_history.append(demand)

    def stock_history_append(self,node_id,stock):
        node = self.graph.nodes[node_id]['node']
        node.stock_history.append(stock)

    def debt_history_append(self,node_id,debt):
        node = self.graph.nodes[node_id]['node']
        node.debt_history.append(debt)       

    def qualified_demand_history_append(self,node_id,debt):
        node = self.graph.nodes[node_id]['node']
        node.qualified_demand_history.append(debt) 

    def stockdeviation_history_append(self,node_id,stock_dev):
        node = self.graph.nodes[node_id]['node']
        node.stockdeviation_history.append(stock_dev)

    def get_last_demand(self, node_id):
        if node_id not in self.graph.nodes:
            return -1
        node = self.graph.nodes[node_id]['node']
        if not node.demand_history:
            return -1
        return node.demand_history[-1]
    
    def get_last_stock(self, node_id):
        # V8 FIX A2: the dataspace shows the current state of the nodes ("real time visibility", Sections 5.4 and 6.2.2).
        # V7 returned the value published by each node in the middle of the previous cycle, before its inbound delivery.
        lg = getattr(self, 'live_graph', None)
        if lg is not None and node_id in lg.nodes:
            return lg.nodes[node_id]['node'].stock
        if node_id not in self.graph.nodes:
            return -1
        node = self.graph.nodes[node_id]['node']
        if not node.stock_history:
            return -1
        return node.stock_history[-1]

    def get_qualified_demand(self, node_id):
        lg = getattr(self, 'live_graph', None)  # V8 FIX A2: current open orders of the node
        if lg is not None and node_id in lg.nodes:
            return lg.nodes[node_id]['node'].get_qualified_demand()
        if node_id not in self.graph.nodes:
            return -1
        node = self.graph.nodes[node_id]['node']
        if not node.qualified_demand_history:
            return -1
        return node.qualified_demand_history[-1]

    def get_true_qualified_demand(self, node_id, customer_id):
        """V7 FIX DDQ: qualified demand of node_id, i.e. the open orders that its customer has placed on it.
        get_qualified_demand(customer_id) returns the open orders placed by customer_id on its suppliers
        (its on-order quantity), which for a single supplier is the qualified demand of that supplier."""
        if customer_id is None:
            return 0
        return max(0, self.get_qualified_demand(customer_id))

    def get_last_stockdeviation(self, node_id):
        if node_id not in self.graph.nodes:
            return -1
        node = self.graph.nodes[node_id]['node']
        if not node.stockdeviation_history:
            return -1
        return node.stockdeviation_history[-1]    
    
    #############################################
    # DDQ Methods - Linear Supply Chain

    def get_node_capacity(self, node_id, supply_chain_graph):
        if node_id not in supply_chain_graph.nodes:
            return 0
        node = supply_chain_graph.nodes[node_id]['node']
        return node.production_rate

    def get_node_lead_time(self, node_id, supply_chain_graph):
        if node_id not in supply_chain_graph.nodes:
            return 0
        node = supply_chain_graph.nodes[node_id]['node']
        return node.lead_time

    def _get_upstream_path(self, starting_node_id):
        """
        Goes upstream the supply chain till the supplier
        Returns: List of node_id from starting_node toward supplier
        """
        path = []
        current_node_id = starting_node_id
        while True:
            predecessors = list(self.graph.predecessors(current_node_id))
            if not predecessors:
                break
            upstream_node_id = predecessors[0]
            path.append(upstream_node_id)
            current_node_id = upstream_node_id
        return path

    def _analyze_linear_path_for_ddq(self, retailer_node_id, upstream_path, amount_needed, supply_chain_graph, retailer_qd=0):
        """
        Analyzes a single path for a linear supply chain to calculate DDQ
        """
        cumulative_lead_time = 0
        accumulated_stock = 0
        accumulated_debt = 0
        accumulated_production = 0
        bottleneck_capacity = float('inf')
        path_analysis = []
        
        fulfillment_node = None
        lead_time_to_fulfillment = 0
        can_fulfill_from_stock = False
        
        stock_retailer = self.get_last_stock(retailer_node_id)
        debt_retailer = 0
        # V7 FIX DDQ: the new order is served after the open end customer orders (FIFO), so the retailer stock must
        # cover qd(R) + O. V6 subtracted the on-order quantity of the retailer (get_qualified_demand) instead of qd(R).
        qualified_demand_retailer = retailer_qd
        if (amount_needed<=(stock_retailer-qualified_demand_retailer)):
            can_fulfill_from_stock = True
            lead_time_to_fulfillment = 0
            production_cycles_needed = 0
            fulfillment_node = retailer_node_id
            accumulated_stock = stock_retailer
            accumulated_debt = debt_retailer
            return {
                'cumulative_lead_time': cumulative_lead_time, 
                'lead_time_to_fulfillment': lead_time_to_fulfillment, 
                'production_cycles_needed': production_cycles_needed,
                'can_fulfill_from_stock': can_fulfill_from_stock,
                'fulfillment_node': fulfillment_node, 
                'total_stock_available': accumulated_stock,
                'total_debt_pending': accumulated_debt,
                'net_stock_available': accumulated_stock - accumulated_debt,
                'bottleneck_capacity': bottleneck_capacity if bottleneck_capacity != float('inf') else 0,
                'path_length': len(upstream_path),
                'path_analysis': path_analysis
            }

        # V7 FIX DDQ, eq. (13.3): the net availability along the path starts from the retailer stock net of qd(R),
        # counted once (Appendix J2); V6 ignored both the retailer stock and qd(R) in the upstream scan.
        accumulated_stock = stock_retailer - qualified_demand_retailer
        downstream_id = retailer_node_id
        for node_id in upstream_path:
            stock = self.get_last_stock(node_id)
            debt = 0
            # V7 FIX DDQ, eq. (14): the weight uses the qualified demand of node k (open orders of its customer);
            # V6 used the on-order quantity of node k.
            qualified_demand = self.get_true_qualified_demand(node_id, downstream_id)
            # V7 FIX DDQ, eq. (13): L(i) is the inbound lead time of node i (Table 2), so material shipped by node k
            # reaches the retailer after the lead times of the nodes below k; L(R) is added by the caller. V6 used L(k).
            lt_node = downstream_id
            downstream_id = node_id
                        
            capacity = self.get_node_capacity(node_id, supply_chain_graph)
            lead_time = self.get_node_lead_time(lt_node, supply_chain_graph)
            
            if (conf.CEnableDataSpaceDDQWeigth):
                if ((stock+qualified_demand)>0):
                    weight = 1-max(0, stock / (stock+qualified_demand))
                else:
                    weight = 1.
            else:
                weight = 1.    

            cumulative_lead_time += lead_time*weight

            if stock > 0:
                accumulated_stock += stock

            if capacity > 0:
                accumulated_production += capacity
                if capacity < bottleneck_capacity:
                    bottleneck_capacity = capacity

            path_analysis.append({
                'node_id': node_id,
                'stock': stock,
                'debt': debt,
                'capacity': capacity,
                'lead_time': lead_time,
                'cumulative_lead_time': cumulative_lead_time,
                'accumulated_stock': accumulated_stock,
                'accumulated_debt': accumulated_debt
            })
            
            accumulated_net_stock_at_this_node = (accumulated_stock + accumulated_production)

            if (fulfillment_node is None) and (accumulated_net_stock_at_this_node >= amount_needed):
                fulfillment_node = node_id
                lead_time_to_fulfillment = cumulative_lead_time
                can_fulfill_from_stock = True

            remain_amount = max(0,amount_needed-accumulated_net_stock_at_this_node)

        if fulfillment_node is None: # There is not enough stock in the supply chain 
            net_stock_available = accumulated_stock+accumulated_production
            shortage = amount_needed - net_stock_available   # V7: net availability may be negative (qd(R) > stock)
            
            if bottleneck_capacity > 0 and bottleneck_capacity != float('inf'):
                #production_cycles_needed = math.ceil(shortage / bottleneck_capacity)
                production_cycles_needed = math.ceil(shortage / accumulated_production)
            else:
                production_cycles_needed = math.ceil(shortage / max(1, amount_needed * 0.1))*0
                production_cycles_needed = float('inf')
            
            fulfillment_node = upstream_path[-1] if upstream_path else None
            lead_time_to_fulfillment = cumulative_lead_time
            can_fulfill_from_stock = False
        else:
            production_cycles_needed = 0
        
        return {
            'cumulative_lead_time': cumulative_lead_time, 
            'lead_time_to_fulfillment': lead_time_to_fulfillment, 
            'production_cycles_needed': production_cycles_needed,
            'can_fulfill_from_stock': can_fulfill_from_stock,
            'fulfillment_node': fulfillment_node, 
            'total_stock_available': accumulated_stock,
            'total_debt_pending': accumulated_debt,
            'net_stock_available': accumulated_stock - accumulated_debt,
            'bottleneck_capacity': bottleneck_capacity if bottleneck_capacity != float('inf') else 0,
            'path_length': len(upstream_path),
            'path_analysis': path_analysis
        }

    def calculate_ddq_linear_from_dataspace(self, amount_needed, retailer_node_id, retailer_lead_time, supply_chain_graph, retailer_qd=0):
        retailer_upstream_path = self._get_upstream_path(retailer_node_id)
        if not retailer_upstream_path:
            input('*** ERROR: strike a button')
            return retailer_lead_time
        
        analysis = self._analyze_linear_path_for_ddq(
            retailer_node_id,
            retailer_upstream_path,
            amount_needed,
            supply_chain_graph,
            retailer_qd)
        
        if analysis['can_fulfill_from_stock']:
            ddq = retailer_lead_time + analysis['lead_time_to_fulfillment'] + conf.CFT_FS_DDQSafteyMargin
        else:
            ddq = retailer_lead_time + (analysis['lead_time_to_fulfillment'] + 
                   analysis['production_cycles_needed']) + conf.CFT_FP_DDQSafteyMargin

        return ddq

    #############################################
    # DDQ Methods - Multiple path Supply Chain

    def _get_all_upstream_paths(self, starting_node_id, current_path=None):
        """
        Explores all possible upstream paths in the supply chain from starting_node
        Returns: List of paths, where each path is a list of node_ids from starting_node toward suppliers
        """
        if current_path is None:
            current_path = []
        
        predecessors = list(self.graph.predecessors(starting_node_id))
        
        # Base case: no more predecessors (reached a supplier node)
        if not predecessors:
            return [current_path] if current_path else [[]]
        
        # Recursive case: explore all predecessor branches
        all_paths = []
        for upstream_node_id in predecessors:
            new_path = current_path + [upstream_node_id]
            # Recursively get all paths from this upstream node
            sub_paths = self._get_all_upstream_paths(upstream_node_id, new_path)
            all_paths.extend(sub_paths)
        
        return all_paths
    
    def multiple_sourcing_selection(self, amount_needed, starting_node_id, supply_chain_graph):
        """
        Retrieve the total lead times along every path
        """
        multi_path_analysis = None
        all_upstream_paths = self._get_all_upstream_paths(starting_node_id)
        
        if not all_upstream_paths or all_upstream_paths == [[]]:
            print('*** ERROR no upstream path is available')
            input('Strike a button')
            return multi_path_analysis

        multi_path_analysis = self._multiple_sourcing_analyze_multiple_paths(starting_node_id, all_upstream_paths, amount_needed, supply_chain_graph)

        return multi_path_analysis

    def _multiple_sourcing_analyze_multiple_paths(self, starting_node_id, all_upstream_paths, amount_needed, supply_chain_graph):
        """
        Analyzes all possible upstream paths and determines the best dual sourcing strategy
        """
        stock_starting = self.get_last_stock(starting_node_id)
        debt_starting = 0*self.get_last_demand(starting_node_id) # DISABLED
        qualified_demand_starting = self.get_qualified_demand(starting_node_id)     
        capacity_starting = self.get_node_capacity(starting_node_id, supply_chain_graph)
        lead_time_starting = self.get_node_lead_time(starting_node_id, supply_chain_graph)        

        starting_node_info = {
            'stock_starting': stock_starting,
            'debt_starting': debt_starting,
            'qualified_demand_starting': qualified_demand_starting,
            'capacity_starting': capacity_starting,
            'lead_time_starting': lead_time_starting
        }

        path_analyses = []
    
        for path_idx, upstream_path in enumerate(all_upstream_paths):
            cumulative_lead_time = 0
            accumulated_stock = 0
            accumulated_qualified_demand = 0
            accumulated_debt = 0
            accumulated_production = 0
          
            for node_id in upstream_path:
                stock = self.get_last_stock(node_id)
                debt = 0*self.get_last_demand(node_id) # DISABLED
                qualified_demand = self.get_qualified_demand(node_id)
                capacity = self.get_node_capacity(node_id, supply_chain_graph)
                lead_time = self.get_node_lead_time(node_id, supply_chain_graph)

                if (conf.CEnableDataSpaceDDQWeigth):
                    if ((stock+qualified_demand)>0):
                        weight = 1-max(0, stock / (stock+qualified_demand))
                    else:
                        weight = 1.
                else:
                    weight = 1.    

                cumulative_lead_time += lead_time*weight
                
                if stock > 0:
                    accumulated_stock += stock
                if debt > 0:
                    accumulated_debt += debt
                if qualified_demand > 0:
                    accumulated_qualified_demand += qualified_demand
                if capacity > 0:
                    accumulated_production += capacity

                accumulated_net_stock_at_this_node = (accumulated_stock+accumulated_production)

            path_analyses.append({
                'path_index': path_idx,
                'path': upstream_path,
                'cumulative_lead_time': cumulative_lead_time,
                'total_stock_available': accumulated_stock,
                'total_debt_pending': accumulated_debt,
                'net_stock_available': accumulated_net_stock_at_this_node,
                'accumulated_capacity': accumulated_production,
                'accumulated_qulified_demand': accumulated_qualified_demand,
                'path_length': len(upstream_path)})

        if not path_analyses:
            return None
        
        return {
            'starting_node_info': starting_node_info,
            'all_paths': path_analyses
        }

    def _analyze_multiple_paths_for_ddq(self, retailer_node_id, all_upstream_paths, amount_needed, supply_chain_graph, retailer_qd=0):
        """
        Analyzes all possible upstream paths and determines the best fulfillment strategy
        Returns: Dictionary with analysis of all paths and the optimal fulfillment plan
        """

        stock_retailer = self.get_last_stock(retailer_node_id)
        debt_retailer = 0
        qualified_demand_retailer = retailer_qd   # V7 FIX DDQ, as in the linear case
        if (amount_needed<=(stock_retailer-qualified_demand_retailer)):
            can_fulfill_from_stock = True
            cumulative_lead_time = 0
            lead_time_to_fulfillment = 0
            production_cycles_needed = 0
            bottleneck_capacity = 0
            fulfillment_node = retailer_node_id
            accumulated_stock = stock_retailer
            accumulated_debt = debt_retailer
            optimal_path = {
                'ddq': 0,
                'cumulative_lead_time': cumulative_lead_time, 
                'lead_time_to_fulfillment': lead_time_to_fulfillment, 
                'production_cycles_needed': production_cycles_needed,
                'can_fulfill_from_stock': can_fulfill_from_stock,
                'fulfillment_node': fulfillment_node, 
                'total_stock_available': accumulated_stock,
                'total_debt_pending': accumulated_debt,
                'net_stock_available': accumulated_stock - accumulated_debt,
                'bottleneck_capacity': bottleneck_capacity if bottleneck_capacity != float('inf') else 0,
                'path_length': 0,
                'path_analysis': []
            }
            return {
                'optimal_path': optimal_path,
                'all_paths': [],
                'num_paths_analyzed': 1
            }

        path_analyses = []
    
        for path_idx, upstream_path in enumerate(all_upstream_paths):
            cumulative_lead_time = 0
            accumulated_stock = 0
            accumulated_qualified_demand = 0
            accumulated_debt = 0
            accumulated_production = 0
            bottleneck_capacity = float('inf')
            total_capacity = 0
            path_analysis_details = []
            
            fulfillment_node = None
            lead_time_to_fulfillment = 0
            can_fulfill_from_stock = False
            
            # V7 FIX DDQ: start from the retailer stock net of qd(R), counted once; V6 subtracted the last order
            # placed by every node of the path ("debt") and ignored the retailer stock.
            accumulated_stock = stock_retailer - qualified_demand_retailer
            downstream_id = retailer_node_id
            for node_id in upstream_path:
                stock = self.get_last_stock(node_id)
                debt = 0
                qualified_demand = self.get_true_qualified_demand(node_id, downstream_id)
                # V7 FIX DDQ, eq. (13): L(i) is the inbound lead time of node i (Table 2), so material shipped by node k
                # reaches the retailer after the lead times of the nodes below k; L(R) is added by the caller. V6 used L(k).
                lt_node = downstream_id
                downstream_id = node_id

                capacity = self.get_node_capacity(node_id, supply_chain_graph)
                lead_time = self.get_node_lead_time(lt_node, supply_chain_graph)

                # V7: weight of eq. (20.1), as in the linear case (V6 used no weight on multiple paths)
                if (conf.CEnableDataSpaceDDQWeigth) and ((stock+qualified_demand)>0):
                    weight = qualified_demand / (stock+qualified_demand)
                else:
                    weight = 1.
                cumulative_lead_time += lead_time*weight
                
                if stock > 0:
                    accumulated_stock += stock
                if debt > 0:
                    accumulated_debt += debt
                if qualified_demand > 0:
                    accumulated_qualified_demand += qualified_demand

                if capacity > 0:
                    accumulated_production += capacity
                    if capacity < bottleneck_capacity:
                        bottleneck_capacity = capacity
                
                path_analysis_details.append({
                    'node_id': node_id,
                    'stock': stock,
                    'debt': debt,
                    'capacity': capacity,
                    'lead_time': lead_time,
                    'cumulative_lead_time': cumulative_lead_time,
                    'accumulated_stock': accumulated_stock,
                    'accumulated_debt': accumulated_debt
                })

                accumulated_net_stock_at_this_node = (accumulated_stock+accumulated_production)

                if (fulfillment_node is None) and (accumulated_net_stock_at_this_node >= amount_needed):
                    fulfillment_node = node_id
                    lead_time_to_fulfillment = cumulative_lead_time
                    can_fulfill_from_stock = True

            # Calculate fulfillment metrics for this path
            if fulfillment_node is None:
                net_stock_available = accumulated_stock+accumulated_production
                shortage = amount_needed - net_stock_available
                #shortage = amount_needed - max(0, net_stock_available)
                
                if bottleneck_capacity > 0 and bottleneck_capacity != float('inf'):
                    #production_cycles_needed = math.ceil(shortage / bottleneck_capacity)
                    production_cycles_needed = math.ceil(shortage / accumulated_production)
                    # if (production_cycles_needed>2):
                    #     print(amount_needed)                     
                    #     print(net_stock_available)
                    #     print(shortage)
                        
                    #     print(accumulated_stock)
                    #     print(accumulated_debt)
                    #     print(bottleneck_capacity)
                    #     print(accumulated_production)
                    #     input('Production necessary')
                else:
                    print('ERROR')
                    production_cycles_needed = math.ceil(shortage / max(1, amount_needed * 0.1))
                    input('Strike')

                fulfillment_node = upstream_path[-1] if upstream_path else None
                lead_time_to_fulfillment = cumulative_lead_time
                can_fulfill_from_stock = False
            else:
                production_cycles_needed = 0
        
            # Calculate total DDQ for this path
            if can_fulfill_from_stock:
                path_ddq = lead_time_to_fulfillment + conf.CFT_FS_DDQSafteyMargin
            else:
                path_ddq = cumulative_lead_time + production_cycles_needed + conf.CFT_FP_DDQSafteyMargin
            
            path_analyses.append({
                'path_index': path_idx,
                'path': upstream_path,
                'ddq': path_ddq,
                'cumulative_lead_time': cumulative_lead_time,
                'lead_time_to_fulfillment': lead_time_to_fulfillment,
                'production_cycles_needed': production_cycles_needed,
                'can_fulfill_from_stock': can_fulfill_from_stock,
                'fulfillment_node': fulfillment_node,
                'total_stock_available': accumulated_stock,
                'total_debt_pending': accumulated_debt,
                'net_stock_available': accumulated_stock - accumulated_debt,
                'bottleneck_capacity': bottleneck_capacity if bottleneck_capacity != float('inf') else 0,
                'path_length': len(upstream_path),
                'path_details': path_analysis_details
            })
    
        # Find the optimal path (shortest DDQ)
        if not path_analyses:
            return None
        
        min_DDQ_path = min(path_analyses, key=lambda x: x['ddq'])
        max_DDQ_path = max(path_analyses, key=lambda x: x['ddq'])
        
        # print('DDQ')
        # print(min_DDQ_path['ddq'])
        # print(max_DDQ_path['ddq'])

        optimal_path = max_DDQ_path

        return {
            'optimal_path': optimal_path,
            'all_paths': path_analyses,
            'num_paths_analyzed': len(path_analyses)
        }

    def calculate_ddq_multiple_from_dataspace(self, amount_needed, starting_node_id, retailer_lead_time, supply_chain_graph, retailer_qd=0):
        """
        Calculate DDQ considering all possible upstream paths in the supply chain
        """
        all_upstream_paths = self._get_all_upstream_paths(starting_node_id)
        
        if not all_upstream_paths or all_upstream_paths == [[]]:
            print('*** ERROR no upstream path is available')
            input('Strike a button')
            return retailer_lead_time
        
        multi_path_analysis = self._analyze_multiple_paths_for_ddq(
            starting_node_id,
            all_upstream_paths, 
            amount_needed, 
            supply_chain_graph,
            retailer_qd   # V7 FIX 4: qd(R) was not passed, so the multi-path DDQ used qd(R) = 0
        )
        
        if multi_path_analysis is None:
            return retailer_lead_time
        
        optimal_path_info = multi_path_analysis['optimal_path']
        ddq = retailer_lead_time + optimal_path_info['ddq']
        self.last_ddq_analysis = multi_path_analysis
        
        return ddq
