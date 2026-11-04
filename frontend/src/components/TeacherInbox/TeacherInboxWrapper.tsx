import React from 'react';
import { TeacherInquiryInbox } from './TeacherInquiryInbox';
import { useApp } from '../../context/AppContext';

export const TeacherInboxWrapper: React.FC = () => {
  const { inquiries, resolveTeacherInquiry, assessment, isLiveMode } = useApp();

  const handleAccept = async (inquiryId: string, newScore: number, teacherResponse?: string) => {
    resolveTeacherInquiry(inquiryId, 'ACCEPT', newScore, teacherResponse);
  };

  const handleDismiss = async (inquiryId: string, teacherResponse: string) => {
    resolveTeacherInquiry(inquiryId, 'DISMISS', undefined, teacherResponse);
  };

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0B0F19]">
      <TeacherInquiryInbox
        assessmentId={assessment.id}
        initialInquiries={isLiveMode ? undefined : inquiries}
        onAcceptInquiry={handleAccept}
        onDismissInquiry={handleDismiss}
      />
    </div>
  );
};
