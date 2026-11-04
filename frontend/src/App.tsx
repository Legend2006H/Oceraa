import React from 'react';
import {
  BookOpen,
  FileCode,
  Layers,
  FileEdit,
  Inbox,
  BarChart3,
  GraduationCap,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Info,
  X,
  Building,
  UserCheck,
  LogOut,
  LogIn,
  Sliders,
} from 'lucide-react';
import { AppProvider, useApp } from './context/AppContext';
import { CourseManagement } from './components/Courses/CourseManagement';
import { RubricBuilder } from './components/Rubrics/RubricBuilder';
import { BookletQueue } from './components/Intake/BookletQueue';
import { WorkbenchWrapper } from './components/EvaluationWorkbench/WorkbenchWrapper';
import { TeacherInboxWrapper } from './components/TeacherInbox/TeacherInboxWrapper';
import { StudentPortalView } from './components/StudentPortal/StudentPortalView';
import { NbaAnalyticsView } from './components/Analytics/NbaAnalyticsView';
import { AdminPortalView } from './components/Admin/AdminPortalView';
import { AuthModal } from './components/Auth/AuthModal';

const MainShell: React.FC = () => {
  const {
    role,
    setRole,
    activeTab,
    setActiveTab,
    isLiveMode,
    setIsLiveMode,
    assessment,
    inquiries,
    booklets,
    toasts,
    removeToast,
    currentUser,
    isAuthModalOpen,
    setIsAuthModalOpen,
    logout,
  } = useApp();

  const openInquiriesCount = inquiries.filter((inq) => inq.status === 'OPEN').length;
  const pendingReviewBookletsCount = booklets.filter((b) => b.status === 'READY_FOR_REVIEW').length;

  return (
    <div className="flex flex-col w-full h-screen bg-[#0B0F19] text-[#F8FAFC] overflow-hidden select-none font-sans">
      {/* Top Application Header / Global Navbar */}
      <header className="h-14 bg-[#0F172A] border-b border-[#1E293B] px-4 flex items-center justify-between shrink-0 z-50">
        {/* Brand & Assessment Context */}
        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-[#2563EB] to-[#38BDF8] flex items-center justify-center font-bold font-mono text-white shadow-lg shadow-sky-500/20">
              O
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <span className="font-bold text-sm tracking-tight text-white">Oceraa</span>
                <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-sky-500/20 text-[#38BDF8] border border-sky-500/30">
                  AI Assessment Copilot
                </span>
              </div>
              <p className="text-[11px] text-[#94A3B8] font-mono truncate max-w-xs flex items-center space-x-1">
                <Building size={11} className="text-[#64748B]" />
                <span>Apex Institute of Technology</span>
              </p>
            </div>
          </div>

          <div className="hidden lg:block h-5 w-px bg-[#1E293B]" />

          {/* Active Assessment Chip */}
          <div className="hidden lg:flex items-center space-x-2 px-2.5 py-1 rounded-md bg-[#0B0F19] border border-[#1E293B] text-xs font-mono">
            <span className="text-[#38BDF8] font-semibold">{assessment.course_code || 'CS201'}</span>
            <span className="text-[#64748B]">•</span>
            <span className="text-[#94A3B8] truncate max-w-sm">{assessment.title}</span>
            <span className={`ml-2 px-1.5 py-0.2 rounded text-[10px] font-semibold ${
              assessment.status === 'PUBLISHED'
                ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                : assessment.status === 'REVIEW_READY'
                ? 'bg-sky-500/20 text-sky-300 border border-sky-500/30'
                : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
            }`}>
              {assessment.status}
            </span>
          </div>
        </div>

        {/* Right Controls: Role Switcher & Environment Toggle */}
        <div className="flex items-center space-x-3 text-xs">
          {/* Role Switcher */}
          <div className="flex items-center bg-[#0B0F19] p-1 rounded-lg border border-[#1E293B]">
            <button
              type="button"
              onClick={() => setRole('TEACHER')}
              className={`flex items-center space-x-1.5 px-3 py-1 rounded-md text-xs font-medium transition ${
                role === 'TEACHER'
                  ? 'bg-[#2563EB] text-white shadow-md'
                  : 'text-[#94A3B8] hover:text-white'
              }`}
            >
              <ShieldCheck size={13} />
              <span>Teacher</span>
            </button>
            <button
              type="button"
              onClick={() => setRole('STUDENT')}
              className={`flex items-center space-x-1.5 px-3 py-1 rounded-md text-xs font-medium transition ${
                role === 'STUDENT'
                  ? 'bg-[#2563EB] text-white shadow-md'
                  : 'text-[#94A3B8] hover:text-white'
              }`}
            >
              <GraduationCap size={13} />
              <span>Student</span>
            </button>
            <button
              type="button"
              onClick={() => setRole('ADMIN')}
              className={`flex items-center space-x-1.5 px-3 py-1 rounded-md text-xs font-medium transition ${
                role === 'ADMIN'
                  ? 'bg-[#2563EB] text-white shadow-md'
                  : 'text-[#94A3B8] hover:text-white'
              }`}
            >
              <Sliders size={13} />
              <span>Admin</span>
            </button>
          </div>

          {/* User Profile / Auth Button */}
          {currentUser ? (
            <div className="flex items-center space-x-2 bg-[#0B0F19] border border-[#1E293B] px-2.5 py-1 rounded-lg">
              <UserCheck size={13} className="text-emerald-400" />
              <div className="flex flex-col text-left">
                <span className="text-[11px] font-medium text-white leading-tight">
                  {currentUser.full_name}
                </span>
                <span className="text-[9px] text-[#64748B] font-mono leading-tight">
                  {currentUser.role}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setIsAuthModalOpen(true)}
                className="text-[10px] text-[#38BDF8] hover:underline ml-1"
                title="Switch Account"
              >
                Switch
              </button>
              <button
                type="button"
                onClick={logout}
                className="text-[#64748B] hover:text-rose-400 ml-1 transition"
                title="Sign Out"
              >
                <LogOut size={12} />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setIsAuthModalOpen(true)}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-[#2563EB]/20 border border-[#2563EB]/40 text-[#38BDF8] hover:bg-[#2563EB]/30 transition"
            >
              <LogIn size={13} />
              <span>Sign In / Auth</span>
            </button>
          )}

          {/* Live vs Demo Toggle */}
          <button
            type="button"
            onClick={() => setIsLiveMode(!isLiveMode)}
            className={`px-2.5 py-1 rounded-md text-[11px] font-mono border transition ${
              isLiveMode
                ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                : 'bg-amber-500/20 border-amber-500/40 text-amber-300'
            }`}
            title="Toggle between Live API and Preloaded Assessment Dataset"
          >
            {isLiveMode ? '● Live API' : '○ Offline Demo'}
          </button>
        </div>
      </header>

      {/* Main Body with Sidebar & Content */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left Sidebar Navigation */}
        <aside className="w-56 bg-[#0F172A] border-r border-[#1E293B] flex flex-col justify-between shrink-0 select-none">
          {/* Navigation Links */}
          <div className="p-3 space-y-1">
            {role === 'TEACHER' && (
              <>
                <div className="px-3 py-2 text-[10px] font-mono uppercase tracking-wider text-[#64748B]">
                  Academic Workflow
                </div>

                <button
                  type="button"
                  onClick={() => setActiveTab('courses')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'courses'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <BookOpen size={15} />
                    <span>Courses & Rosters</span>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('rubric')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'rubric'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <FileCode size={15} />
                    <span>Rubric Builder</span>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('queue')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'queue'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <Layers size={15} />
                    <span>Booklet Intake & Queue</span>
                  </div>
                  {pendingReviewBookletsCount > 0 && (
                    <span className="w-4 h-4 rounded-full bg-amber-500/20 text-amber-300 text-[10px] flex items-center justify-center font-mono">
                      {pendingReviewBookletsCount}
                    </span>
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('workbench')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'workbench'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <FileEdit size={15} />
                    <span>Evaluation Workbench</span>
                  </div>
                </button>

                <div className="pt-3 px-3 py-2 text-[10px] font-mono uppercase tracking-wider text-[#64748B]">
                  Feedback & Attainment
                </div>

                <button
                  type="button"
                  onClick={() => setActiveTab('inbox')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'inbox'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <Inbox size={15} />
                    <span>Teacher Inbox</span>
                  </div>
                  {openInquiriesCount > 0 && (
                    <span className="w-4 h-4 rounded-full bg-amber-500/20 text-amber-300 text-[10px] flex items-center justify-center font-mono">
                      {openInquiriesCount}
                    </span>
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('analytics')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'analytics'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <BarChart3 size={15} />
                    <span>NBA/NAAC Attainment</span>
                  </div>
                </button>
              </>
            )}

            {role === 'STUDENT' && (
              <>
                <div className="px-3 py-2 text-[10px] font-mono uppercase tracking-wider text-[#64748B]">
                  Student Perspectives
                </div>

                <button
                  type="button"
                  onClick={() => setActiveTab('student_portal')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'student_portal'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <GraduationCap size={15} />
                    <span>Marksheet & Booklet</span>
                  </div>
                </button>
              </>
            )}

            {role === 'ADMIN' && (
              <>
                <div className="px-3 py-2 text-[10px] font-mono uppercase tracking-wider text-[#64748B]">
                  Institutional Admin
                </div>

                <button
                  type="button"
                  onClick={() => setActiveTab('admin')}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition ${
                    activeTab === 'admin'
                      ? 'bg-[#2563EB] text-white shadow-md'
                      : 'text-[#94A3B8] hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  <div className="flex items-center space-x-2.5">
                    <Sliders size={15} />
                    <span>Governance & Users</span>
                  </div>
                </button>
              </>
            )}
          </div>

          {/* Sidebar Footer info */}
          <div className="p-3 border-t border-[#1E293B] text-[11px] font-mono text-[#64748B] space-y-1">
            <div className="flex items-center justify-between text-white">
              <span>Oceraa Core</span>
              <span className="text-[#38BDF8]">v2.4-airgap</span>
            </div>
            <p className="text-[10px] text-[#475569]">Zero Data Egress Active</p>
          </div>
        </aside>

        {/* Dynamic Viewport */}
        <main className="flex-1 overflow-hidden relative">
          {activeTab === 'courses' && <CourseManagement />}
          {activeTab === 'rubric' && <RubricBuilder />}
          {activeTab === 'queue' && <BookletQueue />}
          {activeTab === 'workbench' && <WorkbenchWrapper />}
          {activeTab === 'inbox' && <TeacherInboxWrapper />}
          {activeTab === 'analytics' && <NbaAnalyticsView />}
          {activeTab === 'student_portal' && <StudentPortalView />}
          {activeTab === 'admin' && <AdminPortalView />}
        </main>
      </div>

      {/* Auth Modal */}
      <AuthModal isOpen={isAuthModalOpen} onClose={() => setIsAuthModalOpen(false)} />

      {/* Floating Global Toasts */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col space-y-2 pointer-events-none">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`pointer-events-auto flex items-center justify-between space-x-3 px-4 py-2.5 rounded-lg shadow-2xl border text-xs font-sans transition-all animate-in slide-in-from-bottom duration-200 ${
              toast.type === 'success'
                ? 'bg-[#0F172A] border-emerald-500/40 text-emerald-300'
                : toast.type === 'warning'
                ? 'bg-[#0F172A] border-amber-500/40 text-amber-300'
                : toast.type === 'error'
                ? 'bg-[#0F172A] border-rose-500/40 text-rose-300'
                : 'bg-[#0F172A] border-sky-500/40 text-[#38BDF8]'
            }`}
          >
            <div className="flex items-center space-x-2">
              {toast.type === 'success' && <CheckCircle2 size={15} className="text-emerald-400" />}
              {toast.type === 'warning' && <AlertCircle size={15} className="text-amber-400" />}
              {toast.type === 'error' && <AlertCircle size={15} className="text-rose-400" />}
              {toast.type === 'info' && <Info size={15} className="text-[#38BDF8]" />}
              <span className="font-medium text-white">{toast.message}</span>
            </div>
            <button
              type="button"
              onClick={() => removeToast(toast.id)}
              className="text-[#64748B] hover:text-white ml-2"
            >
              <X size={13} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <AppProvider>
      <MainShell />
    </AppProvider>
  );
};
