import uuid
from decimal import Decimal
import pytest
from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.course import Course
from app.models.user import User, UserRole
from tests.conftest import create_token_headers_for_user


@pytest.fixture
def test_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS301",
        name="Data Structures & Algorithms",
        description="Core CS Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def other_course(db_session, other_institution, other_institution_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        instructor_id=other_institution_user.id,
        code="CS301",
        name="Data Structures & Algorithms",
        description="Horizon Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.teacher@apex.edu",
        full_name="Prof. Unassigned",
        role=UserRole.TEACHER.value,
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def unassigned_teacher_headers(unassigned_teacher) -> dict:
    return create_token_headers_for_user(unassigned_teacher)


def test_valid_assessment_creation(client, teacher_token_headers, test_course, db_session):
    payload = {
        "course_id": str(test_course.id),
        "title": "Midterm Examination Fall 2026",
        "total_marks": 10.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L2",
                "text_prompt": "Explain Binary Search Tree insertion algorithm.",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Correct algorithmic approach and edge case handling",
                        "marks": 1.0,
                        "accepted_alternatives": "Iterative or recursive formulations accepted",
                    },
                    {
                        "criterion_order": 2,
                        "description": "Pseudocode or diagram clarity",
                        "marks": 2.5,
                        "accepted_alternatives": None,
                    },
                    {
                        "criterion_order": 3,
                        "description": "Time and space complexity analysis",
                        "marks": 1.5,
                        "accepted_alternatives": None,
                    },
                ],
            },
            {
                "question_number": 2,
                "max_marks": 5.0,
                "co_tag": "CO2",
                "blooms_level": "L3",
                "text_prompt": "Implement QuickSort partition function.",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Complete and robust partition logic",
                        "marks": 5.0,
                        "accepted_alternatives": "Lomuto or Hoare partition schemes",
                    }
                ],
            },
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 201
    data = res.json()

    assert data["title"] == "Midterm Examination Fall 2026"
    assert Decimal(str(data["total_marks"])) == Decimal("10.0")
    assert data["status"] == AssessmentStatus.DRAFT.value
    assert len(data["questions"]) == 2

    q1 = data["questions"][0]
    assert q1["question_number"] == 1
    assert Decimal(str(q1["max_marks"])) == Decimal("5.0")
    assert q1["co_tag"] == "CO1"
    assert q1["blooms_level"] == "L2"
    assert len(q1["rubric_criteria"]) == 3
    assert Decimal(str(q1["rubric_criteria"][0]["marks"])) == Decimal("1.0")
    assert Decimal(str(q1["rubric_criteria"][1]["marks"])) == Decimal("2.5")
    assert Decimal(str(q1["rubric_criteria"][2]["marks"])) == Decimal("1.5")

    q2 = data["questions"][1]
    assert q2["question_number"] == 2
    assert Decimal(str(q2["max_marks"])) == Decimal("5.0")
    assert q2["co_tag"] == "CO2"
    assert q2["blooms_level"] == "L3"
    assert len(q2["rubric_criteria"]) == 1
    assert Decimal(str(q2["rubric_criteria"][0]["marks"])) == Decimal("5.0")

    # Verify persistence in database
    db_assessment = db_session.query(Assessment).filter(Assessment.id == uuid.UUID(data["id"])).first()
    assert db_assessment is not None
    assert len(db_assessment.questions) == 2
    assert len(db_assessment.questions[0].rubric_criteria) == 3


def test_criteria_marks_mismatch_under(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Quiz 1",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Definition",
                        "marks": 4.5,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 400
    assert res.json()["detail"] == "Criteria marks sum (4.5) does not match Question 1 max marks (5.0)"


def test_criteria_marks_mismatch_over(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Quiz 1",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Definition",
                        "marks": 5.5,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 400
    assert res.json()["detail"] == "Criteria marks sum (5.5) does not match Question 1 max marks (5.0)"


def test_total_marks_mismatch(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Quiz 1",
        "total_marks": 10.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 8.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Full solution",
                        "marks": 8.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 400
    assert res.json()["detail"] == "Total marks (10.0) does not match sum of question marks (8.0)"


def test_invalid_blooms_level(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Invalid Blooms",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L7",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422


def test_invalid_co_tag(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Invalid CO Tag",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO7",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422


def test_duplicate_question_numbers(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Duplicate QNums",
        "total_marks": 10.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion A",
                        "marks": 5.0,
                    }
                ],
            },
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO2",
                "blooms_level": "L2",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion B",
                        "marks": 5.0,
                    }
                ],
            },
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 400
    assert res.json()["detail"] == "Duplicate question number: 1"


