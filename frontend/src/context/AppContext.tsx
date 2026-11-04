import React, { createContext, useContext, useState, ReactNode } from 'react';
import {
  CourseData,
  StudentRosterItem,
  AssessmentItem,
  BookletQueueItem,
  INITIAL_COURSES,
  INITIAL_ROSTER,
  INITIAL_ASSESSMENT,
  INITIAL_BOOKLETS,
} from '../data/portalMockData';
import { mockInquiriesData } from '../data/mockAppData';
import { InquiryRead } from '../types/inquiry';
import { ApprovedMark } from '../types/evaluation';

export type UserRole = 'TEACHER' | 'STUDENT' | 'ADMIN';
export type TeacherTab = 'courses' | 'rubric' | 'intake' | 'queue' | 'workbench' | 'inbox' | 'analytics';
export type StudentTab = 'student_portal' | 'student_inquiries';
export type ActiveTab = TeacherTab | StudentTab;

export interface ToastMessage {
  id: string;
  type: 'success' | 'info' | 'warning' | 'error';
  message: string;
}

interface AppContextType {
  role: UserRole;
  setRole: (role: UserRole) => void;
  activeTab: ActiveTab;
  setActiveTab: (tab: ActiveTab) => void;
  isLiveMode: boolean;
  setIsLiveMode: (live: boolean) => void;
  
  // Courses & Rosters (Phase 2)
  courses: CourseData[];
  selectedCourseId: string;
  setSelectedCourseId: (id: string) => void;
  addCourse: (course: Omit<CourseData, 'id' | 'enrolled_students_count' | 'assessments_count'>) => void;
  roster: StudentRosterItem[];
  addStudentToRoster: (student: Omit<StudentRosterItem, 'id'>) => void;
  bulkImportRoster: (students: Omit<StudentRosterItem, 'id'>[]) => void;
  
  // Assessment & Rubrics (Phase 2)
  assessment: AssessmentItem;
  updateAssessmentQuestions: (questions: AssessmentItem['questions']) => void;
  
  // Booklet Queue & Workbench (Phase 3 & 4)
  booklets: BookletQueueItem[];
  activeBookletId: string;
  setActiveBookletId: (id: string) => void;
  activeBooklet: BookletQueueItem | undefined;
  approveBookletInQueue: (bookletId: string) => void;
  overrideScoreInQueue: (bookletId: string, questionId: string, criterionId: string, newScore: number) => void;
  addBookletsToQueue: (newItems: BookletQueueItem[]) => void;
  
  // Inquiries (Phase 5)
  inquiries: InquiryRead[];
  submitStudentInquiry: (inquiry: { question_id: string; question_number: number; student_note: string; max_marks: number; current_score: number }) => void;
  resolveTeacherInquiry: (inquiryId: string, action: 'ACCEPT' | 'DISMISS', newScore?: number, remarks?: string) => void;
  
  // Student Session
  studentRoll: string;
  setStudentRoll: (roll: string) => void;
  
  // Toast notifications
  toasts: ToastMessage[];
  addToast: (type: ToastMessage['type'], message: string) => void;
  removeToast: (id: string) => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [role, setRoleState] = useState<UserRole>('TEACHER');
  const [activeTab, setActiveTabState] = useState<ActiveTab>('courses');
  const [isLiveMode, setIsLiveMode] = useState<boolean>(false);
  
  // Courses state
  const [courses, setCourses] = useState<CourseData[]>(INITIAL_COURSES);
  const [selectedCourseId, setSelectedCourseId] = useState<string>(INITIAL_COURSES[0].id);
  const [roster, setRoster] = useState<StudentRosterItem[]>(INITIAL_ROSTER);
  
  // Assessment state
  const [assessment, setAssessment] = useState<AssessmentItem>(INITIAL_ASSESSMENT);
  
