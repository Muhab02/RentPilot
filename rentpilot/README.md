# RentPilot

**Smarter Property Management. Easier Rent Collection.**

RentPilot is a full-stack property-management MVP built with React, Django REST Framework, and PostgreSQL. It includes a landlord dashboard, property and tenant management, rent-payment records, expense tracking, basic reports, and a Paystack NGN subscription checkout starter.

> This is a runnable MVP starter, not a production-hardened commercial service. Before accepting real payments or storing real tenant data, complete the security, privacy, legal, backup, and payment-provider work listed below.

## Stack

- Frontend: React + Vite
- Styling: plain CSS (easy to customize)
- Backend: Python + Django + Django REST Framework
- Database: PostgreSQL (Docker Compose)
- Authentication: Django REST Framework token authentication

## Quick start (recommended: Docker)

Install Docker Desktop, then from this folder run:

```bash
docker compose up --build
```

Open:
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000/api/
- Django admin: http://localhost:8000/admin/

Create an admin account in another terminal:

```bash
docker compose exec backend python manage.py createsuperuser
```

The frontend includes a demo sign-in shortcut for local exploration. For real authentication, create a Django user in the admin and use the API token endpoint (`/api/auth/token/`). The demo shortcut is intentionally local-only and must be removed before deployment.

## Run without Docker

### Backend

1. Install Python 3.11+ and PostgreSQL.
2. Create a database and user, then set environment variables from `.env.example`.
3. In `backend/`:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

### Frontend

In `frontend/`:

```bash
npm install
npm run dev
```

Set `VITE_API_URL=http://localhost:8000/api` in `frontend/.env` if your API is hosted elsewhere.

## Paystack subscriptions (NGN)

The Billing page includes Starter, Professional, and Business monthly subscriptions. The current sample prices are **₦5,000 / ₦10,000 / ₦20,000 per month**; they are placeholders, not validated market prices. Change them in `.env` before launch using `RENTPILOT_STARTER_NGN`, `RENTPILOT_PROFESSIONAL_NGN`, and `RENTPILOT_BUSINESS_NGN`.

1. Create/verify your Paystack merchant account and confirm with Paystack that a property-management SaaS is an acceptable business category for your account.
2. Copy `.env.example` to `.env` in the project root. Put your Paystack **test** secret key in `PAYSTACK_SECRET_KEY`. Keep keys out of source code and never share the secret key in chat or commit `.env` to Git.
3. Start the project. Sign in with a user account that has a valid email address, then open **Billing** and choose a plan. RentPilot creates the recurring Paystack plan and redirects the customer to Paystack Checkout.
4. Deploy the backend to a public HTTPS address. In Paystack Dashboard → Developers / API configuration, configure the webhook to `https://YOUR-API-HOST/api/billing/paystack/webhook/`. Add the Paystack webhook signing secret as `PAYSTACK_WEBHOOK_SECRET` (and retain `PAYSTACK_SECRET_KEY` for API calls). Restart the backend after changing environment variables.
5. Test with Paystack test keys and test cards first. Only after webhook delivery and subscription state changes have been tested should you request/use live keys. Set `PAYSTACK_CALLBACK_URL` to your deployed frontend callback URL.

The backend uses server-side checkout initialization and verifies Paystack webhook signatures before updating subscription status. The browser redirect alone does not activate a plan. Subscription event handling is an MVP foundation: add automated tests, idempotent event storage, subscription cancellation/management UI, failed-payment recovery, email notices, and production monitoring before commercial launch. Paystack recurring subscriptions currently support cards and Nigerian direct debit; payment methods and account eligibility depend on Paystack approval.

## Main API endpoints

All business endpoints require a token in the header:

`Authorization: Token YOUR_TOKEN`

- `POST /api/auth/token/` — obtain token (`username`, `password`)
- `GET/POST /api/properties/`
- `GET/POST /api/tenants/`
- `GET/POST /api/payments/`
- `GET/POST /api/expenses/`
- `GET /api/dashboard/`
- `GET /api/billing/plans/`
- `POST /api/billing/checkout/`
- `GET /api/billing/subscription/`
- `POST /api/billing/paystack/webhook/` (Paystack only)

