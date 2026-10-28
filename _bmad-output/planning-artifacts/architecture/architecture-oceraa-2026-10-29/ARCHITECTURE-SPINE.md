---
name: Oceraa Architecture Spine
type: architecture-spine
purpose: build-substrate
altitude: system
paradigm: modular-monolith
scope: Oceraa AI-Assisted Examination Evaluation Platform (MVP)
status: final
created: 2026-10-29
updated: 2026-10-29
binds:
  - FR-1..18
  - NFR-P1..A2
sources:
  - _bmad-output/planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - _bmad-output/planning-artifacts/ux-designs/ux-oceraa-2026-10-29/EXPERIENCE.md
  - _bmad-output/planning-artifacts/ux-designs/ux-oceraa-2026-10-29/DESIGN.md
---

# Architecture Spine — Oceraa

## 1. Design Paradigm: Modular Monolith

Oceraa is structured as a **Modular Monolith** with a single FastAPI backend application decoupled into strictly isolated internal modules, paired with a React (Vite) single-page application. 

```
┌────────────────────────────────────────────────────────────────────────┐
│                        OCERAA SYSTEM TOPOLOGY                          │
├────────────────────────────────────────────────────────────────────────┤
│  Frontend Client: React + Vite (TypeScript/Tailwind CSS)               │
│  • Teacher Workbench (Split-Screen)  • Student Portal (Mobile-First)   │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTPS (REST API + SSE Stream)
┌───────────────────────────────────▼────────────────────────────────────┐
│  Backend Application: Python 3.12 + FastAPI (Modular Monolith)         │
│  ├── Core & Auth (JWT, RBAC, Tenant Isolation)                         │
│  ├── Assessment & Rubric Service (CRUD, CO-PO Tagging)                 │
│  ├── Document Intake Service (PyMuPDF, DPI Pre-check, Splitter)        │
│  ├── Ingestion & Batch Queue (Redis + Celery / ARQ)                    │
│  ├── AI Evaluation Engine (OCR Pre-Processor + Model Gateway)          │
│  ├── Deterministic Arithmetic & Audit Engine                           │
│  └── Outcome-Based Analytics Service (NBA/NAAC Export)                 │
└───────────────┬───────────────────────────────┬────────────────────────┘
                │ SQL (SQLAlchemy + Alembic)    │ S3 SDK (boto3)
┌───────────────▼──────────────┐ ┌──────────────▼────────────────────────┐
│ PostgreSQL 16 Database       │ │ Private Object Storage (S3 / MinIO)   │
│ • Relational Tables          │ │ • Scanned Answer Booklet PDFs         │
│ • JSONB Rubrics & Revisions  │ │ • High-Res Page Crops (AES-256)       │
└──────────────────────────────┘ └───────────────────────────────────────┘
```

### Architectural Layering Rules
* **UI Layer (`/frontend`):** Communicates with the backend exclusively via typed OpenAPI contracts. Never invokes storage or AI APIs directly.
* **API Route Handlers (`/api`):** Thin controllers handling request validation, auth checks, and delegating to domain services.
* **Domain Services (`/services`):** Pure Python business logic. No direct HTTP request parsing.
* **Data Access Layer (`/models` & `/repositories`):** SQLAlchemy ORM models with strict multi-tenant filtering.
* **Worker Tasks (`/workers`):** Asynchronous background workers consuming from Redis.

---

## 2. Invariants & Architectural Decisions (ADs)

### AD-1 [ADOPTED]: Modular Monolith Over Microservices
* **Binds:** System architecture, deployment.
* **Prevents:** Distributed transaction overhead, network latency, microservice orchestration bloat, and operational complexity for a single-college MVP.
* **Rule:** The entire backend runs in a single deployable container/process with clearly isolated module namespaces (`auth`, `assessments`, `intake`, `evaluation`, `analytics`). Inter-module communication is performed via Python in-memory service calls, never internal HTTP calls.

### AD-2 [ADOPTED]: Question-Chunked Evaluation Pipeline
* **Binds:** `FR-8`, `FR-9`, AI Evaluation Engine.
* **Prevents:** Prompt context exhaustion, hallucinations, lost spatial references, and exorbitant token costs from sending 30-page booklets in a single prompt.
* **Rule:** Entire booklets are **never** submitted to an AI model as a single prompt. The intake engine segments submissions by question. The AI engine receives only the single question's rubric criteria and the specific cropped page image/text slices belonging to that question. Every returned judgment must link to coordinate bounding boxes.

