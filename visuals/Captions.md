# Figures and accessible captions

Use the photographs or figures alongside the article’s selectable English text. The comparison between Besu, Kaleido, Avalanche and Rayls stays in prose.

| Figure | Where to use it | Suggested alt text |
| --- | --- | --- |
| 00-cover.png | Binance Square cover, 2.5:1; not a second inline copy | Private EVM in practice: the same contract code can be deployed to separate ledgers. |
| 01-ledger-isolation.png | After the results in “I deployed the same contract on two local ledgers” | A and B have matching bytecode at the same address. Initially both totals are zero. A’s write sets A to 42 while B is zero; B’s own write sets B to 17 while A stays at 42. The viewer on A can read but its write fails. |
| 02-deployment-limits.png | After the runtime and initcode result bullets in “I checked whether the same deployment would be accepted” | In the baseline, 24,576 runtime bytes deploy but 24,577 results in a failed receipt. 49,152 initcode bytes deploy; 49,153 is rejected before mining. Both one-byte-over inputs deploy under the relaxed Hardhat setting. |

The exact supplied Rayls mark is used with its existing black backdrop. The cover’s two modules are an editorial illustration. The figures describe local evidence rather than operating screens from a live Sovereign network.
