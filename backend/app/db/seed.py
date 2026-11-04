import os
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from sqlalchemy.orm import Session
import pymupdf

from app.core.security import get_password_hash
from app.core.storage import LOCAL_STORAGE_DIR
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.evaluation import ExtractedSegment, ProvisionalJudgment, ApprovedMark, ReevaluationInquiry, InquiryStatus


def create_sample_pdf(filepath: str, student_name: str, roll_number: str) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    doc = pymupdf.open()
    
    # Page 1: Cover Page
    page1 = doc.new_page(width=595, height=842)
    page1.insert_text((50, 70), "APEX INSTITUTE OF TECHNOLOGY", fontsize=18, fontname="helv", color=(0.1, 0.2, 0.5))
    page1.insert_text((50, 95), "DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING", fontsize=12, fontname="helv")
    page1.insert_text((50, 115), "MID-TERM EXAMINATION — NOVEMBER 2026", fontsize=11, fontname="helv")
    page1.draw_rect(pymupdf.Rect(50, 130, 545, 132), color=(0.2, 0.4, 0.8), fill=(0.2, 0.4, 0.8))
    
    page1.insert_text((50, 160), f"Student Name: {student_name}", fontsize=12, fontname="helv")
    page1.insert_text((50, 185), f"Roll Number:  {roll_number}", fontsize=13, fontname="helv")
    page1.insert_text((50, 210), "Course:        CS201 Data Structures & Algorithms", fontsize=11, fontname="helv")
    page1.insert_text((50, 230), "Max Marks:     10.0   |   Duration: 2 Hours", fontsize=11, fontname="helv")
    page1.draw_rect(pymupdf.Rect(45, 140, 545, 250), color=(0.7, 0.7, 0.7), width=1)

    page1.insert_text((50, 290), "INSTRUCTIONS TO CANDIDATES:", fontsize=11, fontname="helv")
    page1.insert_text((50, 310), "1. Answer all questions with pseudocode and architectural diagrams.", fontsize=10, fontname="helv")
    page1.insert_text((50, 325), "2. Show explicit time and space complexity derivations.", fontsize=10, fontname="helv")
    
    page1.insert_text((50, 370), "Q1: Dijkstra's Single Source Shortest Path Algorithm", fontsize=12, fontname="helv")
    page1.insert_text((50, 400), "Solution:", fontsize=11, fontname="helv")
    page1.insert_text((50, 420), "Initialize dist[v] = infinity for all v in V, dist[source] = 0.", fontsize=10, fontname="helv")
    page1.insert_text((50, 440), "PriorityQueue pq; pq.insert(source, 0);", fontsize=10, fontname="helv")
    page1.insert_text((50, 460), "while not pq.isEmpty():", fontsize=10, fontname="helv")
    page1.insert_text((70, 480), "u = pq.extractMin()", fontsize=10, fontname="helv")
    page1.insert_text((70, 500), "for each neighbor v of u with edge weight w:", fontsize=10, fontname="helv")
    page1.insert_text((90, 520), "if dist[u] + w < dist[v]:", fontsize=10, fontname="helv")
    page1.insert_text((110, 540), "dist[v] = dist[u] + w", fontsize=10, fontname="helv")
    page1.insert_text((110, 560), "pq.decreaseKey(v, dist[v])", fontsize=10, fontname="helv")
    page1.insert_text((50, 600), "Time Complexity: O((V + E) log V) using Min-Binary Heap.", fontsize=10, fontname="helv")
    
    # Page 2: Question 2 AVL Trees
    page2 = doc.new_page(width=595, height=842)
    page2.insert_text((50, 70), "Q2: AVL Tree Balance Factors & Rotations", fontsize=12, fontname="helv")
    page2.insert_text((50, 100), "Definition:", fontsize=11, fontname="helv")
    page2.insert_text((50, 120), "An AVL tree is a self-balancing Binary Search Tree where the difference", fontsize=10, fontname="helv")
    page2.insert_text((50, 135), "between heights of left and right subtrees for any node is at most 1.", fontsize=10, fontname="helv")
    page2.insert_text((50, 160), "Balance Factor formula: BF(node) = height(left_subtree) - height(right_subtree)", fontsize=10, fontname="helv")
    page2.insert_text((50, 180), "Valid balance factor values: BF in {-1, 0, +1}.", fontsize=10, fontname="helv")
    
    page2.insert_text((50, 220), "Single Right Rotation (LL Case):", fontsize=11, fontname="helv")
    page2.insert_text((50, 240), "When inserted in left child of left subtree (BF = +2).", fontsize=10, fontname="helv")
    page2.draw_rect(pymupdf.Rect(50, 260, 350, 360), color=(0.3, 0.6, 0.3), width=1)
    page2.insert_text((70, 290), "[Node Z (+2)]  -->  Rotate Right around Z", fontsize=10, fontname="helv")
    page2.insert_text((70, 310), "     /                  Result: [Node Y (0)]", fontsize=10, fontname="helv")
    page2.insert_text((70, 330), "[Node Y (+1)]                 /      \\", fontsize=10, fontname="helv")
    page2.insert_text((70, 345), "                           [Node X]  [Node Z]", fontsize=10, fontname="helv")

    page2.insert_text((50, 400), "Double Rotation (LR Case):", fontsize=11, fontname="helv")
    page2.insert_text((50, 420), "Left-Rotate child Y, then Right-Rotate root Z.", fontsize=10, fontname="helv")
    
    doc.save(filepath)
    doc.close()


