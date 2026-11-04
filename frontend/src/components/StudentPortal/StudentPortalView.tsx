import React, { useState } from 'react';
import {
  GraduationCap,
  Clock,
  Send,
  MessageSquare,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { StudentMarksheetViewer } from '../StudentMarksheet/StudentMarksheetViewer';
import { mockMarksheetData } from '../../data/mockAppData';
import { StudentMarksheetResponse } from '../../types/studentMarksheet';

export const StudentPortalView: React.FC = () => {
  const {
    studentRoll,
    setStudentRoll,
    inquiries,
    submitStudentInquiry,
    addToast,
    assessment,
    booklets,
    roster,
  } = useApp();

  const [showInquiryModal, setShowInquiryModal] = useState<boolean>(false);
  const [selectedQuestionNumber, setSelectedQuestionNumber] = useState<number>(1);
  const [inquiryCategory, setInquiryCategory] = useState<string>('Step Marks Verification');
  const [inquiryReason, setInquiryReason] = useState<string>('');

  const matchingBooklet = booklets.find((b) => b.roll_number === studentRoll) || booklets[0];
  const matchingStudent = roster.find((s) => s.roll_number === studentRoll);

  const studentName = matchingBooklet?.student_name || matchingStudent?.name || 'Amit Patel';
  const obtainedScore = matchingBooklet ? matchingBooklet.total_score : 4.5;
  const maxScore = matchingBooklet ? matchingBooklet.max_score : assessment.total_marks;
  const percentage = ((obtainedScore / (maxScore || 1)) * 100).toFixed(1);

  // Generate dynamic marksheet data based on selected student
  const studentData: StudentMarksheetResponse = {
    ...mockMarksheetData,
    booklet: {
      ...mockMarksheetData.booklet,
      id: matchingBooklet?.id || mockMarksheetData.booklet.id,
      presigned_pdf_url:
        matchingBooklet?.evaluation_data.booklet.presigned_pdf_url ||
        mockMarksheetData.booklet.presigned_pdf_url,
      page_count: matchingBooklet?.page_count || 4,
    },
    student: {
      id: `s-${studentRoll}`,
      roll_number: studentRoll,
      full_name: studentName,
      email: `${studentRoll.toLowerCase()}@college.edu`,
    },
    assessment: {
      ...mockMarksheetData.assessment,
      title: assessment.title,
      total_marks: String(maxScore),
      total_obtained_marks: String(obtainedScore),
      percentage: percentage,
      status: matchingBooklet?.status === 'APPROVED' ? 'PUBLISHED' : 'EVALUATION_IN_PROGRESS',
    },
  };

  const studentInquiries = inquiries.filter((inq) => inq.student_roll_number === studentRoll);

  const handleSubmitInquiry = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inquiryReason.trim()) return;

    submitStudentInquiry({
      question_id: `q${selectedQuestionNumber}`,
      question_number: selectedQuestionNumber,
      student_note: `[${inquiryCategory}] ${inquiryReason.trim()}`,
      max_marks: 5.0,
      current_score: 4.5,
    });

    setInquiryReason('');
    setShowInquiryModal(false);
  };

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0B0F19] p-6 lg:p-8 space-y-8 font-sans">
      {/* Top Banner / Hero */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1E293B] pb-6">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-[#38BDF8] mb-1">
            <GraduationCap size={16} />
            <span>STUDENT PORTAL • SECURE EXAMINATION RESULTS</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-3">
            <span>Official Marksheet & Evaluated Answer Booklet</span>
            <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              Verified & Published
            </span>
          </h1>
          <p className="text-sm text-[#94A3B8] mt-1 max-w-3xl">
            Review question-by-question scoring, verified evidence highlights from your scanned booklet, and teacher remarks. Submit clarification inquiries within the 5-day post-publication window.
          </p>
        </div>

        {/* Quick Student Switcher for Demo testing */}
        <div className="flex items-center space-x-2 bg-[#0F172A] p-2 rounded-xl border border-[#1E293B] shrink-0">
          <span className="text-xs text-[#64748B] font-mono mr-1">Select Student:</span>
          <select
            value={studentRoll}
            onChange={(e) => {
              setStudentRoll(e.target.value);
              addToast('info', `Viewing Marksheet for Student ${e.target.value}`);
            }}
            className="bg-[#0B0F19] text-[#38BDF8] border border-[#334155] rounded-md px-2.5 py-1 text-xs font-mono font-bold focus:outline-none"
          >
            {booklets.map((b) => (
              <option key={b.id} value={b.roll_number}>
                {b.roll_number} — {b.student_name} ({b.status === 'APPROVED' ? 'Approved' : 'Provisional'})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Student Identity Card & Score Banner */}
      <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="flex items-center space-x-4">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-tr from-[#2563EB] to-[#38BDF8] flex items-center justify-center text-white font-bold text-lg font-mono shadow-lg shadow-sky-500/20">
            {(studentData.student.roll_number || '000').slice(-3)}
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-base font-bold text-white">{studentData.student.full_name}</h2>
              <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-[#0B0F19] text-[#38BDF8] border border-[#334155]">
                {studentData.student.roll_number}
              </span>
            </div>
            <p className="text-xs text-[#94A3B8] font-mono mt-0.5">
              {studentData.student.email} • Computer Science & Engineering (Semester 5)
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-6 border-t md:border-t-0 md:border-l border-[#1E293B] pt-4 md:pt-0 md:pl-6 text-xs font-mono">
          <div>
            <span className="text-[#64748B] text-[10px] block">ASSESSMENT SCORE</span>
            <span className="text-xl font-bold text-emerald-400">
              {studentData.assessment.total_obtained_marks} / {studentData.assessment.total_marks}
            </span>
          </div>

          <div className="border-l border-[#1E293B] pl-6">
            <span className="text-[#64748B] text-[10px] block">PERCENTAGE</span>
            <span className="text-xl font-bold text-white">{studentData.assessment.percentage}%</span>
          </div>

          <div className="border-l border-[#1E293B] pl-6">
            <button
              type="button"
              onClick={() => setShowInquiryModal(true)}
              className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 text-xs font-medium transition shadow-md"
            >
              <MessageSquare size={14} />
              <span>Submit Clarification</span>
            </button>
          </div>
        </div>
      </div>

      {/* Submitted Clarification Inquiries (if any) */}
      {studentInquiries.length > 0 && (
        <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-md space-y-4">
          <h3 className="text-sm font-bold text-white flex items-center space-x-2">
            <Clock size={16} className="text-amber-400" />
            <span>Your Active Clarification Inquiries ({studentInquiries.length})</span>
          </h3>

          <div className="space-y-3">
            {studentInquiries.map((inq) => (
              <div
                key={inq.id}
                className="p-4 rounded-lg bg-[#0B0F19] border border-[#1E293B] space-y-2 text-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-white">
                    Question {inq.question_number} (Awarded: {inq.current_score} / {inq.max_marks} pts)
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                      inq.status === 'RESOLVED'
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                        : 'bg-amber-500/10 text-amber-300 border-amber-500/20'
                    }`}
                  >
                    {inq.status === 'RESOLVED' ? 'Resolved by Teacher' : 'Under Teacher Review'}
                  </span>
                </div>
                <p className="text-[#94A3B8]">{inq.student_note}</p>
                {inq.teacher_response && (
                  <div className="p-2.5 rounded bg-sky-500/10 border border-sky-500/20 text-[#38BDF8]">
                    <span className="font-bold font-mono text-[11px] block">Teacher Response:</span>
                    <span>{inq.teacher_response}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Marksheet Viewer Embedded */}
      <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl overflow-hidden shadow-2xl">
        <StudentMarksheetViewer initialData={studentData} />
      </div>

      {/* Submit Clarification Inquiry Modal */}
      {showInquiryModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-2xl space-y-4 font-sans">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <MessageSquare size={18} className="text-amber-400" />
              <span>Submit Grade Clarification Request</span>
            </h3>

            <p className="text-xs text-[#94A3B8]">
              In accordance with academic evaluation policy, you can request re-verification of steps, arithmetic calculation, or uncredited answers within 5 days of publication.
            </p>

            <form onSubmit={handleSubmitInquiry} className="space-y-4 text-xs">
              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Select Question</label>
                <select
                  value={selectedQuestionNumber}
                  onChange={(e) => setSelectedQuestionNumber(parseInt(e.target.value, 10))}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                >
                  <option value={1}>Question 1 - Dijkstra Algorithm (4.5 / 5.0 pts)</option>
                  <option value={2}>Question 2 - AVL Tree Rotations (4.0 / 5.0 pts)</option>
                </select>
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Inquiry Reason Category</label>
                <select
                  value={inquiryCategory}
                  onChange={(e) => setInquiryCategory(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                >
                  <option value="Step Marks Verification">Step Marks Verification</option>
                  <option value="Arithmetic Sum Discrepancy">Arithmetic Sum Discrepancy</option>
                  <option value="Unmarked Page / Section">Unmarked Page / Section</option>
                  <option value="Diagram Interpretation Clarification">Diagram Interpretation Clarification</option>
                </select>
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Detailed Justification / Note for Evaluator</label>
                <textarea
                  required
                  rows={4}
                  placeholder="Specify page number, line number, and why you believe the rubric criteria were satisfied..."
                  value={inquiryReason}
                  onChange={(e) => setInquiryReason(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
                <button
                  type="button"
                  onClick={() => setShowInquiryModal(false)}
                  className="px-3 py-1.5 rounded-md bg-[#1E293B] text-[#94A3B8] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="flex items-center space-x-2 px-4 py-1.5 rounded-md bg-amber-500 hover:bg-amber-600 text-black font-semibold shadow-md"
                >
                  <Send size={14} />
                  <span>Submit to Evaluator</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
