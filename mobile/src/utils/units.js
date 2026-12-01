/**
 * Standard energy unit utilities for BigBachat mobile UI.
 * Normalizes legacy MW-scale feeder values and kWh smart-meter values to standard kWh.
 */

export const ENERGY_UNIT = 'kWh';

/**
 * Convert a numeric energy/demand reading to standard kWh.
 * - sourceUnit === 'kWh': keeps value as-is (rounded to 2 decimals)
 * - sourceUnit === 'MW': converts feeder-level MW to household-equivalent kWh (/ 1000)
 * - sourceUnit === 'auto': treats values >= 500 as legacy MW-scale and normalizes to kWh
 */
export function toKwh(value, sourceUnit = 'auto') {
  const num = Number(value);
  if (value === null || value === undefined || Number.isNaN(num)) {
    return 0;
  }

  let kwhVal = num;
  if (sourceUnit === 'MW') {
    kwhVal = num / 1000;
  } else if (sourceUnit === 'auto' && Math.abs(num) >= 500) {
    kwhVal = num / 1000;
  }

  return Math.round(kwhVal * 100) / 100;
}

/**
 * Format a value in standard kWh with up to 2 decimal places.
 */
export function formatKwh(value, sourceUnit = 'auto') {
  const val = toKwh(value, sourceUnit);
  return `${val.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${ENERGY_UNIT}`;
}
