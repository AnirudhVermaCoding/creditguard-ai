# Synthetic stress cases

The [scenario definitions](../scenarios.py) declare the expected result and reason independently of production verification code. There are 22 main families with six document variants each. Six other families use two layouts reserved for the held-out set, with four variants per family. Both PDF and UTF-8 text are represented. The held-out set includes unfamiliar field labels to test whether the engine abstains gracefully.

Run `python -m benchmark.sources` from the repository root to rebuild labelled manifests and the case-derived documents. Inspect the declared family, actual generated text and expected outcome for one synthetic case with `python -m benchmark.inspect_case S10-1`. Add `--write DIRECTORY` to write its documents locally.

Synthetic cases contain no customer records. Template siblings share logic. Success on these reports is insufficient to claim support for actual bureau layouts. [Results and denominators](../../evaluation/results.md)
