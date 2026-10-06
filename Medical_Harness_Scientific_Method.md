---
title: "Medical Harness Scientific Method"
subtitle: "Consistency-guided adaptive evidence acquisition for abdominal CT tumor localization"
document_type: internal_project_protocol
status: proposed_v0.1
date_created: 2026-09-27
last_rules_check: 2026-09-27
intended_audience:
  - student researchers
  - mentors
  - coding agents
  - experiment-review agents
official_isef_research_plan: false
---

# Medical Harness Scientific Method

## Document boundary

This document is an internal research-design and implementation reference. It is **not** the student-authored ISEF Research Plan, abstract, paper, poster, or conclusions.

Under the current ISEF generative-AI guidance, the student must independently write the initial Research Plan, abstract, paper, and poster. AI-generated code must be acknowledged and accompanied by prompt logs. Statistical interpretation and conclusions remain the student's responsibility.

Agents may use this file to:

- Implement data-audit, baseline, scoring, logging, and experiment infrastructure.
- Check an experiment against the frozen protocol.
- Identify missing evidence, leakage, or reproducibility problems.
- Suggest alternatives during the exploratory phase.

Agents must not:

- Present this file as an approved ISEF Research Plan.
- Infer clinical efficacy from benchmark performance.
- place private or protected scans into an unapproved coding-agent or cloud environment.
- Select conclusions for the student.
- Change the locked test protocol silently after test results are viewed.

## Project definition

### Working title

**Consistency-Guided Adaptive Evidence Acquisition for Reliable Abdominal Tumor Localization in 3D CT**

### Scientific bottleneck

Tumor-localization systems can produce confident but spatially inconsistent predictions across adjacent CT slices. A conventional tool-using agent may call the right segmentation or visualization tool while still returning an incorrect medical localization.

### Research question

At an equal computational and tool-call budget, does a controller that checks anatomical and slice-to-slice consistency improve abdominal tumor localization over a specialist model, a fixed workflow, and a confidence-only adaptive controller?

### Primary hypothesis

On a locked patient-level test set, an anatomy-constrained slice-consistency controller will improve tumor-wise sensitivity at 95% specificity without exceeding the matched mean tool-call budget.

### Null hypothesis

The proposed controller does not improve tumor-wise sensitivity at 95% specificity over the strongest matched baseline.

### Claim boundary

The project evaluates algorithmic reliability for a retrospective imaging benchmark. It does not establish:

- Diagnostic safety
- Improved patient outcomes
- Clinical equivalence to a radiologist
- Prospective performance
- FDA readiness
- General performance outside the tested datasets, organs, and acquisition conditions

## Proposed system

### Fixed components

1. A tumor-segmentation model that produces candidate 3D lesions and confidence values.
2. An organ-segmentation model that identifies anatomical boundaries.
3. A CT renderer supporting declared window settings.
4. A scoring layer that produces per-case predictions in a stable schema.

### Experimental component

The proposed controller computes a consistency vector for every candidate lesion:

- Neighboring-slice mask overlap
- Centroid displacement in physical millimeters
- Abrupt cross-sectional area or diameter change
- Organ-containment violations
- Disagreement across clinically declared CT windows
- Disagreement across permitted repeated predictions
- Unexpected disappearance and reappearance across slices
- Connected-component fragmentation in three dimensions

If evidence is inconsistent, the controller may spend a fixed additional evidence budget on neighboring slices or alternate window settings. It then performs exactly one of three predeclared actions:

- **Accept:** preserve the original localization.
- **Correct:** return the recovered localization.
- **Abstain:** flag the case for review without making a localization claim.

The controller should be deterministic where practical. A language model may be evaluated as a secondary interface or baseline, but the primary scientific result must not depend on unscored prose.

## Variables

### Independent variable

Localization workflow:

1. Standalone specialist
2. Fixed workflow
3. Confidence-only controller
4. Proposed consistency controller
5. Random-view budget control
6. Component ablations

### Dependent variables

Primary:

- Tumor-wise sensitivity at 95% specificity under a matched mean tool-call budget

Secondary:

- Patient-wise sensitivity
- False positives per scan
- Three-dimensional Dice coefficient
- Three-dimensional intersection over union
- Lesion-centroid error in millimeters
- Selective error at predeclared coverage levels
- Area under the risk-coverage curve
- Brier score and calibration error
- Mean and tail latency
- Tool calls and compute per scan

### Controlled variables

- Model checkpoints
- Input volumes and initial views
- Image preprocessing and voxel-spacing handling
- Window settings
- Candidate-detection thresholds, except when the threshold is the declared experimental variable
- Maximum and mean tool-call budget
- Tuning dataset
- Hardware class when runtime is compared
- Random seeds
- Output schema and scoring implementation

## Experimental arms

