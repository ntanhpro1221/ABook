# Public token G2P gate

Only isolated tokens/names and their own phonemes are distributed. calibration.json
contains the same isolated token population as tokens.json, with token phones.
No sentence phones, sentence word lists, sentence hashes or sentence identities
are allowed. Book identifier hashes in tokens.json identify books, not sentences.

The former calibration fixture leaked sentence transcriptions. It was removed by
rebuilding dev/integ168b from 6398020de with a sanitized squash. Do not publish the
old dev/integ168 history. Nothing in this repair authorizes a push.

All 442 historical calibration rows, sentence hashes and contextual rulings are
private, in D:/Novels/ABook/Corpus/g2pgate/calibration_context.json. `<Corpus>` below
means the main Git checkout's independent private Corpus repository, found through
`git rev-parse --path-format=absolute --git-common-dir`, including from worktrees.
Keep private inputs there and back them up in the private repository. A scratch
directory or an agent task folder is never a default or a backup.

| Variable | Durable path below `<Corpus>` | Use |
|---|---|---|
| `G2PGATE_CALIBRATION_SOURCE` | `g2pgate/clips.json` | Optional Python replay, explicitly enabled |
| `G2PGATE_CALIBRATION_FIXTURE` | `g2pgate/calibration_context.json` | Required context when replay is enabled; default resolves here |
| `ABOOK_G2P_CALIBRATION_FIXTURE` | `g2pgate/calibration_parity.json` | Optional Kotlin exact parity, explicitly enabled; exactly 442 rows |
| `ABOOK_G2P_OCCURRENCE_FIXTURE` | `g2pgate/occurrences.json` | Optional override; gate generates a fresh durable `g2pgate/generated/<run>/occurrences.json` when unset |

Optional exports remain opt-in: set the variable to the durable path to enable
them. An unset optional variable records SKIP with a reason. A variable that is
set to an empty or missing path fails preflight, even when a companion is unset.
An enabled replay with missing default context fails too. Never turn a stale
override into a skip, reduce 442, or infer source text from hashes.

Restore the original clips and context from a verified private backup (for tracked
data: `git -C <Corpus> restore --source=<verified-private-revision> -- g2pgate/clips.json g2pgate/calibration_context.json`).
If no backup exists, recovery of the original source is required; the hash-only
context cannot rebuild it. This change does not perform source recovery.

From `_internal`, using the pinned Python, rebuild Kotlin input without changing
public snapshots:

```text
python -X utf8 scripts/generate_g2p_parity.py --private-only --private
python -X utf8 scripts/generate_g2p_parity.py --private-only --occurrence-out <Corpus>/g2pgate/occurrences.json
```

The first command uses the durable defaults (or explicit command-line paths),
validates the original source hashes and preserves the complete population.
It ignores stale fixture environment overrides when choosing rebuild defaults.
Set `ABOOK_G2P_CALIBRATION_FIXTURE=<Corpus>/g2pgate/calibration_parity.json` for the
JVM test. For Python replay set `G2PGATE_CALIBRATION_SOURCE=<Corpus>/g2pgate/clips.json`.
Other private inputs and their recovery commands are listed in [RELEASING.md](../../../docs/RELEASING.md).

Run the CPU token test with the pinned Python:

    python -X utf8 -m pytest -q -rs -rf tests/test_g2pgate.py tests/test_public_fixture_privacy.py

The privacy guard scans every tracked or untracked public fixture under data,
fixtures and testdata directories, including non-JSON UTF-8 files and gzip text.
It rejects sentence/context fields and at least eight consecutive phonetic
syllables. Existing regression fixtures outside tests/data have exact-byte
exceptions in scripts/public_fixture_exceptions.json; these are printed explicitly,
never wildcard exemptions. The G2P data directory cannot be exempted. Review any
changed exception against its authored test/generator before updating its hash.
The historical unsafe calibration blob is rejected by a dedicated regression test.

expected.json is a policy-derived token regression oracle, not human phoneme gold.
Normalized metrics ignore stress, punctuation, length and level-tone 1; exact
regressions separately cover those details. No audio quality claim follows.

# Desktop and phone parity

scripts/generate_g2p_parity.py --check checks the desktop token snapshot.
For private parity pass --calibration-source, --calibration-context and
--private-out; all private inputs and output must be outside the checkout.
The private report can contain sentence phones and must also remain private.
Build host JNI with scripts/prepare_sea_g2p_android.py --host-only (AC power only).
Set ABOOK_REQUIRE_G2P_PARITY=1, ABOOK_SEA_G2P_LIB and ABOOK_SEA_G2P_DICT before
running G2pGateParityTest. Missing required native inputs must fail the release gate.
Historical parity measurements in TEST_REPORT predate this repair and do not
validate the repaired frontend; see its repair section for current results.

`stretches_parity.json` adds 115 synthetic cries and lexical regressions: all Vietnamese vowels
and five written tones, short-vowel codas, bare short-vowel cries, decomposed
Unicode, and ordinary syllables such as cứu/lưu/soóc/goòng that must stay intact.
`generate_g2p_parity.py` generates/checks it alongside the 744-token
fixture. `G2pGateParityTest.allMarkedStretchesMatchDesktopExactly` checks the same
exact phonemes and unit boundaries through the phone JNI pipeline. Bare ă/â/y
cries use sustainable a/ơ/i with their written tone, rather than letter names.
This is frontend parity on CPU; no regenerated speech or acoustic gain is claimed.
