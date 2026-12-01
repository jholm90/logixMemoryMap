# Command Reference

Every command used on this project. Three groups: the analyzer itself, the
capture pipeline (Windows, with Studio 5000), and the analysis and generation
scripts.

---

## 1. The analyzer

Run from `src/`, no install needed:

```bash
cd src
python -m l5x_memory_analyzer.cli ui    path/to/file.L5X   # treemap, file loaded
python -m l5x_memory_analyzer.cli ui                       # treemap, file picker
python -m l5x_memory_analyzer.cli size  path/to/file.L5X   # flat byte breakdown
python -m l5x_memory_analyzer.cli dump  path/to/file.L5X   # raw parsed XML
```

`ui` options: `--host` (default `127.0.0.1`), `--port` (default `8765`),
`--no-browser`.

The UI's tabs: Treemap, List, Type Summary, **Element Usage** (every tag, AOI and UDT with
its references (hover: the first ten, as program / routine / location) and how many of its
elements anything uses, browsed column by column, arrays
never split by index; served by `/api/unused`
and `/api/unused/item`, worked out the first time the tab opens), Errors and
Cross-Reference. The tour in `README.md` shows each.

After `pip install -e .` the same subcommands work as `l5x-memory-analyzer`
from anywhere:

```bash
l5x-memory-analyzer ui path/to/file.L5X --port 9000 --no-browser
```

**Windows, nothing installed:** double-click `Setup.cmd` in the repository root
(it runs `scripts/setup_windows.ps1`). It installs Python per-user if none is
found, builds `.venv`, self-checks, adds a desktop shortcut and opens the UI.
Works on a fresh Windows 10 install (2026-10-17). The shortcut runs one server however often it is clicked (a second click finds it and only opens the browser) and that server exits 60 minutes after the last browser tab closes; the page keeps it alive with a heartbeat every 30 s. If that heartbeat fails (the Python window was closed), the page dims and a red banner says the analyzer has stopped and how to start it again; it checks every 5 s and clears itself when the server is back. `Uninstall.cmd` (`scripts/uninstall_windows.ps1`) stops any analyzer server running from the folder, deletes the shortcut and `.venv`, and uninstalls Python only when `Setup.cmd` installed it (it leaves `.python-installed-by-setup` when it does); the folder itself is left for you to delete. Windows 7 is not supported:
its PowerShell 2.0 has no `$PSScriptRoot`, and Python 3.9 and later do not run
on it.

## 2. Tests

```bash
python -m pytest -q -n auto     # every core (pytest-xdist, in the dev extras)
python -m pytest -q             # one process
```

`pyproject.toml` sets `pythonpath = ["src"]` and `testpaths = ["tests"]`, so bare
`pytest` works from the repo root once dev extras are installed
(`pip install -e ".[dev]"`).

How long it takes (2026-10-23, 4 cores): about 36 s with `-n auto` and 110 s in one process, cold cache or warm (595 s and 338 s before TASKS 0zf).

What keeps it there:

- The `regenerate` fixture keeps what it rebuilds in the git-ignored `.cache/regenerate/`,
  keyed per call by the requested generators, every `sample_gen` module they import and the
  package's data files, so a generator edit rebuilds only the families built from it (an edit
  to a module they all import, such as `manifest.py` or `lint.py`, still rebuilds them all). It does not price what it rebuilds (that price only ever reached the manifest),
  and a lock lets parallel workers share the cache. Delete `.cache/` to force a rebuild.
- The engine scans each distinct rung once per process (the rung and routine caches in
  `parser/logic.py`), builds the memory model once per file content, and remembers each
  operand's type per scope, so a batch of files on the same plant pays for the plant once.
- The waiting-batch guards in `test_build_guards` are one test per waiting file, so `-n`
  spreads them.

---

## 3. Capture pipeline

Run on the Windows machine with Studio 5000. Full procedure in
`TESTING_PLAN.md`. Three pieces, in order.

