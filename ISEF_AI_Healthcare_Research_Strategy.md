---
title: "What Successful ISEF Projects Teach Us: AI and ML in Healthcare"
document_type: markdown_conversion
source_file: "ISEF_AI_Healthcare_Research_Strategy.pdf"
source_created: 2026-09-08
converted_to_markdown: 2026-09-27
pages: 8
status: reference_material
official_isef_research_plan: false
---

# What Successful ISEF Projects Teach Us

## A research strategy for AI and ML in healthcare

Prepared for the student team on 8 September 2026.

> This Markdown file is a structured conversion of `ISEF_AI_Healthcare_Research_Strategy.pdf`. It preserves the PDF's major claims, evidence boundaries, examples, recommendations, and embedded source links. It is orientation material, not an official Research Plan.

The best starting point is a specific healthcare problem where the student can make and convincingly test one original contribution. The model is a means to that contribution. Across the seven cases examined here, useful patterns include a biologically motivated representation, a complete measurement workflow, and a targeted response to unreliable real-world data.

The first recommendation is to look for a reliability or measurement problem:

- When does an existing method fail?
- Why does it fail?
- Can a targeted intervention fix that failure under a realistic constraint?

This produces a stronger research question than simply choosing a disease and training several classifiers.

## What the judging criteria reward

The official science rubric allocates:

- 10 points to the research question
- 15 points to methodology
- 20 points to execution and analysis
- 20 points to creativity and potential impact
- 35 points to presentation

Presentation includes a 25-point interview assessing understanding, limitations, and independence. Engineering uses the same section weights, with emphasis on practical constraints, alternatives, prototypes, and testing across conditions.

These criteria support investing in experimental design and the student's ability to defend it, alongside implementation.

Sources:

