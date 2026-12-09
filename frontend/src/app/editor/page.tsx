'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import {
  PenTool,
  Sparkles,
  Check,
  RotateCcw,
  Save,
  AlertTriangle,
  AlertCircle,
  ShieldCheck,
} from 'lucide-react';
import { api, ApiError, isAuthError } from '@/lib/api';
import { BulletImprovement, Resume } from '@/types';

type BulletStyle = 'achievement' | 'technical' | 'shorter' | 'ats_friendly';

const STYLE_OPTIONS: ReadonlyArray<{ id: BulletStyle; label: string }> = [
  { id: 'achievement', label: 'Achievement-Focused' },
  { id: 'technical', label: 'More Technical' },
  { id: 'shorter', label: 'Executive Brevity' },
  { id: 'ats_friendly', label: 'ATS-Friendly' },
];

export default function ResumeEditorPage() {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState('');
  const [resumeText, setResumeText] = useState('');
  const [selectedBullet, setSelectedBullet] = useState('');
  const [activeStyle, setActiveStyle] = useState<BulletStyle>('achievement');
  const [targetContext, setTargetContext] = useState('');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedMessage, setSavedMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);

  const [currentImprovement, setCurrentImprovement] = useState<BulletImprovement | null>(null);

  useEffect(() => {
    async function loadResumes() {
      try {
        const list = await api.getResumes();
        setResumes(list);
        if (list.length > 0) {
          setSelectedResumeId(list[0].id);
          setResumeText(list[0].raw_text || '');
        }
      } catch (err) {
        if (isAuthError(err)) {
          setErrorStatus(401);
          setErrorMsg('Sign in required to load saved resumes and run AI bullet optimization.');
        }
      }
    }
    loadResumes();
  }, []);

  const detectedBullets = useMemo(() => {
    return resumeText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => /^[•\-*]/.test(line))
      .map((line) => line.replace(/^[•\-*]\s*/, '').trim())
      .filter(Boolean)
      .slice(0, 6);
  }, [resumeText]);

  const handleSelectResume = (resumeId: string) => {
    setSelectedResumeId(resumeId);
    const match = resumes.find((r) => r.id === resumeId);
    setResumeText(match?.raw_text || '');
    setSavedMessage(null);
  };

  const handleImproveBullet = async (style: BulletStyle = activeStyle) => {
    if (!selectedBullet.trim()) {
      setErrorStatus(null);
      setErrorMsg('Please select or paste a bullet point to optimize.');
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    setErrorStatus(null);
    try {
      const res = await api.improveBullet(selectedBullet, style, targetContext || undefined);
      setCurrentImprovement(res);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorStatus(err.status);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to optimize bullet point.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleApplyToResume = () => {
    if (!currentImprovement || !selectedBullet) return;
    const updated = resumeText.replace(selectedBullet, currentImprovement.improved);
    setResumeText(updated);
    setSelectedBullet(currentImprovement.improved);
    setSavedMessage('Applied to draft');
    setTimeout(() => setSavedMessage(null), 2500);
  };

  const handleSaveVersion = async () => {
    if (!selectedResumeId) {
      setErrorStatus(null);
      setErrorMsg('Select a saved resume from your library to persist a new version.');
      return;
    }
    setSaving(true);
    setErrorMsg(null);
    setErrorStatus(null);
    try {
      const updated = await api.updateResume(selectedResumeId, { raw_text: resumeText });
      setResumes((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setSavedMessage('Saved new version to library');
      setTimeout(() => setSavedMessage(null), 2500);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorStatus(err.status);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to save resume version.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleSelectText = (text: string) => {
    setSelectedBullet(text.trim());
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 max-w-7xl mx-auto">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-zinc-200 dark:border-zinc-800">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <PenTool className="w-5 h-5 text-indigo-500" />
              <span>AI Resume Improvement Editor</span>
            </h1>
            <p className="text-xs text-zinc-500 mt-1">
              Split-screen workspace: audit weak bullets, enhance action verbs, and apply optimizations in real-time.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {savedMessage && (
              <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                <Check className="w-4 h-4" /> {savedMessage}
              </span>
            )}
            <select
              value={selectedResumeId}
              onChange={(e) => handleSelectResume(e.target.value)}
              className="px-3 py-2 rounded-xl text-xs border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 text-zinc-700 dark:text-zinc-200"
            >
              <option value="">Scratchpad (unsaved)</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title || r.file_name}
                </option>
              ))}
            </select>
            <button
              onClick={handleSaveVersion}
              disabled={saving || !selectedResumeId}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 hover:opacity-90 transition-opacity shadow-xs disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{saving ? 'Saving...' : 'Save Version'}</span>
            </button>
          </div>
        </div>

        {errorMsg && (
          <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
            {errorStatus === 401 && (
              <Link href="/login" className="font-bold underline">
                Sign In
              </Link>
            )}
          </div>
        )}

        {/* Split Screen Container */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Column: Editable Resume with Issue Highlights (7 cols) */}
          <div className="lg:col-span-7 p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-100 dark:border-zinc-800">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                  Editable Document
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400">
                  Click bullet to load into Improver
                </span>
              </div>
              <span className="text-xs text-zinc-400">
                {resumeText.split(/\s+/).filter(Boolean).length} words
              </span>
            </div>

            {/* Quick Clickable Suggestions Bar */}
            {detectedBullets.length > 0 && (
              <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-100 dark:border-zinc-800 space-y-1.5">
                <span className="text-[10px] font-bold uppercase tracking-wider text-rose-600 dark:text-rose-400 flex items-center gap-1">
                  <AlertTriangle className="w-3 h-3" /> Detected Bullets in Document:
                </span>
                <div className="flex flex-wrap gap-2 text-xs">
                  {detectedBullets.map((b, i) => (
                    <button
                      key={i}
                      onClick={() => handleSelectText(b)}
                      className="px-2.5 py-1 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-800 dark:text-zinc-200 hover:border-indigo-500 text-[11px] text-left truncate max-w-xs transition-colors"
                    >
                      &ldquo;{b}&rdquo;
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Document Editor Area */}
            <textarea
              rows={22}
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
              placeholder="Select a resume above or paste your resume content here to begin editing..."
              className="w-full p-4 text-xs font-mono rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/30 dark:bg-zinc-950/40 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-indigo-500 leading-relaxed resize-y"
            />
          </div>

          {/* Right Column: AI Bullet Improver (5 cols) */}
          <div className="lg:col-span-5 p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-5 sticky top-24">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-100 dark:border-zinc-800">
              <div className="flex items-center gap-2">
                <div className="p-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400">
                  <Sparkles className="w-4 h-4" />
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  AI Bullet Improver
                </h3>
              </div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5" /> Zero Fake Metrics
              </span>
            </div>

            {/* Target Job Context */}
            <div>
              <label className="block text-[11px] font-semibold text-zinc-500 mb-1">
                Target Role Context
              </label>
              <input
                type="text"
                value={targetContext}
                onChange={(e) => setTargetContext(e.target.value)}
                placeholder="e.g. Senior Backend Engineer at Stripe"
                className="w-full px-3 py-1.5 text-xs rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none"
              />
            </div>

            {/* Selected Bullet Input */}
            <div>
              <label className="block text-[11px] font-semibold text-zinc-500 mb-1">
                Selected Bullet Point
              </label>
              <textarea
                rows={3}
                value={selectedBullet}
                onChange={(e) => setSelectedBullet(e.target.value)}
                placeholder="Select or paste a bullet point to improve..."
                className="w-full px-3 py-2 text-xs rounded-lg border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>

            {/* Style Selector Tabs */}
            <div>
              <label className="block text-[11px] font-semibold text-zinc-500 mb-1.5">
                Rewrite Goal / Style
              </label>
              <div className="grid grid-cols-2 gap-2">
                {STYLE_OPTIONS.map((s) => (
                  <button
                    key={s.id}
                    onClick={() => {
                      setActiveStyle(s.id);
                      handleImproveBullet(s.id);
                    }}
                    className={`px-3 py-2 rounded-xl text-xs font-semibold text-center border transition-all ${
                      activeStyle === s.id
                        ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-500'
                        : 'border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300 hover:border-zinc-300'
                    }`}
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Generate Button */}
            <button
              onClick={() => handleImproveBullet()}
              disabled={loading}
              className="w-full inline-flex items-center justify-center gap-2 py-2.5 rounded-xl text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 hover:opacity-90 transition-opacity shadow-xs disabled:opacity-50"
            >
              <RotateCcw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{loading ? 'Optimizing with AI...' : 'Regenerate Bullet'}</span>
            </button>

            {/* Improved Bullet Result Box */}
            {currentImprovement && (
              <div className="p-4 rounded-xl border border-emerald-200 dark:border-emerald-800/80 bg-emerald-50/30 dark:bg-emerald-950/20 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                    Optimized Output
                  </span>
                  <span className="text-[10px] text-zinc-400 font-mono capitalize">
                    {currentImprovement.style}
                  </span>
                </div>

                <p className="text-xs font-medium text-zinc-900 dark:text-zinc-100 leading-relaxed">
                  "{currentImprovement.improved}"
                </p>

                {/* Changes List */}
                <div className="pt-2 border-t border-emerald-100 dark:border-emerald-900/60 space-y-1">
                  <span className="text-[10px] font-bold text-zinc-500 uppercase tracking-wider">
                    Improvements Applied:
                  </span>
                  <ul className="space-y-1 text-[11px] text-emerald-800 dark:text-emerald-300">
                    {currentImprovement.changes_made.map((ch, i) => (
                      <li key={i} className="flex items-start gap-1">
                        <Check className="w-3 h-3 text-emerald-500 shrink-0 mt-0.5" />
                        <span>{ch}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Apply Button */}
                <button
                  onClick={handleApplyToResume}
                  className="w-full mt-2 inline-flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-bold bg-emerald-600 text-white hover:bg-emerald-700 transition-colors shadow-xs"
                >
                  <Check className="w-3.5 h-3.5" />
                  <span>Apply to Document</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