### AD-3 [ADOPTED]: Strict Four-Stage Data Isolation
* **Binds:** Database schema, `FR-10`, `FR-15`.
* **Prevents:** Leaking unapproved AI hallucinations to students, data corruption, and inability to audit changes.
* **Rule:** The data model strictly separates four distinct states into isolated database entities:
  1. `ExtractedText`: Raw OCR transcription and coordinate metadata.
  2. `ProvisionalJudgment`: AI-generated suggested marks, confidence scores, and reasoning (hidden from students).
  3. `ApprovedMark`: Teacher-reviewed and authorized scores.
  4. `PublishedResult`: Final immutable student-visible grade snapshot.

### AD-4 [ADOPTED]: Deterministic Fixed-Point Arithmetic Engine
* **Binds:** Score calculations, `FR-4`, `FR-12`.
* **Prevents:** Floating-point rounding discrepancies, calculation errors, and relying on LLM arithmetic.
* **Rule:** LLMs are **strictly prohibited** from computing total marks or sub-criteria additions. All score summations, mark caps (`score <= max_marks`), penalty deductions, and cover page totals must be computed by deterministic Python code using `decimal.Decimal` and enforced by PostgreSQL `CHECK` constraints.

### AD-5 [ADOPTED]: Asynchronous Ingestion with Server-Sent Events (SSE)
* **Binds:** `FR-5`, `NFR-P2`, Scan Intake.
* **Prevents:** HTTP gateway timeouts during large batch PDF uploads (e.g., 240-page scans).
* **Rule:** Uploading a batch PDF immediately returns a `202 Accepted` with a `job_id`. Background workers handle page splitting, image rendering, and AI calls. The frontend listens to real-time progress via Server-Sent Events (`/api/jobs/:job_id/stream`), eliminating aggressive client polling.

### AD-6 [ADOPTED]: Pluggable AI Model Provider Gateway
* **Binds:** AI Evaluation Engine.
* **Prevents:** Vendor lock-in to OpenAI, Google, or Anthropic.
* **Rule:** The evaluation service consumes an abstract `LLMProvider` interface (via LiteLLM or native adapters). Swapping between Google Gemini 1.5 Pro, OpenAI GPT-4o, Claude 3.5 Sonnet, or self-hosted Qwen2-VL requires changing only an environment variable (`MODEL_PROVIDER`) with zero downstream service changes.

### AD-7 [ADOPTED]: S3-Compatible Storage with Pre-Signed Ephemeral URLs
* **Binds:** Storage security, `NFR-S3`.
* **Prevents:** Public data exposure, unauthorized PDF downloads, and unauthorized access across courses.
* **Rule:** Scanned booklets are stored in private S3/MinIO buckets with AES-256 server-side encryption. The frontend never accesses storage directly; it retrieves time-limited pre-signed URLs (maximum TTL: 15 minutes) generated only after verified JWT authorization.

### AD-8 [ADOPTED]: Indian Data Residency & Zero-Retention Compliance
* **Binds:** DPDP Act 2023 compliance, `NFR-S1`, `NFR-S2`.
* **Prevents:** Legal non-compliance, regulatory penalties, and student data being harvested for foundation model training.
* **Rule:** All database instances and storage buckets must reside in India regions (AWS `ap-south-1` Mumbai / GCP `asia-south1`). All LLM API calls must use enterprise agreements with Zero-Data-Retention (ZDR) clauses.

---

## 3. Database Schema & Entity-Relationship Architecture

```mermaid
erDiagram
    INSTITUTION ||--o{ USER : employs
    INSTITUTION ||--o{ COURSE : owns
    COURSE ||--o{ ASSESSMENT : contains
    COURSE ||--o{ ENROLLMENT : registers
    USER ||--o{ ENROLLMENT : represents_student
    USER ||--o{ ASSESSMENT : created_by_teacher
    
    ASSESSMENT ||--o{ QUESTION : defines
    QUESTION ||--o{ RUBRIC_CRITERIA : contains
    
    ASSESSMENT ||--o{ BOOKLET : receives
    USER ||--o{ BOOKLET : belongs_to_student
    BOOKLET ||--o{ BOOKLET_PAGE : contains
    
    BOOKLET ||--o{ EXTRACTED_SEGMENT : parsed_into
    QUESTION ||--o{ EXTRACTED_SEGMENT : maps_to
    
    EXTRACTED_SEGMENT ||--o{ PROVISIONAL_JUDGMENT : evaluated_by_ai
    RUBRIC_CRITERIA ||--o{ PROVISIONAL_JUDGMENT : scores_criterion
    
    BOOKLET ||--o{ APPROVED_MARK : finalized_by_teacher
    QUESTION ||--o{ APPROVED_MARK : records_question_score
    
    APPROVED_MARK ||--o{ MARK_REVISION_AUDIT : logs_changes
    APPROVED_MARK ||--o{ REEVALUATION_INQUIRY : contested_by_student
```

