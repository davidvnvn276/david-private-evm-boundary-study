# Private EVM study: selected observations

CGTDave · Recorded on 2 December 2026 in local Hardhat/EDR. The two profiles were run with Cancun and Prague settings using the same engine.

Private EVM admission, application write permissions and ledger state are distinct. In this study the same contract address contained byte-identical runtime on two local ledgers. After an operator wrote to A, the totals were 42 on A and 0 on B. A separate write to B produced 42 on A and 17 on B.

| Check | Observation | Request IDs in each archive |
| --- | --- | --- |
| After the operator writes to A | A = 42, B = 0 | 143 and 144 |
| Viewer tries to write to A | Mined status 0, no approval event; A still reads 42 | 146 and 148 |
| After a separate authorised write to B | A = 42, B = 17 | 152 and 153 |
| Baseline, 24,577-byte runtime | Mined status 0, with empty code at expected address | 39 and 40 |
| Baseline, 49,153-byte initcode | Submission rejected; block height and sender nonce unchanged | 66, 63–64 and 67–68 |
| Relaxed profile | Both corresponding oversized inputs deployed | 97 and 127 |

For byte lengths and outcomes across all 24 attempts, use [size-results.csv](size-results.csv). For the original requests and replies, open the [Cancun archive](local/rpc.json) or [Prague archive](prague/rpc.json); the compact [selected-observations.json](selected-observations.json) gives the archive hashes and points to the same records. See [the offline verification and replay procedure](../REPRODUCE.md).

This is synthetic lab data. It does not establish a deployed Sovereign code limit, test a bank's permissions, or show an auditor reading a live record.
