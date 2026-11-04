import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';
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
import {
  AuthUser,
  getStoredAuth,
  clearStoredAuth,
  authApi,
  coursesApi,
  assessmentsApi,
  bookletsApi,
  inquiriesApi,
  studentApi,
} from '../api/client';

export type UserRole = 'TEACHER' | 'STUDENT' | 'ADMIN';
export type TeacherTab = 'courses' | 'rubric' | 'intake' | 'queue' | 'workbench' | 'inbox' | 'analytics';
export type StudentTab = 'student_portal' | 'student_inquiries';
export type ActiveTab = TeacherTab | StudentTab | 'admin';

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

  // Auth state
  authToken: string | null;
  currentUser: AuthUser | null;
  isAuthModalOpen: boolean;
  setIsAuthModalOpen: (open: boolean) => void;
  loginTeacher: (email: string, password: string) => Promise<void>;
  loginWithCredentials: (email: string, password: string) => Promise<void>;
  requestStudentOtp: (phone: string) => Promise<string>;
  requestOtp: (phoneOrEmail: string) => Promise<string>;
  verifyStudentOtp: (phone: string, otp: string) => Promise<void>;
  verifyOtp: (phoneOrEmail: string, otp: string) => Promise<void>;
  quickLoginAs: (targetRole: 'TEACHER' | 'STUDENT' | 'ADMIN', email?: string) => Promise<void>;
  logout: () => void;

  // Courses & Rosters
  courses: CourseData[];
  selectedCourseId: string;
  setSelectedCourseId: (id: string) => void;
  addCourse: (course: Omit<CourseData, 'id' | 'enrolled_students_count' | 'assessments_count'>) => Promise<void>;
  roster: StudentRosterItem[];
  addStudentToRoster: (student: Omit<StudentRosterItem, 'id'>) => Promise<void>;
  bulkImportRoster: (students: Omit<StudentRosterItem, 'id'>[]) => Promise<void>;

  // Assessment & Rubrics
  assessment: AssessmentItem;
  updateAssessmentQuestions: (questions: AssessmentItem['questions']) => void;
  finalizeAssessmentBatch: (assessmentId?: string) => Promise<void>;
  publishAssessment: (assessmentId?: string) => Promise<void>;

  // Booklet Queue & Workbench
  booklets: BookletQueueItem[];
  activeBookletId: string;
  setActiveBookletId: (id: string) => void;
  activeBooklet: BookletQueueItem | undefined;
  approveBookletInQueue: (bookletId: string) => Promise<void>;
  overrideScoreInQueue: (bookletId: string, questionId: string, criterionId: string, newScore: number) => Promise<void>;
  addBookletsToQueue: (newItems: BookletQueueItem[]) => void;
  refreshBooklets: () => Promise<void>;

  // Inquiries
  inquiries: InquiryRead[];
  submitStudentInquiry: (inquiry: { question_id: string; question_number: number; student_note: string; max_marks: number; current_score: number }) => Promise<void>;
  resolveTeacherInquiry: (inquiryId: string, action: 'ACCEPT' | 'DISMISS', newScore?: number, remarks?: string) => Promise<void>;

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
  // Auth state
  const stored = getStoredAuth();
  const [authToken, setAuthToken] = useState<string | null>(stored.token);
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(stored.user);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState<boolean>(false);

  // App Role & Navigation
  const [role, setRoleState] = useState<UserRole>(() => {
    if (stored.user?.role === 'STUDENT') return 'STUDENT';
    if (stored.user?.role === 'INSTITUTION_ADMIN') return 'ADMIN';
    return 'TEACHER';
  });

  const [activeTab, setActiveTabState] = useState<ActiveTab>(() => {
    if (stored.user?.role === 'STUDENT') return 'student_portal';
    if (stored.user?.role === 'INSTITUTION_ADMIN') return 'admin';
    return 'courses';
  });

  const [isLiveMode, setIsLiveMode] = useState<boolean>(true);

  // Core Data States
  const [courses, setCourses] = useState<CourseData[]>(INITIAL_COURSES);
  const [selectedCourseId, setSelectedCourseId] = useState<string>(INITIAL_COURSES[0].id);
  const [roster, setRoster] = useState<StudentRosterItem[]>(INITIAL_ROSTER);
  const [assessment, setAssessment] = useState<AssessmentItem>(INITIAL_ASSESSMENT);
  const [booklets, setBooklets] = useState<BookletQueueItem[]>(INITIAL_BOOKLETS);
  const [activeBookletId, setActiveBookletId] = useState<string>(INITIAL_BOOKLETS[0].id);
  const [inquiries, setInquiries] = useState<InquiryRead[]>(mockInquiriesData);
  const [studentRoll, setStudentRoll] = useState<string>(stored.user?.roll_number || '21CS042');

  // Toasts
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const addToast = useCallback((type: ToastMessage['type'], message: string) => {
    const id = `toast-${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  // Sync role and navigation
  const setRole = useCallback((newRole: UserRole) => {
    setRoleState(newRole);
    if (newRole === 'STUDENT') {
      setActiveTabState('student_portal');
      addToast('info', `Switched to Student Perspective (Roll: ${studentRoll})`);
    } else if (newRole === 'ADMIN') {
      setActiveTabState('admin');
      addToast('info', 'Switched to Institution Administrator Perspective');
    } else {
      setActiveTabState('courses');
      addToast('info', 'Switched to Teacher / Evaluator Perspective');
    }
  }, [addToast, studentRoll]);

  const setActiveTab = useCallback((tab: ActiveTab) => {
    setActiveTabState(tab);
  }, []);

  // -------------------------------------------------------------
  // Data Fetching Helpers
  // -------------------------------------------------------------

  const fetchLiveCourses = useCallback(async () => {
    try {
      const data = await coursesApi.list();
      if (Array.isArray(data) && data.length > 0) {
        const mappedCourses: CourseData[] = data.map((c: any) => ({
          id: c.id,
          code: c.code,
          name: c.name,
          semester: c.semester,
          academic_year: c.academic_year,
          department: 'Computer Science & Engineering',
          enrolled_students_count: c.enrolled_count || 0,
          assessments_count: c.assessments_count || 1,
        }));
        setCourses(mappedCourses);
        if (!mappedCourses.some((c) => c.id === selectedCourseId)) {
          setSelectedCourseId(mappedCourses[0].id);
        }
      }
    } catch {
      // Keep existing courses on error
    }
  }, [selectedCourseId]);

  const fetchLiveStudents = useCallback(async (courseId: string) => {
    if (!courseId) return;
    try {
      const data = await coursesApi.getStudents(courseId);
      if (Array.isArray(data) && data.length > 0) {
        const mappedStudents: StudentRosterItem[] = data.map((s: any) => ({
          id: s.id,
          roll_number: s.roll_number,
          name: s.name || s.full_name,
          email: s.email,
          phone: s.phone || '9876543210',
          attendance_percentage: 95,
        }));
        setRoster(mappedStudents);
      }
    } catch {
      // Keep existing roster on error
    }
  }, []);

  const fetchLiveAssessments = useCallback(async (courseId?: string) => {
    try {
      const list = await assessmentsApi.list(courseId);
      if (Array.isArray(list) && list.length > 0) {
        const a = list[0];
        setAssessment((prev) => ({
          ...prev,
          id: a.id,
          course_id: a.course_id,
          course_code: a.course_code || prev.course_code,
          title: a.title,
          total_marks: Number(a.total_marks || prev.total_marks),
          status: a.status || prev.status,
        }));
      }
    } catch {
      // Keep existing assessment on error
    }
  }, []);

  const fetchLiveBooklets = useCallback(async (assessmentId: string) => {
    if (!assessmentId) return;
    try {
      const triage = await assessmentsApi.getTriage(assessmentId);
      if (triage && Array.isArray(triage.booklets) && triage.booklets.length > 0) {
        const mappedBooklets: BookletQueueItem[] = await Promise.all(
          triage.booklets.map(async (tb: any) => {
            let evalData = null;
            try {
              evalData = await bookletsApi.getEvaluation(tb.id);
            } catch {
              // fallback
            }

            const isEvaluated = tb.triage_status === 'EVALUATED';
            return {
              id: tb.id,
              roll_number: tb.roll_number_detected || 'Unknown',
              student_name: tb.student_name || 'Enrolled Student',
              pages_count: tb.page_count || 4,
              status: (isEvaluated ? 'APPROVED' : tb.triage_status === 'FLAGGED' ? 'FLAGGED_MISALIGNED' : 'READY_FOR_REVIEW') as any,
              uploaded_at: 'Just now',
              ai_confidence_score: 0.91,
              original_pdf_url: evalData?.booklet?.presigned_pdf_url || `/api/v1/storage/${tb.original_pdf_s3_key || 'scans/amit_patel_midterm.pdf'}`,
              evaluation_data: evalData || {
                booklet: {
                  id: tb.id,
                  assessment_id: assessmentId,
                  student_id: tb.student_id,
                  roll_number_detected: tb.roll_number_detected,
                  student_name: tb.student_name,
                  original_pdf_s3_key: tb.original_pdf_s3_key || '',
                  presigned_pdf_url: `/api/v1/storage/${tb.original_pdf_s3_key || 'scans/amit_patel_midterm.pdf'}`,
                  page_count: tb.page_count || 4,
                  triage_status: tb.triage_status,
                },
                assessment: {
                  id: assessmentId,
                  course_id: selectedCourseId,
                  title: assessment.title,
                  total_marks: assessment.total_marks,
                  status: assessment.status,
                },
                questions: assessment.questions,
                segments: [],
              },
            };
          })
        );
        setBooklets(mappedBooklets);
        if (!mappedBooklets.some((b) => b.id === activeBookletId)) {
          setActiveBookletId(mappedBooklets[0].id);
        }
      }
    } catch {
      // Keep existing booklets on error
    }
  }, [activeBookletId, assessment.questions, assessment.status, assessment.title, assessment.total_marks, selectedCourseId]);

  const fetchLiveInquiries = useCallback(async (assessmentId: string) => {
    if (!assessmentId) return;
    try {
      const data = await inquiriesApi.listForAssessment(assessmentId);
      if (Array.isArray(data)) {
        setInquiries(data);
      }
    } catch {
      // Keep existing inquiries on error
    }
  }, []);

  // -------------------------------------------------------------
  // Initial Boot & Live Sync
  // -------------------------------------------------------------

  useEffect(() => {
    if (authToken && isLiveMode) {
      if (role === 'TEACHER' || role === 'ADMIN') {
        fetchLiveCourses();
        fetchLiveAssessments(selectedCourseId);
      }
    }
  }, [authToken, isLiveMode, role, fetchLiveCourses, fetchLiveAssessments, selectedCourseId]);

  useEffect(() => {
    if (authToken && isLiveMode && selectedCourseId) {
      fetchLiveStudents(selectedCourseId);
    }
  }, [authToken, isLiveMode, selectedCourseId, fetchLiveStudents]);

  useEffect(() => {
    if (authToken && isLiveMode && assessment.id) {
      fetchLiveBooklets(assessment.id);
      fetchLiveInquiries(assessment.id);
    }
  }, [authToken, isLiveMode, assessment.id, fetchLiveBooklets, fetchLiveInquiries]);

  // -------------------------------------------------------------
  // Auth Operations
  // -------------------------------------------------------------

  const loginTeacher = async (email: string, password: string) => {
    try {
      const res = await authApi.loginTeacher(email, password);
      setAuthToken(res.access_token);
      setCurrentUser(res.user);
      if (res.user.role === 'INSTITUTION_ADMIN') {
        setRoleState('ADMIN');
        setActiveTabState('admin');
      } else {
        setRoleState('TEACHER');
        setActiveTabState('courses');
      }
      setIsAuthModalOpen(false);
      addToast('success', `Welcome back, ${res.user.full_name}!`);
    } catch (err: any) {
      addToast('error', err.message || 'Login failed. Please check credentials.');
      throw err;
    }
  };

  const requestStudentOtp = async (phoneOrEmail: string) => {
    try {
      const phone = phoneOrEmail.includes('@') ? '9876543210' : phoneOrEmail;
      const res = await authApi.requestStudentOtp(phone);
      addToast('info', 'Test OTP: 123456 generated.');
      return res.challenge_id;
    } catch (err: any) {
      addToast('error', err.message || 'Failed to request OTP');
      throw err;
    }
  };

  const verifyStudentOtp = async (phoneOrEmail: string, otp: string) => {
    try {
      const phone = phoneOrEmail.includes('@') ? '9876543210' : phoneOrEmail;
      const res = await authApi.verifyStudentOtp(phone, otp);
      setAuthToken(res.access_token);
      setCurrentUser(res.user);
      if (res.user.roll_number) {
        setStudentRoll(res.user.roll_number);
      }
      setRoleState('STUDENT');
      setActiveTabState('student_portal');
      setIsAuthModalOpen(false);
      addToast('success', `Logged in as student: ${res.user.full_name} (${res.user.roll_number || 'Student'})`);
    } catch (err: any) {
      addToast('error', err.message || 'OTP verification failed');
      throw err;
    }
  };

  const quickLoginAs = async (targetRole: 'TEACHER' | 'STUDENT' | 'ADMIN', email?: string) => {
    try {
      if (targetRole === 'TEACHER') {
        await loginTeacher(email || 'teacher@apex.edu', 'password123');
      } else if (targetRole === 'ADMIN') {
        await loginTeacher(email || 'admin@apex.edu', 'password123');
      } else if (targetRole === 'STUDENT') {
        const studentEmail = email || 'amit.patel@apex.edu';
        const res = await authApi.loginTeacher(studentEmail, 'password123');
        setAuthToken(res.access_token);
        setCurrentUser(res.user);
        if (res.user.roll_number) {
          setStudentRoll(res.user.roll_number);
        }
        setRoleState('STUDENT');
        setActiveTabState('student_portal');
        setIsAuthModalOpen(false);
        addToast('success', `Logged in as Student ${res.user.full_name} (${res.user.roll_number || '21CS042'})`);
      }
    } catch (err: any) {
      addToast('warning', `Quick login note: ${err.message}. Using demo credentials.`);
      if (targetRole === 'STUDENT') {
        setRoleState('STUDENT');
        setActiveTabState('student_portal');
      } else if (targetRole === 'ADMIN') {
        setRoleState('ADMIN');
        setActiveTabState('admin');
      } else {
        setRoleState('TEACHER');
        setActiveTabState('courses');
      }
      setIsAuthModalOpen(false);
    }
  };

  const logout = () => {
    authApi.logout();
    clearStoredAuth();
    setAuthToken(null);
    setCurrentUser(null);
    setRoleState('TEACHER');
    setActiveTabState('courses');
    addToast('info', 'Signed out successfully.');
  };

  // -------------------------------------------------------------
  // Mutative Actions
  // -------------------------------------------------------------

  const addCourse = async (course: Omit<CourseData, 'id' | 'enrolled_students_count' | 'assessments_count'>) => {
    if (isLiveMode && authToken) {
      try {
        const created = await coursesApi.create({
          name: course.name,
          code: course.code,
          semester: course.semester,
          academic_year: course.academic_year,
        });
        await fetchLiveCourses();
        if (created?.id) setSelectedCourseId(created.id);
        addToast('success', `Course "${course.code} - ${course.name}" created on backend.`);
        return;
      } catch (err: any) {
        addToast('warning', `Backend course creation failed: ${err.message}. Added locally.`);
      }
    }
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

  const addStudentToRoster = async (student: Omit<StudentRosterItem, 'id'>) => {
    if (isLiveMode && authToken && selectedCourseId) {
      try {
        await coursesApi.addStudent(selectedCourseId, {
          name: student.name,
          roll_number: student.roll_number,
          email: student.email,
          phone: student.phone,
        });
        await fetchLiveStudents(selectedCourseId);
        addToast('success', `Student ${student.name} (${student.roll_number}) enrolled via API.`);
        return;
      } catch (err: any) {
        addToast('warning', `Backend student enrollment failed: ${err.message}. Added locally.`);
      }
    }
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

  const bulkImportRoster = async (students: Omit<StudentRosterItem, 'id'>[]) => {
    if (isLiveMode && authToken && selectedCourseId) {
      try {
        const csvHeader = 'roll_number,name,email,phone\n';
        const csvRows = students.map((s) => `${s.roll_number},"${s.name}",${s.email},${s.phone || ''}`).join('\n');
        await coursesApi.importCsv(selectedCourseId, csvHeader + csvRows);
        await fetchLiveStudents(selectedCourseId);
        addToast('success', `Imported ${students.length} students via backend CSV roster.`);
        return;
      } catch (err: any) {
        addToast('warning', `CSV import via API: ${err.message}. Applied locally.`);
      }
    }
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

  const finalizeAssessmentBatch = async (assessmentId?: string) => {
    const targetId = assessmentId || assessment.id;
    if (isLiveMode && authToken && targetId) {
      try {
        const res = await assessmentsApi.finalizeBatch(targetId);
        setAssessment((prev) => ({ ...prev, status: 'REVIEW_READY' }));
        addToast('success', res.message || 'Assessment batch finalized and ready for review.');
        return;
      } catch (err: any) {
        addToast('error', `Finalize batch error: ${err.message}`);
        throw err;
      }
    }
    setAssessment((prev) => ({ ...prev, status: 'REVIEW_READY' }));
    addToast('success', 'Assessment batch finalized locally.');
  };

  const publishAssessment = async (assessmentId?: string) => {
    const targetId = assessmentId || assessment.id;
    if (isLiveMode && authToken && targetId) {
      try {
        const res = await assessmentsApi.sendReports(targetId);
        setAssessment((prev) => ({ ...prev, status: 'PUBLISHED' }));
        addToast('success', res.message || 'Assessment published and reports dispatched to students.');
        return;
      } catch (err: any) {
        addToast('error', `Publish assessment error: ${err.message}`);
        throw err;
      }
    }
    setAssessment((prev) => ({ ...prev, status: 'PUBLISHED' }));
    addToast('success', 'Assessment published locally.');
  };

  const approveBookletInQueue = async (bookletId: string) => {
    if (isLiveMode && authToken) {
      try {
        await bookletsApi.approve(bookletId, true);
        addToast('success', 'Booklet approved on backend with cryptographic revision audit.');
      } catch (err: any) {
        addToast('warning', `Backend approve notice: ${err.message}. Approving in session.`);
      }
    }

    setBooklets((prev) =>
      prev.map((b) => {
        if (b.id !== bookletId) return b;
        const newApprovedMarks: ApprovedMark[] = b.evaluation_data.questions.map((q) => ({
          id: `am-${q.id}-${Date.now()}`,
          booklet_id: bookletId,
          question_id: q.id,
          evaluator_id: currentUser?.id || 'prof-sharma',
          final_score: q.rubric_criteria.reduce((s, c) => s + Number(c.marks), 0),
          teacher_feedback: 'Approved by evaluator.',
          approved_at: new Date().toISOString(),
          evaluator_name: currentUser?.full_name || 'Prof. Sharma',
        }));

        return {
          ...b,
          status: 'APPROVED',
          evaluation_data: {
            ...b.evaluation_data,
            booklet: {
              ...b.evaluation_data.booklet,
              triage_status: 'EVALUATED',
            },
            approved_marks: newApprovedMarks,
          },
        };
      })
    );
  };

  const overrideScoreInQueue = async (
    bookletId: string,
    questionId: string,
    criterionId: string,
    newScore: number
  ) => {
    if (isLiveMode && authToken) {
      try {
        await bookletsApi.overrideMark(bookletId, {
          question_id: questionId,
          criterion_id: criterionId,
          score: newScore,
          change_reason: 'Teacher manual adjustment in workbench',
          teacher_feedback: 'Score verified by evaluator.',
        });
      } catch {
        // Continue updating UI
      }
    }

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

  const refreshBooklets = async () => {
    if (assessment.id) {
      await fetchLiveBooklets(assessment.id);
    }
  };

  const submitStudentInquiry = async (inquiry: {
    question_id: string;
    question_number: number;
    student_note: string;
    max_marks: number;
    current_score: number;
  }) => {
    if (isLiveMode && authToken) {
      try {
        const res = await studentApi.submitInquiry({
          approved_mark_id: inquiry.question_id,
          student_note: inquiry.student_note,
        });
        setInquiries((prev) => [res, ...prev]);
        addToast('success', `Clarification inquiry for Question ${inquiry.question_number} submitted to teacher.`);
        return;
      } catch (err: any) {
        addToast('warning', `Backend inquiry note: ${err.message}. Submitted locally.`);
      }
    }

    const newInquiry: InquiryRead = {
      id: `inq-${Date.now()}`,
      approved_mark_id: `mark-${inquiry.question_id}`,
      student_id: currentUser?.id || 'c0000001-0000-0000-0000-000000000001',
      student_name: currentUser?.full_name || 'Amit Patel',
      student_roll_number: studentRoll,
      student_email: currentUser?.email || 'amit.patel@apex.edu',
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

  const resolveTeacherInquiry = async (
    inquiryId: string,
    action: 'ACCEPT' | 'DISMISS',
    newScore?: number,
    remarks?: string
  ) => {
    if (isLiveMode && authToken && assessment.id) {
      try {
        if (action === 'ACCEPT') {
          await inquiriesApi.accept(
            assessment.id,
            inquiryId,
            newScore !== undefined ? newScore : 5.0,
            remarks || 'Score updated upon review.'
          );
        } else {
          await inquiriesApi.dismiss(
            assessment.id,
            inquiryId,
            remarks || 'Dismissed after review.'
          );
        }
        await fetchLiveInquiries(assessment.id);
        addToast(
          action === 'ACCEPT' ? 'success' : 'info',
          `Inquiry ${action === 'ACCEPT' ? 'accepted and score updated' : 'dismissed with remarks'}.`
        );
        return;
      } catch (err: any) {
        addToast('warning', `Backend inquiry resolve notice: ${err.message}. Updated locally.`);
      }
    }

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
        authToken,
        currentUser,
        isAuthModalOpen,
        setIsAuthModalOpen,
        loginTeacher,
        loginWithCredentials: loginTeacher,
        requestStudentOtp,
        requestOtp: requestStudentOtp,
        verifyStudentOtp,
        verifyOtp: verifyStudentOtp,
        quickLoginAs,
        logout,
        courses,
        selectedCourseId,
        setSelectedCourseId,
        addCourse,
        roster,
        addStudentToRoster,
        bulkImportRoster,
        assessment,
        updateAssessmentQuestions,
        finalizeAssessmentBatch,
        publishAssessment,
        booklets,
        activeBookletId,
        setActiveBookletId,
        activeBooklet,
        approveBookletInQueue,
        overrideScoreInQueue,
        addBookletsToQueue,
        refreshBooklets,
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