### Before handing over files: `check_proven_blocks.py`

```powershell
python scripts/check_proven_blocks.py samples/generated/modules/<file>.L5X
```

Every 2198 module and AXIS_CIP_DRIVE block in the file must match a block from a
capture with zero build errors, with names, addresses, MotionModule and AxisID
normalised. Non-zero exit on any unproven block. `tests/test_build_guards.py` runs it
over every file waiting for capture. Proven blocks are read from
`samples/proven_blocks.json` plus any zero-error capture still on disk.

```powershell
python scripts/check_proven_blocks.py --record    # before deleting a captured batch
```

Writes every proven block currently known into `samples/proven_blocks.json`, so it
survives the batch's L5X files being deleted (CLAUDE.md, "Generated L5X files are
deleted once their batch is written up").

### 3a. Convert L5X to ACD

`scripts/batch_l5x_to_acd.ps1` wraps Rockwell's `l5xgit` CLI. **The l5xgit source
is vendored in `tools/ra-logix-designer-vcs-custom-tools`** (MIT, pinned commit in
`tools/README.md`) and built on first use by `scripts/build_l5xgit.ps1`, so no
separate checkout of the Rockwell repository is needed. Resumable, with
content-hash staleness tracking — safe to re-run against the same output directory
any time.

```powershell
# From the repository root. l5xgit is built from tools/ on first use.
.\scripts\batch_l5x_to_acd.ps1 -InputDir .\samples\generated -OutputDir C:\l5x_scratch\acd

# Build l5xgit on its own, or rebuild after updating the vendored source:
.\scripts\build_l5xgit.ps1
.\scripts\build_l5xgit.ps1 -Force
```

Parameters: `-InputDir` and `-OutputDir` (both required), `-L5xGitPath` (optional;
omit it to use the vendored build), `-UnsafeSkipDependencyCheck`, `-AdoptExisting`.

Machine prerequisites that cannot be vendored: the .NET 10 SDK, and Studio 5000
Logix Designer with the Logix Designer SDK 2.2+, whose local NuGet folder supplies
the proprietary `RockwellAutomation.LogixDesigner.CSClient` package the build needs.

Pushes `convert_log.csv` when it finishes.

> **Conversion success does not mean the program compiles.** The SDK only opens
> and parses the project. It performs no ladder verification, so a file with a
> missing array subscript converts cleanly and never builds at scale. That is what
> `src/sample_gen/lint.py` is for.

### 3b. AHK companion

`scripts/logix_build_capture.ahk` **must already be running before step 3c.** It
drives Studio's File > Open inside the same already-running instance — about 5
seconds per file against about 65 for a full close and reopen.

| key | action |
|---|---|
| `Ctrl+F1` | start the capture loop |
| `Esc` | abort |
| `Ctrl+F2` | stop wherever the loop is and go back to IDLE; press `Ctrl+F1` to start again |
| `F9` | debug helper — show the Capacity tab's Edit3 (standard used) and Edit6 (safety used) text |

### 3c. Capture memory readings

`scripts/batch_memory_capture.ps1` consumes `convert_log.csv` from 3a. Fully
unattended, safe to leave running overnight.

```powershell
# Smoke test the first 10 files before committing to a full run:
./batch_memory_capture.ps1 -ConvertLog C:\l5x_scratch\acd\convert_log.csv -Limit 10

# Full run:
./batch_memory_capture.ps1 -ConvertLog C:\l5x_scratch\acd\convert_log.csv
```

Parameters: `-ConvertLog` (required), `-ManifestPath`, `-HandoffPath`,
`-OpenRequestPath`, `-TimeoutSeconds` (default 1200), `-Limit`.

**Capture order is the row order of the `-ConvertLog` file** (`ok` rows, minus
anything already in `captures.csv`), read once at start. That is the log next to the
ACDs, `C:\l5x_scratch\acd\convert_log.csv` — **not** `samples/convert_log.csv`, which
is a mirror the next conversion run overwrites, so sorting it does nothing. A
conversion run rewrites the outside log and appends new files in folder/name order,
and a re-converted file keeps its older `ok` row higher up.