| ID | Arm | Description | Scientific purpose |
|---|---|---|---|
| A | Specialist alone | Raw tumor-segmentation output | Establish specialist performance |
| B | Fixed workflow | Same tools with a fixed set of neighboring slices and ordinary postprocessing | Test whether nonadaptive integration is sufficient |
| C | Confidence-only | Acquire more evidence when model confidence is low | Test an ordinary uncertainty baseline |
| D | Full controller | Consistency audit, adaptive acquisition, recovery, and abstention | Test the proposed intervention |
| E | Random-view control | Same additional evidence budget as D, with randomly selected views | Test whether extra evidence alone explains improvement |
| F1 | No anatomy ablation | Remove organ-containment features | Isolate anatomy constraints |
| F2 | No adaptive acquisition | Retain consistency scoring but use fixed views | Isolate evidence selection |
| F3 | No recovery | Permit only acceptance or abstention | Isolate correction logic |
| F4 | No abstention | Force an answer on every case | Quantify the effect and cost of referral |

If an ordinary tool-using MLLM is included, it is an additional secondary arm and must receive the same accessible tools and evidence budget.

## Data design

### Preferred public core dataset

AbdomenAtlas 2.0 is the preferred starting point because its official repository reports:

- 10,135 abdominal CT scans
- 15,130 annotated tumors
- Tumors across six organs
- 5,893 control scans
- Benchmark definitions for patient-wise sensitivity, tumor-wise sensitivity, specificity, AUC, and Dice

These reported counts must be verified against the exact downloaded release and metadata before being used in the student's work.

### Required data audit

Before model experimentation, generate a manifest containing:

- Dataset name and version
- Source institution or source dataset when available
- Stable patient key
- Stable scan key
- Visit and phase identifiers
- Acquisition date or relative ordering when permitted
- Voxel spacing and orientation
- Tumor-positive or control status
- Number of tumors
- Tumor organ and subtype when available
- Annotation provenance
- License and permitted uses
- Whether each candidate model has seen the scan or source during training

### Partition policy

Provisional proportions:

- Development: approximately 60%
- Tuning: approximately 20%
- Locked internal test: approximately 20%
- External replication: one compatible source held out in its entirety

Mandatory rules:

- Keep every scan, visit, phase, crop, slice, and derivative from the same patient in one partition.
- Group duplicate or near-duplicate scans.
- Prevent source-level leakage where possible.
- Use the tuning set for thresholds and stopping choices.
- Do not inspect aggregate locked-test performance until the protocol is frozen.
- Do not evaluate a checkpoint on images or patients used to train that checkpoint.
- Preserve tumor-negative controls so specificity can be estimated.

If a reliable patient mapping is unavailable, stop and resolve it. Do not call a scan-level split a patient-level split.

### External replication

Use a compatible public dataset or source held out from all development. Apply the frozen model and thresholds without retuning.

Private internship or JHH scans are optional replication data only. They require:

- Written permission for the proposed use
- Confirmation of the permitted computing environment
- De-identification certification when applicable
- Adult sponsor and SRC review
- RRI or institutional documentation when applicable

## Instance and output definitions

These definitions must be finalized before the confirmatory phase.

### Independent unit

The independent statistical unit is the patient. Lesions and scans are nested within patients.

### Tumor match

A predicted tumor counts as localized only when it satisfies a predeclared three-dimensional overlap or spatial-matching rule with a ground-truth tumor. The matching algorithm, threshold, and handling of multiple lesions must be specified before the locked test.

### Patient-wise sensitivity

A tumor-positive patient is detected when at least one ground-truth tumor is correctly localized.

### Tumor-wise sensitivity

A ground-truth tumor is detected only when a prediction is correctly localized to that tumor.

### Specificity

Specificity is calculated on tumor-negative control scans or patients using a predeclared decision threshold.

### Abstention

An abstention counts as unanswered, not correct. Report:

- Coverage: fraction of cases answered
- Error among answered cases
- Overall task performance with abstentions counted according to the predeclared primary analysis
- Results at matched coverage for all selective methods

## Statistical plan

### Primary comparison

Compare the full controller with the strongest matched baseline on tumor-wise sensitivity at 95% specificity under a matched mean tool-call budget.

### Uncertainty

- Report 95% confidence intervals from patient-clustered bootstrap resampling.
- Use at least 2,000 bootstrap samples unless a justified alternative is frozen.
- Keep all lesions and scans from a sampled patient together.

### Paired testing

- Use McNemar's test or a paired permutation test for paired binary outcomes.
- Use paired patient-clustered bootstrap differences for continuous and aggregate metrics.
- Do not treat slices or lesions from the same patient as independent observations.

### Multiple analyses

- The primary outcome receives one confirmatory test.
- Mark all other analyses secondary or exploratory.
- If making formal claims across multiple secondary outcomes, use a declared correction such as Holm's method.