### Core Relational Schema Contracts

```sql
-- 1. Institutional Multi-Tenancy
CREATE TABLE institutions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    code VARCHAR(50) UNIQUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 2. Role-Based Users
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    institution_id UUID NOT NULL REFERENCES institutions(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('INSTITUTION_ADMIN', 'TEACHER', 'STUDENT')),
    roll_number VARCHAR(50), -- Nullable for teachers/admins
    hashed_password VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_institution_email UNIQUE (institution_id, email),
    CONSTRAINT uq_institution_roll UNIQUE (institution_id, roll_number)
);

-- 3. Assessments & Question Rubrics
CREATE TABLE assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    course_id UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    teacher_id UUID NOT NULL REFERENCES users(id),
    title VARCHAR(255) NOT NULL,
    total_marks DECIMAL(5,2) NOT NULL CHECK (total_marks > 0),
    status VARCHAR(50) NOT NULL DEFAULT 'DRAFT' 
        CHECK (status IN ('DRAFT', 'INGESTING', 'GRADING', 'REVIEW_READY', 'PUBLISHED')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE questions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    question_number INT NOT NULL,
    max_marks DECIMAL(5,2) NOT NULL CHECK (max_marks > 0),
    co_tag VARCHAR(20) NOT NULL, -- e.g., 'CO1', 'CO2'
    blooms_level VARCHAR(20) NOT NULL CHECK (blooms_level IN ('L1','L2','L3','L4','L5','L6')),
    text_prompt TEXT,
    CONSTRAINT uq_assessment_qnum UNIQUE (assessment_id, question_number)
);

CREATE TABLE rubric_criteria (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id UUID NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    criterion_order INT NOT NULL,
    description TEXT NOT NULL,
    marks DECIMAL(5,2) NOT NULL CHECK (marks > 0),
    accepted_alternatives TEXT
);

-- 4. Scanned Booklets & Segmentation
CREATE TABLE booklets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    student_id UUID REFERENCES users(id),
    roll_number_detected VARCHAR(50),
    original_pdf_s3_key VARCHAR(512) NOT NULL,
    page_count INT NOT NULL,
    triage_status VARCHAR(50) NOT NULL DEFAULT 'PENDING' 
        CHECK (triage_status IN ('PENDING', 'FLAGGED_UNREADABLE', 'READY', 'EVALUATED')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE extracted_segments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booklet_id UUID NOT NULL REFERENCES booklets(id) ON DELETE CASCADE,
    question_id UUID NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    page_number INT NOT NULL,
    bounding_box JSONB, -- { "x": 0.1, "y": 0.2, "width": 0.8, "height": 0.4 }
    extracted_text TEXT,
    diagram_detected BOOLEAN DEFAULT FALSE,
    ocr_confidence DECIMAL(5,2)
);

-- 5. AI Provisional Judgments (Strictly Internal)
CREATE TABLE provisional_judgments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    segment_id UUID NOT NULL REFERENCES extracted_segments(id) ON DELETE CASCADE,
    criterion_id UUID NOT NULL REFERENCES rubric_criteria(id) ON DELETE CASCADE,
    suggested_marks DECIMAL(5,2) NOT NULL,
    confidence_score DECIMAL(5,2) NOT NULL,
    evidence_text TEXT NOT NULL,
    reasoning TEXT NOT NULL,
    requires_manual_review BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 6. Teacher Approved Marks (Source of Truth)
CREATE TABLE approved_marks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booklet_id UUID NOT NULL REFERENCES booklets(id) ON DELETE CASCADE,
    question_id UUID NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    evaluator_id UUID NOT NULL REFERENCES users(id),
    final_score DECIMAL(5,2) NOT NULL CHECK (final_score >= 0),
    teacher_feedback TEXT,
    approved_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_booklet_question UNIQUE (booklet_id, question_id)
);

CREATE TABLE mark_revision_audits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    approved_mark_id UUID NOT NULL REFERENCES approved_marks(id) ON DELETE CASCADE,
    modifier_id UUID NOT NULL REFERENCES users(id),
    previous_score DECIMAL(5,2),
    new_score DECIMAL(5,2) NOT NULL,
    change_reason VARCHAR(255) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 7. Student Inquiries
CREATE TABLE reevaluation_inquiries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    approved_mark_id UUID NOT NULL REFERENCES approved_marks(id) ON DELETE CASCADE,
    student_id UUID NOT NULL REFERENCES users(id),
    student_note VARCHAR(300) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'RESOLVED', 'DISMISSED')),
    teacher_response TEXT,
    resolved_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

---

## 4. End-to-End Processing & AI Evaluation Pipeline

```mermaid
flowchart TD
    A["Batch Scanned PDF Upload (T-4)"] --> B["Pre-Flight Quality Check (PyMuPDF)"]
    B -->|Check DPI >= 150 & Page Count| C{"Quality Pass?"}
    C -->|No: Low DPI or Split Mismatch| D["Ingestion Triage Queue (T-5)"]
    D -->|Teacher Fixes Split/Rotates| E["OCR & Layout Engine"]
    C -->|Yes| E
    
    E --> F["Question Isolation & Segmentation"]
    F -->|Detect Diagrams / Schematics| G{"Contains Diagram or Low OCR?"}
    G -->|Yes: Diagram Detected| H["Flag: [Spatial Verification Required]\nProvisional Score = Unassigned"]
    G -->|No: Text/Formulas Clean| I["Chunked Rubric Prompt to Model Gateway"]
    
    I --> J["Model Gateway (LiteLLM: Gemini / GPT-4o)"]
    J --> K["Structured JSON Extraction"]
    K --> L["Deterministic Score Clamping & Arithmetic Validator"]
    
    H --> M["Provisional Database State"]
    L --> M
    M --> N["Teacher Split-Screen Review Workbench (T-6)"]
    N -->|Teacher Approves / Overrides| O["Approved Marks & NBA Export"]
