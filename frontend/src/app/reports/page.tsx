'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { ScoreBadge } from '@/components/ui/ScoreBadge';
import {
  FileCheck2,
  Download,
  ExternalLink,
  Clock,
  Sparkles,
  Building,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { Analysis } from '@/types';
import { formatDate } from '@/lib/utils';

export default function ReportsPage() {
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [authRequired, setAuthRequired] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const loadReports = async () => {
    setLoading(true);
    setLoadError(null);
    setAuthRequired(false);
    try {
      const list = await api.getAllAnalyses();
      setAnalyses(list);
    } catch (err: unknown) {
      setAnalyses([]);
      if (err instanceof ApiError && err.status === 401) {
        setAuthRequired(true);
        setLoadError('Sign in to view and download your ATS audit reports.');
      } else {
        setLoadError(err instanceof Error ? err.message : 'Unable to load reports.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const handleDownload = async (id: string, companyName?: string) => {
    setDownloadError(null);
    setDownloadingId(id);
    try {
      const safeCompany = (companyName || 'Report').replace(/[^A-Za-z0-9_-]+/g, '_');
      await api.downloadReportPdf(id, `ResumeIQ_Analysis_${safeCompany}.pdf`);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 401) {
        setDownloadError(err.message);
      } else {
        setDownloadError(err instanceof Error ? err.message : 'Unable to download PDF report.');
      }
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 max-w-6xl mx-auto">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-zinc-200 dark:border-zinc-800">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <FileCheck2 className="w-5 h-5 text-indigo-500" />
              <span>ATS Audit Reports</span>
            </h1>
            <p className="text-xs text-zinc-500 mt-1">
              Download and share professional executive PDF audit reports for each application.
            </p>
          </div>

          <Link
            href="/analyze"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-zinc-900 text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200 transition-all shadow-xs w-fit"
          >
            <Sparkles className="w-4 h-4 text-indigo-400 dark:text-indigo-600" />
            <span>Generate New Audit</span>
          </Link>
        </div>

        {/* Download error banner */}
        {downloadError && (
          <div className="p-3.5 rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 text-xs text-rose-700 dark:text-rose-300 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{downloadError}</span>
          </div>
        )}

        {/* Reports Grid / Loading / Error / Empty */}
        {loading ? (
          <div className="py-20 flex flex-col items-center justify-center text-center space-y-3">
            <RefreshCw className="w-7 h-7 text-indigo-600 animate-spin" />
            <p className="text-xs text-zinc-500">Loading your ATS audit reports...</p>
          </div>
        ) : loadError ? (
          <div className="py-12 px-6 rounded-2xl border border-rose-200 dark:border-rose-800 bg-rose-50/40 dark:bg-rose-950/20 text-center space-y-3">
            <AlertCircle className="w-7 h-7 text-rose-500 mx-auto" />
            <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
              {authRequired ? 'Authentication Required' : 'Failed to Load Reports'}
            </h3>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">{loadError}</p>
            {authRequired ? (
              <Link
                href="/login"
                className="inline-flex px-4 py-2 rounded-xl text-xs font-semibold bg-indigo-600 text-white hover:bg-indigo-700"
              >
                Sign In
              </Link>
            ) : (
              <button
                onClick={loadReports}
                className="inline-flex px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
              >
                Retry
              </button>
            )}
          </div>
        ) : analyses.length === 0 ? (
          <div className="py-16 px-6 rounded-2xl border-2 border-dashed border-zinc-200 dark:border-zinc-800 text-center space-y-3">
            <FileCheck2 className="w-8 h-8 text-zinc-400 mx-auto" />
            <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">No Audit Reports Yet</h3>
            <p className="text-xs text-zinc-500 max-w-sm mx-auto">
              Run a resume analysis against a target job description to generate a downloadable PDF scorecard.
            </p>
            <Link
              href="/analyze"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Run Analysis</span>
            </Link>
          </div>
        ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {analyses.map((report) => (
            <div
              key={report.id}
              className="p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-4 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div className="space-y-1">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                      Official ATS Evaluation
                    </span>
                    <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
                      {report.job_title || 'Senior Software Engineer'}
                    </h3>
                    <div className="flex items-center gap-2 text-xs text-zinc-500">
                      <Building className="w-3.5 h-3.5" />
                      <span>{report.company_name || 'Stripe'}</span>
                      <span>•</span>
                      <span>{report.resume_title || 'Resume.pdf'}</span>
                    </div>
                  </div>

                  <ScoreBadge score={report.overall_ats_score} label={`${Math.round(report.overall_ats_score)}/100`} />
                </div>

                <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-100 dark:border-zinc-800 mt-4 text-xs text-zinc-600 dark:text-zinc-400 line-clamp-2">
                  {report.summary}
                </div>

                <div className="grid grid-cols-3 gap-2 mt-4 text-center">
                  <div className="p-2 rounded-lg bg-zinc-50 dark:bg-zinc-800/60 border border-zinc-100 dark:border-zinc-800">
                    <span className="text-[10px] text-zinc-400 block">Job Match</span>
                    <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100">
                      {Math.round(report.job_match_score)}%
                    </span>
                  </div>
                  <div className="p-2 rounded-lg bg-zinc-50 dark:bg-zinc-800/60 border border-zinc-100 dark:border-zinc-800">
                    <span className="text-[10px] text-zinc-400 block">Keywords</span>
                    <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100">
                      {Math.round(report.keyword_match_score)}%
                    </span>
                  </div>
                  <div className="p-2 rounded-lg bg-zinc-50 dark:bg-zinc-800/60 border border-zinc-100 dark:border-zinc-800">
                    <span className="text-[10px] text-zinc-400 block">Quality</span>
                    <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100">
                      {Math.round(report.quality_score)}%
                    </span>
                  </div>
                </div>
              </div>

              {/* Bottom Actions */}
              <div className="pt-4 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between">
                <span className="text-[11px] text-zinc-400 flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" />
                  {formatDate(report.created_at)}
                </span>

                <div className="flex items-center gap-2">
                  <Link
                    href={`/analysis/${report.id}`}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-700 dark:text-zinc-200 hover:bg-zinc-50 transition-colors flex items-center gap-1"
                  >
                    <span>View Interactive</span>
                    <ExternalLink className="w-3 h-3" />
                  </Link>
                  <button
                    onClick={() => handleDownload(report.id, report.company_name)}
                    disabled={downloadingId === report.id}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 hover:opacity-90 transition-opacity shadow-xs disabled:opacity-50"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>{downloadingId === report.id ? 'Downloading...' : 'Download PDF'}</span>
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
        )}
      </div>
    </DashboardLayout>
  );
}