### Model variability

If any component is trained or stochastic, run at least three predetermined seeds and report between-run variability. If the system is deterministic, verify exact or tolerance-bounded reproducibility.

### Power and sample size

Before opening the locked test:

1. Define the minimum practically meaningful improvement.
2. Use development data only to estimate the expected paired discordance rate.
3. Calculate the required number of independent patients for the paired primary test.
4. Inflate for exclusions and unusable scans.
5. If the available sample is insufficient, label the work as a pilot and narrow its conclusions.

A provisional practical threshold may be a five-percentage-point absolute improvement or a 10% relative reduction in localization failures, but the student and mentor must justify and freeze the chosen threshold.

## Stress tests

### Natural conditions

When metadata and sample counts permit, evaluate:

- Lesion size
- Organ
- Dataset or institution
- Slice thickness
- Contrast phase
- Scanner or reconstruction differences
- Low-confidence and low-contrast cases
- Single versus multiple tumors

### Controlled perturbations

Mechanism tests may include:

- Missing intermediate slices
- Increased slice spacing
- Small in-plane translations
- Window changes
- Controlled noise
- Removed or corrupted tool outputs

Synthetic perturbations test mechanism only. They do not establish real-world clinical robustness.

## Iteration and freeze protocol

### Phase 0: compliance and feasibility

Exit criteria:

- Dataset permissions confirmed
- Required identifiers and annotations confirmed
- Training-overlap audit completed
- Adult sponsor/SRC classification completed
- Required preapprovals completed

### Phase 1: reproducible baseline

Tasks:

- Load a development-only sample.
- Reproduce a credible specialist result.
- Verify units, orientation, spacing, and matching logic.
- Run the baseline repeatedly and confirm reproducibility.

Exit criteria:

- Repeated deterministic runs match exactly, or stochastic runs remain within the frozen tolerance.
- Manual spot checks find no systematic orientation or coordinate error.

### Phase 2: failure taxonomy

Classify representative failures using development data only:

- Missed small tumor
- Organ leakage
- Fragmented prediction
- Slice-to-slice drift
- Abrupt size change
- Window sensitivity
- False positive structure
- Multiple-tumor confusion

If the baseline failure rate is below roughly 10%, select a harder, clearly defined condition. If it is above roughly 60%, reconsider whether the specialist is strong enough to support a controller study.

### Phase 3: mechanism pilot

Use development and tuning data only to determine whether consistency features identify failure better than raw confidence and whether adaptive acquisition improves recovery.

Required comparisons:

- Consistency score versus confidence score
- Adaptive selection versus random additional views
- Full controller versus fixed workflow

### Phase 4: protocol freeze

Freeze and version:

- Hypothesis
- Primary endpoint
- Practical effect threshold
- Inclusion and exclusion rules
- Dataset manifests and split files
- Model checkpoints
- Arms and ablations
- Thresholds
- Tool-call budget
- Seeds
- Statistical tests
- Analysis scripts

Create a signed or hashed freeze record before test evaluation.

### Phase 5: locked internal test

1. Generate and save per-case predictions without viewing aggregate results.
2. Hash or otherwise freeze prediction files.
3. Run the frozen scoring script.
4. Do not modify thresholds or exclusions after viewing results.

If the method is changed after test results are viewed, assign a new version and use a new untouched test source. The revised experiment is exploratory until independently confirmed.

### Phase 6: external replication

Apply the frozen system and thresholds to the held-out external source. No retuning is permitted for the confirmatory replication.

### Phase 7: interpretation and error analysis

The student must independently interpret:

- Whether the primary hypothesis was supported
- Effect size and uncertainty
- Failures and regressions
- Dataset and model limitations
- Where the evidence stops
- What experiment should come next

## Decision gates

| Gate | Required evidence | Stop or redirect condition |
|---|---|---|
| G0: Compliance | Permissions, identifiers, approvals, environment | Any unresolved data-use or approval issue |
| G1: Baseline | Reproducible specialist evaluation | Coordinate errors, leakage, or irreproducible scoring |
| G2: Failure signal | A meaningful number of genuine localization failures | Failure too rare or specialist unusably weak |
| G3: Mechanism | Consistency adds signal beyond confidence on development data | No incremental signal or random views perform equally |
| G4: Freeze | Complete protocol and adequate power | Metric, sample, or analysis remains undecided |
| G5: Internal confirmation | Predeclared primary result with uncertainty | Result is null, reversed, or too imprecise |
| G6: Replication | Frozen evaluation on a new source | Gain disappears under source shift |

A failed gate is a scientific result. Do not add unrelated components merely to produce a positive result.

## Reproducibility contract

Every run must save:

