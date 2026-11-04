import io
import re
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def _get_val(obj: Any, attr: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(attr, default)
    return getattr(obj, attr, default)


def generate_nba_export_workbook(
    institution_name: str,
    course_code: str,
    course_name: str,
    assessment_title: str,
    assessment_total_marks: float,
    questions: List[Any],
    evaluated_booklets: List[Any],
) -> Workbook:
    """Generate a multi-tab, audit-ready NBA/NAAC Course Outcome (CO) attainment Excel workbook."""
    wb = Workbook()

    # Sheet 1: Detailed Roster & CO Attainment
    ws_attainment = wb.active
    ws_attainment.title = "NBA_CO_Attainment"

    # Sheet 2: CO Summary & NBA Attainment Level
    ws_summary = wb.create_sheet(title="CO_Summary")

    # 1. Parse question metadata
    questions_data = []
    for q in questions:
        qid = _get_val(q, "id")
        q_num = _get_val(q, "question_number", 1)
        co_tag = _get_val(q, "co_tag", "CO1")
        blooms = _get_val(q, "blooms_level", "L1")
        max_m = float(_get_val(q, "max_marks", 0.0))
        questions_data.append({
            "id": qid,
            "number": int(q_num),
            "co_tag": str(co_tag).strip().upper(),
            "blooms": str(blooms).strip().upper(),
            "max_marks": max_m,
        })
    questions_data.sort(key=lambda x: x["number"])

    # 2. Extract active Course Outcomes present in this assessment
    active_cos_dict: Dict[str, List[Dict[str, Any]]] = {}
    for qd in questions_data:
        co = qd["co_tag"]
        if co not in active_cos_dict:
            active_cos_dict[co] = []
        active_cos_dict[co].append(qd)

    def co_sort_key(co_name: str):
        digits = re.findall(r"\d+", co_name)
        return (int(digits[0]) if digits else 999, co_name)

    active_cos = sorted(active_cos_dict.keys(), key=co_sort_key)

    co_max_marks = {
        co: sum(qd["max_marks"] for qd in active_cos_dict[co])
        for co in active_cos
    }
    co_blooms = {
        co: ", ".join(sorted(list({qd["blooms"] for qd in active_cos_dict[co]})))
        for co in active_cos
    }
    co_qnums = {
        co: ", ".join(f"Q{qd['number']}" for qd in active_cos_dict[co])
        for co in active_cos
    }

    # 3. Parse evaluated students and marks
    students_data = []
    for b in evaluated_booklets:
        student_obj = _get_val(b, "student")
        roll = (
            _get_val(b, "roll_number_detected")
            or (_get_val(student_obj, "roll_number") if student_obj else None)
            or "N/A"
        )
        name = (
            (_get_val(student_obj, "full_name") if student_obj else None)
            or _get_val(b, "student_name")
            or roll
            or "Student"
        )

        app_marks = _get_val(b, "approved_marks", []) or []
        marks_map: Dict[Any, float] = {}
        for m in app_marks:
            m_qid = _get_val(m, "question_id")
            m_score = float(_get_val(m, "final_score", 0.0))
            marks_map[m_qid] = m_score

        q_scores: Dict[int, float] = {}
        for qd in questions_data:
            q_scores[qd["number"]] = marks_map.get(qd["id"], 0.0)

        total_score = sum(q_scores.values())

        co_scores: Dict[str, float] = {}
        co_attained: Dict[str, int] = {}
        for co in active_cos:
            score_in_co = sum(q_scores[qd["number"]] for qd in active_cos_dict[co])
            co_scores[co] = score_in_co
            c_max = co_max_marks[co]
            # Attained if individual student reaches >= 60.0% of available marks for that CO
            threshold = 0.60 * c_max
            attained = 1 if (c_max > 0 and score_in_co >= round(threshold, 2)) else 0
            co_attained[co] = attained

        students_data.append({
            "roll_number": roll,
            "name": name,
            "q_scores": q_scores,
            "total_score": total_score,
            "co_scores": co_scores,
            "co_attained": co_attained,
        })

    # Sort students by roll number if available
    students_data.sort(key=lambda s: s["roll_number"])

    total_evaluated_students = len(students_data)

    # 4. Compute class attainment and NBA Levels
    co_summary_data = []
    for co in active_cos:
        c_max = co_max_marks[co]
        attained_count = sum(s["co_attained"][co] for s in students_data)
        if total_evaluated_students > 0:
            attainment_pct = round((attained_count / total_evaluated_students) * 100.0, 2)
        else:
            attainment_pct = 0.0

        # NBA 3-tier mapping:
        # Level 3: >= 70%
        # Level 2: >= 60%
        # Level 1: >= 50%
        # Level 0: < 50%
        if total_evaluated_students == 0:
            nba_level = 0
            status_label = "Not Evaluated"
        elif attainment_pct >= 70.0:
            nba_level = 3
            status_label = "Attained"
        elif attainment_pct >= 60.0:
            nba_level = 2
            status_label = "Attained"
        elif attainment_pct >= 50.0:
            nba_level = 1
            status_label = "Attained"
        else:
            nba_level = 0
            status_label = "Not Attained"

        co_summary_data.append({
            "co": co,
            "questions": co_qnums[co],
            "blooms": co_blooms[co],
            "max_marks": c_max,
            "total_students": total_evaluated_students,
            "attained_count": attained_count,
            "attainment_pct": attainment_pct,
            "nba_level": nba_level,
            "status": status_label,
        })

    # ================= Styles =================
    header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    meta_fill = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
    meta_font = Font(name="Calibri", size=10, bold=True, color="1F497D")
    title_font = Font(name="Calibri", size=14, bold=True, color="1F497D")
    subtitle_font = Font(name="Calibri", size=10, italic=True, color="595959")
    summary_fill = PatternFill(start_color="E9EDF4", end_color="E9EDF4", fill_type="solid")
    summary_font = Font(name="Calibri", size=10, bold=True, color="000000")
    regular_font = Font(name="Calibri", size=10)
    thin_border = Border(
        left=Side(style="thin", color="D9D9D9"),
        right=Side(style="thin", color="D9D9D9"),
        top=Side(style="thin", color="D9D9D9"),
        bottom=Side(style="thin", color="D9D9D9"),
    )
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    # ================= Populate Sheet 1: NBA_CO_Attainment =================
    ws_attainment.cell(row=1, column=1, value=f"{institution_name} - Course Outcome (CO) Attainment Matrix").font = title_font
    ws_attainment.cell(row=2, column=1, value=f"Course: {course_code} - {course_name}  |  Assessment: {assessment_title}").font = subtitle_font
    ws_attainment.cell(row=3, column=1, value=f"Total Marks: {assessment_total_marks}  |  Attainment Benchmark: >= 60.0% CO Scored").font = subtitle_font

    num_q = len(questions_data)
    total_col_idx = 3 + num_q

    # Row 5: Column Headers
    ws_attainment.cell(row=5, column=1, value="Roll Number")
    ws_attainment.cell(row=5, column=2, value="Student Name")
    for j, qd in enumerate(questions_data):
        ws_attainment.cell(row=5, column=3 + j, value=f"Q{qd['number']}")
    ws_attainment.cell(row=5, column=total_col_idx, value="Total Marks")

    for k, co in enumerate(active_cos):
        ws_attainment.cell(row=5, column=total_col_idx + 1 + 2 * k, value=f"{co} Score")
        ws_attainment.cell(row=5, column=total_col_idx + 2 + 2 * k, value=f"{co} Attained")

    total_table_cols = total_col_idx + 2 * len(active_cos)

    # Apply Header Styles to Row 5
    for c in range(1, total_table_cols + 1):
        cell = ws_attainment.cell(row=5, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = thin_border

    # Row 6: CO Tag mapping
    ws_attainment.cell(row=6, column=1, value="CO Mapping")
    ws_attainment.cell(row=6, column=2, value="Outcome Tag")
    for j, qd in enumerate(questions_data):
        ws_attainment.cell(row=6, column=3 + j, value=qd["co_tag"])
    ws_attainment.cell(row=6, column=total_col_idx, value="-")
    for k, co in enumerate(active_cos):
        ws_attainment.cell(row=6, column=total_col_idx + 1 + 2 * k, value=co)
        ws_attainment.cell(row=6, column=total_col_idx + 2 + 2 * k, value=co)

    # Row 7: Bloom's Level
    ws_attainment.cell(row=7, column=1, value="Bloom's Level")
    ws_attainment.cell(row=7, column=2, value="Cognitive Level")
    for j, qd in enumerate(questions_data):
        ws_attainment.cell(row=7, column=3 + j, value=qd["blooms"])
    ws_attainment.cell(row=7, column=total_col_idx, value="-")
    for k, co in enumerate(active_cos):
        ws_attainment.cell(row=7, column=total_col_idx + 1 + 2 * k, value=co_blooms[co])
        ws_attainment.cell(row=7, column=total_col_idx + 2 + 2 * k, value="-")

    # Row 8: Maximum Marks & Attainment Thresholds
    ws_attainment.cell(row=8, column=1, value="Max Marks")
    ws_attainment.cell(row=8, column=2, value="Weightage / Threshold")
    for j, qd in enumerate(questions_data):
        ws_attainment.cell(row=8, column=3 + j, value=qd["max_marks"])
    ws_attainment.cell(row=8, column=total_col_idx, value=sum(qd["max_marks"] for qd in questions_data))
    for k, co in enumerate(active_cos):
        ws_attainment.cell(row=8, column=total_col_idx + 1 + 2 * k, value=co_max_marks[co])
        ws_attainment.cell(row=8, column=total_col_idx + 2 + 2 * k, value=round(0.60 * co_max_marks[co], 2))

    for r in (6, 7, 8):
        for c in range(1, total_table_cols + 1):
            cell = ws_attainment.cell(row=r, column=c)
            cell.fill = meta_fill
            cell.font = meta_font
            cell.alignment = align_center if c > 2 else align_left
            cell.border = thin_border

    # Student Data Rows (Starting Row 9)
    first_student_row = 9
    first_q_col = get_column_letter(3)
    last_q_col = get_column_letter(2 + num_q)

    if total_evaluated_students > 0:
        for idx, s in enumerate(students_data):
            row_num = first_student_row + idx
            ws_attainment.cell(row=row_num, column=1, value=s["roll_number"]).alignment = align_center
            ws_attainment.cell(row=row_num, column=2, value=s["name"]).alignment = align_left

            for j, qd in enumerate(questions_data):
                score_cell = ws_attainment.cell(row=row_num, column=3 + j, value=s["q_scores"][qd["number"]])
                score_cell.alignment = align_right

            # Dynamic formula: Student Total =SUM(...)
            tot_cell = ws_attainment.cell(
                row=row_num,
                column=total_col_idx,
                value=f"=SUM({first_q_col}{row_num}:{last_q_col}{row_num})",
            )
            tot_cell.alignment = align_right

            # CO score and attainment
            for k, co in enumerate(active_cos):
                co_sc_col = total_col_idx + 1 + 2 * k
                co_att_col = co_sc_col + 1

                co_q_col_letters = [
                    get_column_letter(3 + j)
                    for j, qd in enumerate(questions_data)
                    if qd["co_tag"] == co
                ]
                if len(co_q_col_letters) == 1:
                    co_sc_val = f"={co_q_col_letters[0]}{row_num}"
                else:
                    co_sc_val = f"=SUM({','.join(f'{cl}{row_num}' for cl in co_q_col_letters)})"

                sc_cell = ws_attainment.cell(row=row_num, column=co_sc_col, value=co_sc_val)
                sc_cell.alignment = align_right

                # Attained: 1 vs 0
                att_cell = ws_attainment.cell(row=row_num, column=co_att_col, value=s["co_attained"][co])
                att_cell.alignment = align_center

            for c in range(1, total_table_cols + 1):
                cell = ws_attainment.cell(row=row_num, column=c)
                cell.font = regular_font
                cell.border = thin_border

        last_student_row = first_student_row + total_evaluated_students - 1
    else:
        # Edge case: Empty student roster
        last_student_row = 8
        empty_row = 9
        ws_attainment.cell(row=empty_row, column=1, value="No evaluated students").alignment = align_left
        ws_attainment.cell(row=empty_row, column=2, value="-").alignment = align_center
        for c in range(3, total_table_cols + 1):
            ws_attainment.cell(row=empty_row, column=c, value=0.0 if c <= total_col_idx else 0).alignment = align_center
        for c in range(1, total_table_cols + 1):
            cell = ws_attainment.cell(row=empty_row, column=c)
            cell.font = regular_font
            cell.border = thin_border

    # Class Summary Formulas Rows
    avg_row = last_student_row + 1 if total_evaluated_students > 0 else 10
    att_cnt_row = avg_row + 1
    att_pct_row = avg_row + 2

    # Row: Class Average
    ws_attainment.cell(row=avg_row, column=1, value="Class Average").alignment = align_left
    ws_attainment.cell(row=avg_row, column=2, value="-").alignment = align_center
    if total_evaluated_students > 0:
        for j in range(num_q):
            col_letter = get_column_letter(3 + j)
            ws_attainment.cell(
                row=avg_row,
                column=3 + j,
                value=f"=AVERAGE({col_letter}{first_student_row}:{col_letter}{last_student_row})",
            ).alignment = align_right
        tot_col_letter = get_column_letter(total_col_idx)
        ws_attainment.cell(
            row=avg_row,
            column=total_col_idx,
            value=f"=AVERAGE({tot_col_letter}{first_student_row}:{tot_col_letter}{last_student_row})",
        ).alignment = align_right
        for k, co in enumerate(active_cos):
            co_sc_col = total_col_idx + 1 + 2 * k
            co_sc_letter = get_column_letter(co_sc_col)
            ws_attainment.cell(
                row=avg_row,
                column=co_sc_col,
                value=f"=AVERAGE({co_sc_letter}{first_student_row}:{co_sc_letter}{last_student_row})",
            ).alignment = align_right
            ws_attainment.cell(row=avg_row, column=co_sc_col + 1, value="-").alignment = align_center
    else:
        for c in range(3, total_table_cols + 1):
            ws_attainment.cell(row=avg_row, column=c, value=0.0).alignment = align_center

    # Row: Students Attained (>=60%)
    ws_attainment.cell(row=att_cnt_row, column=1, value="Students Attained (>=60%)").alignment = align_left
    ws_attainment.cell(row=att_cnt_row, column=2, value="-").alignment = align_center
    for j in range(num_q + 1):
        ws_attainment.cell(row=att_cnt_row, column=3 + j, value="-").alignment = align_center
    for k, co in enumerate(active_cos):
        co_sc_col = total_col_idx + 1 + 2 * k
        co_att_col = co_sc_col + 1
        ws_attainment.cell(row=att_cnt_row, column=co_sc_col, value="-").alignment = align_center
        if total_evaluated_students > 0:
            att_col_letter = get_column_letter(co_att_col)
            ws_attainment.cell(
                row=att_cnt_row,
                column=co_att_col,
                value=f"=COUNTIF({att_col_letter}{first_student_row}:{att_col_letter}{last_student_row}, 1)",
            ).alignment = align_center
        else:
            ws_attainment.cell(row=att_cnt_row, column=co_att_col, value=0).alignment = align_center

    # Row: Class Attainment %
    ws_attainment.cell(row=att_pct_row, column=1, value="Class Attainment %").alignment = align_left
    ws_attainment.cell(row=att_pct_row, column=2, value="-").alignment = align_center
    for j in range(num_q + 1):
        ws_attainment.cell(row=att_pct_row, column=3 + j, value="-").alignment = align_center
    for k, co in enumerate(active_cos):
        co_sc_col = total_col_idx + 1 + 2 * k
        co_att_col = co_sc_col + 1
        ws_attainment.cell(row=att_pct_row, column=co_sc_col, value="-").alignment = align_center
        if total_evaluated_students > 0:
            att_col_letter = get_column_letter(co_att_col)
            ws_attainment.cell(
                row=att_pct_row,
                column=co_att_col,
                value=f"=ROUND((COUNTIF({att_col_letter}{first_student_row}:{att_col_letter}{last_student_row}, 1)/{total_evaluated_students})*100, 2)",
            ).alignment = align_center
        else:
            ws_attainment.cell(row=att_pct_row, column=co_att_col, value=0.0).alignment = align_center

    for r in (avg_row, att_cnt_row, att_pct_row):
        for c in range(1, total_table_cols + 1):
            cell = ws_attainment.cell(row=r, column=c)
            cell.fill = summary_fill
            cell.font = summary_font
            cell.border = thin_border

    # ================= Populate Sheet 2: CO_Summary =================
    ws_summary.cell(row=1, column=1, value=f"{institution_name} - Course Outcome Summary & Accreditation Attainment").font = title_font
    ws_summary.cell(row=2, column=1, value=f"Course: {course_code} - {course_name}  |  Assessment: {assessment_title}").font = subtitle_font
    ws_summary.cell(
        row=3,
        column=1,
        value="NBA Benchmark: >=60% of Max Marks | Attainment Levels: Level 3 (>=70%), Level 2 (>=60%), Level 1 (>=50%), Level 0 (<50%)",
    ).font = subtitle_font

    summary_headers = [
        "Course Outcome",
        "Mapped Questions",
        "Bloom's Level",
        "Max Weightage",
        "Evaluated Students",
        "Students Attained",
        "Class Attainment %",
        "NBA Attainment Level",
        "Status",
    ]

    for col_idx, h_text in enumerate(summary_headers, start=1):
        cell = ws_summary.cell(row=5, column=col_idx, value=h_text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = thin_border

    for i, cd in enumerate(co_summary_data):
        r = 6 + i
        ws_summary.cell(row=r, column=1, value=cd["co"]).alignment = align_center
        ws_summary.cell(row=r, column=2, value=cd["questions"]).alignment = align_center
        ws_summary.cell(row=r, column=3, value=cd["blooms"]).alignment = align_center
        ws_summary.cell(row=r, column=4, value=cd["max_marks"]).alignment = align_right
        ws_summary.cell(row=r, column=5, value=cd["total_students"]).alignment = align_center
        ws_summary.cell(row=r, column=6, value=cd["attained_count"]).alignment = align_center
        ws_summary.cell(row=r, column=7, value=cd["attainment_pct"]).alignment = align_right
        ws_summary.cell(row=r, column=8, value=cd["nba_level"]).alignment = align_center
        ws_summary.cell(row=r, column=9, value=cd["status"]).alignment = align_center

        for c in range(1, len(summary_headers) + 1):
            cell = ws_summary.cell(row=r, column=c)
            cell.font = regular_font
            cell.border = thin_border

    # Auto-adjust column widths for both sheets
    for ws in [ws_attainment, ws_summary]:
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                if cell.row in (1, 2, 3):
                    continue
                v_str = str(cell.value or "")
                if v_str.startswith("="):
                    v_len = 8
                else:
                    v_len = len(v_str)
                if v_len > max_len:
                    max_len = v_len
            ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

    return wb


def generate_nba_export_bytes(
    institution_name: str,
    course_code: str,
    course_name: str,
    assessment_title: str,
    assessment_total_marks: float,
    questions: List[Any],
    evaluated_booklets: List[Any],
) -> bytes:
    """Generate Excel workbook and return serialized bytes."""
    wb = generate_nba_export_workbook(
        institution_name=institution_name,
        course_code=course_code,
        course_name=course_name,
        assessment_title=assessment_title,
        assessment_total_marks=assessment_total_marks,
        questions=questions,
        evaluated_booklets=evaluated_booklets,
    )
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
