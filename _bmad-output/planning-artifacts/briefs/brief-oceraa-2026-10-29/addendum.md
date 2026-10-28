# Addendum: Product Brief (Oceraa)

This document captures architectural considerations, rejected alternative pathways, and experiment logs supporting the core Product Brief.

---

## 1. Rejected Alternatives & Rationale

* **Rejected: Centralized University Board / End-Term Evaluation:**
  * *Rationale:* High-volume semester-end evaluation is entrenched in government tenders, physical secrecy cells, and barcoded unstitched booklet handling. Giant vendors (TCS iON, Coempt, MeritTrac) have multi-year contracts. Furthermore, evaluators earn ₹15–₹35/paper, making automation a perceived threat to income.
* **Rejected: General Consumer K-12 Copy-Checking:**
  * *Rationale:* Startups such as Evalezy and GradeSense have already initiated a price race at ₹1/page. Competing for individual school teachers requires massive consumer marketing and offers low stickiness. Higher-ed engineering with NBA compliance offers institutional enterprise pricing and defensibility.
* **Rejected: Fully Autonomous AI Grading:**
  * *Rationale:* Legally indefensible under Indian university statutes. Any student challenging an exam outcome under RTI or court appeal requires a certified human examiner on record.

---

## 2. Technical Architecture & Cost Model Considerations

* **Multi-Page Segmentation Strategy:**
  * For the MVP, students will use either a standardized 4-page booklet with printed question markers (Option B-lite) or the teacher will verify/tag page ranges in the on-screen viewer before running AI grading.
* **Cost Engineering:**
  * Direct high-resolution multimodal inference on an entire 6-page test booklet costs ~$0.04 to $0.08 (₹3 to ₹6) per student paper on frontier models.
  * To achieve sustainable economics, the production pipeline should use:
    1. A specialized open-weights OCR/HTR engine (e.g., fine-tuned TrOCR or PaddleOCR) for baseline text transcription.
    2. A targeted Vision-LLM call only for technical diagram segments or complex handwritten mathematical formulas.

---

## 3. Data Privacy & Compliance Safeguards (DPDP Act 2023)

* **Data Isolation:** All student data must reside within an Indian cloud region (e.g., AWS Mumbai / GCP Delhi / Azure Central India).
* **Zero-Retention API Contracts:** APIs used for inference must explicitly guarantee that customer data is not retained for model training.
* **PII Masking:** Student roll numbers, names, and college identification numbers should be masked on the scanned cover page prior to inference.
