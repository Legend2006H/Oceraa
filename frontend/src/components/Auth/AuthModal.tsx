import React, { useState } from 'react';
import {
  ShieldCheck,
  GraduationCap,
  Building,
  KeyRound,
  Mail,
  Lock,
  ArrowRight,
  CheckCircle2,
  X,
  AlertCircle,
  Loader2,
  Sparkles,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({ isOpen, onClose }) => {
  const {
    currentUser,
    loginWithCredentials,
    requestOtp,
    verifyOtp,
    quickLoginAs,
    logout,
    addToast,
  } = useApp();

  const [activeMode, setActiveMode] = useState<'TEACHER' | 'STUDENT' | 'ADMIN'>('TEACHER');

  // Teacher / Admin Login state
  const [email, setEmail] = useState<string>('teacher@apex.edu');
  const [password, setPassword] = useState<string>('password123');
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Student OTP state
  const [studentEmail, setStudentEmail] = useState<string>('priya.sharma@apex.edu');
  const [otpCode, setOtpCode] = useState<string>('');
  const [otpSent, setOtpSent] = useState<boolean>(false);
  const [otpLoading, setOtpLoading] = useState<boolean>(false);

  if (!isOpen) return null;

  const handlePasswordLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await loginWithCredentials(email.trim(), password);
      addToast('success', `Signed in successfully as ${email}`);
      onClose();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Login failed. Check credentials.');
      addToast('error', err?.message || 'Login failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setOtpLoading(true);
    try {
      await requestOtp(studentEmail.trim());
      setOtpSent(true);
      addToast('success', `Verification code sent to ${studentEmail}`);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to request OTP');
      addToast('error', err?.message || 'Failed to request OTP');
    } finally {
      setOtpLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setOtpLoading(true);
    try {
      await verifyOtp(studentEmail.trim(), otpCode.trim());
      addToast('success', 'Student authentication verified with scoped cryptographic JWT');
      onClose();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Invalid or expired OTP');
      addToast('error', err?.message || 'Invalid OTP');
    } finally {
      setOtpLoading(false);
    }
  };

  const handleQuickSwitch = async (role: 'TEACHER' | 'STUDENT' | 'ADMIN', targetEmail?: string) => {
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await quickLoginAs(role, targetEmail);
      addToast('success', `Switched session to ${role}`);
      onClose();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Quick login failed');
      addToast('error', err?.message || 'Quick login failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 animate-in fade-in duration-150">
      <div className="w-full max-w-lg bg-[#0F172A] border border-[#1E293B] rounded-2xl shadow-2xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[#1E293B] bg-[#0B0F19]/60">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-[#2563EB] to-[#38BDF8] flex items-center justify-center font-bold text-white shadow-md">
              <KeyRound size={16} />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white tracking-tight">Institutional Authentication</h2>
              <p className="text-[11px] text-[#94A3B8] font-mono">Apex Institute of Technology (APEX)</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#64748B] hover:text-white hover:bg-[#1E293B] transition"
          >
            <X size={16} />
          </button>
        </div>

        {/* Current User Status Banner if already logged in */}
        {currentUser && (
          <div className="px-6 py-3 bg-emerald-500/10 border-b border-emerald-500/20 flex items-center justify-between text-xs">
            <div className="flex items-center space-x-2">
              <CheckCircle2 size={15} className="text-emerald-400" />
              <div>
                <span className="text-white font-medium">Logged in: </span>
                <span className="font-mono text-emerald-300">{currentUser.full_name}</span>
                <span className="text-[#64748B] ml-1">({currentUser.role})</span>
              </div>
            </div>
            <button
              type="button"
              onClick={logout}
              className="text-[11px] text-rose-400 hover:text-rose-300 font-medium underline"
            >
              Sign Out
            </button>
          </div>
        )}

        {/* Role Tabs */}
        <div className="grid grid-cols-3 border-b border-[#1E293B] bg-[#0B0F19]">
          <button
            type="button"
            onClick={() => {
              setActiveMode('TEACHER');
              setEmail('teacher@apex.edu');
              setPassword('password123');
              setErrorMsg(null);
            }}
            className={`py-3 text-xs font-semibold flex items-center justify-center space-x-1.5 border-b-2 transition ${
              activeMode === 'TEACHER'
                ? 'border-[#2563EB] text-[#38BDF8] bg-[#0F172A]'
                : 'border-transparent text-[#94A3B8] hover:text-white'
            }`}
          >
            <ShieldCheck size={14} />
            <span>Teacher</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setActiveMode('STUDENT');
              setErrorMsg(null);
            }}
            className={`py-3 text-xs font-semibold flex items-center justify-center space-x-1.5 border-b-2 transition ${
              activeMode === 'STUDENT'
                ? 'border-[#2563EB] text-[#38BDF8] bg-[#0F172A]'
                : 'border-transparent text-[#94A3B8] hover:text-white'
            }`}
          >
            <GraduationCap size={14} />
            <span>Student (OTP)</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setActiveMode('ADMIN');
              setEmail('admin@apex.edu');
              setPassword('password123');
              setErrorMsg(null);
            }}
            className={`py-3 text-xs font-semibold flex items-center justify-center space-x-1.5 border-b-2 transition ${
              activeMode === 'ADMIN'
                ? 'border-[#2563EB] text-[#38BDF8] bg-[#0F172A]'
                : 'border-transparent text-[#94A3B8] hover:text-white'
            }`}
          >
            <Building size={14} />
            <span>Administrator</span>
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 space-y-5">
          {errorMsg && (
            <div className="flex items-start space-x-2 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
              <AlertCircle size={15} className="shrink-0 mt-0.5 text-rose-400" />
              <span>{errorMsg}</span>
            </div>
          )}

          {activeMode === 'STUDENT' ? (
            /* Student OTP Form */
            <div className="space-y-4">
              <p className="text-xs text-[#94A3B8]">
                Student access uses cryptographic passwordless OTP verification to ensure zero credential compromise and strict results scoping.
              </p>

              {!otpSent ? (
                <form onSubmit={handleRequestOtp} className="space-y-3">
                  <div>
                    <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                      Student Registered Email
                    </label>
                    <div className="relative">
                      <Mail size={14} className="absolute left-3 top-2.5 text-[#64748B]" />
                      <input
                        type="email"
                        required
                        value={studentEmail}
                        onChange={(e) => setStudentEmail(e.target.value)}
                        placeholder="e.g. priya.sharma@apex.edu"
                        className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg pl-9 pr-3 py-2 text-xs text-white placeholder-[#475569] focus:outline-none focus:border-[#2563EB]"
                      />
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={otpLoading}
                    className="w-full flex items-center justify-center space-x-2 py-2.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-white text-xs font-semibold shadow-md transition"
                  >
                    {otpLoading ? <Loader2 size={14} className="animate-spin" /> : <Mail size={14} />}
                    <span>Request Verification Code</span>
                  </button>
                </form>
              ) : (
                <form onSubmit={handleVerifyOtp} className="space-y-3">
                  <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300 flex items-center justify-between">
                    <span>Code dispatched to <strong>{studentEmail}</strong></span>
                    <button
                      type="button"
                      onClick={() => setOtpSent(false)}
                      className="text-[11px] text-[#38BDF8] hover:underline"
                    >
                      Change
                    </button>
                  </div>

                  <div>
                    <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                      Enter 6-Digit OTP Code
                    </label>
                    <input
                      type="text"
                      required
                      maxLength={6}
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value)}
                      placeholder="e.g. 785836"
                      className="w-full tracking-widest text-center text-lg font-mono font-bold bg-[#0B0F19] border border-[#1E293B] rounded-lg py-2 text-[#38BDF8] focus:outline-none focus:border-[#2563EB]"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={otpLoading || otpCode.length < 6}
                    className="w-full flex items-center justify-center space-x-2 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold shadow-md transition"
                  >
                    {otpLoading ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}
                    <span>Verify Code & View Marksheet</span>
                  </button>
                </form>
              )}
            </div>
          ) : (
            /* Teacher / Admin Form */
            <form onSubmit={handlePasswordLogin} className="space-y-3">
              <div>
                <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                  Institutional Email
                </label>
                <div className="relative">
                  <Mail size={14} className="absolute left-3 top-2.5 text-[#64748B]" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@apex.edu"
                    className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg pl-9 pr-3 py-2 text-xs text-white placeholder-[#475569] focus:outline-none focus:border-[#2563EB]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                  Password
                </label>
                <div className="relative">
                  <Lock size={14} className="absolute left-3 top-2.5 text-[#64748B]" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg pl-9 pr-3 py-2 text-xs text-white placeholder-[#475569] focus:outline-none focus:border-[#2563EB]"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full flex items-center justify-center space-x-2 py-2.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-white text-xs font-semibold shadow-md transition"
              >
                {isSubmitting ? <Loader2 size={14} className="animate-spin" /> : <ArrowRight size={14} />}
                <span>Sign In as {activeMode === 'ADMIN' ? 'Institution Administrator' : 'Course Teacher'}</span>
              </button>
            </form>
          )}

          {/* Quick-Switch Demo Accounts */}
          <div className="pt-4 border-t border-[#1E293B] space-y-2">
            <div className="flex items-center space-x-1.5 text-[11px] font-mono text-[#64748B]">
              <Sparkles size={12} className="text-[#38BDF8]" />
              <span>1-Click Authenticate Synthetic Test Accounts:</span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <button
                type="button"
                onClick={() => handleQuickSwitch('TEACHER')}
                disabled={isSubmitting}
                className="p-2 rounded-lg bg-[#0B0F19] hover:bg-[#1E293B] border border-[#1E293B] text-left transition flex flex-col"
              >
                <span className="font-bold text-white text-[11px]">Prof. R. Sharma</span>
                <span className="text-[10px] text-[#38BDF8] font-mono">Teacher</span>
              </button>
              <button
                type="button"
                onClick={() => handleQuickSwitch('STUDENT', 'priya.sharma@apex.edu')}
                disabled={isSubmitting}
                className="p-2 rounded-lg bg-[#0B0F19] hover:bg-[#1E293B] border border-[#1E293B] text-left transition flex flex-col"
              >
                <span className="font-bold text-white text-[11px]">Priya Sharma</span>
                <span className="text-[10px] text-emerald-400 font-mono">Student (21CS058)</span>
              </button>
              <button
                type="button"
                onClick={() => handleQuickSwitch('ADMIN')}
                disabled={isSubmitting}
                className="p-2 rounded-lg bg-[#0B0F19] hover:bg-[#1E293B] border border-[#1E293B] text-left transition flex flex-col"
              >
                <span className="font-bold text-white text-[11px]">Apex Admin</span>
                <span className="text-[10px] text-amber-300 font-mono">Administrator</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
