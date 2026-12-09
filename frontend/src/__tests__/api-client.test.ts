import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiClient, ApiError, isAuthError } from '@/lib/api';
import {
  extractSkillLabel,
  formatDate,
  formatParsedSectionValue,
  sanitizeCsvCell,
} from '@/lib/utils';

describe('ApiClient authentication, error handling, and blob downloads', () => {
  let client: ApiClient;
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    localStorage.clear();
    client = new ApiClient();
    fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('attaches Bearer token on authenticated requests', async () => {
    client.setToken('jwt-token-123');
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify([]), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    const resumes = await client.getResumes();
    expect(resumes).toEqual([]);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toMatch(/\/api\/resumes$/);
    const headers = new Headers(init.headers);
    expect(headers.get('Authorization')).toBe('Bearer jwt-token-123');
  });

  it('does not invent demo fallback data on 401 and clears stored session', async () => {
    client.setToken('expired-token');
    client.setStoredUser({
      id: 'u1',
      email: 'user@example.com',
      full_name: 'Real User',
      plan: 'free',
      is_recruiter: false,
      created_at: '2026-01-01T00:00:00Z',
    });

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Could not validate credentials' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    let caught: unknown = null;
    try {
      await client.getDashboardStats();
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect((caught as ApiError).status).toBe(401);
    expect((caught as ApiError).message).toBe('Could not validate credentials');
    expect(isAuthError(caught)).toBe(true);
    expect(client.hasToken()).toBe(false);
    expect(client.getStoredUser()).toBeNull();
  });

  it('surfaces 403 permission errors without clearing valid user session', async () => {
    client.setToken('candidate-jwt');
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Recruiter access required' }), {
        status: 403,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    let caught: unknown = null;
    try {
      await client.getRecruiterJobs();
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect((caught as ApiError).status).toBe(403);
    expect((caught as ApiError).message).toBe('Recruiter access required');
    expect(isAuthError(caught)).toBe(false);
    expect(client.hasToken()).toBe(true);
  });

  it('throws on failed endpoints instead of falling back to DEMO_* fixtures', async () => {
    fetchMock.mockRejectedValue(new Error('ECONNREFUSED'));

    await expect(client.getResumes()).rejects.toBeInstanceOf(ApiError);
    await expect(client.getAllAnalyses()).rejects.toBeInstanceOf(ApiError);
    await expect(client.getBillingOverview()).rejects.toBeInstanceOf(ApiError);
    await expect(client.getCopilotJobs()).rejects.toBeInstanceOf(ApiError);
    await expect(client.getCopilotCandidates()).rejects.toBeInstanceOf(ApiError);
  });

  it('rejects failed blob downloads instead of saving error JSON as PDF', async () => {
    client.setToken('valid-token');
    const createObjectUrlSpy = vi.fn().mockReturnValue('blob:mock');
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      writable: true,
      value: createObjectUrlSpy,
    });

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Not authorized to download this report' }), {
        status: 403,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    let caught: unknown = null;
    try {
      await client.downloadReportPdf('analysis-other-user');
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    expect((caught as ApiError).status).toBe(403);
    expect((caught as ApiError).message).toBe('Not authorized to download this report');
    expect(createObjectUrlSpy).not.toHaveBeenCalled();
  });

  it('downloads authenticated blobs when server responds 200', async () => {
    vi.useFakeTimers();
    try {
      client.setToken('valid-token');
      const createObjectUrlSpy = vi.fn().mockReturnValue('blob:ok');
      const revokeObjectUrlSpy = vi.fn();
      Object.defineProperty(URL, 'createObjectURL', {
        configurable: true,
        writable: true,
        value: createObjectUrlSpy,
      });
      Object.defineProperty(URL, 'revokeObjectURL', {
        configurable: true,
        writable: true,
        value: revokeObjectUrlSpy,
      });
      const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

      fetchMock.mockResolvedValueOnce(
        new Response('%PDF-1.4 fake content', {
          status: 200,
          headers: { 'Content-Type': 'application/pdf' },
        })
      );

      await client.downloadResume('res-1', 'my-resume.pdf');
      vi.advanceTimersByTime(1000);

      const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
      expect(url).toMatch(/\/api\/resumes\/res-1\/download$/);
      expect(new Headers(init.headers).get('Authorization')).toBe('Bearer valid-token');
      expect(createObjectUrlSpy).toHaveBeenCalledTimes(1);
      expect(clickSpy).toHaveBeenCalledTimes(1);
      expect(revokeObjectUrlSpy).toHaveBeenCalledWith('blob:ok');
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('Contract parsing and utility helpers', () => {
  it('extracts labels from both string skills and skill objects', () => {
    expect(extractSkillLabel('Python')).toBe('Python');
    expect(extractSkillLabel({ skill_name: 'FastAPI' })).toBe('FastAPI');
  });

  it('formats string, array, and object parsed sections safely', () => {
    expect(formatParsedSectionValue('Built REST APIs')).toBe('Built REST APIs');
    expect(formatParsedSectionValue(['Python', 'PostgreSQL'])).toBe('Python\nPostgreSQL');
    expect(formatParsedSectionValue({ role: 'Senior Engineer', years: 6 })).toContain(
      '"role": "Senior Engineer"'
    );
  });

  it('neutralizes CSV formula prefixes and escapes quotes', () => {
    expect(sanitizeCsvCell('=CMD("calc")')).toBe('"\'=CMD(""calc"")"');
    expect(sanitizeCsvCell('+SUM(A1:A2)')).toBe('"\'+SUM(A1:A2)"');
    expect(sanitizeCsvCell('Normal Name')).toBe('"Normal Name"');
  });

  it('returns an em-dash for empty date values rather than a hardcoded fake date', () => {
    expect(formatDate(undefined)).toBe('—');
    expect(formatDate('')).toBe('—');
  });
});