**Keep firmware versions together.** Opening a v38 project after a v35 one switches
Logix Designer versions, over two minutes each time, and name order alternates them
(the L9/v38 batch's `_l8v35` / `_l8v38` / `_l9v38` siblings). After the last
conversion run and before capturing, sort the outside log so each version is
contiguous:

```powershell
$log = 'C:\l5x_scratch\acd\convert_log.csv'
$rows = Import-Csv $log | Sort-Object @{ e = { if ($_.l5x_path -match 'v38\.L5X$|v36ren_') { 1 } else { 0 } } }
$lines = @('l5x_path,acd_path,status,message,l5x_hash') +
    ($rows | ForEach-Object { "$($_.l5x_path),$($_.acd_path),$($_.status),$($_.message),$($_.l5x_hash)" })
Set-Content -Path $log -Value $lines -Encoding utf8
```

**Write the log back in its own unquoted format, never with `Export-Csv`.** `Export-Csv`
quotes every field, including the header. `batch_l5x_to_acd.ps1` used to compare the
header text exactly, took a quoted header for an old-format log, "migrated" it and blanked
every recorded hash — and the next conversion run reconverted all ~3,800 files. The
script now strips quotes before comparing and keeps hashes when it migrates, but write
the log unquoted anyway. **If hashes are ever lost, re-run conversion with
`-AdoptExisting`**: it records the current hash for every file that already has an ACD
and converts only files with none.

`captures.csv` is written after every file; only the auto-commit and push wait for
the end of the run.

**Controller model and firmware are not parameters.** They are read from each
L5X's own `Controller/@ProcessorType` and
`RSLogix5000Content/@SoftwareRevision`. A file whose head cannot be parsed records
`UNKNOWN` with a `PROCTYPE-UNREAD` note rather than a guess.

> Until 2026-10-17 every row came out `UNKNOWN` / `PROCTYPE-UNREAD` (1,863 rows): the
> loop never assigned the L5X path it read from, and it cast the first 40 lines, a
> fragment, to `[xml]`, which cannot parse. It now resolves the path from the repo root
> and matches the two attributes as text.

**Safety memory.** On a safety catalog (one ending in S, S2 or S3) the AHK script
also reads the Capacity tab's safety used memory (`Edit6`) after a good standard read
(`Edit3`), and the capture lands in the `safety_bytes` column of `captures.csv`. A
blank or non-numeric safety value on a safety catalog keeps the standard reading,
adds `SAFETY NOT READ` to the notes, and is retried on the next run like a
zero-capacity row; a standard controller's `safety_bytes` is always blank. A missing
`Edit6` never stops the AHK loop (OQ-SAFETYPARTITION).

> They used to be mandatory switches, and whatever was typed on the command line
> was stamped onto every row regardless of what the file declared — 1,926 of 1,959
> captured rows ended up carrying a processor that contradicted their own XML.
> **Never ask for a value the file already states.**

Writes `samples/captures.csv` and pushes it when finished. Window-title-mismatch
and zero-capacity rows are detected and retried automatically on the next run.

> **Known gap:** 1769-series processors need the Estimate button clicked before
> Controller Properties shows a capacity figure. The AHK loop does not do this, so
> those rows need manual reporting. 1769 is dead architecture, so this is not
> being fixed.

---

## 4. Analysis scripts

### `confidence_census.py` — what the UI actually claims to know

```
python scripts/confidence_census.py samples/local/<file>.L5X
python scripts/confidence_census.py --summary samples/local/*.L5X   # one line per file
```

`--summary` prints the file-level figure the Errors tab shows, and its band split,
without expanding every element — seconds per file rather than minutes.

Expands every element the tree can reach and buckets it by the confidence the UI
shows, driving the real load path and mirroring the client's own `nodeConfidence`
walk rather than forming a second opinion about it.

Counts elements and bytes separately, because they disagree sharply: a file is
mostly tiny exact leaves by count and a few large aggregates by byte. Only leaves
are summed for the byte view, so a parent and its children are not both counted.

Use it to answer "does this look like guessing?" with a number instead of an
impression, and to find which groups carry the real uncertainty.

### `sample_gen.lint` — build-validity check of any generated file

```
PYTHONPATH=src python -m sample_gen.lint FILE...
```

Prints every finding and exits 1 if any file has one. Every generator already runs it on each
file it writes (`write_sample`); this is for checking files on disk after a rule changes.

### `gen_ld_gaps.py` — batch G, ladder instructions no ladder file measured (OQ-LDGAPS)

```
PYTHONPATH=src python -m sample_gen.gen_ld_gaps [--only REGEX]
```

### `build_instruction_reference.py` — the local instruction reference

```
python -m pip install pdfplumber pikepdf
python scripts/build_instruction_reference.py MANUAL.pdf [MANUAL2.pdf ...]
```

Reads an instruction manual sent over chat (a tagged PDF) and writes
`samples/local/reference/instructions.json` and `INSTRUCTION_REFERENCE.md`: every
instruction's languages, ST call form and operand tables (name, data type per controller
family, format). Gitignored, never committed; refuses any other destination. Rerun with each
new manual (RM006, MOTION-RM002); entries merge.