- [Grand Award Judging Criteria](https://www.societyforscience.org/isef/grand-award/criteria/)
- [Regeneron ISEF Awards](https://www.societyforscience.org/isef/awards/)

## Selection lens

### A precise gap

What can an existing method not do adequately, for whom, and under what conditions?

### A defensible contribution

What idea, measurement, dataset improvement, or design decision belongs to the student?

### A fair comparison

What credible alternative receives the same data, tuning effort, and test conditions?

### A meaningful outcome

Does the improvement affect missed cases, measurement error, time, cost, or review workload?

### A convincing explanation

Which experiment isolates why the method works, and where does it still fail?

## How to read the examples

This is a purposive study of seven award recipients from 2019-2026: six AI/ML projects and one biomedical-materials comparison. It includes category awards and top awards, with distinctions stated explicitly. It is not a census of finalists or a statistical study of winning odds.

All seven reached ISEF; award recipients are a subset of finalists. Qualification occurs through affiliated fairs, whose selection procedures vary. Neither a category First Award nor a special recognition means first overall.

Evidence labels:

- Project results are reported by the students in official abstracts unless a later paper is identified.
- Strengths and lessons are analytical interpretations aligned with the rubric.
- Actual judge scorecards, complete notebooks, and most underlying data were unavailable.

Research-scope assumption: public datasets and modest computing. The student's deadline, specialty, and mentor access were unspecified when the original report was created.

# Case studies

## Krithik Ramesh: surgical navigation, 2019

**Result:** Overall Gordon E. Moore Award; Biomedical Engineering Best of Category and First Award.

**What he built:** Computer vision and machine learning mapped spinal anatomy and suggested a surgical approach through an augmented-reality headset. The abstract describes testing on scans from more than 2,000 patients and postoperative validation using data from 34 observed surgeries. It reports an 88-second mapping time and 1.33 mm accuracy relative to reference values in the headset evaluation.

**Why it is a useful model:** The work connects an algorithm to a particular clinical task. The evidence addresses geometry and time, which are more interpretable for navigation than a generic classifier score. It also separates algorithm evaluation from an attempt to evaluate the surrounding workflow.

**What remains unproven:** Observing 34 surgeries does not mean surgeons performed 34 operations using the system. The abstract does not fully define its accuracy measures or patient split, and it does not establish improved patient outcomes.

**Apply it:** Choose a narrowly defined step, such as locating a landmark, selecting a usable scan, or identifying a case needing review. Measure the error or time at that step, and explain what error would make the output unusable.

Sources:

- [2019 ISEF top winners](https://www.societyforscience.org/blog/the-2019-intel-isef-top-award-winners/)
- [Official project abstract ENBM008](https://abstracts.societyforscience.org/Home/FullAbstract?ProjectId=17147)

## Catherine Kim: drug-interaction mechanisms, 2021

**Result:** Regeneron Young Scientist Award and Computational Biology and Bioinformatics First Award.

**What she investigated:** A hierarchy of random forests and a support-vector machine connected drug chemical fingerprints to target, enzyme, and transporter profiles, then to adverse reactions. The abstract reports 91% accuracy and case analyses involving three widely prescribed drugs. Altering the intermediate profiles helped identify interactions for pathway analysis and comparison with the literature.

**Why it is a useful model:** The biological representation gives the project an intelligible scientific argument. It offers something to investigate beyond the final prediction. It also shows that sophisticated work can use established machine-learning methods.

**What remains unproven:** The abstract omits sample counts, split design, and uncertainty estimates. A mechanism consistent with published literature is a hypothesis supported by context, not causal proof or prospective validation.

**Apply it:** If choosing biomarkers or clinical prediction, identify a medically meaningful intermediate feature and test whether it adds value. Compare the full method with that feature removed. Ask whether the explanation survives a new patient group, drug family, or dataset.

Sources:

- [2021 ISEF top winners](https://www.societyforscience.org/press-release/2021-regeneron-isef-top-winners/)
- [Official project abstract CBIO080](https://abstracts.societyforscience.org/Home/FullAbstract?ProjectId=21359)

## Rishab Jain: ICOR codon optimization, 2022

**Result:** Regeneron Young Scientist Award and Biomedical Engineering First Award.

**What he investigated:** ICOR used a recurrent neural network to choose synonymous codons using surrounding sequence context. The ISEF abstract describes an *E. coli* gene dataset, evaluation on 1,481 genes and 40 benchmark sequences, and comparison with five other techniques across several sequence-quality measures.

**Why it is a useful model:** The architecture has a reason to exist: surrounding sequence may matter when a frequency-based choice misses important context. Multiple benchmarks make the contribution more specific than a single favorable score.

**Evidence boundary:** The abstract's 236% expression-improvement claim needs qualification. The later peer-reviewed article identifies this as an estimate extrapolated from another study's relationship between a computational index and expression. It explicitly says experimental results for the method are not included. The supported conclusion concerns computational measures; it is not a measured improvement in vaccine effectiveness.

**Apply it:** Write down what the outcome directly measures. Distinguish a model score, a biological measurement, and a patient benefit. Explain each additional experiment required to move from one to the next.

Sources:

- [2022 ISEF full awards](https://www.societyforscience.org/press-release/regeneron-isef-full-awards-2022/)
- [Official project abstract ENBM074](https://abstracts.societyforscience.org/Home/FullAbstract?ProjectId=23103)
- [ICOR peer-reviewed paper](https://link.springer.com/article/10.1186/s12859-023-05246-8)

## Grace Sun: bioelectronic transistor materials, 2024

**Result:** Overall George D. Yancopoulos Innovator Award and Materials Science First Award. This is the non-ML comparison case.

**What she investigated:** A chemical-doping strategy addressed performance limitations in n-type organic electrochemical transistors, devices with potential bioelectronic applications. She varied the dopant, its concentration, and the solvent, and compared treated and untreated devices through electrical characterization. The abstract reports 97% higher amplification and 77% improvements in switching speed and charge storage.

**Why it is a useful model:** The study connects a particular intervention to measurable properties through controlled comparisons. The broader medical application gives the work motivation; the actual evidence stays at the device level.

**What remains unproven:** Better transistor measurements do not establish that an implant works safely in patients. The short abstract also leaves full replication and statistical details unavailable.

**Apply it:** Treat the ML contribution like an experimental variable. Compare the same system with and without the proposed change. Then vary the condition the contribution is intended to address, such as noise, missing inputs, or a limited number of labels.

Sources:

- [2024 ISEF full awards](https://www.societyforscience.org/press-release/regeneron-isef-2024-full-awards/)
- [Official project abstract MATS014](https://abstracts.societyforscience.org/Home/FullAbstract?ProjectId=25057)

## Ethan Yan: ALLocate leukemia microscopy, 2024

**Result:** Translational Medical Science Third Award.

**What he built:** An automated microscope scanner combined 3D-printed hardware with image-region quality selection, cell segmentation, and leukemia detection. The abstract reports 96% region-classifier accuracy, 85% U-Net accuracy, and 91% detection mean average precision, plus processing under a minute compared with a reported 30-minute doctor review.

**Why it is a useful model:** The contribution extends from acquiring an image to deciding which parts are usable and analyzing them. These are distinct failure points in a practical system. Familiar model families can form a substantial engineering contribution if their integration and testing solve a real problem.

**What remains unproven:** The abstract does not give patient or slide counts, patient-level separation, or an external test. Its small difference from a doctor's results does not establish clinical equivalence. The three ML metrics measure different tasks and cannot be compared as if they were interchangeable accuracy scores.

**Apply it:** If the bottleneck is image quality, research quality selection directly. Evaluate what happens to downstream performance when the quality stage is removed. Any cost or speed claim should include the full workflow and be measured on specified equipment.

Sources:

- [2024 ISEF full awards](https://www.societyforscience.org/press-release/regeneron-isef-2024-full-awards/)
- [Official project abstract TMED064](https://abstracts.societyforscience.org/Home/FullAbstract?AllAbstracts=True&Category=Any+Category&FairCountry=Any+Country&FairState=Any+State&ISEFYears=0%2C2021%2C2020%2C&ProjectId=25092)

## Vrishank Chandrasekhar: OncoNote prognosis, 2025

**Result:** Translational Medical Science First Award and Dudley R. Herschbach SIYSS Award.

**What he investigated:** FastText representations of clinical narratives fed a neural survival model. The abstract describes approximately 2.3 million narratives from 56,339 patients across 686 institutions and reports concordance scores of 0.72 for survival and 0.77 for recurrence across 32 cancer types. Concordance assesses risk ordering; these numbers are not percentages of patients correctly diagnosed.

**Why it is a useful model:** It asks whether existing clinical documentation contains useful prognostic information. That frames the project around a decision and a source of information without requiring a new assay.

**What remains unproven:** Many source institutions do not establish validation on completely held-out institutions. The abstract does not detail splits, calibration, censoring, or safeguards against using notes written after the prediction time. Better treatment outcomes were not established by the evidence reviewed.

**Apply it:** For any prediction project, define the exact moment the prediction is made. Every input must be available then. Add a comparison using ordinary structured information to determine whether the new data source adds useful signal.

Sources:

- [2025 ISEF full awards](https://www.societyforscience.org/press-release/regeneron-isef-2025-full-awards/)
- [Official project abstract TMED042](https://abstracts.societyforscience.org/Home/FullAbstract?ProjectId=26942)

## Chenpan Li: C2P-Net middle-ear reconstruction, 2026

**Result:** Software Design Third Award.

**What he investigated:** Reconstruction of middle-ear anatomy from noisy, incomplete optical coherence tomography scans. The method combines global alignment, nonlinear deformation, and transformer-derived point correspondences. The abstract explicitly identifies poor real-world generalization, including in an earlier version, as the problem. A model trained in simulation was evaluated on the patient-derived DIOME dataset, reporting a mean deviation of 0.8 mm.

**Why it is a useful model:** This has a clear research arc: identify a failure, develop an intervention suited to it, and test under the condition where the failure matters. It is an especially useful pattern for a computational student project because the research can concentrate on a narrow weakness.

**What remains unproven:** The abstract does not give patient count, the full error distribution, or a numerical baseline comparison. It also does not establish whether 0.8 mm meets a particular clinical requirement. Reconstruction error is not diagnostic accuracy.

**Apply it:** Define difficult cases before the final experiment. Test both the average result and the tail: the most severe noise, the smallest structures, or the patient group with the poorest performance. Do not let a good mean conceal important failures.

Sources:

- [2026 ISEF full awards](https://www.societyforscience.org/press-release/regeneron-isef-2026-full-awards/)
- [Official project abstract SFTD002](https://abstracts.societyforscience.org/Home/FullAbstract?ProjectId=27591)

# Cross-case synthesis

| Pattern | Cases illustrating it | What the student team should produce |
|---|---|---|
| Practical bottleneck | Ramesh, ALLocate | A precise user, task, and acceptable error or workload |
| Domain-informed reasoning | Kim, ICOR | A justified feature or representation and a test of its contribution |
| Controlled intervention | Sun, C2P-Net | A comparison that isolates the proposed change |
| Efficient use of information | OncoNote, ALLocate | Evidence that an accessible input improves a defined decision |
| Claim matched to evidence | All seven, including their gaps | A clear distinction between measured results and potential benefit |

This table is a synthesis of the case studies, not a count of how often these features occur among all ISEF projects. The cases also show different contributions: engineering integration, scientific explanation, sequence modeling, and reconstruction. There is no need to force an idea into a disease-detection application.

## What cannot be inferred from winners alone

These records cannot establish that one architecture, disease, or project category causes success. Mentor access, resources, presentation, and the competition field may matter, but their effects cannot be isolated here.

Missing methodological detail in a short abstract does not prove the student omitted that work. It identifies what remains unverified from public evidence.

# Recommended experiment package

The following is a recommended standard, not a claim that every winner completed every test. Match its scale to the question and available data.

## 1. Fix the question and outcome before tuning

Specify:

- Population
- Available input
- Prediction or measurement task
- Intended use
- Primary outcome

Choose the main metric for the consequence of interest. Examples:

- Sensitivity at a fixed false-positive rate for screening
- Landmark error in millimeters for reconstruction
- False alarms per patient-day for monitoring

## 2. Make the split reflect deployment

- Keep every image, visit, or signal segment from one patient in the same partition.
- Fit preprocessing and select thresholds using development data only.
- For prognosis, exclude information recorded after the prediction time.
- When possible, reserve an entire institution, device, or later time period as the external test.
- Treat an internal random split as a narrower claim.

This is a substantive concern. Zech and colleagues found that pneumonia models could exploit hospital-related information and lose performance across sites. Oakden-Rayner and colleagues showed that strong overall results can conceal poor performance on clinically relevant subsets.

Sources:

- [Cross-site generalization study](https://arxiv.org/abs/1807.00431)
- [Hidden-stratification study](https://arxiv.org/abs/1909.12475)

## 3. Compare the right alternatives

Use:

- A simple credible baseline
- A strong established method
- The proposed method
- An ablation with the proposed component removed

Give all methods comparable data and tuning budgets. If an ordinary threshold or standard augmentation works equally well, acknowledge that result and revisit the novelty claim.

## 4. Stress-test the claim

Test the conditions the contribution is intended to address:

- Natural low-quality inputs
- A different source
- Missing measurements
- A limited label budget

Synthetic corruption is useful for a controlled experiment but does not by itself establish real-world robustness. Check subgroups only where labels and sample counts support a meaningful comparison.

## 5. Report uncertainty and failure costs

- Show sample counts, confidence intervals, and effect sizes.
- Account for repeated samples from the same patient when estimating uncertainty.
- Include variability across training runs where it matters.
- For systems that defer uncertain cases, report the fraction deferred and errors among accepted cases at matched review workloads.
- Do not define success by deferring nearly every case.

## 6. Make the evidence inspectable

Keep:

- Data versions
- Split membership
- Experiment settings
- Unsuccessful approaches
- Illustrative failures and successes, subject to permissions

Build the presentation around the research question, controlled comparison, main result, and strongest remaining limitation. Each teammate should be able to explain these independently.

### Readiness test

Can the student:

1. Explain what would falsify the hypothesis?
2. Show the experiment that isolates the contribution?
3. State exactly where the evidence stops?

If any answer is unclear, that is the next piece of work.

# Three promising directions

These are starting points for scoping, not verified novel inventions. Selection should depend on data quality, mentor access, and executable evidence.

## A. Reliability under difficult inputs

**Recommended first option.**

**Question shape:** Can a targeted quality or uncertainty method reduce important errors when measurements are noisy, incomplete, or from a different source?

**Potential contribution:** A new quality measure, training objective, or referral rule tied to an identified failure.

**Decisive test:** Compare against ordinary confidence thresholds and standard robustness methods at the same review workload on a held-out source.

**Main risk:** A small accuracy gain disappears when the baseline is tuned fairly.

## B. Lower-cost measurement with explicit tradeoffs

**Question shape:** How much measurement quality can be preserved with fewer sensors, lower resolution, less computation, or fewer annotations?

**Potential contribution:** A task-specific selection or reconstruction method.

**Decisive test:** Plot performance against resources saved, test on actual target hardware if making hardware claims, and include difficult cases.

**Main risk:** A simulated low-cost setting does not resemble the intended device or clinic.

## C. Clinically meaningful representation or biomarker

**Question shape:** Does a biologically motivated feature improve prediction beyond the information already available?

**Potential contribution:** A reproducible feature, structured representation, or falsifiable mechanistic hypothesis.

**Decisive test:** Remove the feature, compare against standard clinical inputs, and validate on an independent cohort.

**Main risk:** Confounding or information leakage creates apparent biological insight. This option benefits most from a strong domain mentor.

# Concrete example: ECG reliability

An exploratory question could ask whether signal-quality information improves identification of unreliable atrial-fibrillation predictions at a fixed referral workload across ECG sources.

Before beginning, verify that labels, patient identifiers, and source compatibility support the experiment.

## Feasible starting data

PTB-XL version 1.0.3 contains 21,799 ten-second ECG recordings from 18,869 patients, with quality metadata and recommended patient-separated folds. It is open under CC BY 4.0 and includes a 100 Hz version suitable for an initial small-model experiment. Its historical recordings and population constrain generalization.

The public PhysioNet Challenge 2020 release contains several sources that could support a separate-source test. It also includes PTB-XL, so treating the entire challenge dataset as independent would create overlap. Select a distinct source and audit duplicates, labels, and permissions. Its original hidden competition test set is not automatically available.

Uncertainty-aware ECG classification and noise robustness already have published methods. Combining those concepts is not automatically original. Read the nearest work and define the precise condition or method it does not resolve.

Sources:

- [PTB-XL 1.0.3](https://physionet.org/content/ptb-xl/1.0.3/)
- [PhysioNet Challenge 2020 1.0.2](https://physionet.org/content/challenge-2020/1.0.2/)
- [Relevant uncertainty-aware ECG method](https://arxiv.org/abs/2506.06342)

# Turning the findings into a project

## The first two weeks

1. **Choose two candidate questions.** For each, identify the medical task, closest prior method, suspected failure, and proposed contribution. Keep each question narrow enough to disprove.
2. **Confirm the data.** Verify access, labels, patient identifiers, sample counts, permitted use, and an independent test option. Download and inspect only after relevant access and fair requirements are settled.
3. **Read the nearest studies.** Record each study's inputs, population, comparison, split, metric, and limitation. Determine whether the proposed contribution already exists.
4. **Consult a domain expert where possible.** Ask whether the endpoint matters and whether the reference labels justify the claimed task. Expert advice is different from recruiting people to test the system.
5. **Reproduce one baseline.** Confirm that the data can be loaded, split correctly, and evaluated. Use the result to choose the more defensible question before investing in a complicated model.

## Adjustable ten-week sequence

- Weeks 1-2: question, prior art, data, and approvals
- Weeks 3-4: reliable baseline and split audit
- Weeks 5-6: one targeted contribution and development experiments
- Weeks 7-8: frozen evaluation, ablations, stress tests, and uncertainty
- Weeks 9-10: error analysis, reproducibility, and presentation

This is a proposed schedule. Review processes and data access can require more time.

If external evaluation is impossible, explicitly narrow the claim to the tested population and conditions. If the contribution adds no value against a credible baseline, investigate why before adding more components. A well-supported negative result can still be scientifically informative, although this review does not establish its chance of receiving an award.

# Fair and data requirements

## Resolve requirements early

The Society publishes rules for the 2027 competition year. Pre-existing public-data studies without participant interaction can fall within human-participant exemptions. Retrospective de-identified data supplied by a professional has additional certification and fair-review conditions. Human-participant work that requires IRB review needs approval before experimentation, including applicable testing of student-built applications by other people.

Confirm classification with the adult sponsor and affiliated fair.

Sources:

- [Current ISEF rules](https://www.societyforscience.org/isef/international-rules/)
- [Human-participant requirements](https://www.societyforscience.org/isef/international-rules/human-participants/)

## Data-access constraints

Publicly described data is not always unrestricted data. PhysioNet requires individual credentialing, approved training, and a data-use agreement for credentialed resources, including MIMIC. This can change the feasible project scope.

Source:

- [PhysioNet access FAQ](https://physionet.org/about/faqs/)

## Generative-AI boundary

The linked Society guidance permits idea development with prompt logging but requires students to write their initial Research Plan, abstract, paper, and poster themselves. It also specifies disclosure and prompt logs for AI-generated code.

Students should read original sources and follow the affiliated fair's policy when creating their own work.

Source:

- [Society for Science generative-AI use guidance](https://sspcdn.blob.core.windows.net/files/Documents/SEP/ISEF/2026/Rules/Generative-AI-Use-Table.pdf)

# Decision to make next

Choose the project for which the team can obtain the strongest independent evidence within available resources.

The provisional preference is a narrow reliability study with:

- Public data
- A credible baseline
- An isolated intervention
- Patient-aware evaluation
- An independent or shifted test
- Explicit uncertainty and failure analysis

A medical specialty, mentor, unusual dataset, or hard deadline could change that recommendation.

# Research limitations of this strategy document

- Purposive selection of seven ISEF cases
- Abstract-level evidence for most cases
- No student interviews
- No reproduction of reported results
- No exhaustive novelty review of the proposed directions
- Winner examples cannot estimate an individual project's probability of advancement

