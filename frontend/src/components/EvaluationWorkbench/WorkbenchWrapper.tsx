import React from 'react';
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  Clock,
  GraduationCap,
  UploadCloud,
} from 'lucide-react';
import { SplitScreenWorkbench } from './SplitScreenWorkbench';
import { useApp } from '../../context/AppContext';
import { BookletQueueItem, INITIAL_BOOKLETS } from '../../data/portalMockData';

export const WorkbenchWrapper: React.FC = () => {
  const {
    booklets,
    activeBookletId,
    setActiveBookletId,
    activeBooklet,
    approveBookletInQueue,
    overrideScoreInQueue,
    addBookletsToQueue,
    setActiveTab,
    addToast,
    isLiveMode,
    authToken,
  } = useApp();

  const currentIndex = booklets.findIndex((b) => b.id === activeBookletId);
  const totalBooklets = booklets.length;
  const currentBooklet = activeBooklet || booklets[0] || INITIAL_BOOKLETS[0];

  const handlePrev = () => {
    if (currentIndex > 0) {
      const prevBooklet = booklets[currentIndex - 1];
      setActiveBookletId(prevBooklet.id);
      addToast('info', `Switched to ${prevBooklet.student_name} (${prevBooklet.roll_number})`);
    }
  };

  const handleNext = () => {
    if (currentIndex < totalBooklets - 1) {
      const nextBooklet = booklets[currentIndex + 1];
      setActiveBookletId(nextBooklet.id);
      addToast('info', `Switched to ${nextBooklet.student_name} (${nextBooklet.roll_number})`);
    }
  };

  const handleApprove = () => {
    if (currentBooklet) {
      approveBookletInQueue(currentBooklet.id);
    }
  };

  const handleOverride = (questionId: string, score: number, criterionId?: string) => {
    if (currentBooklet && criterionId) {
      overrideScoreInQueue(currentBooklet.id, questionId, criterionId, score);
    }
  };

  const handleDirectUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const blobUrl = URL.createObjectURL(file);
    const isImage = file.type.startsWith('image/');

    const newBookletId = `b-direct-${Date.now()}`;
    const customStudentName = currentBooklet?.student_name || 'Uploaded Student';
    const customRoll = currentBooklet?.roll_number || '21CS042';

    const newBooklet: BookletQueueItem = {
      id: newBookletId,
      assessment_id: currentBooklet?.assessment_id || 'a1111111-1111-1111-1111-111111111111',
      student_id: `s-${Date.now()}`,
      roll_number: customRoll,
      student_name: customStudentName,
      page_count: 4,
      scan_source: isImage ? 'MOBILE_SCAN' : 'BATCH_PDF',
      ocr_confidence: 97.2,
      status: 'READY_FOR_REVIEW',
      total_score: 4.5,
      max_score: currentBooklet?.max_score || 10.0,
      flags: ['Clean'],
      submitted_at: 'Just now',
      evaluation_data: {
        ...currentBooklet.evaluation_data,
        booklet: {
          ...currentBooklet.evaluation_data.booklet,
          id: newBookletId,
          presigned_pdf_url: blobUrl,
          page_count: 4,
          triage_status: 'READY',
          ...(isImage ? { page_images: { 1: blobUrl } } : {}),
        } as any,
      },
    };

    addBookletsToQueue([newBooklet]);
    setActiveBookletId(newBookletId);
    addToast('success', `Loaded "${file.name}" into Evaluation Viewport.`);
  };

  return (
    <div className="flex flex-col w-full h-full bg-[#0B0F19] overflow-hidden">
      {/* Workbench Global Navigation Header */}
      <div className="h-12 bg-[#0F172A] border-b border-[#1E293B] px-4 flex items-center justify-between shrink-0 font-sans z-40">
        {/* Left: Back button & Student info */}
        <div className="flex items-center space-x-3">
          <button
            type="button"
            onClick={() => setActiveTab('queue')}
            className="flex items-center space-x-1.5 px-2.5 py-1 rounded-md bg-[#0B0F19] hover:bg-[#1E293B] text-[#94A3B8] hover:text-white border border-[#1E293B] text-xs font-medium transition"
          >
            <ArrowLeft size={14} />
            <span>Back to Queue</span>
          </button>

          <div className="h-4 w-px bg-[#1E293B]" />

          <div className="flex items-center space-x-2 text-xs">
            <GraduationCap size={16} className="text-[#38BDF8]" />
            <span className="font-bold text-white font-mono">{currentBooklet?.roll_number}</span>
            <span className="text-[#94A3B8]">({currentBooklet?.student_name})</span>
          </div>

          {currentBooklet?.status === 'APPROVED' ? (
            <span className="flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              <CheckCircle2 size={12} />
              <span>Approved</span>
            </span>
          ) : (
            <span className="flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-mono bg-amber-500/10 text-amber-300 border border-amber-500/20">
              <Clock size={12} />
              <span>Provisional AI</span>
            </span>
          )}
        </div>

        {/* Center / Right: Upload Button & Booklet Stepper Controls */}
        <div className="flex items-center space-x-4 text-xs font-mono">
          {/* Quick upload answer sheet PDF right in workbench */}
          <label className="flex items-center space-x-1.5 px-3 py-1 rounded-md bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-sans font-semibold cursor-pointer transition shadow-md">
            <UploadCloud size={14} />
            <span>Upload PDF Answer Sheet</span>
            <input
              type="file"
              accept="application/pdf,image/*"
              onChange={handleDirectUpload}
              className="hidden"
            />
          </label>

          <div className="h-4 w-px bg-[#1E293B]" />

          <span className="text-[#64748B]">
            Booklet <span className="text-white font-bold">{currentIndex + 1}</span> of{' '}
            <span className="text-white font-bold">{totalBooklets}</span>
          </span>

          <div className="flex items-center space-x-1">
            <button
              type="button"
              disabled={currentIndex <= 0}
              onClick={handlePrev}
              className="p-1.5 rounded bg-[#0B0F19] hover:bg-[#1E293B] disabled:opacity-30 text-[#94A3B8] hover:text-white border border-[#1E293B] transition"
              title="Previous Student Booklet"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              type="button"
              disabled={currentIndex >= totalBooklets - 1}
              onClick={handleNext}
              className="p-1.5 rounded bg-[#0B0F19] hover:bg-[#1E293B] disabled:opacity-30 text-[#94A3B8] hover:text-white border border-[#1E293B] transition"
              title="Next Student Booklet"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </div>

      {/* Main Split Screen Workbench View */}
      <div className="flex-1 overflow-hidden relative">
        <SplitScreenWorkbench
          key={currentBooklet?.id}
          bookletId={isLiveMode ? currentBooklet?.id : undefined}
          initialData={currentBooklet?.evaluation_data}
          authToken={authToken || undefined}
          onApproveBooklet={handleApprove}
          onOverrideMark={handleOverride}
          onNavigateBooklet={(direction) => (direction === 'next' ? handleNext() : handlePrev())}
        />
      </div>
    </div>
  );
};
