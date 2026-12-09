'use client';

import React, { useState, useEffect } from 'react';
import {
  Menu,
  X,
  Plus,
  Sparkles,
  ShieldCheck,
  ArrowLeftRight,
  AlertCircle,
} from 'lucide-react';
import Link from 'next/link';

import {
  RecruiterSidebar,
  RecruiterTab,
} from '@/components/recruiter/RecruiterSidebar';
import { JobsView } from '@/components/recruiter/JobsView';
import { CandidatesView } from '@/components/recruiter/CandidatesView';
import { BulkScreeningView } from '@/components/recruiter/BulkScreeningView';
import { ReportsView } from '@/components/recruiter/ReportsView';
import { SettingsView } from '@/components/recruiter/SettingsView';
import { JobCreationModal } from '@/components/recruiter/JobCreationModal';
import { CandidateDetailModal } from '@/components/recruiter/CandidateDetailModal';
import { RecruiterAuthModal } from '@/components/recruiter/RecruiterAuthModal';

import {
  RecruiterJob,
  CandidateRankingItem,
  CandidateDetail,
  RecruiterJobCreate,
  User as UserType,
} from '@/types';
import { api, ApiError, isAuthError } from '@/lib/api';

export default function RecruiterPortalPage() {
  const [activeTab, setActiveTab] = useState<RecruiterTab>('jobs');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Recruiter authentication state
  const [user, setUser] = useState<UserType | null>(null);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [isAuthChecking, setIsAuthChecking] = useState(true);

  // Data states
  const [jobs, setJobs] = useState<RecruiterJob[]>([]);
  const [candidates, setCandidates] = useState<CandidateRankingItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);

  // Modals
  const [isJobModalOpen, setIsJobModalOpen] = useState(false);
  const [selectedCandidateDetail, setSelectedCandidateDetail] = useState<CandidateDetail | null>(null);
  const [isDetailModalOpen, setIsDetailModalOpen] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const loadRecruiterWorkspace = async () => {
    setWorkspaceError(null);
    try {
      const [liveJobs, liveCandidates] = await Promise.all([
        api.getRecruiterJobs(),
        api.getRankedCandidates(),
      ]);
      setJobs(liveJobs);
      if (liveJobs.length > 0) {
        setSelectedJobId((prev) => prev || liveJobs[0].id);
      } else {
        setSelectedJobId('');
      }
      setCandidates(liveCandidates);
    } catch (err) {
      if (isAuthError(err)) {
        setUser(null);
        setIsAuthModalOpen(true);
        return;
      }
      setWorkspaceError(
        err instanceof Error ? err.message : 'Failed to load recruiter workspace data.'
      );
    }
  };

  // Load user & recruiter data on mount
  useEffect(() => {
    const checkRecruiterAuthAndLoadData = async () => {
      try {
        if (!api.hasToken()) {
          setUser(null);
          setIsAuthModalOpen(true);
          return;
        }

        const verifiedUser = await api.getMe();
        if (!verifiedUser.is_recruiter) {
          setUser(null);
          setIsAuthModalOpen(true);
          return;
        }

        setUser(verifiedUser);
        if (typeof window !== 'undefined') {
          localStorage.setItem('resumeiq_user', JSON.stringify(verifiedUser));
        }

        await loadRecruiterWorkspace();
      } catch {
        setUser(null);
        setIsAuthModalOpen(true);
      } finally {
        setIsAuthChecking(false);
      }
    };

    checkRecruiterAuthAndLoadData();
  }, []);

  // Handlers
  const handleJobCreated = async (jobData: RecruiterJobCreate) => {
    setWorkspaceError(null);
    try {
      const newJob = await api.createRecruiterJob(jobData);
      setJobs((prev) => [newJob, ...prev]);
      setSelectedJobId(newJob.id);
    } catch (err) {
      if (isAuthError(err)) {
        setUser(null);
        setIsAuthModalOpen(true);
        return;
      }
      setWorkspaceError(err instanceof Error ? err.message : 'Failed to create job.');
    }
  };

  const handleDeleteJob = async (jobId: string) => {
    setWorkspaceError(null);
    try {
      await api.deleteRecruiterJob(jobId);
      setJobs((prev) => prev.filter((j) => j.id !== jobId));
      if (selectedJobId === jobId) {
        setSelectedJobId('');
      }
    } catch (err) {
      if (isAuthError(err)) {
        setUser(null);
        setIsAuthModalOpen(true);
        return;
      }
      setWorkspaceError(err instanceof Error ? err.message : 'Failed to delete job.');
    }
  };

  const handleScreeningComplete = (screenedCandidates: CandidateRankingItem[]) => {
    setCandidates((prev) => {
      const combined = [...screenedCandidates, ...prev];
      // deduplicate by analysis_id
      const map = new Map<string, CandidateRankingItem>();
      combined.forEach((c) => map.set(c.analysis_id, c));
      return Array.from(map.values()).sort((a, b) => b.ats_score - a.ats_score);
    });
    // Update candidate count on active job
    setJobs((prev) =>
      prev.map((j) =>
        j.id === selectedJobId
          ? {
              ...j,
              candidate_count: (j.candidate_count || 0) + screenedCandidates.length,
            }
          : j
      )
    );
  };

  const handleOpenCandidateDetail = async (analysisId: string) => {
    setWorkspaceError(null);
    try {
      const detail = await api.getCandidateDetail(analysisId);
      setSelectedCandidateDetail(detail);
      setIsDetailModalOpen(true);
    } catch (err) {
      if (isAuthError(err)) {
        setUser(null);
        setIsAuthModalOpen(true);
        return;
      }
      setWorkspaceError(
        err instanceof Error ? err.message : 'Failed to load candidate dossier.'
      );
    }
  };

  const handleLogout = () => {
    api.clearToken();
    setUser(null);
    setIsAuthModalOpen(true);
  };

  const handleExportPdf = async () => {
    setExportError(null);
    try {
      await api.downloadRecruiterPdf(selectedJobId || undefined);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 401) {
        setUser(null);
        setIsAuthModalOpen(true);
      } else {
        setExportError(err instanceof Error ? err.message : 'Failed to export executive PDF report.');
      }
    }
  };

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950 flex flex-col md:flex-row font-sans">
      {/* Mobile sidebar overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-xs md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Recruiter Sidebar */}
      <RecruiterSidebar
        activeTab={activeTab}
        onTabChange={(tab) => setActiveTab(tab)}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        user={user}
        onLogout={handleLogout}
        candidateCount={candidates.length}
        jobCount={jobs.length}
      />

      {/* Main Content Area */}
      <div className="flex-1 md:pl-64 flex flex-col min-w-0">
        {/* Recruiter Topbar */}
        <header className="sticky top-0 z-20 h-16 bg-white/90 dark:bg-zinc-900/90 backdrop-blur-md border-b border-zinc-200 dark:border-zinc-800 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-2 rounded-lg text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 md:hidden"
            >
              {sidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>

            {/* Breadcrumb Indicator */}
            <div className="flex items-center gap-2 text-xs">
              <span className="font-bold text-purple-600 dark:text-purple-400">
                Recruiter Portal
              </span>
              <span className="text-zinc-400">/</span>
              <span className="font-semibold text-zinc-800 dark:text-zinc-200 capitalize">
                {activeTab === 'screening' ? 'Resume Screening (1-100 files)' : activeTab}
              </span>
            </div>
          </div>

          {/* Quick Header Actions */}
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setIsJobModalOpen(true)}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-white bg-purple-600 hover:bg-purple-700 transition-colors shadow-xs"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Create Job</span>
            </button>

            <button
              onClick={() => setActiveTab('screening')}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-purple-700 dark:text-purple-300 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800 hover:bg-purple-100 transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Bulk Screen</span>
            </button>

            {/* Job Seeker Switcher */}
            <Link
              href="/dashboard"
              className="px-2.5 py-1.5 rounded-xl text-xs font-medium text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors flex items-center gap-1.5"
              title="Return to Job Seeker Dashboard"
            >
              <ArrowLeftRight className="w-3.5 h-3.5" />
              <span className="hidden lg:inline">Seeker Mode</span>
            </Link>

            {/* Recruiter Enterprise Badge */}
            <div className="hidden md:flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wider bg-purple-100 dark:bg-purple-950 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800">
              <ShieldCheck className="w-3 h-3" />
              <span>Enterprise Recruiter</span>
            </div>
          </div>
        </header>

        {/* Tab View Content */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {isAuthChecking && (
            <div className="mb-4 p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-xs text-zinc-500">
              Verifying recruiter credentials...
            </div>
          )}
          {(workspaceError || exportError) && (
            <div className="mb-4 p-3 rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 text-xs text-rose-700 dark:text-rose-300 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{workspaceError || exportError}</span>
            </div>
          )}
          {activeTab === 'jobs' && (
            <JobsView
              jobs={jobs}
              onOpenCreateModal={() => setIsJobModalOpen(true)}
              onSelectJobForScreening={(jobId) => {
                setSelectedJobId(jobId);
                setActiveTab('screening');
              }}
              onViewJobCandidates={(jobId) => {
                setSelectedJobId(jobId);
                setActiveTab('candidates');
              }}
              onDeleteJob={handleDeleteJob}
            />
          )}

          {activeTab === 'candidates' && (
            <CandidatesView
              candidates={candidates}
              jobs={jobs}
              selectedJobId={selectedJobId}
              onSelectJobId={(id) => setSelectedJobId(id)}
              onViewCandidateDetail={handleOpenCandidateDetail}
              onSwitchToScreening={() => setActiveTab('screening')}
            />
          )}

          {activeTab === 'screening' && (
            <BulkScreeningView
              jobs={jobs}
              selectedJobId={selectedJobId}
              onSelectJobId={(id) => setSelectedJobId(id)}
              onScreeningComplete={handleScreeningComplete}
              onViewCandidateDetail={handleOpenCandidateDetail}
            />
          )}

          {activeTab === 'reports' && (
            <ReportsView
              candidates={candidates}
              jobs={jobs}
              selectedJobId={selectedJobId}
            />
          )}

          {activeTab === 'settings' && <SettingsView user={user} />}
        </main>
      </div>

      {/* Modals */}
      <JobCreationModal
        isOpen={isJobModalOpen}
        onClose={() => setIsJobModalOpen(false)}
        onSubmit={handleJobCreated}
      />

      <CandidateDetailModal
        candidate={selectedCandidateDetail}
        isOpen={isDetailModalOpen}
        onClose={() => setIsDetailModalOpen(false)}
        onExportPdf={handleExportPdf}
        onDownloadResume={async () => {
          if (!selectedCandidateDetail?.analysis_id) return;
          setExportError(null);
          try {
            await api.downloadRecruiterCandidateResume(
              selectedCandidateDetail.analysis_id,
              `${selectedCandidateDetail.candidate_name.replace(/\s+/g, '_')}_resume.pdf`
            );
          } catch (err: unknown) {
            if (isAuthError(err)) {
              setUser(null);
              setIsAuthModalOpen(true);
            } else {
              setExportError(err instanceof Error ? err.message : 'Failed to download candidate resume.');
            }
          }
        }}
      />

      <RecruiterAuthModal
        isOpen={isAuthModalOpen}
        onSuccess={async (authenticatedUser) => {
          setUser(authenticatedUser);
          setIsAuthModalOpen(false);
          try {
            await loadRecruiterWorkspace();
          } catch {
            // Let page-level actions surface fetch errors
          }
        }}
        onCancel={() => {
          setIsAuthModalOpen(false);
          window.location.href = '/dashboard';
        }}
      />
    </div>
  );
}
