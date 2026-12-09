# ResumeIQ AI — Billing & Subscription Audit (`BILLING_AUDIT.md`)

**Inspected Modules:**
- `backend/app/api/billing.py`
- `backend/app/services/billing_service.py`
- `backend/app/models/models.py` (`Plan`, `Subscription`, `Invoice`, `Payment`, `UsageTracker`)
- `backend/app/api/analysis.py`, `backend/app/api/ai.py`, `backend/app/api/resumes.py`, `backend/app/api/recruiter.py`
- `frontend/src/app/billing/page.tsx`, `frontend/src/app/pricing/page.tsx`, `frontend/src/app/page.tsx`, `frontend/src/app/settings/page.tsx`

---

## 1. Executive Summary

**Billing is 100% simulated and CANNOT run in production.**  
While the database tables (`plans`, `subscriptions`, `invoices`, `payments`, `usage_trackers`) and the `/billing` UI are well-structured prototypes, **zero real payment processing, gateway verification, or webhook authentication exists** anywhere in the codebase. Neither `stripe` nor `razorpay` Python SDKs are even listed in `backend/requirements.txt` or installed in `.venv`.

---

## 2. Payment Lifecycle Audit

| Stage | Expected Production Behavior | Actual Code Implementation | Verdict |
|---|---|---|---|
| **1. Checkout Session Creation** (`POST /api/billing/checkout`) | Call Stripe Checkout / PaymentIntent API or Razorpay Orders API with server-side plan price; persist pending session. | `BillingService.create_checkout_session` (`billing_service.py:206-241`) fabricates `stripe_sess_{uuid}` / `pi_{uuid}_secret_{uuid}` or `order_razorpay_{uuid}` in memory without calling Stripe or Razorpay. | **Simulated** |
| **2. Frontend Payment Form** (`/billing`) | Render Stripe Elements / Checkout redirect or Razorpay Checkout JS SDK (`window.Razorpay`). | `frontend/src/app/billing/page.tsx:72-81, 913-1024` renders plain HTML `<input>` fields prefilled with fake card `4242 •••• •••• 4242` / fake UPI, and generates `'pi_mock_' + Date.now()` (`line 151`) on submit. | **Simulated** |
| **3. Payment Verification** (`POST /api/billing/verify-payment`) | Verify Razorpay HMAC signature (`razorpay_order_id|razorpay_payment_id`) or retrieve Stripe Session/PaymentIntent status (`paid`) from gateway API; enforce idempotency. | `BillingService.activate_subscription` (`billing_service.py:244-337`) **blindly trusts** client `plan_id`, `provider`, `payment_id`, marks subscription `active`, sets `User.plan = plan_id`, and creates a `paid` `Invoice` and `succeeded` `Payment`. Any user can upgrade to `recruiter` for free with `{ "plan_id": "recruiter", "provider": "stripe", "payment_id": "anything" }`. | **CRITICAL BYPASS** |
| **4. Webhook Verification** (`POST /webhook/stripe`, `POST /webhook/razorpay`) | Verify `Stripe-Signature` (`stripe.Webhook.construct_event`) and `X-Razorpay-Signature` HMAC SHA-256; deduplicate via event ID; process `invoice.paid`, `invoice.payment_failed`, `customer.subscription.deleted`, etc. | `billing.py:294-306` reads `await request.body()` and immediately returns `{"status": "received"}` with comments saying `# In live mode: ...`. Zero signature check, zero DB updates. | **Stub / Unverified** |
| **5. Idempotency** | Prevent duplicate charges, duplicate `Invoice`/`Payment` rows, or duplicate activations on retries/webhooks. | None. Calling `/verify-payment` twice creates two `Subscription`, two `Invoice`, and two `Payment` rows (observed 15 subscriptions and 22 invoices/payments for just 4 users in `backend/resumeiq.db`). | **Missing** |
| **6. Cancellation** (`POST /api/billing/cancel`) | Call Stripe/Razorpay API to cancel immediately or at period end; sync state via webhook. | `BillingService.cancel_subscription` (`billing_service.py:340-373`) updates DB only. Also, clicking "Resume Subscription" in `billing/page.tsx:327` calls `cancelSubscription(false)` again, which cannot un-cancel! | **Local DB Only / Bug** |
| **7. Downgrade** (`POST /api/billing/downgrade`) | Support scheduled or prorated downgrade between paid tiers (e.g., `recruiter` -> `pro`) or to `free` via gateway API. | `billing.py:226-238` takes no body (`frontend` sends `{plan_id}` which is ignored) and calls `cancel_subscription(immediate=True)`, always forcing immediate downgrade to `free`! | **Broken / Partial** |
| **8. Refunds** | Support gateway refund API + `charge.refunded` webhook updating `Payment.status = "refunded"` and revoking entitlements. | No refund endpoint, service method, or webhook handling exists (only a comment `"refunded"` on `Payment.status`). | **Not Implemented** |
| **9. Invoice Creation** | Generate real tax/GST-compliant invoices or link hosted Stripe/Razorpay invoice PDFs. | Creates synthetic `INV-YYYYMM-XXXXXX` DB rows; `invoice_pdf_url` is always `NULL`; frontend "View PDF" opens a browser `window.print()` modal. | **Simulated** |
| **10. Monthly Usage Reset** | Reset quotas on billing cycle anniversary or calendar month atomically without losing history. | `BillingService.get_or_create_usage` (`billing_service.py:105-131`) resets counters when `usage.month != current_month` (`YYYY-MM`), overwriting the single row in place (no historical records, race-prone). | **Needs Improvement** |
| **11. Feature Access & Plan Limits** | Server-side enforcement on every metered/gated endpoint with strict auth. | **Broken in multiple places**: (a) Unauthenticated callers auto-map to `demo@resumeiq.ai` (`pro` plan); (b) `auth/signup` grants `plan="pro"` (`auth.py:22`); (c) `recruiter/auth/signup` grants `plan="enterprise"` (`recruiter.py:200`); (d) `/ai/improve-bullet` and `/ai/rewrite` have zero auth/gating; (e) `/recruiter/*` and `/copilot/*` never call `BillingService.check_feature_access(..., "recruiter")`; (f) `/resumes/upload` increments `resumes_uploaded` but enforces no cap; (g) Frontend `api.ts` returns `DEMO_*` on 403 errors. | **Bypassed / Incomplete** |

