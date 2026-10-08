# Bureau of Indian Standards (BIS) & Central Electricity Authority
## IS 16444 & CEA Guidelines: Smart Meter Anti-Tampering, Audit & Revenue Protection
**Authority**: Central Electricity Authority & BIS  
**Publication Date**: January 2025  
**Document Type**: Technical Audit Protocol  
**Document ID**: src-6  

---

### Section 4.1: Tamper Classification Matrix
Smart electricity meters deployed under IS 16444 standards incorporate tamper event detection sensors:
1. Current Bypass / CT Disconnect: Current magnitude drops to 0 A or below threshold while line voltage remains nominal (>220 V) and supply breaker status is closed.
2. Neutral Disturbance / Missing Neutral: Current imbalance between phase and neutral conductors exceeding 15%.
3. Magnetic Field Influence: Hall-effect sensors trigger alert upon detection of abnormal static magnetic flux (>0.5 Tesla) intended to saturate current sensing transformers.
4. Top Cover / Terminal Cover Open: Physical micro-switch event registered with millisecond timestamp.

### Section 4.4: Automated Tamper Audit and Loss Estimation
Upon receipt of persistent zero-consumption telemetry (<0.05 kW) accompanied by active bus voltage (>220 V) and non-zero line current (>1.0 A) over two consecutive 15-minute intervals:
- The Head-End System (HES) flags an automatic "Critical Tamper Alarm - Suspected Phase Bypass".
- Revenue protection officers calculate estimated unmetered energy loss using the consumer's average sanctioned daily load profile.
- A physical inspection dispatch ticket must be generated within 24 hours pursuant to Electricity Act 2003 Section 135.