```

### Step-by-Step Pipeline Specifications

1. **Intake & Pre-Flight Validation:**
   * Incoming PDF uploaded via chunked HTTP stream directly to S3.
   * Background worker reads PDF metadata using `PyMuPDF` (`fitz`): checks resolution, page orientation, and total page count parity.
   * Pages rotated automatically if EXIF or layout analysis indicates 90°/180°/270° orientation.
2. **Segmentation (Solving Multi-Page Layout):**
   * High-contrast page splitting isolates individual student booklets (4 pages each).
   * Question headers (e.g., *"Q.1"*, *"Ans 2(a)"*) identified via bounding-box regex heuristics and layout analysis.
   * If an answer spans multiple pages, extracted text segments are stitched together with explicit page-coordinate references.
3. **Model Prompting & Evidence Extraction:**
   * Instead of sending full papers, the gateway constructs a structured prompt for **one question at a time**:

```json
{
  "system_prompt": "You are a strict technical examination grading assistant. Evaluate the provided student answer against the official rubric. Output valid JSON strictly conforming to the schema. Do NOT compute total marks. Quote exact sentences from the student answer as evidence.",
  "question_context": {
    "question_number": 1,
    "max_marks": 5.0,
    "rubric_criteria": [
      { "id": "c1", "desc": "Balance factor definition", "marks": 1.0 },
      { "id": "c2", "desc": "Left-Right rotation steps", "marks": 2.5 },
      { "id": "c3", "desc": "Termination condition", "marks": 1.5 }
    ],
    "accepted_alternatives": "Height difference formula written as h(L) - h(R) or h(R) - h(L) accepted."
  },
  "student_submission": {
    "extracted_text": "Balance factor is height of left subtree minus right subtree...",
    "image_snippet_url": "https://s3.ap-south-1.amazonaws.com/crops/b1_q1.jpg"
  }
}
```

4. **Deterministic Score Verification:**
   * When JSON returns, the backend executes:
     `assert awarded_marks <= criterion.max_marks`
     `assert awarded_marks >= 0`
     `question_total = sum(c.awarded_marks for c in criteria)`
   * If the model attempts to award `3.0` on a `2.5` criterion, the backend automatically clamps it to `2.5` and logs an integrity warning.

---

## 5. Background Jobs, Error Handling, & Retry Mechanics

* **Worker Engine:** Celery with Redis broker (or ARQ for pure async Python).
* **Job Queue Topology:**
  * `high_priority_queue`: Real-time single booklet re-evaluations and user clicks.
  * `batch_ingestion_queue`: Large multi-page PDF rendering and OCR extraction.
  * `ai_evaluation_queue`: Model API calls (throttled to respect provider rate limits, e.g., 50 RPM).
* **Retry Behavior:**
  * Model API HTTP 429 (Rate Limit) or 503 (Overloaded): Retries with exponential backoff and jitter (`initial_delay = 2s`, `max_delay = 30s`, `max_retries = 4`).
  * If an individual question fails 4 times: The question status is set to `ERROR_RETRY_FAILED`, and the booklet is flagged for manual teacher scoring. The rest of the batch continues unhindered.

---

## 6. Testing Strategy & Grading Evaluation Framework

1. **Unit & Deterministic Math Testing (Pytest):**
   * 100% test coverage on `ArithmeticValidator`: boundary capping, decimal rounding, negative score rejections.
   * RBAC authorization fixtures verifying students cannot access `/api/teacher/*` or provisional marks.
2. **Golden-Set Benchmark for AI Grading Quality:**
   * A curated test suite of **50 real student answer sheets** across 3 subjects (Data Structures, Electrical Circuits, Engineering Physics) with certified scores from 3 human professors.
   * Continuous Evaluation Pipeline runs whenever prompts or model versions change:
     * **Mean Absolute Error (MAE):** Must be `< 0.75 marks` across all theoretical questions.
     * **Hallucination Metric:** 0% invented evidence quotes (all evidence quotes must substring-match OCR text).
3. **Security & Privacy Audit:**
   * Automated verification that model API payloads contain zero unmasked student roll numbers.

---

## 7. Deployment & Local Development

### Local Development (Single-Command Docker Compose)
```yaml
version: '3.8'
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: oceraa_dev
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: devpassword
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: miniopassword
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - miniodata:/data

  backend:
    build: ./backend
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    environment:
      DATABASE_URL: postgresql://postgres:devpassword@db:5432/oceraa_dev
      REDIS_URL: redis://redis:6379/0
      S3_ENDPOINT: http://minio:9000
    ports:
      - "8000:8000"
    depends_on:
      - db
      - redis
      - minio

  frontend:
    build: ./frontend
    command: npm run dev -- --host
    ports:
      - "5173:5173"
    depends_on:
      - backend

volumes:
  pgdata:
  miniodata:
```

### Production Deployment for Pilot College
* **Single Scalable VM Deployment:** Hosted on AWS Mumbai (`t4g.xlarge` or `c7g.xlarge` Ubuntu 24.04 LTS) running Docker Compose or lightweight Kubernetes (k3s).
* **Managed Database:** AWS RDS PostgreSQL (Single-AZ for pilot, automated daily backups).
* **Storage:** AWS S3 Bucket in `ap-south-1` (AES-256 encryption, bucket policy blocking all public access).

---

## 8. Capability to Architecture Traceability

| PRD Functional Area | Architecture Component | Invariants & Rules |
| :--- | :--- | :--- |
| **A. Auth & Roles** | `app.auth` (JWT + FastAPI OAuth2) | Multi-tenant isolation at DB query layer (`AD-1`, `FR-1`) |
| **B. Classes & Rubrics** | `app.assessments` + PostgreSQL `questions` table | Rubric criteria sum enforced deterministically (`AD-4`, `FR-4`) |
| **C. Intake & Validation** | `app.intake` (PyMuPDF) + Redis Workers | Async processing + SSE stream (`AD-5`, `FR-5`, `FR-6`) |
| **D. AI Evaluation** | `app.evaluation` (LiteLLM Gateway) | Chunked prompts, evidence quoting, provisional isolation (`AD-2`, `AD-3`, `AD-6`) |
| **E. Teacher Review** | `app.workbench` + React Split-Screen View | Deterministic arithmetic validator, audit logs (`AD-3`, `AD-4`, `FR-11`) |
| **F. Student Results** | `app.portal` (Time-Limited Magic OTP) | Access restricted to approved marks only (`AD-3`, `FR-15`, `FR-16`) |
| **G. Analytics & OBE** | `app.analytics` (Pandas / OpenPyXL) | Automated NBA CO-PO matrix generation (`FR-17`) |

---

## 9. Deferred Technical Decisions

The following architectural choices are intentionally deferred to post-pilot phases:
1. **On-Premise Air-Gapped LLM Inference:** Running local quantized models (e.g., Qwen2-VL on campus GPUs) is deferred until after cloud ZDR pilot proves product-market fit.
2. **Native iOS/Android Apps:** Deferred; mobile-responsive web via Tailwind CSS covers student result viewing and teacher monitoring in MVP.
3. **Multi-Region Database Replication:** Single-region (Mumbai) RDS is fully sufficient for pilot loads (1–5 colleges).
