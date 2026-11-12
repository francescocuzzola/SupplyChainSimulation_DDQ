from SupplyChain import SupplyChain
import Configuration as Conf
import time

# V5: capacities doubled (option B, Manufacturer transforms Supplier material; previous effective capacity was 20+20)
if __name__ == "__main__":
    sc = SupplyChain()

    # Adding nodes
    sc.add_node("Retailer", stock=100, max_production_rate=0, initial_demand_forecast=10, lead_time=1)
    sc.add_node("Distributor Tier1", stock=200, max_production_rate=0, initial_demand_forecast=0, lead_time=2)
    sc.add_node("Distributor Tier2", stock=200, max_production_rate=0, initial_demand_forecast=0, lead_time=2)
    if (Conf.CEnableTwoManufacturer):
        sc.add_node("Manufacturer Big", stock=200, max_production_rate=30, initial_demand_forecast=0, lead_time=3)
        sc.add_node("Manufacturer Small", stock=100, max_production_rate=10, initial_demand_forecast=0, lead_time=2)        
    else:
        sc.add_node("Manufacturer", stock=300, max_production_rate=40, initial_demand_forecast=0, lead_time=3)
    sc.add_node("Supplier", stock=500, max_production_rate=40, initial_demand_forecast=0, lead_time=4)

    # Adding edges
    sc.add_edge("Distributor Tier1", "Retailer", capacity=100)
    sc.add_edge("Distributor Tier2", "Distributor Tier1", capacity=100)
    if (Conf.CEnableTwoManufacturer):       
        sc.add_edge("Manufacturer Small", "Distributor Tier2", capacity=100)
        sc.add_edge("Manufacturer Big", "Distributor Tier2", capacity=100)
        sc.add_edge("Supplier", "Manufacturer Big", capacity=100)
        sc.add_edge("Supplier", "Manufacturer Small", capacity=100)
    else: 
        sc.add_edge("Manufacturer", "Distributor Tier2", capacity=100)
        sc.add_edge("Supplier", "Manufacturer", capacity=100)

    # Printing the newtork
    # sc.printnetwork()

    # Simulating steps
    for t in range(400):
        print(f"--- Step {t + 1} ---")
        sc.simulate_step(t)
        #sc.display_status()
        #sc.visualize()
        #time.sleep(0.5)

    # Metrics:
    metrics = sc.Retailer.SatisfiedOrdersStats()
    print('### Final statistics ###')
    print('Total Orders: '+str(metrics['total_orders']))
    print('Mean actual leadtime: '+str(metrics['mean_actual_lead_time']))
    print('Max Delay: '+str(metrics['max_delay']))
    print('Total Delay: '+str(metrics['total_delay_absolute']))
    print('On time count: '+str(metrics['on_time_count']))    
    print('Late count: '+str(metrics['late_count']))    
    print('Early count: '+str(metrics['early_count'])) 
    print('On time %: '+str(metrics['on_time_percentage']))        
    print('Late %: '+str(metrics['late_percentage']))   
    print('Early %: '+str(metrics['early_percentage']))  
    print('MAE DDQ [-]: '+str(metrics['mae_ddq']))   
    print('MRSE DDQ [-]: '+str(metrics['rmse_ddq']))  

    # Plot historical stock levels
    sc.plot_stock_history()
    sc.plot_debt_history()


