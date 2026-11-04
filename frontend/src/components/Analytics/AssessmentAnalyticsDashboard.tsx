import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  AlertCircle,
  CheckCircle2,
  BarChart3,
  Users,
  Award,
  RefreshCw,
  TrendingDown,
  Layers,
  HelpCircle,
} from 'lucide-react';
import {
  AssessmentAnalyticsResponse,
  DifficultyCategory,
} from '../../types/analytics';

export interface AssessmentAnalyticsDashboardProps {
  assessmentId?: string;
  authToken?: string;
  initialData?: AssessmentAnalyticsResponse;
  onRefresh?: () => void;
}

export const AssessmentAnalyticsDashboard: React.FC<AssessmentAnalyticsDashboardProps> = ({
  assessmentId,
  authToken,
  initialData,
  onRefresh,
}) => {
  const [data, setData] = useState<AssessmentAnalyticsResponse | null>(
    initialData || null
  );
  const [loading, setLoading] = useState<boolean>(!initialData && Boolean(assessmentId));
  const [error, setError] = useState<string | null>(null);
  const [difficultyFilter, setDifficultyFilter] = useState<string>('ALL');

  const fetchAnalytics = async () => {
    if (!assessmentId) return;
    setLoading(true);
    setError(null);
    try {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };
      if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
      }

      const res = await fetch(`/api/v1/assessments/${assessmentId}/analytics`, {
        method: 'GET',
        headers,
      });

      if (!res.ok) {
        const errorJson = await res.json().catch(() => null);
        let errorMsg = `Failed to fetch analytics (Status ${res.status})`;
        if (typeof errorJson?.detail === 'string') {
          errorMsg = errorJson.detail;
        } else if (Array.isArray(errorJson?.detail)) {
          errorMsg = errorJson.detail
            .map((e: any) =>
              typeof e === 'string' ? e : e?.msg || JSON.stringify(e)
            )
            .join(', ');
        } else if (errorJson?.detail && typeof errorJson.detail === 'object') {
          errorMsg = errorJson.detail.msg || JSON.stringify(errorJson.detail);
        }
        throw new Error(errorMsg);
      }

      const json: AssessmentAnalyticsResponse = await res.json();
      setData(json);
    } catch (err: any) {
      setError(err.message || 'An error occurred while loading analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!initialData && assessmentId) {
      fetchAnalytics();
    }
  }, [assessmentId, initialData]);

  const handleRefresh = () => {
    if (onRefresh) {
      onRefresh();
    }
    if (assessmentId) {
      fetchAnalytics();
    }
  };

  const getDifficultyBadge = (category: DifficultyCategory) => {
    switch (category) {
      case 'EASY':
        return (
          <span
            data-testid="badge-difficulty-easy"
            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800"
          >
            Easy (P &ge; 0.70)
          </span>
        );
      case 'MEDIUM':
        return (
          <span
            data-testid="badge-difficulty-medium"
            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800"
          >
            Medium (0.40 &le; P &lt; 0.70)
          </span>
        );
      case 'HARD':
        return (
          <span
            data-testid="badge-difficulty-hard"
            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-800"
          >
            Hard (P &lt; 0.40)
          </span>
        );
      case 'NOT_EVALUATED':
      default:
        return (
          <span
            data-testid="badge-difficulty-not-evaluated"
            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700"
          >
            Not Evaluated
          </span>
        );
    }
  };

  const getProgressBarColor = (category: DifficultyCategory) => {
    switch (category) {
      case 'EASY':
        return 'bg-emerald-500';
      case 'MEDIUM':
        return 'bg-amber-500';
      case 'HARD':
        return 'bg-rose-500';
      default:
        return 'bg-slate-300';
    }
  };

  if (loading) {
    return (
      <div
        data-testid="analytics-loading"
        className="flex flex-col items-center justify-center min-h-[360px] p-8 text-slate-500 space-y-4"
      >
        <RefreshCw className="w-8 h-8 animate-spin text-indigo-600" />
        <p className="text-sm font-medium">Loading cohort analytics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div
        data-testid="analytics-error"
        className="max-w-4xl mx-auto my-6 p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 space-y-4 shadow-sm"
      >
        <div className="flex items-center space-x-3">
          <AlertCircle className="w-6 h-6 text-rose-600 shrink-0" />
          <h3 className="text-base font-semibold">Error Loading Analytics</h3>
        </div>
        <p className="text-sm text-rose-700" data-testid="error-message">
          {error}
        </p>
        <button
          type="button"
          onClick={handleRefresh}
          className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-lg text-white bg-rose-600 hover:bg-rose-700 transition"
          data-testid="btn-retry"
        >
          <RefreshCw className="w-4 h-4 mr-2" />
          Retry
        </button>
      </div>
    );
  }

  if (!data) {
    return null;
  }

  const filteredQuestions = data.questions.filter((q) => {
    if (difficultyFilter === 'ALL') return true;
    return q.difficulty_category === difficultyFilter;
  });

  const totalDeductionThemes = data.questions.flatMap((q) =>
    q.deduction_themes.map((theme) => ({
      ...theme,
      question_number: q.question_number,
      co_tag: q.co_tag,
    }))
  );

  return (
    <div
      data-testid="assessment-analytics-dashboard"
      className="max-w-6xl mx-auto p-4 sm:p-6 space-y-8 bg-slate-50 min-h-screen text-slate-900"
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <div className="flex items-center space-x-3">
            <h1
              data-testid="assessment-title"
              className="text-2xl font-bold tracking-tight text-slate-900"
            >
              {data.assessment_title}
            </h1>
            {data.course_code && (
              <span
                data-testid="course-code-badge"
                className="px-2.5 py-0.5 rounded-md text-xs font-semibold bg-indigo-100 text-indigo-700 uppercase"
              >
                {data.course_code}
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Question Difficulty & Cohort Misconception Analytics (PII Scrubbed)
          </p>
        </div>

        <button
          type="button"
          onClick={handleRefresh}
          className="inline-flex items-center px-3.5 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition"
          data-testid="btn-refresh"
        >
          <RefreshCw className="w-4 h-4 mr-2 text-slate-500" />
          Refresh
        </button>
      </div>

      {/* Cohort Alert Callouts */}
      {data.cohort_alerts && data.cohort_alerts.length > 0 && (
        <div data-testid="cohort-alerts-section" className="space-y-3">
          <div className="flex items-center space-x-2 text-slate-700 font-semibold text-sm">
            <AlertTriangle className="w-4 h-4 text-amber-500" />
            <span>High Deduction & Misconception Alerts</span>
          </div>
          <div className="space-y-2">
            {data.cohort_alerts.map((alert, idx) => (
              <div
                key={`alert-${idx}`}
                data-testid="cohort-alert-callout"
                className={`flex items-start justify-between p-4 rounded-xl border ${
                  alert.severity === 'CRITICAL'
                    ? 'bg-rose-50 border-rose-200 text-rose-900'
                    : 'bg-amber-50 border-amber-200 text-amber-900'
                } shadow-sm transition`}
              >
                <div className="flex items-start space-x-3">
                  {alert.severity === 'CRITICAL' ? (
                    <AlertCircle className="w-5 h-5 text-rose-600 mt-0.5 shrink-0" />
                  ) : (
                    <AlertTriangle className="w-5 h-5 text-amber-600 mt-0.5 shrink-0" />
                  )}
                  <div>
                    <p
                      data-testid="alert-message"
                      className="text-sm font-semibold"
                    >
                      {alert.message}
                    </p>
                    <p className="text-xs text-slate-600 mt-0.5">
                      Impacts {alert.cohort_percentage}% of evaluated students in Question{' '}
                      {alert.question_number}
                      {alert.criterion_description
                        ? ` (${alert.criterion_description})`
                        : ''}
                    </p>
                  </div>
                </div>
                <span
                  data-testid="alert-severity-badge"
                  className={`px-2 py-0.5 rounded text-xs font-bold uppercase tracking-wider ${
                    alert.severity === 'CRITICAL'
                      ? 'bg-rose-200 text-rose-800'
                      : 'bg-amber-200 text-amber-800'
                  }`}
                >
                  {alert.severity}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Zero evaluated booklets notice */}
      {data.total_students_evaluated === 0 && (
        <div
          data-testid="zero-evaluated-notice"
          className="p-4 bg-slate-100 border border-slate-200 rounded-xl text-slate-700 text-sm flex items-center space-x-3"
        >
          <HelpCircle className="w-5 h-5 text-slate-400 shrink-0" />
          <span>
            No evaluated booklets recorded yet for this assessment. Question
            breakdowns are initialized to zero until teacher evaluations are approved.
          </span>
        </div>
      )}

      {/* Cohort Overview Cards Grid */}
      <div
        data-testid="overview-cards-grid"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
      >
        {/* Evaluated Students */}
        <div className="p-5 bg-white rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Evaluated Students
            </span>
            <Users className="w-4 h-4 text-indigo-500" />
          </div>
          <div
            data-testid="total-students-evaluated"
            className="text-2xl font-bold text-slate-900"
          >
            {data.total_students_evaluated}
          </div>
          <p className="text-xs text-slate-500">Total booklets evaluated</p>
        </div>

        {/* Cohort Average Score */}
        <div className="p-5 bg-white rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Cohort Average
            </span>
            <Award className="w-4 h-4 text-emerald-500" />
          </div>
          <div
            data-testid="cohort-average-score"
            className="text-2xl font-bold text-slate-900"
          >
            {data.average_score.toFixed(1)} / {data.total_marks.toFixed(1)}
          </div>
          <p className="text-xs text-slate-500">
            {data.total_marks > 0
              ? `${((data.average_score / data.total_marks) * 100).toFixed(1)}% class average`
              : '0.0%'}
          </p>
        </div>

        {/* Overall Difficulty */}
        <div className="p-5 bg-white rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Assessment Difficulty
            </span>
            <BarChart3 className="w-4 h-4 text-amber-500" />
          </div>
          <div data-testid="overall-difficulty-badge">
            {getDifficultyBadge(data.difficulty_category)}
          </div>
          <p className="text-xs text-slate-500">Psychometric difficulty level</p>
        </div>

        {/* Questions Count */}
        <div className="p-5 bg-white rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">
              Questions
            </span>
            <Layers className="w-4 h-4 text-indigo-500" />
          </div>
          <div
            data-testid="total-questions-count"
            className="text-2xl font-bold text-slate-900"
          >
            {data.questions.length}
          </div>
          <p className="text-xs text-slate-500">Configured test questions</p>
        </div>
      </div>

      {/* Question Difficulty & Deduction Rates Breakdown */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              Question Facility Index &amp; Difficulty Breakdown
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Psychometric Facility Value P = Average Score / Max Marks (Easy: P &ge; 0.70, Medium: 0.40 &le; P &lt; 0.70, Hard: P &lt; 0.40)
            </p>
          </div>

          {/* Difficulty Filter */}
          <div
            data-testid="difficulty-filter-tabs"
            className="flex items-center space-x-1 bg-slate-100 p-1 rounded-lg text-xs font-medium text-slate-600"
          >
            {['ALL', 'EASY', 'MEDIUM', 'HARD'].map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setDifficultyFilter(cat)}
                data-testid={`filter-${cat.toLowerCase()}`}
                className={`px-3 py-1.5 rounded-md transition ${
                  difficultyFilter === cat
                    ? 'bg-white text-slate-900 shadow-sm font-semibold'
                    : 'hover:text-slate-900'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {filteredQuestions.length === 0 ? (
          <div
            data-testid="no-questions-match"
            className="text-center py-8 text-sm text-slate-500"
          >
            No questions match difficulty filter &quot;{difficultyFilter}&quot;.
          </div>
        ) : (
          <div data-testid="question-difficulty-list" className="space-y-4">
            {filteredQuestions.map((q) => (
              <div
                key={q.question_id}
                data-testid={`question-item-${q.question_number}`}
                className="p-4 rounded-xl border border-slate-200 hover:border-slate-300 transition bg-slate-50/50 space-y-3"
              >
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                  <div className="flex items-center space-x-3">
                    <span className="font-bold text-slate-900 text-sm">
                      Question {q.question_number}
                    </span>
                    <span
                      data-testid={`badge-co-${q.question_number}`}
                      className="px-2 py-0.5 rounded text-xs font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200"
                    >
                      {q.co_tag}
                    </span>
                    <span
                      data-testid={`badge-blooms-${q.question_number}`}
                      className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-50 text-purple-700 border border-purple-200"
                    >
                      {q.blooms_level}
                    </span>
                    {getDifficultyBadge(q.difficulty_category)}
                  </div>

                  <div className="flex items-center space-x-4 text-xs">
                    <span className="text-slate-600">
                      Average:{' '}
                      <strong className="text-slate-900">
                        {q.average_score.toFixed(1)} / {q.max_marks.toFixed(1)}
                      </strong>
                    </span>
                    <span
                      data-testid={`deduction-rate-${q.question_number}`}
                      className={`inline-flex items-center px-2 py-0.5 rounded font-medium ${
                        q.deduction_rate >= 40
                          ? 'bg-rose-100 text-rose-800'
                          : q.deduction_rate > 0
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-emerald-100 text-emerald-800'
                      }`}
                    >
                      <TrendingDown className="w-3 h-3 mr-1" />
                      Deduction Rate: {q.deduction_rate}%
                    </span>
                  </div>
                </div>

                {/* Facility Progress Bar */}
                <div className="space-y-1">
                  <div className="flex justify-between text-xs text-slate-500 font-medium">
                    <span>Facility Index (P)</span>
                    <span data-testid={`p-value-${q.question_number}`}>
                      P = {q.difficulty_index.toFixed(3)} (
                      {(q.difficulty_index * 100).toFixed(1)}%)
                    </span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden">
                    <div
                      data-testid={`progress-bar-${q.question_number}`}
                      className={`h-full rounded-full transition-all duration-500 ${getProgressBarColor(
                        q.difficulty_category
                      )}`}
                      style={{
                        width: `${Math.min(100, Math.max(0, q.difficulty_index * 100))}%`,
                      }}
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Clustered Misconceptions & Deduction Themes */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-6">
        <div>
          <h2 className="text-lg font-bold text-slate-900">
            Cohort Misconceptions &amp; Clustered Deduction Themes
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Aggregated rubric criteria where students lost marks, highlighting specific conceptual gaps without individual PII.
          </p>
        </div>

        {totalDeductionThemes.length === 0 ? (
          <div
            data-testid="no-deduction-themes"
            className="p-8 text-center bg-slate-50 border border-dashed border-slate-200 rounded-xl space-y-2 text-slate-500"
          >
            <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto" />
            <p className="text-sm font-medium">
              No recurrent misconception patterns detected.
            </p>
            <p className="text-xs">
              All evaluated submissions received full marks or no criteria mark loss was recorded.
            </p>
          </div>
        ) : (
          <div
            data-testid="deduction-themes-grid"
            className="grid grid-cols-1 md:grid-cols-2 gap-4"
          >
            {totalDeductionThemes.map((theme, idx) => (
              <div
                key={`theme-${theme.question_number}-${idx}`}
                data-testid={`theme-card-${theme.question_number}-${idx}`}
                className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3 hover:border-slate-300 transition shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                      Question {theme.question_number}
                    </span>
                    <h3
                      data-testid="theme-criterion-description"
                      className="text-sm font-bold text-slate-900 mt-1"
                    >
                      {theme.criterion_description}
                    </h3>
                  </div>

                  <span
                    data-testid="theme-cohort-pct"
                    className="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold bg-rose-100 text-rose-800"
                  >
                    {theme.cohort_percentage}% cohort
                  </span>
                </div>

                <p
                  data-testid="theme-sanitized-summary"
                  className="text-xs text-slate-600 leading-relaxed"
                >
                  {theme.sanitized_reason_summary}
                </p>

                <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-200/60">
                  <span data-testid="theme-affected-students">
                    Affected:{' '}
                    <strong className="text-slate-800">
                      {theme.affected_student_count} student
                      {theme.affected_student_count !== 1 ? 's' : ''}
                    </strong>
                  </span>
                  <span
                    data-testid="theme-avg-loss"
                    className="text-rose-600 font-semibold"
                  >
                    Avg loss: -{theme.average_mark_loss.toFixed(1)} marks
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