### `gen_st_instructions.py` — batch F, every ST instruction (OQ-STINSTR)

```
PYTHONPATH=src python -m sample_gen.gen_st_instructions [--only REGEX]
```

### `gen_st_extended.py` — batch E, ST (OQ-STEXTENDED)

```
PYTHONPATH=src python -m sample_gen.gen_st_extended [--only REGEX]
```

### `gen_cgl_1769.py` — the 1769 Compact GuardLogix batch (OQ-CGL1769)

Fifteen steps on each of 1769-L30ERMS / L33ERMS at v32 (the floor: the conversion tooling
cannot build v30), the base alone on each at v35, and two 1756-L81ES twins, into
`samples/generated/cgl/`; the Kinetix 5500 safety drives on 1769 are `gen_safety_io --local
--only cgl32`. TASKS 0zi has the capture notes.

```
PYTHONPATH=src python -m sample_gen.gen_cgl_1769 [--only REGEX]
PYTHONPATH=src python -m sample_gen.gen_safety_io --local --only cgl32
```

### `real_program_report.py` — the customer-program report

Every customer program on file (standard processors and safety controllers), priced live by
the current engine against its Capacity readings; never the generated corpus. Writes the
public `docs/REAL_PROGRAM_REPORT.md` (labels only, a dated history row per run) and the local
`samples/local/reports/real_program_report_<date>.html / .csv` (with names). Refuses to write
the public copy if a customer file name, controller name or name fragment would appear. Needs
`samples/local/` (the program files and the two alias tables); about a minute on all cores.

```
python scripts/real_program_report.py
```

### `real_layers.py` — layer files of a real program

Copies of one real export with whole sections removed, by text slicing (no XML round trip):
`_L1_noprogs`, `_L2_notags`, `_L3_nomodules`, `_L4_nounused`, `_L5_empty`, each from the one
before. Reads from `samples/local/` and writes to `samples/local/layers/` only (customer
content); the files are sent over chat and run from the gitignored
`samples/generated/Customer/`. See CLAUDE.md, "Layer files".

```
python scripts/real_layers.py samples/local/realprog_16.L5X
```

### `quick_eval.py` — the accuracy check

`--real-only` evaluates the real production exports and nothing else — no generated
sentinels — and names any recorded real program that is not present. Real exports
are found by file name anywhere under `samples/local/`; a renamed export is mapped
in the gitignored `samples/local/aliases.csv` (`recorded_name.L5X,actual_name.L5X`).

