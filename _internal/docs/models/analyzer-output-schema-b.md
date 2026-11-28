# Analyzer output schema B

The analyzer model registry selects the generator output format through
`PublishedModel.analysis_output_schema`. Existing entries default to `"v5"`.
A model trained with compact targets must have its own pinned entry with
`analysis_output_schema="B"`; select that entry through `analysis.model`.
The response does not carry a version. An unregistered model uses the v5 format.

When preparing the model registry entry with `scripts/publish_model.py`, pass
`--analysis-output-schema B`. The generated entry includes the marker alongside
the pinned model artifact. Keep the normal download URL, artifact checksum, size,
template and parameters; configure any paired speaker model under the new model
name through the existing speaker registry. This app change does not register an
untrained B model, change the default model, or publish an artifact.

`PublishedModel.director_critic_supported=False` marks a model without critic
training. B automatically sets this capability to false. Packaging emits both
markers for B; `--no-director-critic` also marks a v5 model. Config validation
resolves both critic enabled/required flags to false before settings are locked.
The analyzer applies the same capability to a private copy of its input settings,
and Studio shows a short explanation in the model picker and job log. Unmarked
v5 models retain their existing critic behavior.

`abook.schemab_codec.PROMPT` is the output-format instruction used by the app.
The B generator receives `SYSTEM_PROMPT + "\n" + schemab_codec.PROMPT` and a JSON
`format` generated from the existing v5 schema. Enum values come from
`analysis.ALLOWED_*` through that schema; per-ID kind/emotion constraints and
batch cardinality are retained. A forbidden default emotion remains a required
field. Source IDs and retry feedback retain their v5 spelling in the input.

The root is `{"s": [...]}` with optional `p` for pronunciations. Segment keys are
`i/k/s/g/a/e/t/p/v` for local index/kind/speaker/gender/age/emotion/intensity/pace/volume.
Indices cover the complete batch from zero and are unique. The decoder restores
source order and converts them to S001, S002, etc. before stable-ID mapping.
Narration forbids `s/g/a`; dialogue and thought require `s`, including explicit
NARRATOR or UNKNOWN. Every unknown root, segment or pronunciation key is an error.

Missing segment fields expand to gender/age=unknown, emotion=neutral,
intensity=0, pace/volume=normal. Narration expands to speaker=NARRATOR.
Segment confidence is always 0.9; `c` is forbidden on segments.
Pronunciations require all of `u/f/c` (surface/spoken_form/confidence); reason is
omitted on the wire and restored as an empty string to satisfy the v5 schema.
`encode()` canonicalizes narration identity, fixes segment confidence,
and drops pronunciation reason when building compact training targets.

The encoder accepts normalized v5 fields. Extra training annotations such as
`speaker_alt`, `speaker_preferred` and `alt_reason` have no B representation and
are omitted. A round trip preserves the supported fields, rather than those
annotations. Exclude annotated rows when preparing ordinary B training targets.

Run `scripts/audit_schemab_targets.py INPUT --output REPORT` with the app package
on the Python path to check private JSONL targets. It reads generator rows with a
`format`, including annotated rows, and independently counts normalized round
trips, supported-field round trips, validity against the app's B batch schema,
and decoded validity against each row's original v5 schema. The report contains
counts, file hashes and file/line IDs with fixed error codes only. It never emits
target values or validator messages. Exit 1 means at least one row failed a
check; missing annotation support is reported as a round-trip mismatch.

After strict decoding, the existing v5 validation, attribution repair, speaker
locks and confidence gates run as before. A malformed B answer raises
`SchemaBError` and follows the same retry/exhaustion path as malformed v5 JSON.
The response ledger stores the original B bytes; replay decodes those bytes
again. Speaker logprobs use the original B token offsets. The model digest,
policy fingerprint, codec and registry implementation hashes bind the format
outside the response. Existing v5 request bytes and policy fingerprint are pinned
by fixtures captured from the baseline implementation.
Singleton and multi-row v5 critic request hashes are also pinned to the same
pre-schema baseline. CPU tests exercise no-critic completion with a production
database under both quality profiles and confirm that enabled/required settings
resolve to the same effective settings hash, quality policy and fingerprint.