Records are scoped to the authenticated user. Update and delete operations are available through standard DRF model-viewset routes.

## MVP data model

- Property: owner, name, address, type, monthly rent, status
- Tenant: owner, property, contact details, lease dates, status
- Payment: owner, tenant, amount, payment date, period, method, reference
- Expense: owner, property, category, amount, date, notes

## Before launch

1. Replace development secret keys and configure `DEBUG=False`, allowed hosts, HTTPS, secure cookies, and CORS.
2. Remove the local demo sign-in shortcut.
3. Add password reset and verified email workflows.
4. Add automated tests, audit logs, rate limiting, and monitoring.
5. Configure automated database backups and a data-retention policy.
6. Review local tenancy, privacy, consumer-protection, and tax requirements in each target market.
7. Complete a production payment review: verify Paystack merchant eligibility, test webhook retries and duplicate events, and confirm subscription entitlement rules. Do not mark payments paid based only on a browser redirect.
8. Add tenant-facing accounts and secure document storage before uploading real lease documents.
9. Have the app security-reviewed before handling real customer data.

## Project structure

```text
rentpilot/
  backend/
    config/
    core/
    manage.py
    requirements.txt
  frontend/
    src/
    package.json
  docker-compose.yml
  .env.example
```

## Tenant rent collection and 2% RentPilot split

The rent-payment flow is separate from landlord SaaS subscriptions. It uses Paystack subaccounts:

- Each landlord connects a Nigerian bank account. RentPilot asks Paystack to resolve the account number and checks the returned account name before creating a subaccount. Only the verified account name and last four digits are stored by RentPilot; the raw account number is not stored.
- The landlord's Paystack subaccount is created with `percentage_charge: 2`. Paystack defines this as the percentage retained by the main RentPilot account, so the landlord subaccount receives the remaining 98%.
- A landlord can generate a hosted Paystack checkout link for an active tenant. The amount defaults to the property's monthly rent, but the landlord can specify a different amount.
- Paystack transaction initialization uses `subaccount` and `bearer: "subaccount"`, so the landlord's share bears Paystack processing fees. The 2% is the gross RentPilot platform share before any applicable tax or contractual adjustments.
- The rent webhook verifies the signature and independently calls Paystack's transaction verification endpoint. It only marks the matching payment successful after verification; repeated webhook deliveries do not create duplicate payment records.

### New rent-payment API endpoints

All endpoints except the webhook require the landlord's DRF token:

- `GET /api/rent-payments/banks/` — list Nigerian banks and Paystack bank codes.
- `GET /api/rent-payments/settlement-account/` — check whether a settlement subaccount is connected.
- `POST /api/rent-payments/connect-bank/` — verify and connect a landlord bank account. JSON fields: `bank_code`, `bank_name`, `account_number`, `account_name`, and optional `business_name`.
- `POST /api/rent-payments/checkout/` — create a tenant checkout link. JSON fields: `tenant_id`, `rent_period`, and optional `amount` in NGN.
- `POST /api/rent-payments/paystack/webhook/` — Paystack rent-payment webhook.

Configure one webhook URL in the Paystack Dashboard: `https://YOUR-API-HOST/api/billing/paystack/webhook/`. This existing endpoint dispatches rent-payment events and subscription events separately after validating the Paystack signature. `/api/rent-payments/paystack/webhook/` is an alias for the same handler. It accepts `Paystack-Signature` (set `PAYSTACK_WEBHOOK_SECRET`) and the deprecated `x-paystack-signature`. Set `PAYSTACK_RENT_CALLBACK_URL` to the deployed frontend return route. Run `python manage.py migrate` after updating the code.

Use Paystack test keys first. Confirm that your Paystack merchant account is eligible for subaccounts/split settlements and verify a landlord's bank details with the landlord before creating their subaccount. Do not accept real rent until end-to-end test payments, settlement timing, refunds/disputes, and fee responsibility have been checked with Paystack.