**The default instrument.** Evaluates the family under test, all seventeen real
programs, and one sentinel per category to catch a change that leaked further
than intended. Prints `STOPPING RULE ... MET / NOT MET` every run.

```bash
python scripts/quick_eval.py --family '<regex>'
python scripts/quick_eval.py --full          # every manifest row
python scripts/quick_eval.py --real-only     # the real programs and nothing generated
```

Use `--full` for exactly two things: reconciling a newly landed capture batch,
and the single final check before a constant is committed. **Not for iterating** —
a full recompute re-parses thousands of rows and takes minutes where a scoped one
takes seconds.

Other flags: `--worst N`, `--lenient`, `--include-dead` (1756-L7x and 1769 rows,
excluded by default as dead architecture).

### `safety_eval.py` — reconcile the safe_* batch

```bash
python scripts/safety_eval.py            # both partitions, every sweep against its control
python scripts/safety_eval.py --engine   # plus the engine's live prediction, both partitions
```

Differences every `safe_*` capture against its own control in both columns
(`actual_bytes` standard, `safety_bytes` safety): per-tag cost by type and count, name
length against the standard-side hypothesis 56 + 8 × floor(len / 8), scope, each
instruction's backing tag and its rung, ordinary instructions in the safety routine, and
standard logic reading safety tags. Rows that captured with errors or carry a capture flag
are listed and left out of every figure (OQ-SAFETYPARTITION). `--engine` parses every
`safe_*` file on disk (about ten minutes) and groups the files by their residual in each
partition.

### `safety_census.py` — what each real safety program's safety partition carries

```bash
python scripts/safety_census.py               # every real safety program in samples/local
python scripts/safety_census.py RS-17 RS-02   # those labels only
```

Reads the real safety programs (never rewrites them) and counts, per program: safety-routine
operands by spelling (safety tag, member, AOI instance, module connection tag named, by an
adapter's slot or through `Local`, literal), where each safety instruction sits (alone,
chained, beside ordinary instructions), safety tags by scope and kind, program parameters by
`Usage`, descriptions and comments with their characters, safety AOI calls and their operand
counts, and devices. A feature a well-predicted program carries in quantity is bounded by that
program's gap; this is how OQ-SAFETYLOGICIO's opening lead was refuted. Prints labels only,
and a user type as `UDT`, never its name.

The batches: `python -m sample_gen.gen_safety_partition [--only REGEX]` (round 1) and
`python -m sample_gen.gen_safety_round2 [--only REGEX]` (round 2, TASKS 0u) and
`python -m sample_gen.gen_safety_round3 [--only REGEX]` (round 3, logic, TASKS 0v) and
`python -m sample_gen.gen_safety_round4 [--only REGEX]` (round 4, TASKS 0x) and
`python -m sample_gen.gen_safety_io [--only REGEX]` (round 5, safety I/O, TASKS 0za) and
`python -m sample_gen.gen_safety_round6 [--only REGEX]` (round 6, TASKS 0zb). All six, and `--engine`, run on every core with a progress line per file and a watchdog
(`sample_gen/progress.py`). Use `--only` for a partial rebuild: a full one restamps every
file's dates, which changes its hash and queues every captured file for reconversion.

The standard-figure half of the safety pit stop (TASKS 0zb): `python -m sample_gen.gen_st_shapes
[PREFIX]` (`stshape_*`, OQ-STSHAPE; a prefix such as `stshape_aoi_` builds only those) and
`python -m sample_gen.gen_module_repeat [--only REGEX]` (`modrep_*`, OQ-MODREPEAT) and
`python -m sample_gen.gen_aoi_bool_instances` (`aoibool_*`, OQ-AOIBOOLINST) and
`python -m sample_gen.gen_safety_round7 [--local] [--only REGEX]` (batch B, OQ-SAFETYLOGICIO, TASKS 0zd; `--local` the two drive files) and
`python -m sample_gen.gen_string_shapes [--only REGEX]` (`strx_*`, OQ-STRSHAPE) and
`python -m sample_gen.gen_string_members [--only REGEX]` (`strm_*`, which string member a UDT array pays for; `strn_*`, the same nested in a scalar UDT tag, batch C). Batch C (TASKS 0zg):
`python -m sample_gen.gen_udt_name_pool [--only REGEX]` (`udtpool_*`, OQ-UDTMEMBERNAME) and
`python -m sample_gen.gen_zero_conn_modules [--only REGEX]` (`zcm_*`, OQ-MODREPEAT). The local safety files:
`python -m sample_gen.gen_safety_io --local [--only REGEX]` (into the git-ignored
`samples/local/safety_io/`, from the templates in `samples/local/safety_io_blocks.json`).

