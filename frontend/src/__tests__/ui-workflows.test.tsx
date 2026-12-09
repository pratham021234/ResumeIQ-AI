import React, { act } from 'react';
import { createRoot, Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { CandidateDetail, User } from '@/types';

const mockPush = vi.fn();

vi.mock('next/navigation', () => ({
  usePathname: () => '/dashboard',
  useRouter: () => ({ push: mockPush, replace: vi.fn(), prefetch: vi.fn() }),
  useParams: () => ({ id: 'analysis-1' }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock('next/link', () => ({
  default: ({
    href,
    children,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) =>
    React.createElement('a', { href, ...props }, children),
}));

import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { Sidebar } from '@/components/layout/Sidebar';
import { CandidateDetailModal } from '@/components/recruiter/CandidateDetailModal';
import DashboardPage from '@/app/dashboard/page';
import ReportsPage from '@/app/reports/page';
import { api, ApiError } from '@/lib/api';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

async function flushEffects() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

describe('UI security, role-based navigation, and empty/error states', () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    localStorage.clear();
    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => {
      root.unmount();
    });
    container.remove();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('hides recruiter navigation for candidate accounts and shows Sign In when unauthenticated', async () => {
    const candidateUser: User = {
      id: 'cand-1',
      email: 'candidate@example.com',
      full_name: 'Priya Nair',
      plan: 'free',
      is_recruiter: false,
      created_at: '2026-01-01T00:00:00Z',
    };

    vi.spyOn(api, 'hasToken').mockReturnValue(true);
    vi.spyOn(api, 'getMe').mockResolvedValueOnce(candidateUser);

    await act(async () => {
      root.render(
        React.createElement(DashboardLayout, null, React.createElement('div', null, 'Main body'))
      );
    });
    await flushEffects();

    expect(container.textContent).toContain('Priya Nair');
    expect(container.textContent).toContain('candidate@example.com');
    expect(container.textContent).not.toContain('Alex Rivera');
    expect(container.textContent).not.toContain('For Employers & Teams');
    expect(container.querySelector('a[href="/recruiter"]')).toBeNull();
    expect(container.querySelector('a[href="/copilot"]')).toBeNull();

    await act(async () => {
      root.render(
        React.createElement(Sidebar, {
          user: null,
          isOpen: false,
          onClose: vi.fn(),
        })
      );
    });

    expect(container.textContent).toContain('Sign in to access saved resumes and reports.');
    expect(container.querySelector('a[href="/login"]')).not.toBeNull();
    expect(container.querySelector('a[href="/recruiter"]')).toBeNull();
  });

  it('shows recruiter navigation only when user.is_recruiter is true', async () => {
    const recruiterUser: User = {
      id: 'rec-1',
      email: 'recruiter@acme.io',
      full_name: 'Sam Hiring',
      plan: 'enterprise',
      is_recruiter: true,
      created_at: '2026-01-01T00:00:00Z',
    };

    await act(async () => {
      root.render(
        React.createElement(Sidebar, {
          user: recruiterUser,
          isOpen: false,
          onClose: vi.fn(),
        })
      );
    });

    expect(container.textContent).toContain('For Employers & Teams');
    expect(container.querySelector('a[href="/recruiter"]')).not.toBeNull();
    expect(container.querySelector('a[href="/copilot"]')).not.toBeNull();
  });

  it('renders CandidateDetailModal verified_skills objects and sections safely', async () => {
    const candidate: CandidateDetail = {
      analysis_id: 'ana-42',
      resume_id: 'res-42',
      candidate_name: 'Neha Kulkarni',
      email: 'neha@example.com',
      phone: '+91-9876543210',
      education: 'B.Tech CS',
      job_title: 'Staff Backend Engineer',
      company: 'Acme Cloud',
      ats_score: 88,
      match_score: 84,
      skill_match: 90,
      experience_match: 82,
      raw_resume: 'Sample extracted resume content',
      parsed_sections: {
        experience: ['Lead Backend Developer at CloudCo'],
        summary: 'Built distributed Python APIs.',
      },
      match_explanation: 'Strong backend systems match.',
      verified_skills: [
        { skill_name: 'FastAPI', priority: 'required', match_percentage: 100 },
        'PostgreSQL',
      ],
      missing_skills: [
        { skill_name: 'Kubernetes', priority: 'recommended', match_percentage: 0 },
      ],
      strengths: ['Strong API ownership'],
      concerns: ['Limited Kubernetes evidence'],
      scores: [
        { category: 'Keyword Relevance', score: 91, status: 'strong' },
        { category: 'Experience Fit', score: 82, status: 'good' },
      ],
      created_at: '2026-10-01T12:00:00Z',
    };

    await act(async () => {
      root.render(
        React.createElement(CandidateDetailModal, {
          candidate,
          isOpen: true,
          onClose: vi.fn(),
          onExportPdf: vi.fn(),
          onDownloadResume: vi.fn(),
        })
      );
    });

    expect(container.textContent).toContain('Neha Kulkarni');
    expect(container.textContent).toContain('FastAPI');
    expect(container.textContent).toContain('PostgreSQL');
    expect(container.textContent).toContain('Kubernetes');
    expect(container.textContent).toContain('Lead Backend Developer at CloudCo');
    expect(container.textContent).not.toContain('[object Object]');
  });

  it('renders genuine empty and 401 error states on DashboardPage with zero demo fallback', async () => {
    vi.spyOn(api, 'hasToken').mockReturnValue(true);
    vi.spyOn(api, 'getMe').mockResolvedValue({
      id: 'u1',
      email: 'real@example.com',
      full_name: 'Real Candidate',
      plan: 'free',
      is_recruiter: false,
      created_at: '2026-01-01T00:00:00Z',
    });
    vi.spyOn(api, 'getDashboardStats').mockResolvedValueOnce({
      total_analyses: 0,
      average_ats_score: 0,
      best_match_score: 0,
      resumes_improved: 0,
      score_history: [],
      top_missing_skills: [],
      most_frequent_missing_keywords: [],
      suggested_improvements: [],
      recent_analyses: [],
    });

    await act(async () => {
      root.render(React.createElement(DashboardPage));
    });
    await flushEffects();

    expect(container.textContent).toContain('No resume analyses yet.');
    expect(container.textContent).not.toContain('Alex Rivera');
    expect(container.textContent).not.toContain('Stripe (Staff/Sr)');

    await act(async () => {
      root.unmount();
      root = createRoot(container);
    });

    vi.spyOn(api, 'getDashboardStats').mockRejectedValueOnce(
      new ApiError('Session expired', 401)
    );

    await act(async () => {
      root.render(React.createElement(DashboardPage));
    });
    await flushEffects();

    expect(container.textContent).toContain('Authentication Required');
    expect(container.textContent).toContain(
      'Sign in to view your personal ATS analytics and resume history.'
    );
    expect(container.textContent).not.toContain('Alex Rivera');
  });

  it('renders genuine empty and error states on ReportsPage without DEMO_ANALYSIS fallback', async () => {
    vi.spyOn(api, 'hasToken').mockReturnValue(true);
    vi.spyOn(api, 'getMe').mockResolvedValue({
      id: 'u1',
      email: 'real@example.com',
      full_name: 'Real Candidate',
      plan: 'free',
      is_recruiter: false,
      created_at: '2026-01-01T00:00:00Z',
    });
    vi.spyOn(api, 'getAllAnalyses').mockResolvedValueOnce([]);

    await act(async () => {
      root.render(React.createElement(ReportsPage));
    });
    await flushEffects();

    expect(container.textContent).toContain('No Audit Reports Yet');
    expect(container.textContent).not.toContain('Alex Rivera');

    await act(async () => {
      root.unmount();
      root = createRoot(container);
    });

    vi.spyOn(api, 'getAllAnalyses').mockRejectedValueOnce(
      new ApiError('Authentication required', 401)
    );

    await act(async () => {
      root.render(React.createElement(ReportsPage));
    });
    await flushEffects();

    expect(container.textContent).toContain('Authentication Required');
    expect(container.textContent).toContain('Sign in to view and download your ATS audit reports.');
    expect(container.textContent).not.toContain('Alex Rivera');
  });
});
