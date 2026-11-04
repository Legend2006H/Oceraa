/**
 * Oceraa OpenAPI Unified REST & Stream Client
 * Connects Frontend seamlessly with the FastAPI backend modular monolith.
 */

export interface AuthUser {
  id: string;
  institution_id: string;
  email: string;
  full_name: string;
  role: 'INSTITUTION_ADMIN' | 'TEACHER' | 'STUDENT';
  roll_number?: string | null;
  phone?: string | null;
  is_active: boolean;
  created_at?: string;
}

export interface AuthState {
  token: string | null;
  user: AuthUser | null;
  role: 'INSTITUTION_ADMIN' | 'TEACHER' | 'STUDENT';
}

const TOKEN_KEY = 'oceraa_auth_token';
const USER_KEY = 'oceraa_auth_user';

export function getStoredAuth(): { token: string | null; user: AuthUser | null } {
  try {
    const token = localStorage.getItem(TOKEN_KEY);
    const userStr = localStorage.getItem(USER_KEY);
    const user = userStr ? JSON.parse(userStr) : null;
    return { token, user };
  } catch {
    return { token: null, user: null };
  }
}

export function saveStoredAuth(token: string, user: AuthUser): void {
  try {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  } catch {
    // ignore
  }
}

export function clearStoredAuth(): void {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  } catch {
    // ignore
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {},
  explicitToken?: string | null
): Promise<T> {
  const { token } = getStoredAuth();
  const activeToken = explicitToken !== undefined ? explicitToken : token;

  const headers = new Headers(options.headers || {});
  if (activeToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${activeToken}`);
  }

  // Set default JSON Content-Type if body is string and header not present
  if (
    options.body &&
    typeof options.body === 'string' &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }

  const url = path.startsWith('/api') ? path : `/api/v1${path.startsWith('/') ? '' : '/'}${path}`;
  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorDetail = `Request failed with status ${response.status}`;
    try {
      const errJson = await response.json();
      if (typeof errJson.detail === 'string') {
        errorDetail = errJson.detail;
      } else if (Array.isArray(errJson.detail)) {
        errorDetail = errJson.detail.map((e: any) => e.msg || JSON.stringify(e)).join(', ');
      } else if (errJson.message) {
        errorDetail = errJson.message;
      }
    } catch {
      // ignore
    }
    throw new Error(errorDetail);
  }

  // Handle file blob responses (Excel, PDF, Octet-stream)
  const contentType = response.headers.get('content-type') || '';
  if (
    contentType.includes('application/octet-stream') ||
    contentType.includes('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet') ||
    contentType.includes('application/pdf')
  ) {
    return (await response.blob()) as unknown as T;
  }

  if (response.status === 204) {
    return {} as T;
  }

  return response.json();
}

// -------------------------------------------------------------
// Typed API Services
// -------------------------------------------------------------

export const authApi = {
  async loginTeacher(email: string, password: string) {
    const res = await apiRequest<{ access_token: string; token_type: string; user: AuthUser }>(
      '/auth/login',
      {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      }
    );
    saveStoredAuth(res.access_token, res.user);
    return res;
  },

  async requestStudentOtp(phone: string) {
    return apiRequest<{ message: string; challenge_id: string }>(
      '/auth/request-otp',
      {
        method: 'POST',
        body: JSON.stringify({ phone }),
      }
    );
  },

  async verifyStudentOtp(phone: string, otp: string) {
    const res = await apiRequest<{ access_token: string; token_type: string; user: AuthUser }>(
      '/auth/verify-otp',
      {
        method: 'POST',
        body: JSON.stringify({ phone, otp }),
      }
    );
    saveStoredAuth(res.access_token, res.user);
    return res;
  },

  async getMe() {
    return apiRequest<AuthUser>('/auth/me');
  },

  async getUsers() {
    return apiRequest<AuthUser[]>('/auth/users');
  },

  async createUser(userData: {
    email: string;
    full_name: string;
    role: 'INSTITUTION_ADMIN' | 'TEACHER' | 'STUDENT';
    roll_number?: string;
    phone?: string;
    password?: string;
  }) {
    return apiRequest<AuthUser>('/auth/users', {
      method: 'POST',
      body: JSON.stringify(userData),
    });
  },

  logout() {
    clearStoredAuth();
  },
};

export const coursesApi = {
  async list() {
    return apiRequest<any[]>('/courses');
  },

  async get(id: string) {
    return apiRequest<any>(`/courses/${id}`);
  },

  async create(data: { name: string; code: string; semester: string; academic_year: string }) {
    return apiRequest<any>('/courses', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getStudents(courseId: string) {
    return apiRequest<any[]>(`/courses/${courseId}/students`);
  },

  async addStudent(courseId: string, student: { name: string; roll_number: string; email: string; phone?: string }) {
    return apiRequest<any>(`/courses/${courseId}/students`, {
      method: 'POST',
      body: JSON.stringify(student),
    });
  },

  async importCsv(courseId: string, csvContent: string) {
    const formData = new FormData();
    const blob = new Blob([csvContent], { type: 'text/csv' });
    formData.append('file', blob, 'roster.csv');
    return apiRequest<any>(`/courses/${courseId}/students/import-csv`, {
      method: 'POST',
      body: formData,
    });
  },
};

export const assessmentsApi = {
  async list(courseId?: string) {
    const path = courseId ? `/assessments?course_id=${encodeURIComponent(courseId)}` : '/assessments';
    return apiRequest<any[]>(path);
  },

  async get(id: string) {
    return apiRequest<any>(`/assessments/${id}`);
  },

  async create(data: {
    course_id: string;
    title: string;
    assessment_type: string;
    max_score?: number;
    total_marks?: number;
    questions?: any[];
  }) {
    return apiRequest<any>('/assessments', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getTriage(id: string) {
    return apiRequest<any>(`/assessments/${id}/triage`);
  },

  async uploadScans(id: string, files: File[]) {
    const formData = new FormData();
    for (const f of files) {
      formData.append('files', f);
    }
    return apiRequest<any>(`/assessments/${id}/upload-scans`, {
      method: 'POST',
      body: formData,
    });
  },

  async finalizeBatch(id: string) {
    return apiRequest<any>(`/assessments/${id}/finalize-batch`, {
      method: 'POST',
    });
  },

  async sendReports(id: string) {
    return apiRequest<any>(`/assessments/${id}/send-reports`, {
      method: 'POST',
    });
  },

  async getAnalytics(id: string) {
    return apiRequest<any>(`/assessments/${id}/analytics`);
  },

  async exportNba(id: string) {
    return apiRequest<Blob>(`/assessments/${id}/export-nba`);
  },
};

export const bookletsApi = {
  async list(assessmentId?: string) {
    const path = assessmentId ? `/booklets?assessment_id=${encodeURIComponent(assessmentId)}` : '/booklets';
    return apiRequest<any[]>(path);
  },

  async getEvaluation(id: string) {
    return apiRequest<any>(`/booklets/${id}/evaluation`);
  },

  async overrideMark(bookletId: string, data: {
    question_id: string;
    criterion_id?: string;
    score: number;
    change_reason?: string;
    teacher_feedback?: string;
  }) {
    return apiRequest<any>(`/booklets/${bookletId}/marks`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async approve(bookletId: string, force: boolean = true) {
    return apiRequest<any[]>(`/booklets/${bookletId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ force }),
    });
  },

  async realign(bookletId: string, studentId: string) {
    return apiRequest<any>(`/booklets/${bookletId}/realign`, {
      method: 'PATCH',
      body: JSON.stringify({ student_id: studentId }),
    });
  },
};