### `capture_errors.py` — the error gate

Routes every capture that errored to the open question that asked for the test,
and fails if any of them has nowhere to be recorded.

```bash
python scripts/capture_errors.py          # the gate
python scripts/capture_errors.py --list   # every offending sample_id
```

Two classes are routed:

- Rows with `error_count > 0`. The L5X imported and built, but Studio reported
  errors, so **`actual_bytes` is SUSPECT rather than wrong** — part of the file
  may never have reached the controller, which shows up as the model apparently
  over-predicting.
- Committed generated files that were attempted and never reached `ok`.

**A file with no conversion-log row at all is not a failure** — it has simply
never been submitted, which is the normal state of a batch built today.

Ownership comes from the `OQ-` identifier in the sample's own manifest
description, so **every generator must name its question there**.
`samples/oq_owners.csv` covers the two cases a description cannot: a legacy family
whose generator no longer exists, and a closed question handing its errored rows
to its successor. An explicit entry wins over the description.

The gate requires a `**CAPTURE ERRORS: <n> row(s)**` line in each owning
question's entry, with `<n>` matching the live count. **Exit 1 on a missing line,
a stale count, or an unowned row** — the count cannot drift without failing the
check, which is the whole point.

> This exists because it already failed once: a 31-file family sat unexamined at
> +10.5% because every file carried errors, no error text was recorded, and
> nothing tied that fact to the question the files were built to answer.

### `unreconciled.py` — captured rows nobody acted on

Recomputes every captured row against the **current** engine and groups the ones
outside a tolerance by sweep family.

```bash
python scripts/unreconciled.py
python scripts/unreconciled.py --threshold 64 --csv out.csv
```

A stored delta cannot answer this — it goes stale the moment any constant moves,
which is exactly how a clean, exact, answered measurement hides in plain sight.
**A family with many rows, one sign, and a median far from zero is an unreconciled
measurement, not noise.**

### `confound_check.py` — does this family isolate one variable?

Profiles a family across 18 dimensions and fails when consecutive files move more
than one.

```bash
python scripts/confound_check.py --family '^litop_type_sint'
```

**Scope it to one arm.** A whole-family run walks files alphabetically and crosses
arm boundaries, which legitimately varies several dimensions.

> This script exists because generated shapes have repeatedly turned out not to be
> the shape they claimed, and it has since found six blind spots in itself —
> expressions inside rung operands, ST bodies, definition member order, rung
> structure, tag declaration order, and mixed-case AOI call sites. A file that
> converts cleanly is not evidence the shape is right.

### `derive_instruction_accuracy.py` — measured per-instruction accuracy

Finds every captured file where one instruction is the variable under test and
records how far the engine actually landed from the controller's reading. Writes
the table into `memory_model.yaml`.

```bash
python scripts/derive_instruction_accuracy.py
python scripts/derive_instruction_accuracy.py --write
```

**Isolation files are identified by what they CONTAIN, never by name.** Two
filename whitelists were tried and both silently dropped real evidence. Naming
conventions drift; rung text does not.

### Others

