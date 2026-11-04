import React, { useState } from 'react';
import {
  BookOpen,
  Users,
  Plus,
  Upload,
  Search,
  CheckCircle,
  GraduationCap,
  ArrowRight,
  Download,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';

export const CourseManagement: React.FC = () => {
  const {
    courses,
    selectedCourseId,
    setSelectedCourseId,
    addCourse,
    roster,
    addStudentToRoster,
    bulkImportRoster,
    setActiveTab,
    addToast,
  } = useApp();

  const [showAddCourseModal, setShowAddCourseModal] = useState<boolean>(false);
  const [newCode, setNewCode] = useState<string>('');
  const [newName, setNewName] = useState<string>('');
  const [newDept, setNewDept] = useState<string>('Computer Science & Engineering');
  const [newTerm, setNewTerm] = useState<string>('Fall 2026');

  // Single student modal state
  const [showAddStudentModal, setShowAddStudentModal] = useState<boolean>(false);
  const [studentRoll, setStudentRoll] = useState<string>('');
  const [studentName, setStudentName] = useState<string>('');
  const [studentEmail, setStudentEmail] = useState<string>('');
  const [studentSection, setStudentSection] = useState<string>('A');

  // Roster search
  const [searchQuery, setSearchQuery] = useState<string>('');

  // Selected course object
  const currentCourse = courses.find((c) => c.id === selectedCourseId) || courses[0];

  const filteredRoster = roster.filter(
    (s) =>
      s.roll_number.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.email.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleCreateCourse = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCode.trim() || !newName.trim()) return;

    addCourse({
      code: newCode.trim().toUpperCase(),
      name: newName.trim(),
      department: newDept,
      academic_year: '2026-2027',
      semester: newTerm,
    });

    setNewCode('');
    setNewName('');
    setShowAddCourseModal(false);
  };

  const handleAddStudent = (e: React.FormEvent) => {
    e.preventDefault();
    if (!studentRoll.trim() || !studentName.trim() || !studentEmail.trim()) return;

    addStudentToRoster({
      roll_number: studentRoll.trim().toUpperCase(),
      name: studentName.trim(),
      email: studentEmail.trim().toLowerCase(),
      semester: 5,
      section: studentSection,
      status: 'ACTIVE',
    });

    setStudentRoll('');
    setStudentName('');
    setStudentEmail('');
    setShowAddStudentModal(false);
  };

  const handleCsvUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (event) => {
      const text = event.target?.result as string;
      if (!text) return;

      const lines = text.split(/\r?\n/).filter((line) => line.trim().length > 0);
      if (lines.length <= 1) {
        addToast('error', 'CSV file is empty or missing data rows.');
        return;
      }

      // Parse headers
      const headers = lines[0].split(',').map((h) => h.trim().toLowerCase());
      const rollIdx = headers.findIndex((h) => h.includes('roll'));
      const nameIdx = headers.findIndex((h) => h.includes('name'));
      const emailIdx = headers.findIndex((h) => h.includes('email'));
      const secIdx = headers.findIndex((h) => h.includes('sec') || h.includes('div'));

      const parsedStudents = [];
      for (let i = 1; i < lines.length; i++) {
        const cols = lines[i].split(',').map((c) => c.trim());
        if (cols.length >= 2) {
          const roll = rollIdx !== -1 ? cols[rollIdx] : cols[0];
          const name = nameIdx !== -1 ? cols[nameIdx] : cols[1];
          const email = emailIdx !== -1 ? cols[emailIdx] : `${roll.toLowerCase()}@college.edu`;
          const section = secIdx !== -1 ? cols[secIdx] : 'A';

          if (roll && name) {
            parsedStudents.push({
              roll_number: roll.toUpperCase(),
              name: name,
              email: email,
              semester: 5,
              section: section || 'A',
              status: 'ACTIVE' as const,
            });
          }
        }
      }

      if (parsedStudents.length > 0) {
        bulkImportRoster(parsedStudents);
      } else {
        addToast('error', 'Could not parse student records. Ensure CSV has roll_number, name, email columns.');
      }
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  const downloadSampleCsv = () => {
    const sampleContent = `roll_number,name,email,section\n21CS101,Siddharth Joshi,siddharth.j@college.edu,A\n21CS102,Tanvi Kulkarni,tanvi.k@college.edu,A\n21CS103,Rohan Mehta,rohan.m@college.edu,B\n21CS104,Ishita Sen,ishita.s@college.edu,B\n`;
    const blob = new Blob([sampleContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'sample_student_roster.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0B0F19] p-6 lg:p-8 space-y-8 font-sans">
      {/* Top Banner / Hero */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1E293B] pb-6">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-[#38BDF8] mb-1">
            <GraduationCap size={16} />
            <span>ACADEMIC WORKFLOW • STEP 1</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-3">
            <span>Course & Student Roster Management</span>
            <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              NBA Accreditation Ready
            </span>
          </h1>
          <p className="text-sm text-[#94A3B8] mt-1 max-w-3xl">
            Configure academic departments, manage enrolled students with CSV roster ingestion, and link assessments to NBA Course Outcomes (COs).
          </p>
        </div>

        <div className="flex items-center space-x-3 shrink-0">
          <button
            type="button"
            onClick={() => setShowAddCourseModal(true)}
            className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-medium transition shadow-lg shadow-blue-500/20"
          >
            <Plus size={16} />
            <span>Create Course</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('rubric')}
            className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-[#0F172A] hover:bg-[#1E293B] text-[#38BDF8] border border-sky-500/30 text-xs font-medium transition"
          >
            <span>Proceed to Rubric Builder</span>
            <ArrowRight size={16} />
          </button>
        </div>
      </div>

      {/* Courses Cards Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center space-x-2">
            <BookOpen size={18} className="text-[#38BDF8]" />
            <span>Active Courses ({courses.length})</span>
          </h2>
          <span className="text-xs text-[#64748B] font-mono">
            Click a course card to view or manage enrolled roster
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {courses.map((course) => {
            const isSelected = course.id === selectedCourseId;
            return (
              <div
                key={course.id}
                onClick={() => setSelectedCourseId(course.id)}
                className={`p-5 rounded-xl border transition-all cursor-pointer relative overflow-hidden group ${
                  isSelected
                    ? 'bg-[#0F172A] border-[#38BDF8] shadow-lg shadow-sky-500/10 ring-1 ring-sky-500/40'
                    : 'bg-[#0F172A]/70 border-[#1E293B] hover:border-[#334155] hover:bg-[#0F172A]'
                }`}
              >
                {isSelected && (
                  <div className="absolute top-0 right-0 w-2 h-full bg-[#38BDF8]" />
                )}
                <div className="flex items-start justify-between mb-3">
                  <div className="flex items-center space-x-2">
                    <span className="px-2 py-0.5 rounded text-xs font-mono font-bold bg-sky-500/10 text-[#38BDF8] border border-sky-500/20">
                      {course.code}
                    </span>
                    <span className="text-xs text-[#64748B] font-mono">{course.semester}</span>
                  </div>
                  {isSelected && (
                    <span className="flex items-center space-x-1 text-[11px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                      <CheckCircle size={12} />
                      <span>Active</span>
                    </span>
                  )}
                </div>

                <h3 className="text-sm font-semibold text-white group-hover:text-[#38BDF8] transition-colors mb-2">
                  {course.name}
                </h3>
                <p className="text-xs text-[#94A3B8] line-clamp-1 mb-4">{course.department}</p>

                <div className="grid grid-cols-2 gap-2 pt-3 border-t border-[#1E293B] text-xs font-mono">
                  <div>
                    <span className="text-[#64748B] block text-[10px]">ENROLLED ROSTER</span>
                    <span className="text-white font-bold">{course.enrolled_students_count} Students</span>
                  </div>
                  <div>
                    <span className="text-[#64748B] block text-[10px]">ASSESSMENTS</span>
                    <span className="text-[#38BDF8] font-bold">{course.assessments_count} Active</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Course Roster Section */}
      <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-xl space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <Users size={18} className="text-[#38BDF8]" />
              <h2 className="text-base font-semibold text-white">
                Enrolled Roster for {currentCourse.code} ({roster.length} Enrolled)
              </h2>
            </div>
            <p className="text-xs text-[#94A3B8] mt-1">
              Students in this roster are verified against AI-graded answer booklets and receive automated marksheet reports.
            </p>
          </div>

          {/* Action buttons */}
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={downloadSampleCsv}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-[#0B0F19] hover:bg-[#1E293B] text-[#94A3B8] hover:text-white border border-[#334155] text-xs font-medium transition"
              title="Download CSV format template"
            >
              <Download size={14} />
              <span>Sample CSV</span>
            </button>

            <label className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-[#1E293B] hover:bg-[#334155] text-white border border-[#475569] text-xs font-medium cursor-pointer transition">
              <Upload size={14} className="text-[#38BDF8]" />
              <span>Import Roster CSV</span>
              <input
                type="file"
                accept=".csv"
                onChange={handleCsvUpload}
                className="hidden"
              />
            </label>

            <button
              type="button"
              onClick={() => setShowAddStudentModal(true)}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-medium transition"
            >
              <Plus size={14} />
              <span>Add Student</span>
            </button>
          </div>
        </div>

        {/* Filter bar */}
        <div className="flex items-center space-x-3 bg-[#0B0F19] p-2 rounded-lg border border-[#1E293B]">
          <Search size={16} className="text-[#64748B] ml-2" />
          <input
            type="text"
            placeholder="Search by student roll number, name, or email..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-transparent text-xs text-white placeholder-[#64748B] focus:outline-none"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              className="text-xs text-[#94A3B8] hover:text-white px-2"
            >
              Clear
            </button>
          )}
        </div>

        {/* Roster Table */}
        <div className="overflow-x-auto border border-[#1E293B] rounded-lg">
          <table className="w-full text-left text-xs font-sans">
            <thead className="bg-[#0B0F19] border-b border-[#1E293B] text-[#94A3B8] font-mono uppercase text-[10px]">
              <tr>
                <th className="py-3 px-4">Roll Number</th>
                <th className="py-3 px-4">Student Name</th>
                <th className="py-3 px-4">College Email</th>
                <th className="py-3 px-4">Section</th>
                <th className="py-3 px-4">Semester</th>
                <th className="py-3 px-4">Enrollment Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E293B] text-[#F8FAFC]">
              {filteredRoster.map((student) => (
                <tr key={student.id} className="hover:bg-[#1E293B]/40 transition">
                  <td className="py-3 px-4 font-mono font-bold text-[#38BDF8]">
                    {student.roll_number}
                  </td>
                  <td className="py-3 px-4 font-medium text-white">{student.name}</td>
                  <td className="py-3 px-4 font-mono text-[#94A3B8]">{student.email}</td>
                  <td className="py-3 px-4 font-mono">Section {student.section}</td>
                  <td className="py-3 px-4 font-mono">Sem {student.semester}</td>
                  <td className="py-3 px-4">
                    <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                      <span>{student.status}</span>
                    </span>
                  </td>
                </tr>
              ))}
              {filteredRoster.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-[#64748B]">
                    No students found matching your search.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Course Modal */}
      {showAddCourseModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <BookOpen size={18} className="text-[#38BDF8]" />
              <span>Create New Academic Course</span>
            </h3>

            <form onSubmit={handleCreateCourse} className="space-y-4 text-xs font-sans">
              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Course Code (e.g. CS401)</label>
                <input
                  type="text"
                  required
                  placeholder="CS401"
                  value={newCode}
                  onChange={(e) => setNewCode(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Course Title</label>
                <input
                  type="text"
                  required
                  placeholder="Compiler Design & Automata"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Department</label>
                <input
                  type="text"
                  required
                  value={newDept}
                  onChange={(e) => setNewDept(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Semester / Term</label>
                <input
                  type="text"
                  required
                  value={newTerm}
                  onChange={(e) => setNewTerm(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
                <button
                  type="button"
                  onClick={() => setShowAddCourseModal(false)}
                  className="px-3 py-1.5 rounded-md bg-[#1E293B] text-[#94A3B8] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded-md bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-medium shadow-md"
                >
                  Save Course
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Single Student Modal */}
      {showAddStudentModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <Users size={18} className="text-[#38BDF8]" />
              <span>Enroll Student in {currentCourse.code}</span>
            </h3>

            <form onSubmit={handleAddStudent} className="space-y-4 text-xs font-sans">
              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Roll Number</label>
                <input
                  type="text"
                  required
                  placeholder="21CS099"
                  value={studentRoll}
                  onChange={(e) => setStudentRoll(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Student Full Name</label>
                <input
                  type="text"
                  required
                  placeholder="Kavita Rao"
                  value={studentName}
                  onChange={(e) => setStudentName(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">College Email</label>
                <input
                  type="email"
                  required
                  placeholder="kavita.r@college.edu"
                  value={studentEmail}
                  onChange={(e) => setStudentEmail(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Section</label>
                <select
                  value={studentSection}
                  onChange={(e) => setStudentSection(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                >
                  <option value="A">Section A</option>
                  <option value="B">Section B</option>
                  <option value="C">Section C</option>
                </select>
              </div>

              <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
                <button
                  type="button"
                  onClick={() => setShowAddStudentModal(false)}
                  className="px-3 py-1.5 rounded-md bg-[#1E293B] text-[#94A3B8] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded-md bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-medium shadow-md"
                >
                  Enroll Student
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