- Run ID and timestamp
- Code commit or source-tree hash
- Environment lock and relevant hardware
- Dataset version and manifest hash
- Split-file hash
- Model checkpoint hashes
- Complete configuration
- Random seeds
- Per-case predictions
- Per-case tool calls and trace
- Runtime and resource use
- Aggregate metrics generated from saved predictions
- Failure or exception logs
- Whether the run is exploratory or confirmatory

Recommended directory contract:

```text
project/
  data_manifests/
  splits/
  configs/
  src/
  tests/
  runs/
    <run_id>/
      metadata.json
      config.yaml
      predictions.jsonl
      tool_trace.jsonl
      metrics.json
      failures.jsonl
  protocol/
    freeze_record.yaml
  notebooks/
  ai_prompt_logs/
```

## ISEF compliance checklist

Current rules must be rechecked before submission or whenever the protocol changes.

### All projects

- Adult Sponsor reviews the project and required forms.
- Student independently writes the initial Research Plan.
- Forms are completed and signed at the required time.
- Student Support Disclosure Form 2A is completed.
- AI assistance, generated code, and prompt logs are documented as required.
- The project represents the student's own portion of any larger professional study.
- Only eligible research conducted within the permitted continuous research period is presented.

### Public pre-existing data

Public, pre-existing datasets without participant interaction may qualify for a human-participant exemption. The local SRC makes the final classification.

### Professionally supplied retrospective data

- Data must be provided in de-identified or anonymous form.
- The professional provider must certify appropriate de-identification in writing.
- The affiliated fair SRC must review the documentation.
- RRI, Qualified Scientist, risk, or other forms may be required depending on the setting.

### Human testing

Do not recruit people, test a diagnostic application with other people, collect user-performance data, or conduct research surveys without an explicit rules review. IRB preapproval may be required.

### Privacy

- Do not expose private scans or metadata to an unapproved agent, cloud API, repository, or collaboration tool.
- Do not display patient-identifying information.
- Follow dataset-specific licenses and data-use agreements.

## Agent implementation backlog

Agents may implement these items after the corresponding approvals and data access are confirmed:

1. Dataset manifest generator
2. Duplicate and patient-overlap audit
3. Training-overlap registry
4. Patient/source-aware split generator
5. Baseline inference wrapper
6. Three-dimensional lesion matcher
7. Official metric implementation
8. Consistency-feature extractor
9. Budget-matched controller API
10. Ablation configuration system
11. Run ledger and artifact hashing
12. Patient-clustered bootstrap analysis
13. Stress-test generator
14. Failure-case browser using only approved/de-identified data
15. Reproducibility tests

## Immediate next deliverable

Before additional harness development, produce a data-and-baseline audit containing:

- Exact dataset releases available
- Permissions and computing restrictions
- Counts of unique patients, scans, tumors, organs, and controls
- Annotation types and metadata fields
- Candidate checkpoint training histories
- Duplicate and overlap findings
- Proposed leakage-safe partitions
- Baseline results on a development-only sample
- At least ten representative failures classified by mechanism
- Open issues that could invalidate the planned experiment

## Open decisions requiring student and mentor ownership

- Exact clinical task and intended-use wording
- Final tumor-matching rule
- Primary practical effect threshold
- External replication dataset
- Candidate specialist checkpoints
- Acceptable tool-call and compute budget
- Patient identifier strategy
- Whether any private data will be used
- Required fair and institutional approvals
- Category selection

## Primary references

- [ISEF 2027 International Rules](https://www.societyforscience.org/isef/international-rules/)
- [ISEF Human Participants Rules](https://www.societyforscience.org/isef/international-rules/human-participants/)
- [ISEF Forms](https://www.societyforscience.org/isef/forms/)
- [ISEF Grand Award Judging Criteria](https://www.societyforscience.org/isef/grand-award/criteria/)
- [ISEF Generative AI Use Table](https://sspcdn.blob.core.windows.net/files/Documents/SEP/ISEF/2026/Rules/Generative-AI-Use-Table.pdf)
- [AbdomenAtlas 2.0](https://github.com/BodyMaps/AbdomenAtlas2.0)
- [MedSG-Bench paper](https://proceedings.neurips.cc/paper_files/paper/2025/file/6c22b0280d0d7d9e0c3126b1e92df1a0-Paper-Datasets_and_Benchmarks_Track.pdf)
- [MedSG-Bench repository](https://github.com/Yuejingkun/MedSG-Bench)
- [CT-Agent](https://arxiv.org/abs/2505.16229)
- [RadAgent](https://arxiv.org/abs/2604.15231)
- [DeepTumorVQA](https://arxiv.org/abs/2605.09679)
- [ABRA](https://arxiv.org/abs/2605.11224)

## Version history

| Version | Date | Status | Description |
|---|---|---|---|
| 0.1 | 2026-09-27 | Proposed | Initial agent-readable scientific-method framework |
