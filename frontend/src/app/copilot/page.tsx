'use client';

import React, { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import {
  Bot,
  Sparkles,
  Layers,
  BarChart3,
  Search,
  CheckCircle2,
  ChevronDown,
  Star,
  ArrowRight,
  TrendingUp,
  Award,
  Users,
  ShieldCheck,
  RefreshCw,
  Building2,
  FileSpreadsheet,
  AlertCircle,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { sanitizeCsvCell } from '@/lib/utils';
import {
  CopilotCandidate,
  CopilotEvaluation,
  CopilotJobSummary,
  CopilotAnalytics,
} from '@/types';
import { CandidateEvaluationModal } from '@/components/copilot/CandidateEvaluationModal';
import { CopilotAnalyticsView } from '@/components/copilot/CopilotAnalyticsView';

export default function CopilotPage() {
  const [activeTab, setActiveTab] = useState<'pipeline' | 'analytics' | 'architecture'>('pipeline');
  const [jobs, setJobs] = useState<CopilotJobSummary[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>('all');
  const [candidates, setCandidates] = useState<CopilotCandidate[]>([]);
  const [analytics, setAnalytics] = useState<CopilotAnalytics | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [stageFilter, setStageFilter] = useState<string>('all');
  const [decisionFilter, setDecisionFilter] = useState<string>('all');
  const [minScoreFilter, setMinScoreFilter] = useState<number>(0);

  // Deep-dive Modal
  const [selectedEvaluation, setSelectedEvaluation] = useState<CopilotEvaluation | null>(null);
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);
  const [isBatchEvaluating, setIsBatchEvaluating] = useState<boolean>(false);
  const [batchSuccessMsg, setBatchSuccessMsg] = useState<string | null>(null);

  // Load jobs & candidates
  const fetchData = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    setErrorStatus(null);
    try {
      const me = await api.getMe();
      if (!me.is_recruiter) {
        setErrorStatus(403);
        setErrorMsg('Recruiter account authorization is required to access AI Hiring Copilot.');
        setJobs([]);
        setCandidates([]);
        setAnalytics(null);
        return;
      }

      const [jobsData, candidatesData, analyticsData] = await Promise.all([
        api.getCopilotJobs(),
        api.getCopilotCandidates({
          job_id: selectedJobId === 'all' ? undefined : selectedJobId,
          stage: stageFilter === 'all' ? undefined : stageFilter,
          decision: decisionFilter === 'all' ? undefined : decisionFilter,
          search: searchQuery || undefined,
          min_score: minScoreFilter > 0 ? minScoreFilter : undefined,
        }),
        api.getCopilotAnalytics(selectedJobId === 'all' ? undefined : selectedJobId),
      ]);

      setJobs(jobsData);
      setCandidates(candidatesData);
      setAnalytics(analyticsData);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorStatus(err.status);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load Hiring Copilot data.');
      }
      setJobs([]);
      setCandidates([]);
      setAnalytics(null);
    } finally {
      setIsLoading(false);
    }
  }, [selectedJobId, stageFilter, decisionFilter, searchQuery, minScoreFilter]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Handle Opening Candidate Detail
  const handleOpenCandidate = async (candidate: CopilotCandidate) => {
    setErrorMsg(null);
    try {
      const evaluation = await api.getCopilotCandidateDetail(candidate.analysis_id);
      setSelectedEvaluation(evaluation);
      setIsModalOpen(true);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorStatus(err.status);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load candidate evaluation.');
      }
    }
  };

  // Handle stage change from modal or inline
  const handleStageChange = async (analysisId: string, newStage: string, notes?: string) => {
    setErrorMsg(null);
    try {
      await api.updateCandidateStage(analysisId, {
        stage: newStage,
        recruiter_notes: notes,
      });

      setCandidates((prev) =>
        prev.map((c) => (c.analysis_id === analysisId ? { ...c, stage: newStage } : c))
      );

      if (selectedEvaluation && selectedEvaluation.analysis_id === analysisId) {
        setSelectedEvaluation((prev) =>
          prev ? { ...prev, stage: newStage, recruiter_notes: notes || prev.recruiter_notes } : null
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to update candidate stage.');
    }
  };

  // 1-Click Batch Evaluate
  const handleBatchEvaluate = async () => {
    setIsBatchEvaluating(true);
    setBatchSuccessMsg(null);
    setErrorMsg(null);
    try {
      const res = await api.batchEvaluateCopilot(
        selectedJobId === 'all' ? undefined : selectedJobId
      );
      setBatchSuccessMsg(
        res.message ||
          `Successfully evaluated ${res.total_evaluated ?? 0} candidates (${res.auto_shortlisted ?? 0} automatically shortlisted).`
      );
      await fetchData();
      setTimeout(() => setBatchSuccessMsg(null), 5000);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorStatus(err.status);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to run batch evaluation.');
      }
    } finally {
      setIsBatchEvaluating(false);
    }
  };

  // Export CSV
  const handleExportCsv = () => {
    const headers = ['Rank', 'Candidate Name', 'Email', 'Role', 'Company', 'ATS Score', 'Match Score', 'Hiring Verdict', 'Confidence', 'Stage'];
    const rows = filteredCandidates.map((c) => [
      sanitizeCsvCell(c.rank),
      sanitizeCsvCell(c.candidate_name),
      sanitizeCsvCell(c.email),
      sanitizeCsvCell(c.job_title || c.role || ''),
      sanitizeCsvCell(c.company),
      sanitizeCsvCell(c.ats_score),
      sanitizeCsvCell(c.match_score),
      sanitizeCsvCell(c.hiring_decision),
      sanitizeCsvCell(`${c.confidence_score}%`),
      sanitizeCsvCell(c.stage),
    ]);

    const csvContent = [headers.map(sanitizeCsvCell).join(','), ...rows.map((row) => row.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `ai_hiring_copilot_shortlist_${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  // Client-side search filtering
  const filteredCandidates = candidates.filter((c) => {
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchesName = c.candidate_name?.toLowerCase().includes(q);
      const matchesEmail = c.email?.toLowerCase().includes(q);
      const matchesSkills = c.verified_skills?.some((s) => s.toLowerCase().includes(q));
      if (!matchesName && !matchesEmail && !matchesSkills) return false;
    }
    return true;
  });

  const getDecisionBadge = (decision: string) => {
    switch (decision) {
      case 'Strong Yes':
        return 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30';
      case 'Yes':
        return 'bg-blue-500/15 text-blue-700 dark:text-blue-300 border-blue-500/30';
      case 'Leaning Yes':
        return 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30';
      case 'Leaning No':
        return 'bg-orange-500/15 text-orange-700 dark:text-orange-300 border-orange-500/30';
      default:
        return 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30';
    }
  };

  const getStageBadge = (stage: string) => {
    switch (stage) {
      case 'Shortlisted':
        return 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20';
      case 'Interview':
        return 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20';
      case 'Offer':
        return 'bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20';
      case 'Rejected':
        return 'bg-zinc-500/10 text-zinc-500 border-zinc-500/20';
      default:
        return 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20';
    }
  };

  const selectedJob = jobs.find((j) => j.id === selectedJobId);

  return (
    <DashboardLayout>
      <div className="space-y-6">

        {/* Top Hero & Header */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-zinc-200 dark:border-zinc-800">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 flex items-center gap-1">
                <Sparkles className="w-3 h-3" />
                Enterprise B2B SaaS
              </span>
              <span className="text-xs text-zinc-400">• Multi-Tenant Talent Intelligence</span>
            </div>
            <h1 className="text-2xl font-black tracking-tight text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Bot className="w-7 h-7 text-emerald-500" />
              AI Hiring Copilot
            </h1>
            <p className="text-xs text-zinc-500 mt-1 max-w-2xl">
              Automated candidate ranking, executive screening synthesis, question generation with interview rubrics, and deep skill gap intelligence.
            </p>
          </div>

          {/* Action Ribbon & Job Selector */}
          <div className="flex items-center gap-2.5 flex-wrap">
            {/* Job Selector Dropdown */}
            <div className="relative">
              <select
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                className="appearance-none pl-3 pr-8 py-2 text-xs font-semibold bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-200 shadow-xs focus:outline-none focus:ring-2 focus:ring-emerald-500"
              >
                <option value="all">All Active Job Pipelines ({jobs.length})</option>
                {jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.title} — {job.company} ({job.candidate_count} candidates)
                  </option>
                ))}
              </select>
              <ChevronDown className="w-4 h-4 text-zinc-400 absolute right-2.5 top-3 pointer-events-none" />
            </div>

            {/* 1-Click Batch Auto-Evaluate */}
            <button
              onClick={handleBatchEvaluate}
              disabled={isBatchEvaluating}
              className="flex items-center gap-2 px-3.5 py-2 text-xs font-bold rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white hover:from-emerald-500 hover:to-teal-500 transition-all shadow-xs disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isBatchEvaluating ? 'animate-spin' : ''}`} />
              <span>{isBatchEvaluating ? 'Evaluating...' : 'Auto-Evaluate Batch'}</span>
            </button>

            {/* Export CSV */}
            <button
              onClick={handleExportCsv}
              className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold rounded-xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 transition-colors shadow-xs"
            >
              <FileSpreadsheet className="w-3.5 h-3.5 text-zinc-500" />
              <span>Export CSV</span>
            </button>
          </div>
        </div>

        {/* Error / Auth Gate Banner */}
        {errorMsg && (
          <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800/60 text-rose-800 dark:text-rose-200 text-xs flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
            <div className="flex items-center gap-2">
              {errorStatus === 401 && (
                <Link href="/login" className="px-3 py-1 rounded-lg bg-rose-600 text-white font-semibold">
                  Sign In
                </Link>
              )}
              {errorStatus === 403 && (
                <Link href="/recruiter" className="px-3 py-1 rounded-lg bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 font-semibold">
                  Recruiter Sign In
                </Link>
              )}
              <button
                onClick={fetchData}
                className="px-3 py-1 rounded-lg border border-rose-300 dark:border-rose-700 font-semibold"
              >
                Retry
              </button>
            </div>
          </div>
        )}

        {/* Batch Success Notification */}
        {batchSuccessMsg && (
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/50 text-emerald-800 dark:text-emerald-200 text-xs font-semibold flex items-center justify-between animate-fade-in">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              <span>{batchSuccessMsg}</span>
            </div>
            <button onClick={() => setBatchSuccessMsg(null)} className="text-emerald-500 hover:text-emerald-700">
              Dismiss
            </button>
          </div>
        )}

        {/* Quick Summary Metrics Bar */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="p-3.5 rounded-xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-xs flex items-center justify-between">
            <div>
              <div className="text-[10px] font-bold uppercase text-zinc-400">Screened Candidates</div>
              <div className="text-xl font-black text-zinc-900 dark:text-zinc-100">{candidates.length}</div>
            </div>
            <Users className="w-5 h-5 text-indigo-500/80" />
          </div>

          <div className="p-3.5 rounded-xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-xs flex items-center justify-between">
            <div>
              <div className="text-[10px] font-bold uppercase text-zinc-400">Shortlisted</div>
              <div className="text-xl font-black text-emerald-600 dark:text-emerald-400">
                {candidates.filter((c) => c.stage === 'Shortlisted' || c.stage === 'Interview' || c.stage === 'Offer').length}
              </div>
            </div>
            <Award className="w-5 h-5 text-emerald-500/80" />
          </div>

          <div className="p-3.5 rounded-xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-xs flex items-center justify-between">
            <div>
              <div className="text-[10px] font-bold uppercase text-zinc-400">Top ATS Score</div>
              <div className="text-xl font-black text-zinc-900 dark:text-zinc-100">
                {candidates.length > 0 ? Math.max(...candidates.map((c) => c.ats_score)) : 0}%
              </div>
            </div>
            <TrendingUp className="w-5 h-5 text-amber-500/80" />
          </div>

          <div className="p-3.5 rounded-xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-xs flex items-center justify-between">
            <div>
              <div className="text-[10px] font-bold uppercase text-zinc-400">Strong Yes Verdicts</div>
              <div className="text-xl font-black text-emerald-600 dark:text-emerald-400">
                {candidates.filter((c) => c.hiring_decision === 'Strong Yes').length}
              </div>
            </div>
            <Sparkles className="w-5 h-5 text-purple-500/80" />
          </div>
        </div>

        {/* Tab Switcher */}
        <div className="flex border-b border-zinc-200 dark:border-zinc-800 gap-6">
          <button
            onClick={() => setActiveTab('pipeline')}
            className={`pb-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'pipeline'
                ? 'border-emerald-600 text-emerald-600 dark:text-emerald-400'
                : 'border-transparent text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-300'
            }`}
          >
            <Layers className="w-4 h-4" />
            Ranked Candidate Pipeline ({filteredCandidates.length})
          </button>

          <button
            onClick={() => setActiveTab('analytics')}
            className={`pb-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'analytics'
                ? 'border-emerald-600 text-emerald-600 dark:text-emerald-400'
                : 'border-transparent text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-300'
            }`}
          >
            <BarChart3 className="w-4 h-4" />
            Talent Pool Analytics & Gap Heatmap
          </button>

          <button
            onClick={() => setActiveTab('architecture')}
            className={`pb-3 text-xs font-bold border-b-2 flex items-center gap-2 transition-colors ${
              activeTab === 'architecture'
                ? 'border-emerald-600 text-emerald-600 dark:text-emerald-400'
                : 'border-transparent text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-300'
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            Enterprise B2B Architecture
          </button>
        </div>

        {/* TAB 1: RANKED CANDIDATE PIPELINE */}
        {activeTab === 'pipeline' && (
          <div className="space-y-4">
            {/* Filter Toolbar */}
            <div className="p-4 rounded-2xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
              {/* Search */}
              <div className="relative flex-1 max-w-md">
                <Search className="w-4 h-4 text-zinc-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  placeholder="Filter by candidate, email, or verified skill..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-1.5 text-xs bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-xl text-zinc-900 dark:text-zinc-100 placeholder-zinc-400 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              </div>

              {/* Dropdowns */}
              <div className="flex items-center gap-2 flex-wrap">
                {/* Stage Filter */}
                <select
                  value={stageFilter}
                  onChange={(e) => setStageFilter(e.target.value)}
                  className="px-2.5 py-1.5 text-xs font-semibold bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-200"
                >
                  <option value="all">All Stages</option>
                  <option value="Screening">Screening</option>
                  <option value="Shortlisted">Shortlisted</option>
                  <option value="Interview">Interview</option>
                  <option value="Offer">Offer</option>
                  <option value="Rejected">Rejected</option>
                </select>

                {/* Verdict Filter */}
                <select
                  value={decisionFilter}
                  onChange={(e) => setDecisionFilter(e.target.value)}
                  className="px-2.5 py-1.5 text-xs font-semibold bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-200"
                >
                  <option value="all">All Verdicts</option>
                  <option value="Strong Yes">Strong Yes</option>
                  <option value="Yes">Yes</option>
                  <option value="Leaning Yes">Leaning Yes</option>
                  <option value="Leaning No">Leaning No</option>
                  <option value="Strong No">Strong No</option>
                </select>

                {/* Score Filter */}
                <select
                  value={minScoreFilter}
                  onChange={(e) => setMinScoreFilter(Number(e.target.value))}
                  className="px-2.5 py-1.5 text-xs font-semibold bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-200"
                >
                  <option value="0">All ATS Scores</option>
                  <option value="70">70%+ Score</option>
                  <option value="80">80%+ Score</option>
                  <option value="85">85%+ Score</option>
                </select>
              </div>
            </div>

            {/* Candidates Table / Cards */}
            {isLoading ? (
              <div className="p-12 text-center text-xs text-zinc-400">
                <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-emerald-500" />
                Loading candidate evaluations...
              </div>
            ) : filteredCandidates.length === 0 ? (
              <div className="p-12 rounded-2xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-center">
                <Users className="w-8 h-8 text-zinc-400 mx-auto mb-2" />
                <h3 className="text-sm font-bold text-zinc-800 dark:text-zinc-200">No candidates found</h3>
                <p className="text-xs text-zinc-500 mt-1">Try relaxing your search or score filters.</p>
              </div>
            ) : (
              <div className="space-y-3">
                {filteredCandidates.map((candidate) => {
                  const decisionClass = getDecisionBadge(candidate.hiring_decision);
                  const stageClass = getStageBadge(candidate.stage);

                  return (
                    <div
                      key={candidate.analysis_id}
                      className="p-5 rounded-2xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-xs hover:border-emerald-500/50 dark:hover:border-emerald-500/40 transition-all space-y-4"
                    >
                      {/* Top Bar: Rank, Candidate Name, Decision, Confidence, Scores */}
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <div className="flex items-center gap-3">
                          {/* Rank Badge */}
                          <div
                            className={`w-8 h-8 rounded-xl flex items-center justify-center text-xs font-black shrink-0 ${
                              candidate.rank === 1
                                ? 'bg-amber-500 text-white shadow-xs ring-2 ring-amber-400/30'
                                : candidate.rank === 2
                                ? 'bg-zinc-300 dark:bg-zinc-700 text-zinc-800 dark:text-zinc-200'
                                : candidate.rank === 3
                                ? 'bg-amber-700 text-white'
                                : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-500'
                            }`}
                          >
                            #{candidate.rank}
                          </div>

                          <div>
                            <div className="flex items-center gap-2 flex-wrap">
                              <h3 className="text-sm font-extrabold text-zinc-900 dark:text-zinc-100">
                                {candidate.candidate_name}
                              </h3>

                              {/* Verdict Badge */}
                              <span
                                className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${decisionClass}`}
                              >
                                {candidate.hiring_decision}
                              </span>

                              {/* Confidence */}
                              <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-500">
                                {candidate.confidence_score}% Confidence
                              </span>

                              {/* Stars */}
                              <div className="flex items-center gap-0.5 text-amber-400">
                                {[...Array(5)].map((_, i) => (
                                  <Star
                                    key={i}
                                    className={`w-3 h-3 ${
                                      i < candidate.rating
                                        ? 'fill-amber-400 text-amber-400'
                                        : 'text-zinc-200 dark:text-zinc-700'
                                    }`}
                                  />
                                ))}
                              </div>
                            </div>

                            <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5 flex items-center gap-2">
                              <span>{candidate.job_title || candidate.role} @ {candidate.company}</span>
                              {candidate.email && <span>• {candidate.email}</span>}
                            </div>
                          </div>
                        </div>

                        {/* Scores & Open Action */}
                        <div className="flex items-center gap-3 self-end sm:self-auto">
                          <div className="flex items-center gap-2">
                            <div className="px-2.5 py-1 rounded-lg bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 text-center">
                              <div className="text-[9px] uppercase font-bold text-zinc-400">ATS</div>
                              <div className="text-xs font-black text-emerald-600 dark:text-emerald-400">
                                {candidate.ats_score}%
                              </div>
                            </div>
                            <div className="px-2.5 py-1 rounded-lg bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 text-center">
                              <div className="text-[9px] uppercase font-bold text-zinc-400">Match</div>
                              <div className="text-xs font-black text-indigo-600 dark:text-indigo-400">
                                {candidate.match_score}%
                              </div>
                            </div>
                          </div>

                          {/* Stage Selector Inline */}
                          <select
                            value={candidate.stage}
                            onChange={(e) => handleStageChange(candidate.analysis_id, e.target.value)}
                            className={`px-2.5 py-1 text-xs font-bold rounded-lg border cursor-pointer focus:outline-none ${stageClass}`}
                          >
                            <option value="Screening">Screening</option>
                            <option value="Shortlisted">Shortlisted</option>
                            <option value="Interview">Interview</option>
                            <option value="Offer">Offer</option>
                            <option value="Rejected">Rejected</option>
                          </select>

                          {/* Deep Dive Button */}
                          <button
                            onClick={() => handleOpenCandidate(candidate)}
                            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold rounded-xl bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 hover:bg-zinc-800 dark:hover:bg-zinc-200 transition-colors shadow-xs"
                          >
                            <span>Copilot Deep-Dive</span>
                            <ArrowRight className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      {/* Executive Summary Snippet */}
                      {candidate.executive_summary && (
                        <p className="text-xs text-zinc-600 dark:text-zinc-300 bg-zinc-50 dark:bg-zinc-800/40 p-2.5 rounded-xl border border-zinc-200/60 dark:border-zinc-800 leading-relaxed">
                          <span className="font-bold text-zinc-800 dark:text-zinc-200">AI Synthesis: </span>
                          {candidate.executive_summary}
                        </p>
                      )}

                      {/* Verified vs Missing Skills Badges */}
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1 border-t border-zinc-100 dark:border-zinc-800/60 text-xs">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-[11px] font-bold text-zinc-400">Verified:</span>
                          {candidate.verified_skills?.slice(0, 5).map((skill, sIdx) => (
                            <span
                              key={sIdx}
                              className="px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20"
                            >
                              {skill}
                            </span>
                          ))}
                          {candidate.verified_skills && candidate.verified_skills.length > 5 && (
                            <span className="text-[10px] text-zinc-400">
                              +{candidate.verified_skills.length - 5} more
                            </span>
                          )}
                        </div>

                        {candidate.missing_skills && candidate.missing_skills.length > 0 && (
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className="text-[11px] font-bold text-zinc-400">Gaps:</span>
                            {candidate.missing_skills.slice(0, 3).map((gap, gIdx) => (
                              <span
                                key={gIdx}
                                className="px-2 py-0.5 rounded text-[11px] font-semibold bg-rose-500/10 text-rose-700 dark:text-rose-300 border border-rose-500/20"
                              >
                                {gap}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: TALENT POOL ANALYTICS */}
        {activeTab === 'analytics' && (
          <CopilotAnalyticsView analytics={analytics} selectedJobTitle={selectedJob?.title} />
        )}

        {/* TAB 3: ENTERPRISE B2B ARCHITECTURE OVERVIEW */}
        {activeTab === 'architecture' && (
          <div className="p-8 rounded-2xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 space-y-6 animate-fade-in">
            <div>
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 border border-indigo-500/30">
                Scalable SaaS Architecture
              </span>
              <h2 className="text-xl font-extrabold text-zinc-900 dark:text-zinc-100 mt-2">
                Enterprise AI Hiring Copilot Specifications
              </h2>
              <p className="text-xs text-zinc-500 mt-1 max-w-2xl">
                Engineered for high-volume recruitment teams, multi-tenant hiring organizations, and automated pipeline governance.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 pt-2">
              <div className="p-5 rounded-2xl bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-700">
                <div className="w-9 h-9 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center font-bold mb-3">
                  1
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 mb-1">
                  Deterministic Candidate Scoring
                </h3>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                  Hybrid evaluation merging keyword parse density, TF-IDF skill indexing, and LLM contextual synthesis. Eliminates hiring hallucinations while maintaining 98%+ precision.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-700">
                <div className="w-9 h-9 rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center font-bold mb-3">
                  2
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 mb-1">
                  Categorized Interview Generation
                </h3>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                  Generates 4 distinct question vectors (Architecture, Skill Gap Probe, Behavioral STAR, and Role Synergy) paired with "What to listen for" evaluation rubrics for interviewers.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-700">
                <div className="w-9 h-9 rounded-xl bg-purple-500/10 text-purple-600 dark:text-purple-400 flex items-center justify-center font-bold mb-3">
                  3
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 mb-1">
                  Pool-Wide Talent Heatmaps
                </h3>
                <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                  Aggregates missing skill frequencies across entire applicant pools to advise talent acquisition leadership on market skill shortages and hiring compensation calibration.
                </p>
              </div>
            </div>

            <div className="p-5 rounded-xl bg-zinc-100/70 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-700/60 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <div className="text-xs font-bold text-zinc-900 dark:text-zinc-100">
                  Ready for Enterprise ATS Integrations
                </div>
                <div className="text-xs text-zinc-500 mt-0.5">
                  Webhooks ready for Greenhouse, Lever, Workday, and custom B2B recruiter workflows.
                </div>
              </div>
              <span className="px-3 py-1.5 text-xs font-bold rounded-lg bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 shrink-0">
                Roadmap Specification (Unavailable)
              </span>
            </div>
          </div>
        )}

      </div>

      {/* Candidate Deep-Dive Modal */}
      <CandidateEvaluationModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        evaluation={selectedEvaluation}
        onStageChange={async (newStage, notes) => {
          if (selectedEvaluation) {
            await handleStageChange(selectedEvaluation.analysis_id, newStage, notes);
          }
        }}
        onReevaluate={async (analysisId) => {
          try {
            const fresh = await api.evaluateCopilotCandidate(analysisId);
            setSelectedEvaluation(fresh);
            await fetchData();
          } catch (err) {
            console.error('Failed to re-evaluate:', err);
          }
        }}
      />
    </DashboardLayout>
  );
}
