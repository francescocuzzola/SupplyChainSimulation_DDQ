CEnableRetDemandConst = True        # Enable retailer demand constant
CEnableUseForecast = True           # Enable the use of forecast
CEnableDataSpaceControl = False      # Enable DataSpace control
CEnableDataSpaceForecast = False     # Enable DataSpace forecast
CEnableDataSpaceDDQ = False          # Enable DataSpace DDQ
CEnableDataSpaceDDQWeigth = False    # Enable DataSpace DDQ with the weigth
CEnableDDQProjection = False         # V7: DDQ by forward projection of the chain (requires CEnableDataSpaceDDQ)
CDDQProjectionHorizon = 400          # V7: maximum number of projected cycles
CDemandNoiseSigma = 0.0              # V7 stochastic tests: std of a normal noise added to the end customer demand
CDeliverySlipProb = 0.0              # V7 stochastic tests: probability that a due delivery between nodes slips by one cycle
CRandomSeed = 0                      # V7 stochastic tests: seed of the replication (common random numbers)
CEnableTwoManufacturer = False       # Enable two manufacturers
CInfoDelay = 1                       # V5: information delay [cycles], an order becomes visible to the supplier D cycles after it is placed
CStaticAllocation = False            # V5: Model B baseline, static split proportional to production rate instead of eq. (17)

CStockMaxLevelPU = 2.0              # TOG: stock max level (physical storage limit) wrt the initial stock level [pu]
CStockLimitOrderPointPU = 1.0       # V6: nominal stock level S0 [pu]; the amplification k is active only below it (was called TOY in V5)
CStockOrderPointPU = 0.7            # V6: TOY, replenishment threshold of eq. (2), null planning green zone (was called TOR in V5)
CStockRedPU = 0.5                   # V6: TOR, top of red zone [pu]; used only for the critical stock indicator ltTOR%, not in the dynamics
CRetDemanRandComp = 0.0             # Retailer demand - random component
CRetDemanPeriodComp = 10            # Retailer demand - periodic component amplitude
CRetDemanPeriodPeriod = 10.0        # Retailer demand - periodic component period
CRetDemanCostComp = 10.0            # Retailer demand - constant component
CForecastAmplif = 1.10              # Amplification effect on the forecast 
CForecastHorizon = 3                # Forecast horizon

CLTDDQSafteyMargin = 0.5            # Safety margin of the local DDQ: 0.5 cycles = rounding to the nearest cycle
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