export const inquiriesApi = {
  async listForAssessment(assessmentId: string, status?: string) {
    const q = status ? `?status=${encodeURIComponent(status)}` : '';
    return apiRequest<any[]>(`/assessments/${assessmentId}/inquiries${q}`);
  },

  async accept(assessmentId: string, inquiryId: string, newScore: number, remarks: string) {
    return apiRequest<any>(`/assessments/${assessmentId}/inquiries/${inquiryId}/accept`, {
      method: 'POST',
      body: JSON.stringify({
        new_score: newScore,
        teacher_remarks: remarks,
      }),
    });
  },

  async dismiss(assessmentId: string, inquiryId: string, remarks: string) {
    return apiRequest<any>(`/assessments/${assessmentId}/inquiries/${inquiryId}/dismiss`, {
      method: 'POST',
      body: JSON.stringify({
        dismissal_reason: remarks,
      }),
    });
  },
};

export const studentApi = {
  async getCourses() {
    return apiRequest<any[]>('/student/courses');
  },

  async getAssessments() {
    return apiRequest<any[]>('/student/assessments');
  },

  async getMarksheet(assessmentId: string) {
    return apiRequest<any>(`/student/assessments/${assessmentId}/marksheet`);
  },

  async getInquiries() {
    return apiRequest<any[]>('/student/inquiries');
  },

  async submitInquiry(data: {
    approved_mark_id: string;
    student_note: string;
  }) {
    return apiRequest<any>('/student/inquiries', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
};