---

## 3. Plan & Pricing Discrepancies Across Codebase

| Surface | Free | Pro | Recruiter / Enterprise |
|---|---|---|---|
| **Backend `BillingService.seed_plans`** (`billing_service.py:25-78`) | `free` — `₹0/mo`, 3 analyses | `pro` — `₹299/mo`, unlimited analyses, tailor, cover letter | `recruiter` — `₹1999/mo`, everything + recruiter |
| **`/pricing` Page** (`pricing/page.tsx`) | `₹0/mo` | `₹299/mo` (or `₹239/mo` Annual toggle — **not supported by backend**) | `₹1999/mo` (or `₹1599/mo` Annual toggle — **not supported**) |
| **`/billing` Page** (`billing/page.tsx`) | `₹0/mo` | `₹299/mo` | `₹1999/mo` |
| **Landing Page** (`page.tsx:402-463`) | `$0` | `$19 / month` ("Pro Pass") | `$39 / month` ("Career Booster") |
| **Settings Page** (`settings/page.tsx:185`) | — | `$19 / month` ("Pro Plan") | — |
| **User Model / Auth Seed** | Default `"free"` | `signup` sets `"pro"` | `recruiter.py` sets `"enterprise"` (not even in `plans` table!) |

---

## 4. Dangerous Simulation Endpoints Exposed

`backend/app/api/billing.py:259-291` exposes:
- `POST /api/billing/simulate/failed-payment`
- `POST /api/billing/simulate/trial-expiration`

Neither checks `settings.is_development` nor admin permissions, and `frontend/src/app/billing/page.tsx:711-767` renders a `"Payment Lifecycle & Simulation Suite"` toolbar directly to end users. Any user in production can click `"Simulate Payment Failure"` or call the endpoint to corrupt their own (or demo user's) subscription state.
