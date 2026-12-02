import { checkout, lateFee } from './loans.mjs';

const itemId = process.argv[2] || 'EQ301';
const activeLoans = Number(process.argv[3] ?? 2);
const daysLate = Number(process.argv[4] ?? 6);
const borrowedOn = '2026-12-02';
const loan = checkout(itemId, borrowedOn, activeLoans);
const result = {
  itemId,
  borrowedOn,
  ...loan,
  ...(loan.approved ? { daysLate, lateFee: lateFee(itemId, daysLate) } : {}),
};
console.log(JSON.stringify(result, null, 2));
