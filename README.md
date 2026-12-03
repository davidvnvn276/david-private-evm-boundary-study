# What is a private EVM blockchain, and who offers one?

A private EVM blockchain runs [Ethereum-compatible smart contracts](https://ethereum.org/developers/docs/evm/) on a ledger whose access is controlled by its operator or members. [Hyperledger Besu](https://docs.besu-eth.org/private-networks) is a client for running one yourself, [Kaleido](https://api.kaleido.io/platform.html) offers managed environments that can use Besu, [Avalanche Evergreen](https://evergreen.avax.network/) offers institutional L1s with an EVM option, and [Rayls Sovereign](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) gives a financial institution its own EVM ledger.

By CGTDave · Experiments run 2 December 2026

![Two illustrative EVM modules. Same contract code, separate ledger state.](visuals/00-cover.png)

The first question for an institution is where the record lives. Two banks might share one permissioned ledger, or each might keep an independent ledger and exchange records for selected workflows. The same Solidity application can make these designs look similar to a developer. They put the responsibility for operating and sharing the ledger in different places.

## Which private EVM option fits which requirement?

**Hyperledger Besu: run the client yourself.** Besu is a way to build a private EVM network with your own infrastructure and governance. Its [permissioning guide](https://docs.besu-eth.org/private-networks/concepts/permissioning) distinguishes permission to join as a node from permission to act as an account. Local rules apply to the node that enforces them; members still have to agree how to operate the network.

**Kaleido: use managed infrastructure.** The [Kaleido platform API](https://api.kaleido.io/platform.html) describes isolated ledger environments with a choice of clients, including Besu. It is useful to compare who can provision and operate nodes in that managed environment with what your team would operate itself.

**Avalanche Evergreen: configure a dedicated institutional L1.** The [Evergreen documentation](https://evergreen.avax.network/) describes EVM compatibility and permissioned validators. Its [transaction allowlist](https://build.avax.network/docs/avalanche-l1s/precompiles/transaction-allowlist) controls which addresses can submit transactions when configured. [Citi documented](https://www.citigroup.com/rcs/citigpa/storage/public/Fund-Tokenization-Summary-Report.pdf#page=3) a private fund proof of concept on Spruce, a permissioned test network. That example shows a reported pilot.

**Rayls Sovereign: keep the institution’s own ledger.** [Sovereign](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) holds an institution’s internal contracts and state inside its operating perimeter. The [deployment guide](https://docs.rayls.com/docs/deploying-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) describes standard Ethereum JSON-RPC, restricting exposed interfaces and retaining history when required for audit. For workflows between separate member ledgers, the [Rayls Private Network](https://docs.rayls.com/docs/rayls-private-networks?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) model uses a shared Private Network Hub.

## Can the same contract address have different state on two chains?

Yes. In a local Hardhat experiment on 2 December 2026, I deployed the same approval contract at the same address on two ledgers. After a write to ledger A, its approval total was **42** and ledger B’s was still **0**. After a separate write to B, the totals were **42 on A and 17 on B**.

Both deployments used the same account and nonce; the lab used local chain IDs 31337 and 31338. I compared the deployed bytecode byte for byte, then checked the successful write receipts, the contract’s getter and the final storage-slot reads. A viewer with RPC access could read 42 on A but its attempt to write 99 was mined with status `0x0`, emitted no approval event and left A’s total at 42.

![Synthetic state on two local ledgers. Writing A leaves 42 on A and 0 on B. After writing B the totals are 42 and 17.](visuals/01-ledger-isolation.png)

The totals were synthetic. The result gives an application team a concrete check: identify the network as well as the contract address, and verify read access separately from permission to update the contract. The fixture tested separate ledger state and an application write rule; it did not test a bank’s network access controls.

## What can stop the same contract deploying on two EVM networks?

An EVM network’s deployment rules can differ even when the same developer tools connect to it. [EIP-170](https://eips.ethereum.org/EIPS/eip-170) defines a 24,576-byte limit for the runtime code left at the contract address in the baseline I tested. [EIP-3860](https://eips.ethereum.org/EIPS/eip-3860) defines a separate 49,152-byte limit in that baseline for initcode, the input that runs during creation.

I sent six matched inputs through each of two [local Hardhat](https://v2.hardhat.org/hardhat-network/docs/reference) profiles: baseline and relaxed (`allowUnlimitedContractSize`). On both Cancun and Prague, using the same engine, the outcomes matched. That is **24 size attempts**, including the cases one byte below each limit and exactly at each limit.

- **Runtime code:** 24,576 bytes deployed in the baseline. At 24,577 bytes, the transaction was mined with receipt status `0x0` and the expected address still had no code. The relaxed profile deployed the same bytes.
- **Initcode:** 49,152 bytes deployed in the baseline. At 49,153 bytes, RPC submission was rejected before mining; the block height and sender nonce were unchanged. The creation input would have produced only 10 bytes of runtime code. The relaxed profile deployed the same input.

| Creation input tested | Baseline result | Relaxed result |
| --- | --- | --- |
| 24,576 bytes of runtime | Deployed | Deployed |
| 24,577 bytes of runtime | Mined with status 0; no code | Deployed |
| 49,152 bytes of initcode | Deployed | Deployed |
| 49,153 bytes of initcode | Rejected at submission; no receipt | Deployed |

![In the local baseline 24,577 runtime bytes are mined and fail; 49,153 initcode bytes are rejected before mining. Both inputs deploy in the relaxed profile.](visuals/02-deployment-limits.png)

For one accepted baseline case, the same 49,152-byte initcode used 254,920 gas under Cancun and 513,060 under Prague. The Prague number matches the [EIP-7623 calldata floor](https://eips.ethereum.org/EIPS/eip-7623) computed from the recorded bytes. Acceptance and execution cost are separate observations.

[Rayls documents a higher runtime code limit for Sovereign](https://docs.rayls.com/docs/rayls-sovereign-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) and [a smaller design budget for Hub and public targets](https://docs.rayls.com/docs/smart-contracts-in-the-rayls-sovereign-ledger?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave). [Besu exposes a runtime size setting in genesis](https://docs.besu-eth.org/public-networks/reference/genesis-items). The Hardhat results show why to check the actual target profile. I did not measure the limit of a running Sovereign, Besu or Avalanche deployment.

## Who can inspect what?

In Rayls’ documented [Enygma Sovereign oversight model](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave), a Private Network operator can inspect the covered transfers that cross the Hub. Activity that stays on a member’s Sovereign ledger remains outside that operator’s view.

[Enygma Public](https://docs.rayls.com/docs/enygma-public?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) is a separate [testnet pilot](https://docs.rayls.com/docs/try-enygma-public-on-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave). In its documented model, payment details are shielded from the public, not from the auditor designated for that deployment. A team should ask which actor is authorised to inspect a specific workflow. I did not observe a live auditor opening a payment record.

## How to check this study

Start with the [selected observations](evidence/OBSERVATIONS.md) and the [24-case measurement table](evidence/size-results.csv). Use the [reproduction instructions](REPRODUCE.md) to check the [original Cancun](evidence/local/rpc.json) and [Prague](evidence/prague/rpc.json) data.

The package records the synthetic contract, runtime profiles, raw inputs, receipts and state reads. A Python check verifies the saved data offline, and a Node replay repeats the local experiment. My [review of the pinned Rayls CLI](https://github.com/raylsnetwork/rayls-sovereign-cli/blob/c356f9211b168c643d8f25d26df709af7dc4dd92/internal/docker/docker_config.go#L988-L1005) also confirms a standalone Axyl configuration without the Hub. Its [image reference uses a tag](https://github.com/raylsnetwork/rayls-sovereign-cli/blob/c356f9211b168c643d8f25d26df709af7dc4dd92/internal/docker/docker_config.go#L198-L213), so a source commit does not identify the exact container image. That was a source inspection.

For a deployment decision, choose the workflow first. Write down which ledger records it, who can read or update that record, and the target network’s deployment settings. Then put the actual contract artifact through that profile before treating it as portable.
