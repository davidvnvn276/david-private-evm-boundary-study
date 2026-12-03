const fork = process.env.DAVID_EVM_LAB_FORK || 'cancun';
if (!['cancun','prague'].includes(fork)) throw new Error('Use cancun or prague.');
const profile = process.env.DAVID_EVM_LAB_PROFILE;
if (!['baseline','relaxed','ledger_a','ledger_b'].includes(profile)) {
  throw new Error('Start this lab with npm run replay.');
}
module.exports = { networks: { hardhat: {
  chainId: profile === 'ledger_b' ? 31338 : 31337,
  hardfork: fork,
  blockGasLimit: 30000000,
  initialDate: '2026-01-01T00:00:00.000Z',
  mining: { auto: true, interval: 0 },
  allowUnlimitedContractSize: profile === 'relaxed',
  throwOnTransactionFailures: false
} } };
