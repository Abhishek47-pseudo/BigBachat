# Grid Controller of India (POSOCO / Grid-India)
## Renewable Integration Framework: BESS Dispatch & Duck Curve Transition
**Authority**: Grid Controller of India (POSOCO)  
**Publication Date**: December 2024  
**Document Type**: Grid Integration Study  
**Document ID**: src-5  

---

### Section 2.2: Solar Photovoltaic Duck Curve and Net Load Ramps
With over 90 GW of utility-scale solar PV integrated into the regional grids, daytime solar generation creates a pronounced belly in the net load curve between 10:00 and 15:00. 
During the evening solar ramp-down, coinciding with commercial and residential demand surges, grid operators experience steep net-load ramp gradients exceeding 450 MW per hour across state control areas.

### Section 3.1: Evening Ramp Smoothing & BESS Dispatch
Rapid solar photovoltaic generation drop-off between 17:30 and 19:30 (duck curve transition) creates steep net-load ramps up to 450 MW/hour. Utility-scale Battery Energy Storage Systems (BESS) must discharge at a minimum 0.8C rate during this ramp window to maintain grid frequency at 50.00 Hz (±0.05 Hz) and suppress frequency excursions.

BESS assets must maintain a minimum State of Charge (SoC) of 85% prior to 17:00 daily. Dispatch instructions issued via SCADA/EMS mandate automated fast frequency response (FFR) within 200 milliseconds in the event of unforeseen inter-regional line trips during the ramp window.

### Section 3.4: Battery Storage Degradation Management and Cycling Limits
To balance grid stabilization requirements with asset lifecycle economics, BESS cycling shall be bounded between 10% and 90% depth of discharge (DoD) under normal daily operations. Full 100% discharge operations are restricted solely to Grid Security Level 3 emergencies declared by the NLDC system operator.
