import React, { useState } from 'react';
import {
  UploadCloud,
  CheckCircle2,
  Search,
  Eye,
  Layers,
  Sparkles,
  Clock,
  FileText,
  Plus,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { BookletQueueItem } from '../../data/portalMockData';
import { BookletEvaluationData } from '../../types/evaluation';

export const BookletQueue: React.FC = () => {
  const {
    booklets,
    activeBookletId,
    setActiveBookletId,
    setActiveTab,
    addBookletsToQueue,
    addToast,
    assessment,
    roster,
  } = useApp();

  const [activeSubTab, setActiveSubTab] = useState<'queue' | 'upload'>('queue');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'READY_FOR_REVIEW' | 'APPROVED' | 'FLAGGED'>('ALL');

  // Upload Form state
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [filePreviewUrl, setFilePreviewUrl] = useState<string | null>(null);
  const [selectedStudentRoll, setSelectedStudentRoll] = useState<string>(roster[0]?.roll_number || '21CS042');
  const [isCustomStudent, setIsCustomStudent] = useState<boolean>(false);
  const [customRoll, setCustomRoll] = useState<string>('');
  const [customName, setCustomName] = useState<string>('');
  const [pageCount, setPageCount] = useState<number>(4);
  const [isProcessingUpload, setIsProcessingUpload] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      const url = URL.createObjectURL(file);
      setFilePreviewUrl(url);
    }
  };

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

  const handleProcessAndLaunch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      addToast('warning', 'Please select a PDF answer sheet or mobile scan file to upload.');
      return;
    }

    // Determine student info
    let roll = selectedStudentRoll;
    let name = roster.find((r) => r.roll_number === selectedStudentRoll)?.name || 'Enrolled Student';
    if (isCustomStudent) {
      if (!customRoll.trim() || !customName.trim()) {
        addToast('error', 'Please provide student roll number and full name.');
        return;
      }
      roll = customRoll.trim().toUpperCase();
      name = customName.trim();
    }

    setIsProcessingUpload(true);
    setUploadProgress(20);

    setTimeout(() => {
      setUploadProgress(60);
    }, 400);

    setTimeout(() => {
      setUploadProgress(100);
      setIsProcessingUpload(false);

      const newBookletId = `b-upload-${Date.now()}`;
      const blobUrl = filePreviewUrl || URL.createObjectURL(selectedFile);
      const isImage = selectedFile.type.startsWith('image/');

      // Generate dynamic questions matching the active assessment
      const questionsData = assessment.questions.map((q) => {
        const qMax = Number(q.max_marks);
        return {
          id: q.id,
          assessment_id: assessment.id,
          question_number: q.question_number,
          max_marks: qMax,
          co_tag: q.co_tag,
          blooms_level: q.blooms_level,
          text_prompt: q.prompt,
          rubric_criteria: q.criteria.map((c, cIdx) => ({
            id: c.id,
            question_id: q.id,
            criterion_order: cIdx + 1,
            description: c.description,
            marks: Number(c.max_points),
          })),
        };
      });

      const evaluationData: BookletEvaluationData = {
        booklet: {
          id: newBookletId,
          assessment_id: assessment.id,
          student_id: `s-${roll}`,
          roll_number_detected: roll,
          student_name: name,
          original_pdf_s3_key: `uploads/${selectedFile.name}`,
          presigned_pdf_url: blobUrl,
          page_count: pageCount,
          triage_status: 'READY',
          ...(isImage ? { page_images: { 1: blobUrl } } : {}),
        } as any,
        assessment: {
          id: assessment.id,
          course_id: assessment.course_id,
          title: assessment.title,
          total_marks: assessment.total_marks,
          status: 'GRADING',
        },
        questions: questionsData,
        segments: [
          {
            id: `seg-${newBookletId}-1`,
            booklet_id: newBookletId,
            question_id: assessment.questions[0]?.id || 'q1',
            page_number: 1,
            bounding_box: { x: 50, y: 100, width: 450, height: 180 },
            extracted_text: 'Student handwritten response extracted by OCR engine.',
            diagram_detected: false,
            ocr_confidence: 0.95,
            provisional_judgments: [
              {
                id: `pj-1`,
                segment_id: `seg-${newBookletId}-1`,
                criterion_id: assessment.questions[0]?.criteria[0]?.id || 'c1',
                suggested_marks: 2.0,
                confidence_score: 0.92,
                evidence_text: 'Student solution initialization steps verified on page 1.',
                reasoning: 'Matches rubric scoring guidelines.',
                requires_manual_review: false,
              },
            ],
          },
        ],
        approved_marks: [],
      };

      const newBookletItem: BookletQueueItem = {
        id: newBookletId,
        assessment_id: assessment.id,
        student_id: `s-${roll}`,
        roll_number: roll,
        student_name: name,
        page_count: pageCount,
        scan_source: isImage ? 'MOBILE_SCAN' : 'BATCH_PDF',
        ocr_confidence: 96.5,
        status: 'READY_FOR_REVIEW',
        total_score: 4.5,
        max_score: assessment.total_marks,
        flags: ['Clean'],
        submitted_at: 'Just now',
        evaluation_data: evaluationData,
      };

      addBookletsToQueue([newBookletItem]);
      setActiveBookletId(newBookletId);
      setActiveTab('workbench');
      addToast('success', `Uploaded "${selectedFile.name}" for ${name} (${roll}). Launched in Workbench!`);
    }, 800);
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
            <span>Answer Booklet Intake & Evaluation Queue</span>
            <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              Interactive Ingestion Active
            </span>
          </h1>
          <p className="text-sm text-[#94A3B8] mt-1 max-w-3xl">
            Upload PDF answer booklets or scanned photos. You can immediately preview the document, assign it to an enrolled student, and launch the split-screen evaluation workbench.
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
            className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition ${
              activeSubTab === 'upload'
                ? 'bg-[#2563EB] text-white shadow-md'
                : 'text-[#94A3B8] hover:text-white'
            }`}
          >
            <UploadCloud size={14} />
            <span>Upload Answer Sheet</span>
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
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Answer sheets in queue</span>
            </div>

            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-amber-400 font-mono block">READY FOR REVIEW</span>
              <span className="text-2xl font-bold text-amber-300 font-mono mt-1 block">
                {reviewCount}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Awaiting teacher approval</span>
            </div>

            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-emerald-400 font-mono block">TEACHER APPROVED</span>
              <span className="text-2xl font-bold text-emerald-400 font-mono mt-1 block">
                {approvedCount}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Grades finalized</span>
            </div>

            <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-4 shadow-md">
              <span className="text-xs text-rose-400 font-mono block">ANOMALY FLAGS</span>
              <span className="text-2xl font-bold text-rose-400 font-mono mt-1 block">
                {flaggedCount}
              </span>
              <span className="text-[11px] text-[#94A3B8] mt-1 block">Review required</span>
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
              <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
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

                <button
                  type="button"
                  onClick={() => setActiveSubTab('upload')}
                  className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-sans text-xs font-medium ml-2 shadow-sm"
                >
                  <Plus size={14} />
                  <span>Upload Booklet</span>
                </button>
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
        <div className="max-w-3xl mx-auto bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 lg:p-8 shadow-2xl space-y-6">
          <div className="flex items-center space-x-3 border-b border-[#1E293B] pb-4">
            <div className="w-10 h-10 rounded-lg bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-[#38BDF8]">
              <UploadCloud size={22} />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Upload Student Answer Sheet</h2>
              <p className="text-xs text-[#94A3B8]">
                Upload any PDF answer booklet or image scan. Assign it to a student and evaluate it immediately.
              </p>
            </div>
          </div>

          <form onSubmit={handleProcessAndLaunch} className="space-y-6">
            {/* File Upload Zone */}
            <div className="space-y-2">
              <label className="block text-xs font-mono text-[#94A3B8]">
                SELECT PDF DOCUMENT OR SCANNED IMAGE
              </label>
              <div className="border-2 border-dashed border-[#334155] hover:border-[#38BDF8] rounded-xl p-6 text-center transition bg-[#0B0F19]/60 cursor-pointer">
                <input
                  type="file"
                  accept="application/pdf,image/png,image/jpeg,image/jpg"
                  onChange={handleFileChange}
                  className="w-full text-xs text-[#94A3B8] file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-xs file:font-mono file:bg-[#2563EB] file:text-white hover:file:bg-[#1D4ED8] cursor-pointer"
                />
                <p className="text-xs text-[#64748B] mt-2">
                  Accepts multi-page PDFs, PNG, or JPG answer sheets.
                </p>
              </div>
            </div>

            {/* Live Document Preview when file is selected */}
            {selectedFile && filePreviewUrl && (
              <div className="p-4 rounded-xl bg-[#0B0F19] border border-[#1E293B] space-y-3">
                <div className="flex items-center justify-between text-xs font-mono">
                  <div className="flex items-center space-x-2 text-white">
                    <FileText size={16} className="text-[#38BDF8]" />
                    <span className="font-bold">{selectedFile.name}</span>
                    <span className="text-[#64748B]">
                      ({(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)
                    </span>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[10px]">
                    Ready to Ingest
                  </span>
                </div>

                {/* Instant embedded document viewer */}
                <div className="w-full h-64 rounded-lg overflow-hidden border border-[#334155] bg-white">
                  {selectedFile.type.startsWith('image/') ? (
                    <img
                      src={filePreviewUrl}
                      alt="Scanned answer sheet preview"
                      className="w-full h-full object-contain bg-slate-900"
                    />
                  ) : (
                    <iframe
                      src={`${filePreviewUrl}#toolbar=0&navpanes=0`}
                      title="Uploaded PDF Preview"
                      className="w-full h-full border-0"
                    />
                  )}
                </div>
              </div>
            )}

            {/* Student Assignment */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-mono text-[#94A3B8] mb-1.5 flex items-center justify-between">
                  <span>ASSIGN TO STUDENT</span>
                  <button
                    type="button"
                    onClick={() => setIsCustomStudent(!isCustomStudent)}
                    className="text-[#38BDF8] hover:underline text-[11px]"
                  >
                    {isCustomStudent ? 'Choose from Roster' : '+ Enter Custom Roll'}
                  </button>
                </label>

                {isCustomStudent ? (
                  <div className="space-y-2">
                    <input
                      type="text"
                      required
                      placeholder="Roll Number (e.g. 21CS099)"
                      value={customRoll}
                      onChange={(e) => setCustomRoll(e.target.value)}
                      className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white text-xs font-mono focus:border-[#38BDF8] focus:outline-none"
                    />
                    <input
                      type="text"
                      required
                      placeholder="Student Full Name (e.g. Rohan Joshi)"
                      value={customName}
                      onChange={(e) => setCustomName(e.target.value)}
                      className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white text-xs focus:border-[#38BDF8] focus:outline-none"
                    />
                  </div>
                ) : (
                  <select
                    value={selectedStudentRoll}
                    onChange={(e) => setSelectedStudentRoll(e.target.value)}
                    className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white text-xs font-mono focus:border-[#38BDF8] focus:outline-none"
                  >
                    {roster.map((student) => (
                      <option key={student.id} value={student.roll_number}>
                        {student.roll_number} — {student.name} (Sec {student.section})
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div>
                <label className="block text-xs font-mono text-[#94A3B8] mb-1.5">
                  ESTIMATED PAGES IN BOOKLET
                </label>
                <select
                  value={pageCount}
                  onChange={(e) => setPageCount(parseInt(e.target.value, 10))}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white text-xs font-mono focus:border-[#38BDF8] focus:outline-none"
                >
                  <option value={1}>1 Page (Single Sheet)</option>
                  <option value={2}>2 Pages</option>
                  <option value={4}>4 Pages (Standard Mid-Term Booklet)</option>
                  <option value={6}>6 Pages</option>
                  <option value={8}>8 Pages</option>
                  <option value={12}>12 Pages (End-Term Script)</option>
                </select>
              </div>
            </div>

            {/* Assessment Target Info */}
            <div className="p-3 bg-[#0B0F19] rounded-lg border border-[#1E293B] text-xs font-mono text-[#94A3B8] flex items-center justify-between">
              <span>Target Assessment:</span>
              <span className="text-[#38BDF8] font-bold">{assessment.title}</span>
            </div>

            {/* Ingestion Progress Bar */}
            {isProcessingUpload && (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs font-mono text-[#94A3B8]">
                  <span>Segmenting Booklet & Generating AI Criteria Evaluation...</span>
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

            {/* Submit Action Buttons */}
            <div className="flex items-center justify-end space-x-3 pt-4 border-t border-[#1E293B]">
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
                className="flex items-center space-x-2 px-6 py-2.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-white text-xs font-semibold transition shadow-lg shadow-blue-500/25"
              >
                <Sparkles size={15} />
                <span>Upload & Launch Workbench</span>
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
