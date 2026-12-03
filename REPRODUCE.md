# Reproduce the private EVM study

[Read the full answer and its sources](README.md) · [Read the experiment’s claim map](evidence/claim-map.csv) · [View the 24-case measurement table](evidence/size-results.csv)

This package supports a private EVM explainer with two local experiments and a pinned source review. On each of two Hardhat fork settings, the same contract code and CREATE address existed on two separate ledgers. Writing to A changed its synthetic approval total to 42 while B remained 0; writing to B later left the totals at 42 and 17. A viewer could read A’s public getter but its actual write transaction failed.

A second experiment varied deployed runtime length and contract creation input length separately. At one byte over the baseline runtime limit, a transaction was mined with a failed receipt. At one byte over the creation-input limit, local RPC submission failed before mining. In the relaxed local setting, both oversized inputs deployed. The four outcomes were reproduced on Cancun and Prague using the same Hardhat/EDR engine.

These are synthetic, in-process local EVM results. The pinned Rayls CLI review is a source inspection. This study does not measure a live Sovereign code limit, a Hub or relayer run, access to an institution’s RPC, or an auditor opening a real payment record.

## 1. Get the files and find the project folder

On the repository page, choose **Code → Download ZIP**, then extract the entire archive. If you already have the study ZIP, extract that. Open the extracted project folder in your terminal. The correct folder contains `verify.py`, `README.md` and `package.json`. Run the following commands from there, rather than from the parent folder.

In Windows Explorer, you can type `powershell` in the folder’s address bar and press Enter. On Linux or macOS, open a terminal and change into the extracted folder with `cd`.

## 2. Check the original saved evidence first

This path needs Python 3.10 or later. It uses only the standard library. It does not install packages, open a connection or start a blockchain. Use the commands for your OS.

**Windows PowerShell**, with the Python launcher available:

```powershell
py -3 --version
py -3 verify.py
py -3 lab/check_controls.py
```

**Linux/macOS**:

```bash
python3 --version
python3 verify.py
python3 lab/check_controls.py
```

Look for one `PASS` line per recorded fork: **12 size cases, 155 RPC pairs and 16 mined receipts** per fork, along with successful reconciliation of the two-ledger and viewer controls. Those counts measure different things. Each fork has twelve size attempts, eleven mined size receipts and five approval-fixture receipts. One oversized initcode submission per fork produces no receipt. The RPC count includes requests that read configuration, block heights, nonces, code and storage.

The verifier re-derives the CREATE addresses, links transactions to receipts, checks the event topic and the approval totals, and decodes the byte sequences actually submitted. It compares the matched inputs across profiles and checks the initial and final code reads. For the 49,152-byte fixture it rebuilds the [Prague calldata floor](https://eips.ethereum.org/EIPS/eip-7623) from the saved bytes. The control script changes four temporary copies and checks that the semantic verifier rejects each change. It leaves the original files intact.

## 3. Re-run the experiment in a fresh local EVM

This step needs [Node.js 24 and npm](https://nodejs.org/en/download) and Internet access for the initial dependency installation. The replay does not use a wallet, Docker, a testnet faucet or any live RPC. It runs four short-lived Hardhat workers in child processes without binding an HTTP port. The recorded EVM runs used Linux x64 with Node 24.22.3, Hardhat 2.29.1, EDR 0.12.0-next.23 and solc 0.8.26. The exact compiler build and client string are stored in the capture metadata. npm resolves supporting libraries during install. The replay pins Hardhat and ethers and the verifier checks the EDR and compiler versions against the saved run.

```bash
node --version
npm --version
npm install --no-package-lock --ignore-scripts --no-audit --no-fund
npm run replay -- replay-cancun cancun
npm run replay -- replay-prague prague
python3 verify.py --compare replay-cancun replay-prague
```

On Windows, use `py -3 verify.py --compare replay-cancun replay-prague` for the last command. Linux is the recorded replay platform. A Windows reviewer can always use the Python-only saved-data route if the native Node dependency is unavailable for their machine.

Expect two `PASS: fresh … replay matches saved outcomes and control` lines. The replay stores its output in the directories you name. Pick new names if those directories already contain files, for example `replay-cancun-2`. Compare substantive outcomes and authorisation and state evidence; block hashes, timestamps and transaction identifiers may differ between runs. The original evidence stays in `evidence/local` and `evidence/prague`.

## 4. Open a single example without running any code

1. Open [the results CSV](evidence/size-results.csv) and locate `baseline,runtime_24577`. The intended length is 24,577 bytes; the actual code is empty and the outcome is `mined-failed`. In the same CSV, the `relaxed` row uses the same creation-input SHA-256 and has deployed code.
2. Open [the Cancun RPC transcript](evidence/local/rpc.json). Search for the test label `runtime_24577`. The `deploy.receipt` entry has status `0x0` and the `code.after` entry returns `0x`. The `deploy.trace` entry reaches `RETURN` before the deployment failed.
3. Search for `initcode_49153` under `baseline`. The `submit` entry contains a local RPC error; the block height and sender nonce are unchanged. This example has no mined receipt.
4. Search for `isolation`. Compare `after_a.total` on `ledger_a` and `ledger_b`. In the final reads, A holds 42 and B holds 17. The `denied.receipt` entry has status `0x0` and no logs.
5. Compare with the [Prague transcript](evidence/prague/rpc.json) or see the platform-source boundary in [the upstream review](evidence/upstream/README.md).

## 5. What each file proves

| Open | Use it to check |
| --- | --- |
| [README.md](README.md) | Full answer, platform comparisons, scope and directly linked sources |
| [claim-map.csv](evidence/claim-map.csv) | Each headline claim, its evidence and its limit |
| [size-results.csv](evidence/size-results.csv) | One row per fork, profile and input size |
| [Cancun metadata](evidence/local/environment.json) / [Prague metadata](evidence/prague/environment.json) | Runtime versions and capture times |
| [ApprovalBook.sol](lab/ApprovalBook.sol) | Application fixture and write gate |
| [RPC archive](evidence/local/rpc.json) | Request parameters, replies, status, code and trace evidence |
| [Pinned upstream review](evidence/upstream/README.md) | What the CLI source says and what still needs a running node |
| [Workflow](.github/workflows/evidence.yml) | Offline checks for Windows and Linux and clean Linux EVM replay |

To check a public GitHub run, open **Actions → Verify private EVM evidence** and select the run for the exact commit under review. The workflow checks the saved files and reruns the EVM experiments. Publishing these files does not imply a hosted run has succeeded; use the status shown in that run.

`SHA256SUMS.txt` checks file identity. A matching checksum and acceptable local replay support reproducibility of this experiment. Neither authenticates independent production records.