  // Booklets state
  const [booklets, setBooklets] = useState<BookletQueueItem[]>(INITIAL_BOOKLETS);
  const [activeBookletId, setActiveBookletId] = useState<string>(INITIAL_BOOKLETS[0].id);
  
  // Inquiries state
  const [inquiries, setInquiries] = useState<InquiryRead[]>(mockInquiriesData);
  
  // Student roll
  const [studentRoll, setStudentRoll] = useState<string>('21CS042');
  
  // Toasts
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const addToast = (type: ToastMessage['type'], message: string) => {
    const id = `toast-${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  };

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const setRole = (newRole: UserRole) => {
    setRoleState(newRole);
    if (newRole === 'STUDENT') {
      setActiveTabState('student_portal');
      addToast('info', 'Switched to Student Perspective (Roll: 21CS042)');
    } else {
      setActiveTabState('courses');
      addToast('info', 'Switched to Teacher / Evaluator Perspective');
    }
  };

  const setActiveTab = (tab: ActiveTab) => {
    setActiveTabState(tab);
  };

  const addCourse = (course: Omit<CourseData, 'id' | 'enrolled_students_count' | 'assessments_count'>) => {
    const newCourse: CourseData = {
      ...course,
      id: `c-${Date.now()}`,
      enrolled_students_count: 0,
      assessments_count: 0,
    };
    setCourses((prev) => [newCourse, ...prev]);
    setSelectedCourseId(newCourse.id);
    addToast('success', `Course "${course.code} - ${course.name}" created successfully.`);
  };

  const addStudentToRoster = (student: Omit<StudentRosterItem, 'id'>) => {
    const newStudent: StudentRosterItem = {
      ...student,
      id: `s-${Date.now()}`,
    };
    setRoster((prev) => [newStudent, ...prev]);
    setCourses((prev) =>
      prev.map((c) =>
        c.id === selectedCourseId
          ? { ...c, enrolled_students_count: c.enrolled_students_count + 1 }
          : c
      )
    );
    addToast('success', `Student ${student.name} (${student.roll_number}) enrolled in course.`);
  };

  const bulkImportRoster = (students: Omit<StudentRosterItem, 'id'>[]) => {
    const newStudents: StudentRosterItem[] = students.map((s, idx) => ({
      ...s,
      id: `s-bulk-${Date.now()}-${idx}`,
    }));
    setRoster((prev) => [...newStudents, ...prev]);
    setCourses((prev) =>
      prev.map((c) =>
        c.id === selectedCourseId
          ? { ...c, enrolled_students_count: c.enrolled_students_count + newStudents.length }
          : c
      )
    );
    addToast('success', `Imported ${newStudents.length} students from CSV roster.`);
  };

  const updateAssessmentQuestions = (questions: AssessmentItem['questions']) => {
    const totalMarks = questions.reduce((sum, q) => sum + q.max_marks, 0);
    setAssessment((prev) => ({
      ...prev,
      questions,
      total_marks: totalMarks,
    }));
    addToast('success', 'Rubric & questions updated with NBA/NAAC tags.');
  };

  const approveBookletInQueue = (bookletId: string) => {
    setBooklets((prev) =>
      prev.map((b) => {
        if (b.id !== bookletId) return b;
        const newApprovedMarks: ApprovedMark[] = b.evaluation_data.questions.map((q) => ({
          id: `am-${q.id}-${Date.now()}`,
          booklet_id: bookletId,
          question_id: q.id,
          evaluator_id: 'prof-sharma',
          final_score: q.rubric_criteria.reduce((s, c) => s + Number(c.marks), 0),
          teacher_feedback: 'Approved by evaluator.',
          approved_at: new Date().toISOString(),
          evaluator_name: 'Prof. Sharma',
        }));

        return {
          ...b,
          status: 'APPROVED',
          evaluation_data: {
            ...b.evaluation_data,
            booklet: {
              ...b.evaluation_data.booklet,
              triage_status: 'APPROVED',
            },
            approved_marks: newApprovedMarks,
          },
        };
      })
    );
    addToast('success', `Booklet for ${booklets.find((b) => b.id === bookletId)?.roll_number || 'student'} approved.`);
  };

  const overrideScoreInQueue = (
    bookletId: string,
    questionId: string,
    criterionId: string,
    newScore: number
  ) => {
    setBooklets((prev) =>
      prev.map((b) => {
        if (b.id !== bookletId) return b;
        const updatedQuestions = b.evaluation_data.questions.map((q) => {
          if (q.id !== questionId) return q;
          const updatedCriteria = q.rubric_criteria.map((c) =>
            c.id === criterionId ? { ...c, marks: newScore } : c
          );
          return {
            ...q,
            rubric_criteria: updatedCriteria,
          };
        });
        return {
          ...b,
          evaluation_data: {
            ...b.evaluation_data,
            questions: updatedQuestions,
          },
        };
      })
    );
  };

  const addBookletsToQueue = (newItems: BookletQueueItem[]) => {
    setBooklets((prev) => [...newItems, ...prev]);
    addToast('success', `Added ${newItems.length} student answer booklets to evaluation queue.`);
  };

  const submitStudentInquiry = (inquiry: {
    question_id: string;
    question_number: number;
    student_note: string;
    max_marks: number;
    current_score: number;
  }) => {
    const newInquiry: InquiryRead = {
      id: `inq-${Date.now()}`,
      approved_mark_id: `mark-${inquiry.question_id}`,
      student_id: 's1',
      student_name: 'Amit Patel',
      student_roll_number: studentRoll,
      student_email: 'amit.patel@college.edu',
      question_id: inquiry.question_id,
      question_number: inquiry.question_number,
      max_marks: inquiry.max_marks,
      current_score: inquiry.current_score,
      student_note: inquiry.student_note,
      status: 'OPEN',
      teacher_response: null,
      resolved_at: null,
      created_at: new Date().toISOString(),
      assessment_title: assessment.title,
    };
    setInquiries((prev) => [newInquiry, ...prev]);
    addToast('success', `Clarification inquiry for Question ${inquiry.question_number} submitted to teacher.`);
  };

  const resolveTeacherInquiry = (
    inquiryId: string,
    action: 'ACCEPT' | 'DISMISS',
    newScore?: number,
    remarks?: string
  ) => {
    setInquiries((prev) =>
      prev.map((inq) => {
        if (inq.id !== inquiryId) return inq;
        return {
          ...inq,
          status: 'RESOLVED',
          teacher_response: remarks || (action === 'ACCEPT' ? 'Score adjusted after manual re-evaluation.' : 'Dismissed after review.'),
          resolved_at: new Date().toISOString(),
          current_score: action === 'ACCEPT' && newScore !== undefined ? newScore : inq.current_score,
        };
      })
    );
    addToast(
      action === 'ACCEPT' ? 'success' : 'info',
      `Inquiry ${action === 'ACCEPT' ? 'accepted and score updated' : 'dismissed with remarks'}.`
    );
  };

  const activeBooklet = booklets.find((b) => b.id === activeBookletId) || booklets[0];

  return (
    <AppContext.Provider
      value={{
        role,
        setRole,
        activeTab,
        setActiveTab,
        isLiveMode,
        setIsLiveMode,
        courses,
        selectedCourseId,
        setSelectedCourseId,
        addCourse,
        roster,
        addStudentToRoster,
        bulkImportRoster,
        assessment,
        updateAssessmentQuestions,
        booklets,
        activeBookletId,
        setActiveBookletId,
        activeBooklet,
        approveBookletInQueue,
        overrideScoreInQueue,
        addBookletsToQueue,
        inquiries,
        submitStudentInquiry,
        resolveTeacherInquiry,
        studentRoll,
        setStudentRoll,
        toasts,
        addToast,
        removeToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
};
