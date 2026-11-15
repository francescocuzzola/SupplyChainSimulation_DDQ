CEnableRetDemandConst = True        # Enable retailer demand constant
CEnableUseForecast = True           # Enable the use of forecast
CEnableDataSpaceControl = False      # Enable DataSpace control
CEnableDataSpaceForecast = False     # Enable DataSpace forecast
CEnableDataSpaceDDQ = False          # Enable DataSpace DDQ
CEnableDataSpaceDDQWeigth = False    # Enable DataSpace DDQ with the weigth
CEnableTwoManufacturer = False       # Enable two manufacturers
CInfoDelay = 1                       # V5: information delay [cycles], an order becomes visible to the supplier D cycles after it is placed
CStaticAllocation = False            # V5: Model B baseline, static split proportional to production rate instead of eq. (17)

CStockMaxLevelPU = 2.0              # Stock max level wer to the initial stock level [pu] (MAX)
CStockLimitOrderPointPU = 1.0       # Stock order point wrt to initial stock level [pu] (YELLOW)
CStockOrderPointPU = 0.7            # Stock order point wrt to initial stock level [pu] (RED)
CRetDemanRandComp = 0.0             # Retailer demand - random component
CRetDemanPeriodComp = 10            # Retailer demand - periodic component amplitude
CRetDemanPeriodPeriod = 10.0        # Retailer demand - periodic component period
CRetDemanCostComp = 10.0            # Retailer demand - constant component
CForecastAmplif = 1.10              # Amplification effect on the forecast 
CForecastHorizon = 3                # Forecast horizon

CLTDDQSafteyMargin = 0.7            # Saftey margin in DDQ for limited transparency
CFT_FS_DDQSafteyMargin = 0          # Saftey margin in DDQ for full transparency, from stock
CFT_FP_DDQSafteyMargin = 0          # Saftey margin in DDQ for full transparency, from production

CLeadTimeMismatch = 0               # Lead time mismatch: actual vs nominal [cycles], applied to Manufacturer+Supplier only (0 = disabled)




ScenarioCaseSelection = 1       # 1 = Periodic disturbance, 2 = Square demand, 3 = Zeroing of production capability for a period (square)

if (ScenarioCaseSelection == 1):
    CRetDemanPeriodComp = 110   # V5: 110 (V4: 70), mean demand close to the capacity of the chain
    CRetDemanPeriodPeriod = 20.0    # Retailer demand - periodic component period
elif (ScenarioCaseSelection == 2):
    CRetDemanPeriodComp = 0.0           # Retailer demand - periodic component amplitude
    CRetDemanPeriodPeriod = 99999.0     # Retailer demand - periodic component period
    CRetDemanCostCompBasic = 10.0       # Retailer demand - constant component  
    CRetDemanCostCompAnomalyVar = 70.0    # Retailer demand - constant component        
    CRetDemanCostCompBasic = 10.0       # Retailer demand - constant component  
    CRetDemanCostAnomalyStart = 50.0    # Retailer demand - constant component       
    CRetDemanCostAnomalyStop = 70.0    # Retailer demand - constant component            

