import { readFileSync } from 'node:fs';
import { LOAN_RULES, MAX_LATE_FEE, MAX_OPEN_LOANS } from './rules.mjs';

const catalog = JSON.parse(readFileSync(new URL('./catalog.json', import.meta.url), 'utf8'));
const DAY_MS = 24 * 60 * 60 * 1000;

function getItem(id) {
  if (!Object.hasOwn(catalog, id)) {
    throw new Error('Unknown library item: ' + id);
  }
  return catalog[id];
}

function parseDay(date) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
    throw new Error('Use a date in YYYY-MM-DD format.');
  }
  const day = new Date(date + 'T00:00:00.000Z');
  if (Number.isNaN(day.getTime()) || day.toISOString().slice(0, 10) !== date) {
    throw new Error('Use a valid calendar date.');
  }
  return day;
}

export function checkout(id, borrowedOn, activeLoans) {
  const item = getItem(id);
  if (!Number.isInteger(activeLoans) || activeLoans < 0) {
    throw new Error('Active loans must be a non-negative whole number.');
  }
  if (activeLoans >= MAX_OPEN_LOANS) {
    return { approved: false, reason: 'active_loan_limit' };
  }
  const borrowed = parseDay(borrowedOn);
  const due = new Date(borrowed.getTime() + LOAN_RULES[item.type].loanDays * DAY_MS);
  return { approved: true, item: item.name, dueOn: due.toISOString().slice(0, 10) };
}

export function lateFee(id, daysLate) {
  const item = getItem(id);
  if (!Number.isInteger(daysLate)) {
    throw new Error('Days late must be a whole number.');
  }
  const amount = Math.max(0, daysLate) * LOAN_RULES[item.type].dailyLateFee;
  return Math.min(MAX_LATE_FEE, amount);
}
