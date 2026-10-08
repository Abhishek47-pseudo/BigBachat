# Central Electricity Authority (CEA)
## Technical Standards for Smart Meter Telemetry & Power Quality Regulations
**Authority**: Central Electricity Authority (CEA)  
**Publication Date**: February 2025  
**Document Type**: Technical Code & Compliance Manual  
**Document ID**: src-4  

---

### Section 5.1: Smart Meter Communications and Sampling Interval
Advanced Metering Infrastructure (AMI) deployments under the Revamped Distribution Sector Scheme (RDSS) must ensure that smart energy meters record block interval readings every 15 minutes. 
- Instantaneous telemetry parameters (RMS voltage, RMS current, active power, reactive power, frequency, power factor) must be sampled with a timestamp synchronization tolerance of ≤ 1.0 second via NTP/PTP.
- Head-End System (HES) latency must deliver 99.5% of interval data to the Meter Data Management System (MDMS) within 4 hours of measurement.

### Section 5.3: Voltage Sag/Swell & Power Factor Compliance
Grid nominal single-phase voltage is 230V ± 6% (safe operational band 216.2V to 243.8V). Operational power factor must remain above 0.90 lag; falling below 0.85 incurs utility reactive penalty surcharges. Persistent 0 kWh with active bus voltage indicates potential phase tampering, meter bypass, or localized circuit isolation.

Voltage excursions beyond 230V ± 10% (below 207V or above 253V) for greater than 3 continuous 15-minute measurement blocks require automated alert escalation to the distribution transformer supervisory console.

### Section 5.7: Total Harmonic Distortion (THD) and Power Quality Events
Smart meters equipped with power quality telemetry shall measure Total Harmonic Distortion for Voltage (THDv) and Current (THDi) up to the 31st harmonic. Under IEEE 519 / CEA standards, Point of Common Coupling (PCC) voltage harmonic distortion shall not exceed 5.0% for any single consumer installation.
