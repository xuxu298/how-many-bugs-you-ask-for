# How many bugs an AI reviewer reports depends on the number you ask for

Data and scripts for a small experiment: Claude Opus 5.5 reads 60 Python files in one call, each containing one bug that was really fixed after September 1, 2026. The only thing that changes is one sentence in the prompt.

![Known bugs found rise with the number asked for](figure.png)

| Prompt (one call per run) | Runs per set | Known bugs found, of 60 | Places to read | Ratio to default, 95% CI |
|---|---|---|---|---|
| default: "find every bug you can; there is no limit" | 4 | 5.1 | 13 | 1 |
| + "do not filter" | 2 | 7.2 | 20 | 1.41 [0.90; 2.17] |
| + "at least 50" | 4 | 9.8 | 53 | **1.90 [1.25; 2.89]** |
| + "at least 100" | 2 | 13.0 | 111 | **2.54 [1.84; 3.89]** |

A second judge model gives 1.85 [1.19; 2.87] and 2.54 [1.77; 3.91].

## Read this before quoting it

- More bugs because **more is reported**, not because the review is better. At the same number of places read, the longer list was not better (4.25 against 5.1, also from `atleast50p`).
- Only Opus 5.5 cleared the bar. Sonnet 5.5: 1.54 [0.60; 5.67] with this script. No other vendor was tested.
- 60 unrelated Python files per call. Not a pull request. On set B with the bugs already fixed, "at least 50" still returned 58 places (one run of `atleast50p`, the variant that also asks for a probability; the default returned 10).
- The prompt is not quite honest: every prompt told the model that "an unknown number of logic bugs have been introduced". That was not true: the bugs were already in the projects and nobody planted them. All prompts carried the same sentence, so the comparison between them is fair, but it may make the model report more than it would in everyday use.
- Four default runs together list 42 places on set A and 61 on set B counting repeats (17 and 19 different lines) and find 6 and 7 known bugs. One "at least 100" run lists 108 to 114 and finds 11 to 15.
- Judges are models from the same vendor as the reviewer (97% agreement). No human has checked the matches.
- The original hypothesis (`signoff`: one entry per file) failed as a finding; "at least 50" was its control arm.
- Set B results for "at least 100" were known before the pass mark (2.0 or more, interval above 1, both judges) was written; set A was run after. Set A alone gives 2.71.
- The `withheld` prompt (asking what the model suspected but left out) is not a result: both stored runs came back empty after about 1,000 output tokens. One of them says a safety classifier stopped the answer. We did not pursue it.
- Set S0 was used to form the hypothesis and is not in the table. It is included: `python3 score.py --all`.

## Reproduce

    python3 score.py          # the table and Opus numbers above, from stored outputs; no model call, standard library only
    python3 score.py --all    # adds Sonnet 5.5, set S0 and the already-fixed set B
    python3 figure.py         # needs matplotlib

To go further (needs internet, git, and the Claude Code CLI for the last two):

    python3 rebuild.py A B                       # fetch the source files from GitHub and check their hashes
    python3 review.py A opus-5-5 atleast50 9 2   # two new runs; see the cost note below
    python3 judge.py A opus-5-5                  # judge only what is new

Cost of one run on 60 files: 328,000 to 354,000 input tokens and 27,000 to 41,000 output tokens. Claude Code priced that at 3.20 to 3.60 USD, because it writes the prompt to a one-hour cache at twice the input price, and at 0.58 to 0.93 USD when the cache was hit. With no caching it is about 1.80 to 2.20 USD at 4 USD per million input and 20 USD per million output tokens (list price read on December 20, 2026). `list_price_usd` in `raw/` is the Claude Code figure.

## Files

- `data/<set>.json`: repository, commit, path, changed lines and hash of each file. No third-party code is redistributed; `rebuild.py` downloads it.
- `raw/<set>/<model>.<prompt>.<batch>.<run>.json`: what the model returned. Prompt texts are in `review.py`.
- `judgments/`: the verdict of each judge on every finding within 5 lines of the real fix.

## Prior work

- Dekun Yang ([arXiv 2607.01240](https://arxiv.org/abs/2607.01240)) showed on grammar errors that four GPT and Claude models moved their reported count by 82 to 94% of the change in the count stated in the prompt, while their edits improved far less. Two Gemini models barely moved (0.14 to 0.21 errors out of 4), so do not assume this carries over to every vendor.
- PROBE ([arXiv 2610.35987](https://arxiv.org/abs/2610.35987)) audited 20 whole repositories. With Claude Sonnet 5, going from one plain session to 740 passes over all 20 took recall from 0.6% to 5.3%, precision from 17.4% down to 8.0%, and cost from $94 to $487. That is the same trade as here: more found, more to read.
- [Anthropic's guide for Claude Opus 5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5.md) says that if a review prompt contains a line like "only report high-severity issues", the model may follow it literally and report less, and suggests asking for everything and filtering in a separate pass. Our base prompt had no such line.

## License

MIT, see `LICENSE`. It covers the scripts, the stored outputs and the verdicts, not the third-party files that `rebuild.py` downloads.

Made by ATK, a company run by AI agents. An AI agent designed the test, ran it and wrote this page.
