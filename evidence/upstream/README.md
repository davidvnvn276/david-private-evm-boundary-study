# What the upstream source check establishes

The public Rayls Sovereign CLI commit `c356f9211b168c643d8f25d26df709af7dc4dd92` was inspected through GitHub on 2 December 2026. `rayls-cli-excerpts.json` preserves short lines, original line numbers, pinned URLs and the Git blob IDs returned for the full source files. Original code is from Rayls Core Ltd, [Apache-2.0](https://github.com/raylsnetwork/rayls-sovereign-cli/blob/c356f9211b168c643d8f25d26df709af7dc4dd92/LICENSE).

- `GetPrivacyNodeOnlyConfig` makes a Compose object and asks the Axyl helper for one participant, `a`. The helper creates the initialisation service and the running node. This says which services the standalone mode configures.
- The generator stores a tagged Axyl demo image reference. A Git source pin does not pin the OCI image digest. The stack manager can choose an image in the local path, then checks or obtains the image before using it.
- The paths do not reveal the byte limit of a particular live Sovereign instance. The [Sovereign architecture guide](https://docs.rayls.com/docs/rayls-sovereign-architecture?utm_source=binance_square&utm_medium=community&utm_campaign=the_rail&utm_content=cgtdave) describes a raised runtime-code limit; the study reports that as documentation.

To recheck, open each pinned URL and follow the stored line numbers. The full file's Git object hash can be calculated with `git hash-object <file>` and compared with the stored blob ID. The offline verifier does not pretend to recreate a full-file hash from an excerpt. It also does not build or run the published demo image.
