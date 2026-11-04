import React, { useState } from 'react';
import {
  FileCode,
  Plus,
  Trash2,
  ArrowRight,
  Sparkles,
  Award,
  Layers,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { RubricQuestionItem, RubricCriterionItem } from '../../data/portalMockData';

export const RubricBuilder: React.FC = () => {
  const { assessment, updateAssessmentQuestions, setActiveTab, addToast } = useApp();

  const [questions, setQuestions] = useState<RubricQuestionItem[]>(assessment.questions);
  const [expandedQuestionId, setExpandedQuestionId] = useState<string>(questions[0]?.id || '');
  
  // New Question Form state
  const [showAddQuestionModal, setShowAddQuestionModal] = useState<boolean>(false);
  const [newPrompt, setNewPrompt] = useState<string>('');
  const [newMaxMarks, setNewMaxMarks] = useState<number>(5.0);
  const [newCoTag, setNewCoTag] = useState<'CO1' | 'CO2' | 'CO3' | 'CO4' | 'CO5'>('CO3');
  const [newBlooms, setNewBlooms] = useState<'L1' | 'L2' | 'L3' | 'L4' | 'L5'>('L3');

  // New Criterion Form state
  const [targetQuestionId, setTargetQuestionId] = useState<string | null>(null);
  const [critDesc, setCritDesc] = useState<string>('');
  const [critMax, setCritMax] = useState<number>(2.0);
  const [critGuidance, setCritGuidance] = useState<string>('');

  const totalCalculatedMarks = questions.reduce((sum, q) => sum + q.max_marks, 0);

  const toggleExpand = (qId: string) => {
    setExpandedQuestionId((prev) => (prev === qId ? '' : qId));
  };

  const handleAddQuestion = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPrompt.trim()) return;

    const newQ: RubricQuestionItem = {
      id: `q-${Date.now()}`,
      question_number: questions.length + 1,
      prompt: newPrompt.trim(),
      max_marks: Number(newMaxMarks),
      co_tag: newCoTag,
      blooms_level: newBlooms,
      criteria: [
        {
          id: `c-${Date.now()}-1`,
          description: 'Core concepts, formula definition and fundamental steps',
          max_points: Number((newMaxMarks * 0.4).toFixed(1)),
          co_tag: newCoTag,
          blooms_level: newBlooms,
          scoring_guidance: 'Award full marks for explicit formulas and definitions.',
        },
        {
          id: `c-${Date.now()}-2`,
          description: 'Algorithmic logic, calculation accuracy and diagrammatic representation',
          max_points: Number((newMaxMarks * 0.6).toFixed(1)),
          co_tag: newCoTag,
          blooms_level: newBlooms,
          scoring_guidance: 'Award marks for sequential execution and correct boundary handling.',
        },
      ],
    };

    const updated = [...questions, newQ];
    setQuestions(updated);
    updateAssessmentQuestions(updated);
    setNewPrompt('');
    setShowAddQuestionModal(false);
    setExpandedQuestionId(newQ.id);
  };

  const handleAddCriterion = (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetQuestionId || !critDesc.trim()) return;

    const newCriterion: RubricCriterionItem = {
      id: `crit-${Date.now()}`,
      description: critDesc.trim(),
      max_points: Number(critMax),
      co_tag: 'CO3',
      blooms_level: 'L3',
      scoring_guidance: critGuidance.trim() || 'Award proportional points based on verified evidence in answer sheet.',
    };

    const updated = questions.map((q) => {
      if (q.id !== targetQuestionId) return q;
      return {
        ...q,
        criteria: [...q.criteria, newCriterion],
      };
    });

    setQuestions(updated);
    updateAssessmentQuestions(updated);
    setTargetQuestionId(null);
    setCritDesc('');
    setCritGuidance('');
  };

  const handleDeleteCriterion = (questionId: string, criterionId: string) => {
    const updated = questions.map((q) => {
      if (q.id !== questionId) return q;
      return {
        ...q,
        criteria: q.criteria.filter((c) => c.id !== criterionId),
      };
    });
    setQuestions(updated);
    updateAssessmentQuestions(updated);
    addToast('info', 'Criterion removed from question rubric.');
  };

  const handleDeleteQuestion = (questionId: string) => {
    const updated = questions
      .filter((q) => q.id !== questionId)
      .map((q, idx) => ({ ...q, question_number: idx + 1 }));
    setQuestions(updated);
    updateAssessmentQuestions(updated);
    addToast('info', 'Question removed.');
  };

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0B0F19] p-6 lg:p-8 space-y-8 font-sans">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1E293B] pb-6">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-[#38BDF8] mb-1">
            <FileCode size={16} />
            <span>ACADEMIC WORKFLOW • STEP 2</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-3">
            <span>Assessment & Multi-Criteria Rubric Builder</span>
            <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-sky-500/20 text-[#38BDF8] border border-sky-500/30">
              AI Grounding Enabled
            </span>
          </h1>
          <p className="text-sm text-[#94A3B8] mt-1 max-w-3xl">
            Define multi-criteria grading standards for each exam question. Ground AI evaluation with exact points, Course Outcome (CO) tags, and Bloom's cognitive taxonomy levels.
          </p>
        </div>

        <div className="flex items-center space-x-3 shrink-0">
          <button
            type="button"
            onClick={() => setShowAddQuestionModal(true)}
            className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-medium transition shadow-lg shadow-blue-500/20"
          >
            <Plus size={16} />
            <span>Add Question</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('intake')}
            className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-[#0F172A] hover:bg-[#1E293B] text-[#38BDF8] border border-sky-500/30 text-xs font-medium transition"
          >
            <span>Proceed to Booklet Intake</span>
            <ArrowRight size={16} />
          </button>
        </div>
      </div>

      {/* Assessment Context Card */}
      <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-5 shadow-xl flex flex-wrap items-center justify-between gap-4 text-xs font-mono">
        <div className="flex items-center space-x-4">
          <div className="w-10 h-10 rounded-lg bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-[#38BDF8]">
            <Award size={20} />
          </div>
          <div>
            <span className="text-[#64748B] text-[10px] block">ACTIVE ASSESSMENT</span>
            <span className="text-sm font-bold text-white font-sans">{assessment.title}</span>
            <span className="text-xs text-[#94A3B8] block">{assessment.course_code} • {assessment.type}</span>
          </div>
        </div>

        <div className="flex items-center space-x-6">
          <div className="border-l border-[#1E293B] pl-4">
            <span className="text-[#64748B] text-[10px] block">TOTAL QUESTIONS</span>
            <span className="text-sm font-bold text-white">{questions.length} Items</span>
          </div>
          <div className="border-l border-[#1E293B] pl-4">
            <span className="text-[#64748B] text-[10px] block">TOTAL RUBRIC MARKS</span>
            <span className="text-sm font-bold text-emerald-400">{totalCalculatedMarks} / {assessment.total_marks} pts</span>
          </div>
          <div className="border-l border-[#1E293B] pl-4">
            <span className="text-[#64748B] text-[10px] block">NBA OUTCOME TAGS</span>
            <span className="text-xs text-[#38BDF8] font-bold">CO1, CO2, CO3 Covered</span>
          </div>
        </div>
      </div>

      {/* Questions & Rubric Criteria List */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center space-x-2">
            <Layers size={18} className="text-[#38BDF8]" />
            <span>Rubric Questions & Scoring Criteria</span>
          </h2>
          <span className="text-xs text-[#64748B] font-mono">
            Each criterion acts as an explicit AI evaluation prompt
          </span>
        </div>

        {questions.map((q) => {
          const isExpanded = expandedQuestionId === q.id;
          const criteriaTotal = q.criteria.reduce((s, c) => s + c.max_points, 0);

          return (
            <div
              key={q.id}
              className="bg-[#0F172A] border border-[#1E293B] rounded-xl overflow-hidden transition-all shadow-md"
            >
              {/* Question Header Bar */}
              <div
                onClick={() => toggleExpand(q.id)}
                className="p-5 flex items-center justify-between cursor-pointer hover:bg-[#1E293B]/40 transition border-b border-[#1E293B]/60"
              >
                <div className="flex items-center space-x-3">
                  <span className="w-8 h-8 rounded-lg bg-[#2563EB]/20 border border-[#2563EB]/40 text-[#38BDF8] flex items-center justify-center font-mono font-bold text-xs">
                    Q{q.question_number}
                  </span>
                  <div>
                    <h3 className="text-sm font-semibold text-white">{q.prompt}</h3>
                    <div className="flex items-center space-x-2 mt-1 font-mono text-[11px]">
                      <span className="px-2 py-0.5 rounded bg-sky-500/10 text-[#38BDF8] border border-sky-500/20">
                        {q.co_tag}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/20">
                        Bloom's {q.blooms_level}
                      </span>
                      <span className="text-[#64748B]">
                        • {q.criteria.length} criteria ({criteriaTotal} / {q.max_marks} pts)
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center space-x-3 shrink-0">
                  <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-md bg-[#0B0F19] text-white border border-[#334155]">
                    Max {q.max_marks} pts
                  </span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteQuestion(q.id);
                    }}
                    className="p-1.5 rounded text-[#64748B] hover:text-rose-400 hover:bg-rose-500/10 transition"
                    title="Delete Question"
                  >
                    <Trash2 size={16} />
                  </button>
                  {isExpanded ? (
                    <ChevronUp size={18} className="text-[#94A3B8]" />
                  ) : (
                    <ChevronDown size={18} className="text-[#94A3B8]" />
                  )}
                </div>
              </div>

              {/* Collapsible Criteria Section */}
              {isExpanded && (
                <div className="p-5 bg-[#0B0F19]/40 space-y-4">
                  <div className="flex items-center justify-between text-xs text-[#94A3B8] font-mono">
                    <span>EVALUATION CRITERIA & AI JUDGMENT RULES</span>
                    <button
                      type="button"
                      onClick={() => setTargetQuestionId(q.id)}
                      className="flex items-center space-x-1 text-[#38BDF8] hover:underline"
                    >
                      <Plus size={14} />
                      <span>Add Criterion</span>
                    </button>
                  </div>

                  <div className="space-y-3">
                    {q.criteria.map((crit, cIdx) => (
                      <div
                        key={crit.id}
                        className="p-4 rounded-lg bg-[#0F172A] border border-[#1E293B] flex items-start justify-between gap-4"
                      >
                        <div className="space-y-1.5 flex-1">
                          <div className="flex items-center space-x-2">
                            <span className="text-xs font-mono font-bold text-white">
                              Criterion {cIdx + 1}
                            </span>
                            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                              Max {crit.max_points} pts
                            </span>
                          </div>
                          <p className="text-xs text-white font-medium">{crit.description}</p>
                          <p className="text-[11px] text-[#94A3B8] font-mono flex items-center space-x-1">
                            <Sparkles size={12} className="text-amber-400 shrink-0" />
                            <span>AI Guideline: {crit.scoring_guidance}</span>
                          </p>
                        </div>

                        <button
                          type="button"
                          onClick={() => handleDeleteCriterion(q.id, crit.id)}
                          className="p-1 rounded text-[#64748B] hover:text-rose-400 hover:bg-rose-500/10 transition"
                          title="Delete Criterion"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}

                    {q.criteria.length === 0 && (
                      <div className="p-4 rounded-lg border border-dashed border-[#334155] text-center text-xs text-[#64748B]">
                        No criteria configured yet. Click "Add Criterion" to define grading logic.
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Add Question Modal */}
      {showAddQuestionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-2xl space-y-4 font-sans">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <FileCode size={18} className="text-[#38BDF8]" />
              <span>Add Assessment Question</span>
            </h3>

            <form onSubmit={handleAddQuestion} className="space-y-4 text-xs">
              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Question Prompt</label>
                <textarea
                  required
                  rows={3}
                  placeholder="e.g. Write algorithm to detect cycle in a directed graph using DFS..."
                  value={newPrompt}
                  onChange={(e) => setNewPrompt(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-[#94A3B8] mb-1 font-mono">Max Marks</label>
                  <input
                    type="number"
                    step="0.5"
                    min="1"
                    max="50"
                    required
                    value={newMaxMarks}
                    onChange={(e) => setNewMaxMarks(parseFloat(e.target.value))}
                    className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-[#94A3B8] mb-1 font-mono">Course Outcome</label>
                  <select
                    value={newCoTag}
                    onChange={(e) => setNewCoTag(e.target.value as any)}
                    className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                  >
                    <option value="CO1">CO1 - Foundations</option>
                    <option value="CO2">CO2 - Analysis</option>
                    <option value="CO3">CO3 - Implementation</option>
                    <option value="CO4">CO4 - Optimization</option>
                    <option value="CO5">CO5 - Architecture</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[#94A3B8] mb-1 font-mono">Bloom's Taxonomy</label>
                  <select
                    value={newBlooms}
                    onChange={(e) => setNewBlooms(e.target.value as any)}
                    className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                  >
                    <option value="L1">L1 - Remember</option>
                    <option value="L2">L2 - Understand</option>
                    <option value="L3">L3 - Apply</option>
                    <option value="L4">L4 - Analyze</option>
                    <option value="L5">L5 - Evaluate</option>
                  </select>
                </div>
              </div>

              <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
                <button
                  type="button"
                  onClick={() => setShowAddQuestionModal(false)}
                  className="px-3 py-1.5 rounded-md bg-[#1E293B] text-[#94A3B8] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded-md bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-medium shadow-md"
                >
                  Create Question
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Criterion Modal */}
      {targetQuestionId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-[#0F172A] border border-[#1E293B] rounded-xl p-6 shadow-2xl space-y-4 font-sans">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <Plus size={18} className="text-[#38BDF8]" />
              <span>Add Scoring Criterion</span>
            </h3>

            <form onSubmit={handleAddCriterion} className="space-y-4 text-xs">
              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Criterion Description</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Correct visited array and recursion stack logic"
                  value={critDesc}
                  onChange={(e) => setCritDesc(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">Max Criterion Points</label>
                <input
                  type="number"
                  step="0.5"
                  min="0.5"
                  max="20"
                  required
                  value={critMax}
                  onChange={(e) => setCritMax(parseFloat(e.target.value))}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white font-mono focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#94A3B8] mb-1 font-mono">AI Evaluation Guidance</label>
                <textarea
                  rows={3}
                  placeholder="e.g. Award 2.0 if both visited and recStack are updated. Deduct 0.5 if back edge condition is omitted."
                  value={critGuidance}
                  onChange={(e) => setCritGuidance(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0F19] border border-[#334155] rounded-md text-white focus:border-[#38BDF8] focus:outline-none"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
                <button
                  type="button"
                  onClick={() => setTargetQuestionId(null)}
                  className="px-3 py-1.5 rounded-md bg-[#1E293B] text-[#94A3B8] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded-md bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-medium shadow-md"
                >
                  Save Criterion
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