def seed_database(db: Session) -> dict:
    now = datetime.now(timezone.utc)
    
    # 1. Check if already seeded
    existing_inst = db.query(Institution).filter(Institution.code == "APEX").first()
    if existing_inst:
        return {"status": "already_seeded", "institution_id": str(existing_inst.id)}

    inst_id = uuid.UUID("a0000001-0000-0000-0000-000000000001")
    inst = Institution(
        id=inst_id,
        name="Apex Institute of Technology",
        code="APEX",
        created_at=now,
    )
    db.add(inst)
    db.flush()

    pwd_hash = get_password_hash("password123")

    # 2. Users
    admin_id = uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
    admin = User(
        id=admin_id,
        institution_id=inst.id,
        email="admin@apex.edu",
        full_name="Apex Administrator",
        role=UserRole.INSTITUTION_ADMIN.value,
        hashed_password=pwd_hash,
        is_active=True,
        created_at=now,
    )
    db.add(admin)

    teacher_id = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
    teacher = User(
        id=teacher_id,
        institution_id=inst.id,
        email="teacher@apex.edu",
        full_name="Prof. Ramesh Sharma",
        role=UserRole.TEACHER.value,
        hashed_password=pwd_hash,
        is_active=True,
        created_at=now,
    )
    db.add(teacher)

    students_data = [
        ("c0000001-0000-0000-0000-000000000001", "21CS042", "Amit Patel", "amit.patel@apex.edu"),
        ("c0000002-0000-0000-0000-000000000002", "21CS058", "Priya Sharma", "priya.sharma@apex.edu"),
        ("c0000003-0000-0000-0000-000000000003", "21CS019", "Rahul Verma", "rahul.verma@apex.edu"),
        ("c0000004-0000-0000-0000-000000000004", "21CS003", "Ananya Roy", "ananya.roy@apex.edu"),
    ]
    student_users = []
    for uid_str, roll, name, email in students_data:
        s_user = User(
            id=uuid.UUID(uid_str),
            institution_id=inst.id,
            email=email,
            full_name=name,
            roll_number=roll,
            role=UserRole.STUDENT.value,
            hashed_password=pwd_hash,
            is_active=True,
            created_at=now,
        )
        db.add(s_user)
        student_users.append(s_user)
    db.flush()

    # 3. Course
    course_id = uuid.UUID("ca000001-0000-0000-0000-000000000001")
    course = Course(
        id=course_id,
        institution_id=inst.id,
        instructor_id=teacher.id,
        code="CS201",
        name="Data Structures & Algorithms",
        description="Core foundational algorithms, trees, graphs, and dynamic programming.",
        created_at=now,
    )
    db.add(course)
    db.flush()

    # 4. Enrollments
    for s_user in student_users:
        enr = Enrollment(
            id=uuid.uuid4(),
            course_id=course.id,
            student_id=s_user.id,
            enrolled_at=now,
        )
        db.add(enr)
    db.flush()

    # 5. Assessment
    asmt_id = uuid.UUID("aa000001-0000-0000-0000-000000000001")
    assessment = Assessment(
        id=asmt_id,
        course_id=course.id,
        teacher_id=teacher.id,
        title="CS201 Data Structures & Algorithms Mid-Term",
        total_marks=Decimal("10.0"),
        status=AssessmentStatus.GRADING.value,
        created_at=now,
        published_at=now,
    )
    db.add(assessment)
    db.flush()

    # 6. Questions & Rubrics
    q1_id = uuid.UUID("da000001-0000-0000-0000-000000000001")
    q1 = Question(
        id=q1_id,
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("5.0"),
        co_tag="CO3",
        blooms_level="L3",
        text_prompt="Implement Dijkstra's Single Source Shortest Path Algorithm using an Adjacency Matrix and Min-Heap. Provide step-by-step trace and analyze time complexity.",
    )
    db.add(q1)
    db.flush()

    c1_1 = RubricCriteria(
        id=uuid.UUID("ea000001-0000-0000-0000-000000000001"),
        question_id=q1.id,
        criterion_order=1,
        description="Data structures initialization: distance array, visited set and priority queue setup",
        marks=Decimal("2.0"),
        accepted_alternatives="Vector of pairs or Fibonacci heap is acceptable.",
    )
    c1_2 = RubricCriteria(
        id=uuid.UUID("ea000002-0000-0000-0000-000000000002"),
        question_id=q1.id,
        criterion_order=2,
        description="Relaxation logic: correct condition for distance update and queue push",
        marks=Decimal("3.0"),
        accepted_alternatives="Check for visited or non-negative edge constraints.",
    )
    db.add_all([c1_1, c1_2])

    q2_id = uuid.UUID("da000002-0000-0000-0000-000000000002")
    q2 = Question(
        id=q2_id,
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("5.0"),
        co_tag="CO2",
        blooms_level="L2",
        text_prompt="Explain the concept of AVL Trees and describe how single (LL/RR) and double (LR/RL) rotations maintain height balance after insertion.",
    )
    db.add(q2)
    db.flush()

    c2_1 = RubricCriteria(
        id=uuid.UUID("ea000003-0000-0000-0000-000000000003"),
        question_id=q2.id,
        criterion_order=1,
        description="Mathematical balance factor formula: BF = height(left) - height(right)",
        marks=Decimal("2.0"),
        accepted_alternatives="BF = height(right) - height(left) is acceptable if consistent.",
    )
    c2_2 = RubricCriteria(
        id=uuid.UUID("ea000004-0000-0000-0000-000000000004"),
        question_id=q2.id,
        criterion_order=2,
        description="Rotation diagrams illustrating single right rotation (LL) and double rotation (LR)",
        marks=Decimal("3.0"),
        accepted_alternatives="Hand-drawn diagram showing pivot node re-attachment.",
    )
    db.add_all([c2_1, c2_2])
    db.flush()

    # 7. Booklets & PDF Files
    booklets_meta = [
        ("ba000001-0000-0000-0000-000000000001", student_users[0], TriageStatus.READY.value, True),
        ("ba000002-0000-0000-0000-000000000002", student_users[1], TriageStatus.EVALUATED.value, False),
        ("ba000003-0000-0000-0000-000000000003", student_users[2], TriageStatus.READY.value, False),
        ("ba000004-0000-0000-0000-000000000004", student_users[3], TriageStatus.EVALUATED.value, False),
    ]

    for b_uuid_str, s_user, triage, has_inquiry in booklets_meta:
        b_id = uuid.UUID(b_uuid_str)
        pdf_key = f"scans/{s_user.roll_number}_midterm.pdf"
        local_pdf_path = os.path.join(LOCAL_STORAGE_DIR, pdf_key)
        create_sample_pdf(local_pdf_path, s_user.full_name, s_user.roll_number)

        booklet = Booklet(
            id=b_id,
            assessment_id=assessment.id,
            student_id=s_user.id,
            roll_number_detected=s_user.roll_number,
            original_pdf_s3_key=pdf_key,
            page_count=2,
            triage_status=triage,
            created_at=now,
        )
        db.add(booklet)
        db.flush()

        # Segments
        seg1 = ExtractedSegment(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q1.id,
            page_number=1,
            bounding_box={"x": 50, "y": 350, "width": 495, "height": 260},
            extracted_text="Dijkstra implementation with priority queue and min heap. dist[u] + w < dist[v]",
            diagram_detected=False,
            ocr_confidence=Decimal("0.96"),
        )
        db.add(seg1)
        db.flush()

        pj1_1 = ProvisionalJudgment(
            id=uuid.uuid4(),
            segment_id=seg1.id,
            criterion_id=c1_1.id,
            suggested_marks=Decimal("2.0"),
            confidence_score=Decimal("0.97"),
            evidence_text="Initialize dist[v] = infinity, dist[source] = 0. PriorityQueue pq;",
            reasoning="Correct distance and priority queue initialization identified.",
            requires_manual_review=False,
        )
        pj1_2 = ProvisionalJudgment(
            id=uuid.uuid4(),
            segment_id=seg1.id,
            criterion_id=c1_2.id,
            suggested_marks=Decimal("2.5"),
            confidence_score=Decimal("0.92"),
            evidence_text="if dist[u] + w < dist[v]: dist[v] = dist[u] + w",
            reasoning="Edge relaxation condition is fully correct.",
            requires_manual_review=False,
        )
        db.add_all([pj1_1, pj1_2])

        seg2 = ExtractedSegment(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q2.id,
            page_number=2,
            bounding_box={"x": 50, "y": 70, "width": 495, "height": 380},
            extracted_text="AVL tree BF(node) = height(left) - height(right). Single right rotation diagram LL.",
            diagram_detected=True,
            ocr_confidence=Decimal("0.94"),
        )
        db.add(seg2)
        db.flush()

        pj2_1 = ProvisionalJudgment(
            id=uuid.uuid4(),
            segment_id=seg2.id,
            criterion_id=c2_1.id,
            suggested_marks=Decimal("2.0"),
            confidence_score=Decimal("0.98"),
            evidence_text="BF(node) = height(left_subtree) - height(right_subtree) in {-1, 0, +1}",
            reasoning="Standard AVL balance factor formula accurately formulated.",
            requires_manual_review=False,
        )
        pj2_2 = ProvisionalJudgment(
            id=uuid.uuid4(),
            segment_id=seg2.id,
            criterion_id=c2_2.id,
            suggested_marks=Decimal("2.0"),
            confidence_score=Decimal("0.85"),
            evidence_text="Single Right Rotation LL diagram showing pivot re-attachment.",
            reasoning="Diagram present with clear node rotation.",
            requires_manual_review=True,
        )
        db.add_all([pj2_1, pj2_2])
        db.flush()

        # Approved marks if evaluated or ready
        app_mark1 = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q1.id,
            evaluator_id=teacher.id,
            final_score=Decimal("4.5"),
            teacher_feedback="Solid Dijkstra pseudocode and complexity analysis.",
            approved_at=now,
        )
        db.add(app_mark1)
        db.flush()

        app_mark2 = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q2.id,
            evaluator_id=teacher.id,
            final_score=Decimal("4.0"),
            teacher_feedback="Clear AVL rotation schematic.",
            approved_at=now,
        )
        db.add(app_mark2)
        db.flush()

        if has_inquiry:
            inquiry = ReevaluationInquiry(
                id=uuid.UUID("ea999999-0000-0000-0000-000000000001"),
                approved_mark_id=app_mark2.id,
                student_id=s_user.id,
                student_note="Kindly review Criterion 2 diagram marks. I illustrated both LL and LR rotation steps in detail on Page 2.",
                status=InquiryStatus.OPEN.value,
                created_at=now,
            )
            db.add(inquiry)

    db.commit()
    return {"status": "seeded", "institution_id": str(inst.id), "assessment_id": str(assessment.id)}