| script | purpose |
|---|---|
| `accuracy_report.py` | full corpus accuracy report and the shared capture-validity rule |
| `predict_batch.py` | whole-file predictions — the only figure comparable to a controller capacity reading |
| `audit_confidence.py` | confidence-tier audit across the model |
| `coverage_audit.py` | instruction and feature coverage against real usage |
| `conversion_status.py` | cross-reference committed files against the conversion log |
| `extract_module_data.py`, `extract_kinetix_data.py` | pull real module shapes out of the corpus |
| `l5x_validator/` | schema validation helpers |
| `LaunchUI.pyw` | double-click launcher for the UI, no console window. Runs the repository's own code, so a `git pull` takes effect at the next launch; a server still running older code (it reports a fingerprint of its code at `/api/instance`) is stopped and replaced rather than reused. A running server also watches its own source files: when a `git pull` changes them it starts a fresh server on the same port, which takes over, so a launcher that hands a file to the server already running reaches the new code |

> **`strip_ladder.py` is deleted.** Deriving variants of a real export by
> rewriting its XML is forbidden — see the read-only rule in `CLAUDE.md`. Its
> history is in git. Do not revive it, reimplement it with a different XML library,
> or work around it with text-level surgery.

---

## 5. Sample generators

### Parameterised CLI

Run from `src/`. Each subcommand writes an L5X to
`samples/generated/<category>/` and a `samples/manifest.csv` row with
`predicted_bytes` filled in by the sizing engine.

```bash
# A UDT plus one tag of that type
python -m sample_gen.cli udt --name MotorStatus \
    --member Running:BOOL --member Speed:DINT --member Faulted:BOOL \
    --out motorstatus_test

# N tags of a given type and dimensions
python -m sample_gen.cli tags --type DINT --dims 10000 --out dint_10k_array

# N rungs of a given instruction pattern
python -m sample_gen.cli rungs --count 1000 \
    --instr "XIC(In{i})OTE(Out{i});" \
    --decl-tag "In{i}:BOOL" --decl-tag "Out{i}:BOOL" \
    --comment-len 100 --out xic_ote_1000_comment100
```

Flags (`--help` on each shows all):

| subcommand | flags |
|---|---|
| `udt` | `--name --member --member-desc-len --type-desc-len --tag-desc-len --tag-dims --instances --out` |
| `tags` | `--type --dims --count --desc-len --name-prefix --name-len --out` |
| `rungs` | `--count --instr --comment-len --decl-tag --out` |

### One-shot sweep scripts

Every other batch is a standalone script taking no arguments — each is a fixed,
already-designed sweep:

```bash
python -m sample_gen.gen_<name>
```

**Each script's own module docstring is its documentation**: what it measures,
what is held fixed, what each file discriminates, and which question it answers.
Read that rather than a summary table, which goes stale. There are around 140.

**Every new file goes on the realism floor** — build with
`build_l5x(target_name=..., **sample_gen.realism.with_baseline(**arm))`. `write_sample()`
refuses a file with fewer than 5 Ethernet I/O nodes, under 25% of the controller
predicted, or an output bit written twice. The first batch on it is
`python -m sample_gen.gen_realism_batch`.

**L9 and v38 side by side:** `python -m sample_gen.gen_l9_v38` (96 files, OQ-L9PLATFORM).
**Any v36+ build** must respell its rungs with `sample_gen.lint.to_v36_spelling(l5x)`:
a v36+ project rejects the sixteen v35 names, and lint refuses them at v36+.

Grouped by area:

**Tags and UDTs** — `batch2`, `mixed_udt`, `arraypack_boolarray`, `tagscope_alias`,
`comment_sweep`, `sweep_batch`, `retest_v2`, `udt_membername`, `udt_membername2`,
`udt_realworld_isolation`, `udttagslot_closeout`, `tagorder`, `pool_residual`,
`defscale`, `defscale2`, `shell_scale`, `additivity`

**Strings** — `string_tagoverhead`, `string_closure`, `string_batch2`,
`string_close_out`, `custom_string_array_closure`

