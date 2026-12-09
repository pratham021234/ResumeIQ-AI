'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import {
  Settings,
  User,
  Key,
  CreditCard,
  Bell,
  ShieldCheck,
  AlertCircle,
} from 'lucide-react';
import { api, isAuthError } from '@/lib/api';
import { BillingOverview, User as UserType } from '@/types';

type SettingsTab = 'profile' | 'api' | 'billing' | 'preferences';

const SETTINGS_TABS: ReadonlyArray<{ id: SettingsTab; label: string; icon: typeof User }> = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'api', label: 'AI Configuration', icon: Key },
  { id: 'billing', label: 'Billing & Plan', icon: CreditCard },
  { id: 'preferences', label: 'ATS Preferences', icon: Bell },
];

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState<SettingsTab>('profile');
  const [user, setUser] = useState<UserType | null>(null);
  const [billing, setBilling] = useState<BillingOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [authRequired, setAuthRequired] = useState(false);

  const [geminiKey, setGeminiKey] = useState('');
  const [strictness, setStrictness] = useState('standard');

  useEffect(() => {
    async function loadAccount() {
      setLoading(true);
      setLoadError(null);
      setAuthRequired(false);
      try {
        const [me, billingOverview] = await Promise.all([
          api.getMe(),
          api.getBillingOverview().catch(() => null),
        ]);
        setUser(me);
        setBilling(billingOverview);
      } catch (err) {
        if (isAuthError(err)) {
          setAuthRequired(true);
          setLoadError('Sign in required to view your account settings.');
        } else {
          setLoadError(err instanceof Error ? err.message : 'Failed to load account settings.');
        }
      } finally {
        setLoading(false);
      }
    }
    loadAccount();
  }, []);

  return (
    <DashboardLayout>
      <div className="space-y-6 max-w-4xl mx-auto">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-zinc-200 dark:border-zinc-800">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Settings className="w-5 h-5 text-indigo-500" />
              <span>Account Settings</span>
            </h1>
            <p className="text-xs text-zinc-500 mt-1">
              View your authenticated account profile, subscription status, and platform availability.
            </p>
          </div>
        </div>

        {loading && (
          <div className="p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-xs text-zinc-500">
            Loading account details...
          </div>
        )}

        {!loading && loadError && (
          <div className="p-5 rounded-2xl border border-rose-200 dark:border-rose-800 bg-rose-50/70 dark:bg-rose-950/30 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-xs text-rose-700 dark:text-rose-300">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{loadError}</span>
            </div>
            {authRequired && (
              <Link
                href="/login"
                className="px-4 py-2 rounded-xl text-xs font-bold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
              >
                Sign In
              </Link>
            )}
          </div>
        )}

        {/* Tab Buttons */}
        <div className="flex flex-wrap items-center gap-2 border-b border-zinc-200 dark:border-zinc-800 pb-2 text-xs font-semibold">
          {SETTINGS_TABS.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${
                  activeTab === t.id
                    ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 font-bold'
                    : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>

        {/* Profile Tab */}
        {activeTab === 'profile' && user && (
          <div className="p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100 dark:border-zinc-800">
              <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                Personal Profile
              </h3>
              <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-500">
                {user.is_recruiter ? 'Recruiter Account' : 'Candidate Account'}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300 mb-1">
                  Full Name
                </label>
                <input
                  type="text"
                  readOnly
                  value={user.full_name || 'Not set'}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800/60 text-zinc-700 dark:text-zinc-300"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300 mb-1">
                  Email Address
                </label>
                <input
                  type="email"
                  readOnly
                  value={user.email}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800/60 text-zinc-700 dark:text-zinc-300"
                />
              </div>
            </div>

            <p className="text-[11px] text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/50 rounded-xl px-3 py-2">
              Profile updates are currently unavailable in the backend API (coming soon).
            </p>
          </div>
        )}

        {/* AI Configuration Tab */}
        {activeTab === 'api' && (
          <div className="p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-4">
            <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 pb-2 border-b border-zinc-100 dark:border-zinc-800 flex items-center justify-between">
              <span>Google Gemini API Configuration</span>
              <span className="text-[10px] font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5" /> Coming Soon
              </span>
            </h3>

            <p className="text-xs text-zinc-500 leading-relaxed">
              Per-user BYO Gemini API key storage is not yet supported by the backend server. AI features use server-configured credentials where available.
            </p>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300 mb-1">
                Gemini API Key (Unavailable)
              </label>
              <input
                type="password"
                disabled
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder="Not currently configurable via client"
                className="w-full px-3 py-2 text-xs font-mono rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-100 dark:bg-zinc-800/50 text-zinc-500 cursor-not-allowed"
              />
            </div>
          </div>
        )}

        {/* Billing Tab */}
        {activeTab === 'billing' && user && (
          <div className="p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-100 dark:border-zinc-800">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                  Current Membership
                </span>
                <h3 className="text-lg font-extrabold text-zinc-900 dark:text-zinc-100 capitalize">
                  {billing?.current_plan || user.plan || 'free'} Plan
                </h3>
              </div>
              <span className="px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-zinc-100 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-200">
                {billing?.subscription?.status || 'active'}
              </span>
            </div>

            {billing && (
              <p className="text-xs text-zinc-500 leading-relaxed">
                Monthly analyses used: {billing.usage.analyses_used} /{' '}
                {billing.usage.max_analyses === -1 ? 'Unlimited' : billing.usage.max_analyses}.
              </p>
            )}

            <div className="pt-3 flex items-center gap-3">
              <Link
                href="/billing"
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 hover:opacity-90 transition-opacity"
              >
                Open Billing &amp; Subscription
              </Link>
            </div>
          </div>
        )}

        {/* Preferences Tab */}
        {activeTab === 'preferences' && (
          <div className="p-6 rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xs space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100 dark:border-zinc-800">
              <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                ATS Audit Engine Strictness
              </h3>
              <span className="text-[10px] font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                Coming Soon
              </span>
            </div>

            <div className="space-y-3 opacity-75">
              {[
                { id: 'standard', title: 'Standard Industry Benchmark', desc: 'Default scoring profile currently applied across all server evaluations.' },
                { id: 'strict', title: 'Strict Tier (Unavailable)', desc: 'Custom per-user scoring strictness presets are not yet implemented in the backend.' },
              ].map((lvl) => (
                <label
                  key={lvl.id}
                  className={`flex items-start gap-3 p-3.5 rounded-xl border ${
                    strictness === lvl.id
                      ? 'border-indigo-600 bg-indigo-50/50 dark:bg-indigo-950/30'
                      : 'border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800'
                  }`}
                >
                  <input
                    type="radio"
                    name="strictness"
                    value={lvl.id}
                    disabled
                    checked={strictness === lvl.id}
                    onChange={(e) => setStrictness(e.target.value)}
                    className="mt-1"
                  />
                  <div>
                    <h4 className="text-xs font-bold text-zinc-900 dark:text-zinc-100">{lvl.title}</h4>
                    <p className="text-[11px] text-zinc-500 mt-0.5">{lvl.desc}</p>
                  </div>
                </label>
              ))}
            </div>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