def test_empty_questions_list(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Empty Questions",
        "total_marks": 10.0,
        "questions": [],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422
    assert res.json()["detail"] == "Assessment must contain at least one question"


def test_question_without_criteria(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Question Without Criteria",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422
    assert res.json()["detail"] == "Question must contain at least one rubric criterion"


def test_non_existent_course(client, teacher_token_headers):
    payload = {
        "course_id": str(uuid.uuid4()),
        "title": "Non-existent Course Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 404
    assert res.json()["detail"] == "Course not found"


def test_cross_tenant_course_assessment_blocked(client, teacher_token_headers, other_course):
    payload = {
        "course_id": str(other_course.id),
        "title": "Cross Tenant Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Cross-tenant access forbidden"


def test_unassigned_teacher_creation_blocked(client, unassigned_teacher_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Unassigned Teacher Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=unassigned_teacher_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Only assigned course instructor or institution admin can create assessments"


def test_admin_can_create_assessment_for_any_course(client, admin_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Admin Created Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO3",
                "blooms_level": "L4",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Admin defined criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=admin_token_headers)
    assert res.status_code == 201
    assert res.json()["title"] == "Admin Created Assessment"


def test_student_role_blocked_from_creation(client, student_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Student Created Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }

    res = client.post("/api/v1/assessments", json=payload, headers=student_token_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"


def test_retrieve_assessment_by_teacher_and_admin(client, teacher_token_headers, admin_token_headers, test_course):
    # 1. Create assessment
    payload = {
        "course_id": str(test_course.id),
        "title": "Comprehensive Final Exam",
        "total_marks": 10.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 10.0,
                "co_tag": "CO5",
                "blooms_level": "L6",
                "text_prompt": "Design a distributed consensus system.",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Fault tolerance mechanisms",
                        "marks": 6.0,
                    },
                    {
                        "criterion_order": 2,
                        "description": "Leader election proof",
                        "marks": 4.0,
                    },
                ],
            }
        ],
    }
    create_res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert create_res.status_code == 201
    assessment_id = create_res.json()["id"]

    # 2. Retrieve by assigned teacher
    get_res = client.get(f"/api/v1/assessments/{assessment_id}", headers=teacher_token_headers)
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["id"] == assessment_id
    assert len(data["questions"]) == 1
    assert len(data["questions"][0]["rubric_criteria"]) == 2

    # 3. Retrieve by institution admin
    admin_get_res = client.get(f"/api/v1/assessments/{assessment_id}", headers=admin_token_headers)
    assert admin_get_res.status_code == 200
    assert admin_get_res.json()["id"] == assessment_id


def test_retrieve_assessment_not_found(client, teacher_token_headers):
    res = client.get(f"/api/v1/assessments/{uuid.uuid4()}", headers=teacher_token_headers)
    assert res.status_code == 404
    assert res.json()["detail"] == "Assessment not found"


def test_retrieve_assessment_cross_tenant_blocked(client, teacher_token_headers, other_institution_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Tenant Isolation Exam",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }
    create_res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert create_res.status_code == 201
    assessment_id = create_res.json()["id"]

    # Teacher from other institution attempts to retrieve
    res = client.get(f"/api/v1/assessments/{assessment_id}", headers=other_institution_token_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Cross-tenant access forbidden"


def test_retrieve_assessment_student_blocked(client, teacher_token_headers, student_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Confidential Draft Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }
    create_res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assessment_id = create_res.json()["id"]

    res = client.get(f"/api/v1/assessments/{assessment_id}", headers=student_token_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"


def test_retrieve_assessment_unassigned_teacher_blocked(client, teacher_token_headers, unassigned_teacher_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Restricted Course Assessment",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion",
                        "marks": 5.0,
                    }
                ],
            }
        ],
    }
    create_res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assessment_id = create_res.json()["id"]

    res = client.get(f"/api/v1/assessments/{assessment_id}", headers=unassigned_teacher_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Only assigned course instructor or institution admin can access assessment"


def test_course_assessments_list(client, teacher_token_headers, admin_token_headers, unassigned_teacher_headers, other_institution_token_headers, test_course):
    # Create two assessments
    for title in ["Exam 1", "Exam 2"]:
        payload = {
            "course_id": str(test_course.id),
            "title": title,
            "total_marks": 5.0,
            "questions": [
                {
                    "question_number": 1,
                    "max_marks": 5.0,
                    "co_tag": "CO1",
                    "blooms_level": "L1",
                    "rubric_criteria": [
                        {
                            "criterion_order": 1,
                            "description": "Criterion",
                            "marks": 5.0,
                        }
                    ],
                }
            ],
        }
        res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
        assert res.status_code == 201

    # Get course assessments by assigned teacher
    res = client.get(f"/api/v1/courses/{test_course.id}/assessments", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 2

    # Get course assessments by admin
    admin_res = client.get(f"/api/v1/courses/{test_course.id}/assessments", headers=admin_token_headers)
    assert admin_res.status_code == 200
    assert len(admin_res.json()) == 2

    # Unassigned teacher blocked
    unassigned_res = client.get(f"/api/v1/courses/{test_course.id}/assessments", headers=unassigned_teacher_headers)
    assert unassigned_res.status_code == 403

    # Cross tenant blocked
    cross_res = client.get(f"/api/v1/courses/{test_course.id}/assessments", headers=other_institution_token_headers)
    assert cross_res.status_code == 403


def test_positive_marks_validation(client, teacher_token_headers, test_course):
    # Total marks <= 0
    payload = {
        "course_id": str(test_course.id),
        "title": "Negative Total",
        "total_marks": -5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [{"criterion_order": 1, "description": "C", "marks": 5.0}],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422

    # Question max_marks <= 0
    payload["total_marks"] = 0.0
    payload["questions"][0]["max_marks"] = 0.0
    payload["questions"][0]["rubric_criteria"][0]["marks"] = 0.0
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422


def test_duplicate_criterion_order(client, teacher_token_headers, test_course):
    payload = {
        "course_id": str(test_course.id),
        "title": "Duplicate Criterion Order",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion 1a",
                        "marks": 2.5,
                    },
                    {
                        "criterion_order": 1,
                        "description": "Criterion 1b",
                        "marks": 2.5,
                    },
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 400
    assert res.json()["detail"] == "Duplicate criterion order: 1"


def test_non_dyadic_decimal_marks(client, teacher_token_headers, test_course):
    # 0.1 + 0.2 = 0.3 (would fail with binary floating point arithmetic)
    payload = {
        "course_id": str(test_course.id),
        "title": "Non-Dyadic Decimal Test",
        "total_marks": 0.3,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 0.3,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Criterion Part 1",
                        "marks": 0.1,
                    },
                    {
                        "criterion_order": 2,
                        "description": "Criterion Part 2",
                        "marks": 0.2,
                    },
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 201
    data = res.json()
    assert Decimal(str(data["total_marks"])) == Decimal("0.3")
    assert Decimal(str(data["questions"][0]["max_marks"])) == Decimal("0.3")


def test_isolated_non_positive_criteria_and_question_marks(client, teacher_token_headers, test_course):
    # Isolated zero criterion marks
    payload = {
        "course_id": str(test_course.id),
        "title": "Zero Criterion Marks",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {"criterion_order": 1, "description": "C1", "marks": 5.0},
                    {"criterion_order": 2, "description": "C2", "marks": 0.0},
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422

    # Isolated negative criterion marks
    payload["questions"][0]["rubric_criteria"][1]["marks"] = -1.0
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422

    # Isolated zero question max_marks
    payload_zero_q = {
        "course_id": str(test_course.id),
        "title": "Zero Question Marks",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 0.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {"criterion_order": 1, "description": "C1", "marks": 5.0},
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload_zero_q, headers=teacher_token_headers)
    assert res.status_code == 422


def test_marks_overflow_and_precision_boundaries(client, teacher_token_headers, test_course):
    # Total marks > 999.99
    payload = {
        "course_id": str(test_course.id),
        "title": "Overflow Total Marks",
        "total_marks": 1000.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 1000.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {"criterion_order": 1, "description": "C1", "marks": 1000.0},
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload, headers=teacher_token_headers)
    assert res.status_code == 422

    # More than 2 decimal places in total_marks
    payload_decimals = {
        "course_id": str(test_course.id),
        "title": "Excess Decimal Places",
        "total_marks": 5.123,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.123,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [
                    {"criterion_order": 1, "description": "C1", "marks": 5.123},
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload_decimals, headers=teacher_token_headers)
    assert res.status_code == 422


def test_whitespace_and_optional_fields_handling(client, teacher_token_headers, test_course, db_session):
    # Whitespace-only title rejected with 422
    payload_empty_title = {
        "course_id": str(test_course.id),
        "title": "   ",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [{"criterion_order": 1, "description": "Valid", "marks": 5.0}],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload_empty_title, headers=teacher_token_headers)
    assert res.status_code == 422

    # Whitespace-only description rejected with 422
    payload_empty_desc = {
        "course_id": str(test_course.id),
        "title": "Valid Title",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "rubric_criteria": [{"criterion_order": 1, "description": "   ", "marks": 5.0}],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload_empty_desc, headers=teacher_token_headers)
    assert res.status_code == 422

    # Whitespace-only optional fields become None in DB
    payload_optional = {
        "course_id": str(test_course.id),
        "title": "Whitespace Optional Fields",
        "total_marks": 5.0,
        "questions": [
            {
                "question_number": 1,
                "max_marks": 5.0,
                "co_tag": "CO1",
                "blooms_level": "L1",
                "text_prompt": "   ",
                "rubric_criteria": [
                    {
                        "criterion_order": 1,
                        "description": "Valid Description",
                        "marks": 5.0,
                        "accepted_alternatives": "   ",
                    }
                ],
            }
        ],
    }
    res = client.post("/api/v1/assessments", json=payload_optional, headers=teacher_token_headers)
    assert res.status_code == 201
    created_id = uuid.UUID(res.json()["id"])
    db_assessment = db_session.query(Assessment).filter(Assessment.id == created_id).first()
    assert db_assessment.questions[0].text_prompt is None
    assert db_assessment.questions[0].rubric_criteria[0].accepted_alternatives is None
