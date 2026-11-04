import React, { useState } from 'react';
import {
  UploadCloud,
  CheckCircle2,
  Search,
  Eye,
  Camera,
  Layers,
  Sparkles,
  Clock,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { BookletQueueItem, createBookletEvaluationForStudent } from '../../data/portalMockData';

export const BookletQueue: React.FC = () => {
  const {
    booklets,
    activeBookletId,
    setActiveBookletId,
    setActiveTab,
    addBookletsToQueue,
    addToast,
    assessment,
  } = useApp();

  const [activeSubTab, setActiveSubTab] = useState<'queue' | 'upload'>('queue');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'READY_FOR_REVIEW' | 'APPROVED' | 'FLAGGED'>('ALL');

  // Simulated upload state
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isProcessingUpload, setIsProcessingUpload] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [preflightDetails, setPreflightDetails] = useState<{
    deskewAngle: number;
    dpi: number;
    pagesDetected: number;
    cornersRectified: boolean;
  } | null>(null);

  const filteredBooklets = booklets.filter((b) => {
    const matchesSearch =
      b.roll_number.toLowerCase().includes(searchQuery.toLowerCase()) ||
      b.student_name.toLowerCase().includes(searchQuery.toLowerCase());
    if (!matchesSearch) return false;

    if (statusFilter === 'READY_FOR_REVIEW') return b.status === 'READY_FOR_REVIEW';
    if (statusFilter === 'APPROVED') return b.status === 'APPROVED';
    if (statusFilter === 'FLAGGED') return b.flags.some((f) => f !== 'Clean');
    return true;
  });

  const handleLaunchWorkbench = (bookletId: string) => {
    setActiveBookletId(bookletId);
    setActiveTab('workbench');
    const b = booklets.find((item) => item.id === bookletId);
    addToast('info', `Opened Evaluation Workbench for ${b?.student_name} (${b?.roll_number})`);
  };

  const handleSimulateUpload = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      addToast('warning', 'Please select a PDF answer sheet or mobile scan file.');
      return;
    }

    setIsProcessingUpload(true);
    setUploadProgress(15);

    setTimeout(() => {
      setUploadProgress(45);
      setPreflightDetails({
        deskewAngle: 1.4,
        dpi: 300,
        pagesDetected: 4,
        cornersRectified: true,
      });
    }, 700);

    setTimeout(() => {
      setUploadProgress(85);
    }, 1400);

    setTimeout(() => {
      setIsProcessingUpload(false);
      setUploadProgress(100);

      const rollSuffix = Math.floor(100 + Math.random() * 900);
      const newBookletId = `b-new-${Date.now()}`;
      const newRoll = `21CS${rollSuffix}`;
      const newName = 'Simulated Student';

      const newBooklet: BookletQueueItem = {
        id: newBookletId,
        assessment_id: assessment.id,
        student_id: `s-new-${Date.now()}`,
        roll_number: newRoll,
        student_name: newName,
        page_count: 4,
        scan_source: 'MOBILE_SCAN',
        ocr_confidence: 95.8,
        status: 'READY_FOR_REVIEW',
        total_score: 4.5,
        max_score: 10.0,
        flags: ['Clean'],
        submitted_at: 'Just now',
        evaluation_data: createBookletEvaluationForStudent(newBookletId, newRoll, newName, false),
      };

      addBookletsToQueue([newBooklet]);
      setActiveSubTab('queue');
      setSelectedFile(null);
    }, 2000);
  };

  const approvedCount = booklets.filter((b) => b.status === 'APPROVED').length;
  const reviewCount = booklets.filter((b) => b.status === 'READY_FOR_REVIEW').length;
  const flaggedCount = booklets.filter((b) => b.flags.some((f) => f !== 'Clean')).length;

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0B0F19] p-6 lg:p-8 space-y-8 font-sans">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1E293B] pb-6">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-[#38BDF8] mb-1">
            <Layers size={16} />
            <span>ACADEMIC WORKFLOW • STEP 3</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-3">
            <span>Booklet Intake & Evaluation Queue</span>
            <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              Batch Pipeline Active
            </span>
          </h1>
          <p className="text-sm text-[#94A3B8] mt-1 max-w-3xl">
            Ingest exam booklets via multi-page PDF or mobile scan. Automated OCR deskewing and AI provisional scoring are triaged here for teacher review.
          </p>
        </div>

        {/* View Switcher Tabs */}
        <div className="flex items-center space-x-2 bg-[#0F172A] p-1 rounded-lg border border-[#1E293B] shrink-0">
          <button
            type="button"
            onClick={() => setActiveSubTab('queue')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
              activeSubTab === 'queue'
                ? 'bg-[#2563EB] text-white shadow-md'
                : 'text-[#94A3B8] hover:text-white'
            }`}
          >
            <span>Booklet Queue ({booklets.length})</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveSubTab('upload')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
              activeSubTab === 'upload'
                ? 'bg-[#2563EB] text-white shadow-md'
                : 'text-[#94A3B8] hover:text-white'
            }`}
          >
            <span>Scan Intake & Upload</span>
          </button>
        </div>
      </div>

      {activeSubTab === 'queue' && (
        <>
          {/* Summary Metric Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-[#64748B] font-mono block">TOTAL INGESTED</span>
              <span className="text-2xl font-bold text-white font-mono mt-1 block">
                {booklets.length}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Answer sheets in pipeline</span>
            </div>

            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-amber-400 font-mono block">READY FOR REVIEW</span>
              <span className="text-2xl font-bold text-amber-300 font-mono mt-1 block">
                {reviewCount}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Awaiting teacher sign-off</span>
            </div>

            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-emerald-400 font-mono block">TEACHER APPROVED</span>
              <span className="text-2xl font-bold text-emerald-400 font-mono mt-1 block">
                {approvedCount}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Published to students</span>
            </div>

            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-rose-400 font-mono block">ANOMALY FLAGS</span>
              <span className="text-2xl font-bold text-rose-400 font-mono mt-1 block">
                {flaggedCount}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Diagrams / OCR warnings</span>
            </div>
          </div>

          {/* Table Controls */}
          <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-xl space-y-5">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              {/* Search */}
              <div className="flex items-center space-x-3 bg-[#0B0F19] px-3 py-2 rounded-lg border border-[#1E293B] flex-1 max-w-md">
                <Search size={16} className="text-[#64748B]" />
                <input
                  type="text"
                  placeholder="Search by student roll number or name..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full bg-transparent text-xs text-white placeholder-[#64748B] focus:outline-none"
                />
              </div>

              {/* Status Filters */}
              <div className="flex items-center space-x-2 text-xs font-mono">
                <span className="text-[#64748B]">Filter:</span>
                {(['ALL', 'READY_FOR_REVIEW', 'APPROVED', 'FLAGGED'] as const).map((filter) => (
                  <button
                    key={filter}
                    type="button"
                    onClick={() => setStatusFilter(filter)}
                    className={`px-2.5 py-1 rounded-md text-[11px] transition ${
                      statusFilter === filter
                        ? 'bg-[#2563EB] text-white'
                        : 'bg-[#0B0F19] text-[#94A3B8] hover:text-white border border-[#1E293B]'
                    }`}
                  >
                    {filter === 'ALL'
                      ? 'All'
                      : filter === 'READY_FOR_REVIEW'
                      ? 'Pending Review'
                      : filter === 'APPROVED'
                      ? 'Approved'
                      : 'Flagged'}
                  </button>
                ))}
              </div>
            </div>

            {/* Booklets Queue Table */}
            <div className="overflow-x-auto border border-[#1E293B] rounded-lg">
              <table className="w-full text-left text-xs font-sans">
                <thead className="bg-[#0B0F19] border-b border-[#1E293B] text-[#94A3B8] font-mono uppercase text-[10px]">
                  <tr>
                    <th className="py-3 px-4">Student Roll & Name</th>
                    <th className="py-3 px-4">Scan Source</th>
                    <th className="py-3 px-4">Pages / OCR</th>
                    <th className="py-3 px-4">Evaluation Status</th>
                    <th className="py-3 px-4">Awarded Score</th>
                    <th className="py-3 px-4">Safety Flags</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E293B] text-[#F8FAFC]">
                  {filteredBooklets.map((b) => {
                    const isSelected = b.id === activeBookletId;
                    return (
                      <tr
                        key={b.id}
                        className={`hover:bg-[#1E293B]/40 transition ${
                          isSelected ? 'bg-sky-500/5' : ''
                        }`}
                      >
                        <td className="py-3 px-4">
                          <div className="font-mono font-bold text-[#38BDF8]">{b.roll_number}</div>
                          <div className="text-white text-xs font-medium">{b.student_name}</div>
                        </td>

                        <td className="py-3 px-4 font-mono text-[11px]">
                          <span className="px-2 py-0.5 rounded bg-[#0B0F19] text-[#94A3B8] border border-[#334155]">
                            {b.scan_source}
                          </span>
                        </td>

                        <td className="py-3 px-4 font-mono text-[11px]">
                          <span className="text-white font-bold">{b.page_count} Pages</span>
                          <span className="text-[#64748B] block">{b.ocr_confidence}% OCR Conf</span>
                        </td>

                        <td className="py-3 px-4">
                          {b.status === 'APPROVED' ? (
                            <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                              <CheckCircle2 size={12} />
                              <span>Approved</span>
                            </span>
                          ) : (
                            <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-mono bg-amber-500/10 text-amber-300 border border-amber-500/20">
                              <Clock size={12} />
                              <span>Provisional</span>
                            </span>
                          )}
                        </td>

                        <td className="py-3 px-4 font-mono">
                          <span className="text-sm font-bold text-white">
                            {b.total_score}
                          </span>
                          <span className="text-[#64748B] text-[11px]"> / {b.max_score} pts</span>
                        </td>

                        <td className="py-3 px-4">
                          <div className="flex flex-wrap gap-1">
                            {b.flags.map((flag, fIdx) => (
                              <span
                                key={fIdx}
                                className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${
                                  flag === 'Clean'
                                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                                    : 'bg-rose-500/10 text-rose-300 border-rose-500/20'
                                }`}
                              >
                                {flag}
                              </span>
                            ))}
                          </div>
                        </td>

                        <td className="py-3 px-4 text-right">
                          <button
                            type="button"
                            onClick={() => handleLaunchWorkbench(b.id)}
                            className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-medium transition shadow-md shadow-blue-500/10"
                          >
                            <Eye size={14} />
                            <span>Launch Workbench</span>
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                  {filteredBooklets.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-[#64748B]">
                        No answer booklets found matching the search and filter criteria.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Scan Intake & Upload Tab */}
      {activeSubTab === 'upload' && (
        <div className="max-w-2xl mx-auto bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-2xl space-y-6">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-lg bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-[#38BDF8]">
              <UploadCloud size={22} />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Answer Sheet Ingestion Pipeline</h2>
              <p className="text-xs text-[#94A3B8]">
                Upload PDF batches or multi-page images for automated 4-corner perspective deskew and OCR segmentation.
              </p>
            </div>
          </div>

          <form onSubmit={handleSimulateUpload} className="space-y-4">
            <div className="border-2 border-dashed border-[#334155] hover:border-[#38BDF8] rounded-xl p-8 text-center transition bg-[#0B0F19]/40 cursor-pointer">
              <Camera size={32} className="mx-auto text-[#64748B] mb-3" />
              <input
                type="file"
                accept="application/pdf,image/*"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="w-full text-xs text-[#94A3B8] file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-xs file:font-mono file:bg-[#2563EB] file:text-white hover:file:bg-[#1D4ED8]"
              />
              <p className="text-xs text-[#94A3B8] mt-3">
                Select student booklet PDF or camera photo for assessment{' '}
                <span className="font-mono text-white">{assessment.title}</span>
              </p>
            </div>

            {/* Preflight inspection details */}
            {preflightDetails && (
              <div className="p-4 rounded-lg bg-[#0B0F19] border border-[#1E293B] space-y-2 text-xs font-mono">
                <span className="text-[#38BDF8] font-bold block flex items-center space-x-1">
                  <CheckCircle2 size={14} className="text-emerald-400" />
                  <span>PRE-FLIGHT OCR CHECKS PASSED</span>
                </span>
                <div className="grid grid-cols-2 gap-2 text-[#94A3B8]">
                  <div>Deskew Angle: <span className="text-white">+{preflightDetails.deskewAngle}° (Rectified)</span></div>
                  <div>Resolution: <span className="text-white">{preflightDetails.dpi} DPI (Standard)</span></div>
                  <div>Pages Detected: <span className="text-white">{preflightDetails.pagesDetected} Exam Pages</span></div>
                  <div>Corner Rectification: <span className="text-emerald-400">Locked 4 Corners</span></div>
                </div>
              </div>
            )}

            {isProcessingUpload && (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-mono text-[#94A3B8]">
                  <span>Running AI Segmentation & Rubric Inference...</span>
                  <span className="text-white font-bold">{uploadProgress}%</span>
                </div>
                <div className="w-full h-2 rounded-full bg-[#1E293B] overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-[#2563EB] to-[#38BDF8] transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}

            <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
              <button
                type="button"
                onClick={() => setActiveSubTab('queue')}
                className="px-4 py-2 rounded-lg bg-[#1E293B] text-[#94A3B8] hover:text-white text-xs font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isProcessingUpload || !selectedFile}
                className="flex items-center space-x-2 px-5 py-2 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-white text-xs font-medium transition shadow-lg shadow-blue-500/20"
              >
                <Sparkles size={14} />
                <span>Process & Add to Queue</span>
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
