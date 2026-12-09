import {
  User,
  Resume,
  JobDescription,
  Analysis,
  DashboardStats,
  BulletImprovement,
  CoverLetter,
  ResumeTailorRequest,
  ResumeTailorResponse,
  RecruiterJob,
  CandidateRankingItem,
  CandidateDetail,
  RecruiterJobCreate,
  BatchScreenResponse,
  BillingOverview,
  CheckoutSessionResponse,
  Subscription,
  Invoice,
  Payment,
  CopilotCandidate,
  CopilotEvaluation,
  CopilotJobSummary,
  CopilotAnalytics,
  ReportMetadata,
} from '@/types';
import { env } from './env';

const API_BASE = env.NEXT_PUBLIC_API_URL;

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export function isAuthError(err: unknown): boolean {
  return err instanceof ApiError && err.status === 401;
}

export class ApiClient {
  private getToken(): string | null {
    if (typeof window === 'undefined') return null;
    return localStorage.getItem('resumeiq_token');
  }

  public hasToken(): boolean {
    return Boolean(this.getToken());
  }

  public setToken(token: string) {
    if (typeof window !== 'undefined') {
      localStorage.setItem('resumeiq_token', token);
    }
  }

  public clearToken() {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('resumeiq_token');
      localStorage.removeItem('resumeiq_user');
    }
  }

  public getStoredUser(): User | null {
    if (typeof window === 'undefined') return null;
    const raw = localStorage.getItem('resumeiq_user');
    if (!raw) return null;
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  }

  public setStoredUser(user: User) {
    if (typeof window !== 'undefined') {
      localStorage.setItem('resumeiq_user', JSON.stringify(user));
    }
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const token = this.getToken();
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };

    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    if (!(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
    }

    let response: Response;
    try {
      response = await fetch(`${API_BASE}${endpoint}`, {
        ...options,
        headers,
      });
    } catch {
      throw new ApiError('Unable to reach the server. Please check your connection and try again.', 0);
    }

    if (!response.ok) {
      let errMessage = 'Request failed';
      try {
        const errData = await response.json();
        errMessage = errData.detail || errData.message || response.statusText || errMessage;
      } catch {
        errMessage = response.statusText || errMessage;
      }

      if (
        response.status === 401 &&
        !endpoint.startsWith('/auth/login') &&
        !endpoint.startsWith('/auth/signup') &&
        !endpoint.startsWith('/recruiter/auth/login')
      ) {
        this.clearToken();
        throw new ApiError(errMessage || 'Your session has expired. Please sign in again.', 401);
      }

      throw new ApiError(errMessage, response.status);
    }

    return (await response.json()) as T;
  }

  private async downloadAuthenticatedFile(endpoint: string, fallbackFilename: string): Promise<void> {
    const token = this.getToken();
    const headers: Record<string, string> = {};
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    let response: Response;
    try {
      response = await fetch(`${API_BASE}${endpoint}`, {
        method: 'GET',
        headers,
      });
    } catch {
      throw new ApiError('Unable to reach the server to download the file.', 0);
    }

    if (!response.ok) {
      let errMessage = 'Failed to download file.';
      try {
        const errData = await response.json();
        errMessage = errData.detail || errData.message || response.statusText || errMessage;
      } catch {
        errMessage = response.statusText || errMessage;
      }

      if (response.status === 401) {
        this.clearToken();
        throw new ApiError('Your session has expired. Please sign in again to download this file.', 401);
      }

      throw new ApiError(errMessage, response.status);
    }

    const disposition = response.headers.get('content-disposition') || '';
    const match = disposition.match(/filename\*?=(?:UTF-8''|")?([^";\r\n"]+)/i);
    const filename = match?.[1] ? decodeURIComponent(match[1].trim()) : fallbackFilename;

    const blob = await response.blob();
    if (typeof window !== 'undefined') {
      const objectUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 1000);
    }
  }

  // Auth
  async signup(data: { email: string; password: string; full_name?: string }): Promise<{ access_token: string; user: User }> {
    const res = await this.request<{ access_token: string; user: User }>('/auth/signup', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setToken(res.access_token);
    this.setStoredUser(res.user);
    return res;
  }

  async login(data: { email: string; password: string }): Promise<{ access_token: string; user: User }> {
    const res = await this.request<{ access_token: string; user: User }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setToken(res.access_token);
    this.setStoredUser(res.user);
    return res;
  }

  async demoLogin(): Promise<{ access_token: string; user: User }> {
    const res = await this.request<{ access_token: string; user: User }>('/auth/demo-login', {
      method: 'POST',
    });
    this.setToken(res.access_token);
    this.setStoredUser(res.user);
    return res;
  }

  async getMe(): Promise<User> {
    const user = await this.request<User>('/auth/me');
    this.setStoredUser(user);
    return user;
  }

  // Resumes
  async uploadResume(file: File, title?: string): Promise<Resume> {
    const formData = new FormData();
    formData.append('file', file);
    if (title) formData.append('title', title);

    return this.request<Resume>('/resumes/upload', {
      method: 'POST',
      body: formData,
    });
  }

  async getResumes(): Promise<Resume[]> {
    return this.request<Resume[]>('/resumes');
  }

  async getResume(id: string): Promise<Resume> {
    return this.request<Resume>(`/resumes/${encodeURIComponent(id)}`);
  }

  async updateResume(
    id: string,
    data: { title?: string; raw_text?: string; parsed_sections?: Record<string, unknown> },
  ): Promise<Resume> {
    return this.request<Resume>(`/resumes/${encodeURIComponent(id)}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async duplicateResume(id: string): Promise<Resume> {
    return this.request<Resume>(`/resumes/${encodeURIComponent(id)}/duplicate`, {
      method: 'POST',
    });
  }

  async deleteResume(id: string): Promise<{ status: string; message?: string; id?: string }> {
    return this.request<{ status: string; message?: string; id?: string }>(`/resumes/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  // Job Descriptions
  async createJob(data: { title: string; company: string; raw_text: string }): Promise<JobDescription> {
    return this.request<JobDescription>('/jobs', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getJobs(): Promise<JobDescription[]> {
    return this.request<JobDescription[]>('/jobs');
  }

  // Analysis
  async runAnalysis(data: {
    resume_id?: string;
    resume_text?: string;
    resume_filename?: string;
    job_id?: string;
    job_title?: string;
    job_company?: string;
    job_text?: string;
  }): Promise<Analysis> {
    return this.request<Analysis>('/analysis', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getAnalysis(id: string): Promise<Analysis> {
    return this.request<Analysis>(`/analysis/${encodeURIComponent(id)}`);
  }

  async getSampleAnalysis(): Promise<Analysis> {
    return this.request<Analysis>('/analysis/demo/sample');
  }

  async getAllAnalyses(): Promise<Analysis[]> {
    return this.request<Analysis[]>('/analysis');
  }

  // Dashboard Stats
  async getDashboardStats(): Promise<DashboardStats> {
    return this.request<DashboardStats>('/dashboard/stats');
  }

  // AI features
  async improveBullet(bullet: string, style: string = 'achievement', job_context?: string): Promise<BulletImprovement> {
    return this.request<BulletImprovement>('/ai/improve-bullet', {
      method: 'POST',
      body: JSON.stringify({ bullet, style, job_context }),
    });
  }

  async rewriteText(
    text: string,
    instruction: string,
    context?: string,
  ): Promise<{ original: string; rewritten: string; summary_of_changes: string }> {
    return this.request<{ original: string; rewritten: string; summary_of_changes: string }>('/ai/rewrite', {
      method: 'POST',
      body: JSON.stringify({ text, instruction, context }),
    });
  }

  async generateCoverLetter(data: {
    resume_id?: string;
    resume_text?: string;
    job_title: string;
    company: string;
    job_description: string;
    tone?: string;
    length?: string;
  }): Promise<CoverLetter> {
    return this.request<CoverLetter>('/ai/cover-letter', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getCoverLetters(): Promise<CoverLetter[]> {
    return this.request<CoverLetter[]>('/ai/cover-letters');
  }

  // Resume Tailor
  async tailorResume(data: ResumeTailorRequest): Promise<ResumeTailorResponse> {
    return this.request<ResumeTailorResponse>('/ai/tailor', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Reports & Private Downloads
  async getReportMetadata(analysisId: string): Promise<ReportMetadata> {
    return this.request<ReportMetadata>(`/reports/${encodeURIComponent(analysisId)}`);
  }

  async downloadResume(resumeId: string, filename?: string): Promise<void> {
    await this.downloadAuthenticatedFile(`/resumes/${encodeURIComponent(resumeId)}/download`, filename || 'resume.pdf');
  }

  async downloadReportPdf(analysisId: string, filename?: string): Promise<void> {
    await this.downloadAuthenticatedFile(`/reports/${encodeURIComponent(analysisId)}/pdf`, filename || 'ResumeIQ_Audit_Report.pdf');
  }

  // --- RECRUITER PORTAL API ---
  async recruiterDemoLogin(): Promise<{ access_token: string; user: User }> {
    const res = await this.request<{ access_token: string; user: User }>('/recruiter/auth/demo-login', {
      method: 'POST',
    });
    this.setToken(res.access_token);
    this.setStoredUser(res.user);
    return res;
  }

  async recruiterLogin(data: { email: string; password: string }): Promise<{ access_token: string; user: User }> {
    const res = await this.request<{ access_token: string; user: User }>('/recruiter/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    this.setToken(res.access_token);
    this.setStoredUser(res.user);
    return res;
  }

  async getRecruiterJobs(): Promise<RecruiterJob[]> {
    return await this.request<RecruiterJob[]>('/recruiter/jobs');
  }

  async createRecruiterJob(data: RecruiterJobCreate): Promise<RecruiterJob> {
    return await this.request<RecruiterJob>('/recruiter/jobs', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async deleteRecruiterJob(jobId: string): Promise<{ message: string; success?: boolean }> {
    return await this.request<{ message: string; success?: boolean }>(`/recruiter/jobs/${encodeURIComponent(jobId)}`, {
      method: 'DELETE',
    });
  }

  async screenBatchResumes(jobId: string, files: File[]): Promise<BatchScreenResponse> {
    const formData = new FormData();
    formData.append('job_id', jobId);
    for (const file of files) {
      formData.append('files', file);
    }

    return await this.request<BatchScreenResponse>('/recruiter/screen-batch', {
      method: 'POST',
      body: formData,
    });
  }

  async getRankedCandidates(params?: {
    job_id?: string;
    min_score?: number;
    max_score?: number;
    skills?: string;
    experience_level?: string;
    education?: string;
    search?: string;
    sort_by?: string;
  }): Promise<CandidateRankingItem[]> {
    const query = new URLSearchParams();
    if (params?.job_id) query.append('job_id', params.job_id);
    if (params?.min_score !== undefined) query.append('min_score', params.min_score.toString());
    if (params?.max_score !== undefined) query.append('max_score', params.max_score.toString());
    if (params?.skills) query.append('skills', params.skills);
    if (params?.experience_level) query.append('experience_level', params.experience_level);
    if (params?.education) query.append('education', params.education);
    if (params?.search) query.append('search', params.search);
    if (params?.sort_by) query.append('sort_by', params.sort_by);

    const qs = query.toString();
    return await this.request<CandidateRankingItem[]>(`/recruiter/candidates${qs ? `?${qs}` : ''}`);
  }

  async getCandidateDetail(analysisId: string): Promise<CandidateDetail> {
    return await this.request<CandidateDetail>(`/recruiter/candidates/${encodeURIComponent(analysisId)}`);
  }

  async downloadRecruiterCandidateResume(analysisId: string, filename?: string): Promise<void> {
    await this.downloadAuthenticatedFile(
      `/recruiter/candidates/${encodeURIComponent(analysisId)}/resume`,
      filename || 'candidate_resume.pdf',
    );
  }

  async downloadRecruiterCsv(jobId?: string): Promise<void> {
    const qs = jobId ? `?job_id=${encodeURIComponent(jobId)}` : '';
    await this.downloadAuthenticatedFile(`/recruiter/export/csv${qs}`, 'ResumeIQ_Candidate_Leaderboard.csv');
  }

  async downloadRecruiterPdf(jobId?: string): Promise<void> {
    const qs = jobId ? `?job_id=${encodeURIComponent(jobId)}` : '';
    await this.downloadAuthenticatedFile(`/recruiter/export/pdf${qs}`, 'ResumeIQ_Candidate_Screening_Report.pdf');
  }

  // Subscription Billing
  async getBillingOverview(): Promise<BillingOverview> {
    return await this.request<BillingOverview>('/billing/overview');
  }

  async createCheckoutSession(data: { plan_id: string; provider?: string }): Promise<CheckoutSessionResponse> {
    return await this.request<CheckoutSessionResponse>('/billing/checkout', {
      method: 'POST',
      body: JSON.stringify({
        plan_id: data.plan_id,
        provider: data.provider || 'stripe',
      }),
    });
  }

  async verifyPayment(data: {
    plan_id: string;
    provider: string;
    payment_id?: string;
    payment_method?: string;
  }): Promise<{
    success: boolean;
    message: string;
    plan?: string;
    subscription?: Subscription;
    invoice?: Invoice;
    payment?: Payment;
  }> {
    return await this.request('/billing/verify-payment', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async downgradeSubscription(): Promise<{
    success: boolean;
    message: string;
    cancel_at_period_end?: boolean;
    current_period_end?: string;
  }> {
    return await this.request('/billing/downgrade', {
      method: 'POST',
    });
  }

  async cancelSubscription(immediate: boolean = false): Promise<{
    success: boolean;
    message: string;
    cancel_at_period_end: boolean;
    current_period_end?: string;
  }> {
    return await this.request('/billing/cancel', {
      method: 'POST',
      body: JSON.stringify({ immediate }),
    });
  }

  async simulateFailedPayment(
    provider: string = 'stripe',
    reason?: string,
  ): Promise<{ success: boolean; message: string; status: string }> {
    return await this.request('/billing/simulate/failed-payment', {
      method: 'POST',
      body: JSON.stringify({ provider, reason }),
    });
  }

  async simulateTrialExpiration(): Promise<{ success: boolean; message: string; plan: string }> {
    return await this.request('/billing/simulate/trial-expiration', {
      method: 'POST',
      body: JSON.stringify({}),
    });
  }

  // --- AI HIRING COPILOT (B2B SaaS Module) ---
  async getCopilotJobs(): Promise<CopilotJobSummary[]> {
    return await this.request<CopilotJobSummary[]>('/copilot/jobs');
  }

  async getCopilotCandidates(params?: {
    job_id?: string;
    stage?: string;
    decision?: string;
    search?: string;
    min_score?: number;
  }): Promise<CopilotCandidate[]> {
    const query = new URLSearchParams();
    if (params?.job_id) query.append('job_id', params.job_id);
    if (params?.stage) query.append('stage', params.stage);
    if (params?.decision) query.append('decision', params.decision);
    if (params?.search) query.append('search', params.search);
    if (params?.min_score !== undefined) query.append('min_score', params.min_score.toString());

    const qs = query.toString();
    return await this.request<CopilotCandidate[]>(`/copilot/candidates${qs ? `?${qs}` : ''}`);
  }

  async getCopilotCandidateDetail(analysisId: string): Promise<CopilotEvaluation> {
    return await this.request<CopilotEvaluation>(`/copilot/candidate/${encodeURIComponent(analysisId)}`);
  }

  async evaluateCopilotCandidate(analysisId: string): Promise<CopilotEvaluation> {
    return await this.request<CopilotEvaluation>(`/copilot/candidate/${encodeURIComponent(analysisId)}/evaluate`, {
      method: 'POST',
    });
  }

  async updateCandidateStage(
    analysisId: string,
    data: { stage: string; recruiter_notes?: string; hiring_decision?: string; rating?: number },
  ): Promise<CopilotEvaluation> {
    return await this.request<CopilotEvaluation>(`/copilot/candidate/${encodeURIComponent(analysisId)}/stage`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async getCopilotAnalytics(jobId?: string): Promise<CopilotAnalytics> {
    const qs = jobId ? `?job_id=${encodeURIComponent(jobId)}` : '';
    return await this.request<CopilotAnalytics>(`/copilot/analytics${qs}`);
  }

  async batchEvaluateCopilot(jobId?: string): Promise<{
    success: boolean;
    total_evaluated: number;
    auto_shortlisted: number;
    message: string;
  }> {
    return await this.request('/copilot/batch-evaluate', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId || null }),
    });
  }
}

export const api = new ApiClient();
