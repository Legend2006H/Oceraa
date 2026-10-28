# Digest: Technical Feasibility & Legal Compliance (Round 1)

## Findings
- **Technical Benchmarks (Math & Diagrams)**:
  - Vision-LLMs (GPT-4o, Gemini 1.5 Pro) degrade when handwritten mathematical proofs interleave equations, unconstrained cursive slants, and hand-drawn geometric or electrical diagrams.
  - The critical error dichotomy identified in academic benchmarks (GradeLab, CalcTutor, arXiv) is *perception errors* (misinterpreting exponents, stray marks, diagram lines) vs *reasoning errors* (improper rubric deduction).
  - Multi-page document layout analysis (detecting "Question 2(a) continued on page 6") remains an unsolved purely zero-shot problem without templated bounding boxes or human-assisted segmentation.
- **DPDP Act 2023 & Indian Privacy Rules**:
  - Educational institutions act as "Data Fiduciaries" and third-party AI platforms act as "Data Processors".
  - Section 2(f) defines anyone under 18 as a child, requiring verifiable parental consent before profiling or automated processing.
  - Feeding raw student examination data into public commercial LLMs for model training violates data minimization and purpose limitation clauses.
  - Institutions risk strict regulatory penalties for data breaches; vendor contracts must enforce zero-retention and data localization.

## Sources
- King Stubb & Kasiva Legal Analysis on DPDP Act in Education: https://ksandk.com (Accessed Oct 2026)
- DPDP Act 2023 India Statutory Text: https://dpdpactindia.in (Accessed Oct 2026)
- Academic Benchmarks on LLM Grading of Handwritten Mathematics: arXiv:2605.19043 / GradeLab (Accessed Oct 2026)
