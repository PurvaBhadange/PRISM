/**
 * PRISM Shared Surveillance and Governance Constants
 */

export const SEVERITY_RULE_DESCRIPTION =
  'Score ≥ 0.90 CRITICAL, ≥ 0.80 HIGH, else MEDIUM; rule alerts flow ≥ $50k/$100k CRITICAL, else HIGH. Incidents inherit worst severity (CRITICAL > HIGH > MEDIUM > LOW).';

export const FORMAT_CURRENCY = (val) => {
  if (val === null || val === undefined || isNaN(val)) return '$0.00';
  return `$${Number(val).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
};