**AOIs** — `aoi_sweep`, `aoi_sweep2`, `aoi_array_packing`,
`aoi_array_align_closeout`, `aoi_arraylocaltag_sweep`, `aoi_arraylocaltag2`,
`aoi_boolmix_grid`, `aoi_boolpack_clean`, `aoi_boolpack_pairing`,
`aoi_boolpack_pairing_iso2`, `aoi_closeout2`, `aoi_closure`,
`aoi_generalization`, `aoi_internal_logic_isolation`,
`aoi_internal_shape_isolation`, `aoi_localtag_density`, `aoi_nested_inout`,
`aoi_orphaned_def`, `aoi_required_visible`, `aoi_structure`,
`aoidefshape_closeout`, `boolpack_test`, `driveaxis_aoi`

**Logic and instructions** — `logic_sweep`, `logic_typesweep`,
`logic_random_mix`, `instruction_firstpass`, `unweighted_instructions`,
`unweighted_closeout`, `nontag_instruction_sweep`, `verified_instructions`,
`branch_empty_rungs`, `branchdepth_closeout`, `branchdepth_staggered`,
`rungshape`, `seriesoutput_closeout`, `literaloperand`, `empty_routine`,
`indirect_addressing`, `lbljmp_rules`, `msg_typesweep`, `phase3_closeout`,
`batch3_followups`, `model_gap_closers`, `oq_closeout`, `assumed_closeout`,
`segment_closeout`

**Expressions** — `cpt_comprehensive`, `cpt_confirm`, `cpt_mixed_operators`,
`cpt_arrangement_closeout`, `cpt_closeout`, `cmpcpt_complexity`,
`cmpcpt_layout`, `cmpcpt_expr_closeout`

**Structured Text** — `st_sizing`, `st_expression_grid`, `st_closeout`

**JSR, SBR and subroutines** — `jsr_sbr_ret`, `jsr_decompose`,
`jsr_midchain_isolation`, `jsr_multi_distinct_targets`,
`jsr_multi_distinct_targets_scale`, `jsr_paramcost_closeout`,
`jsr_paramtype_isolation`, `jsr_paramtype_isolation_iso2`,
`jsr_target_content_scale`, `subroutine_and_for`

**Tasks, programs and scope** — `task_overhead`, `task_overhead_disentangle`,
`xprogref`, `program_multi_distinct_scale`, `event_task_trigger`

**Motion and axis** — `axis_composite`, `axis_marginal`, `motion_instructions`,
`motion_predefined`, `motion_syntax_combos`, `cam_sweep`, `cam_closure`,
`module_axis_scale`

**Modules and I/O** — `io_modules`, `module_sweep`, `module_sweep_variants`,
`module_sweep_gap`, `module_motion`, `module_vfd`, `module_prototype`,
`module_kinetix_bus`, `module_marginal`, `module_bridge_placeholder`,
`module_cip_generic_scale`, `module_rack_pointio`, `module_pointio_rack`,
`pointio_conn_sweep`, `module_rack_1756local`, `module_rack_1756remote`,
`module_1756_rack_scale`, `module_5069_aent_rack`, `module_full_program`,
`generic_ethernet_module`, `prodcons`

**Alarms** — `alarm_conditions`, `alarm_definitions`, `alarm_bitbacking`,
`alarm_separation`, `almd_singletag`

**Platform and baseline** — `fw_catalog_matrix`, `platform_equivalence`,
`blockbyte_l71`, `identname_closeout`, `predefined_probe`

**Composite and realistic** — `composite_realistic`, `composite_realistic_v2`,
`composite_realistic_v3`, `composite_realistic_v4`, `realscale_surcharge`,
`realshape_aoi`, `v3_error_ablation`

> **Test files are supplied, not invented.** Ask before generating a batch, every
> time; no prior batch authorises the next. The deliverable at the design step is a
> written spec — what varies, what is held fixed, what each file discriminates,
> and against which existing captures it differences — not files on disk. See
> `SAMPLE_GENERATION.md`.
