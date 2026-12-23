# Intelligent Customer Support & Ticket Resolution System

## Problem Statement

Customer support teams receive high volumes of requests across web, email and
chat channels. Manual classification, prioritization, department routing,
information retrieval and response drafting increase workload and delay
resolution. This project demonstrates a local, end-to-end support prototype
that uses AI-assisted classification and verified business tools while
retaining human oversight for sensitive or unverifiable requests.

## Objectives and Scope

- Accept natural-language support requests without predefined questions.
- Classify requests into 27 existing intents and 11 categories.
- Assign priority, sentiment and a support department.
- Retrieve only verified synthetic customer, order, payment, refund and policy
  information.
- Persist tickets, conversation history, processing state and audit events.
- Provide customer, support-agent and manager role workspaces.
- Keep sensitive cancellation/refund operations under human approval.
- Preserve the original evaluation evidence and existing database records.

## Business Challenges and Proposed Solution

Support teams need consistent classification, verified information retrieval,
 department routing and human oversight. The proposed solution combines a
 local Qwen3 4B model, LangGraph orchestration, native tool calling and SQLite
 persistence. It keeps sensitive actions under human approval and exposes
 customer, support-agent and manager workspaces through authenticated APIs.

The application is a local demonstration. It does not send email, execute
financial transactions, cancel/refund real orders or provide production-grade
security. Approval records a decision only; it does not perform the requested
sensitive operation.

## Final Technology Stack

| Area | Technology |
|---|---|
| Language model | Ollama, Qwen3 4B |
| Agent orchestration | LangGraph |
| Tool calling | Ollama native tool calling |
| Structured validation | Pydantic |
| Backend | FastAPI, Uvicorn |
| Database | SQLite |
| React frontend | React 19, React Router, Vite |
| Dataset processing | Pandas |
| Automated tests | Pytest |

The existing technology stack is unchanged. No paid API, vector database,
fine-tuning or additional model is used.

## System Architecture

```text
React frontend (Customer / Support Agent / Manager)
    |
    | bearer token + JSON
    v
FastAPI authentication and role-protected APIs
    |
    +--> SQLite ticket, conversation, approval and audit records
    |
    +--> LangGraph support workflow
             |
             +--> Qwen3 4B classification
             +--> business-rule routing
             +--> intent-specific native tool selection
             +--> verified SQLite/policy tools
             +--> customer response / clarification / escalation
```

The Vite development server proxies `/api` to
`http://127.0.0.1:8000`. The React frontend stores only the bearer token in
browser local storage and obtains the authenticated role and identity from
`GET /auth/me`.

## Stakeholder Workflows

### Customer Portal

- Register or log in.
- Use a Web form, Chat or simulated Email channel.
- Describe support problems freely in natural language.
- Submit an immediate ticket and receive a ticket ID.
- View only the authenticated customer's tickets from all channels.
- Filter ticket history by Web, Chat or Email.
- Read persistent customer-visible conversation history.
- Continue chat conversations within the same ticket.
- Submit simulated email with a subject and message; no external email is sent.
- Add follow-up messages through the existing ticket endpoint.
- Select an authorized order when clarification is required.
- Observe processing status through lightweight polling.

### Support Agent Workspace

- View tickets assigned to the authenticated employee's department.
- Search and filter the department queue by status, priority, category and channel.
- Clear filters and preserve continuous search typing.
- View the assigned department, customer reference, submission date and channel.
- Review the source channel and email subject where applicable.
- Review customer requests, classification fields and conversation history.
- View internal AI recommendations and readable verified tool information.
- Edit an available AI draft or send a manual customer response.
- Request additional information or resolve eligible tickets.
- Use existing backend status-transition rules.

### Manager Workspace

- View live ticket statistics across departments.
- Monitor tickets by department, status and priority.
- Filter tickets by source channel.
- Search by ticket ID, customer or request.
- Open a dedicated read-only ticket details page.
- View historical approval decisions and ticket audit logs.
- View actual ticket distribution by channel.
- Review pending approvals and their verified evidence.
- Approve or reject with a mandatory reason.
- Read ticket audit trails.
- View simple distribution charts.

Approval is a decision record only. It does not execute a cancellation, refund
or other sensitive operation.

## AI Classification and Agent Flow

The classifier uses the existing development dataset to improve prompt
distinctions, but it does not hardcode complete questions or dataset answers.
It retains 27 intents and 11 categories. The structured response includes
intent, sentiment, entities and scope:

- `SUPPORTED`: an existing supported customer-service intent.
- `HUMAN_SUPPORT`: a genuine unsupported customer problem.
- `OUT_OF_SCOPE`: unrelated general knowledge.

Classification also distinguishes `GUIDANCE` from `ACTION`. Guidance requests
use verified policies and do not trigger approval. Actual sensitive actions
retain cancellation/refund eligibility, confirmation and approval safeguards.

The LangGraph workflow:

1. Classify the request.
2. Route out-of-scope requests to a polite scope response.
3. Escalate genuine unsupported or critical requests.
4. Clarify missing or ambiguous targets.
5. Select only intent-relevant tools.
6. Validate tool arguments and ownership.
7. Require relevant successful evidence before generating an answer.
8. Run cancellation/refund eligibility checks for sensitive requests.
9. Return an answer, clarification, approval request or escalation.

### AI Regression Root Cause and Repair

The live escalation regression was caused by the classifier falling back to
`unknown` when Ollama connectivity or structured-response parsing failed.
The fallback intent requires escalation, so valid requests became the generic
human-support response. The repair adds bounded Ollama connection retries,
malformed-response diagnostics, request-type-aware guidance/action routing,
explicit identifier extraction and deterministic factual responses for verified
order/payment/refund results.

The application does not claim improved classification accuracy without a live
held-out evaluation. The original evaluation evidence remains unchanged.

Tool execution is restricted to the registered tool registry. Order IDs must
be explicitly present in trusted current/conversation context. Sensitive
requests require explicit target confirmation. Successful unrelated tool calls
are not accepted as sufficient evidence.

## Available Tools

| Tool | Purpose |
|---|---|
| `get_customer_details` | Authenticated customer account details |
| `get_customer_orders` | Authenticated customer's order references |
| `get_order_details` | Verified order status/product/delivery data |
| `get_payment_status` | Verified payment status |
| `get_refund_status` | Verified refund status |
| `get_policy` | Official policy from `data/knowledge_base/policies.json` |
| `check_cancellation_eligibility` | Preliminary cancellation eligibility only |
| `check_refund_eligibility` | Preliminary refund eligibility only |

No tool invents identifiers or transaction details.

## Dataset

The project uses the Bitext Customer Service Tagged Training Dataset for LLM
Virtual Assistants, obtained from Kaggle.

- Original records: 26,872
- Cleaned records: 24,274
- Development records: 19,420
- Held-out test records: 4,854
- Categories: 11
- Intents: 27
- Support departments: 7
- Original evaluation sample: 81 records
- Original random seed: 42

The model is not fine-tuned. The development dataset is used for prompt
improvements. The original evaluated sample is preserved and excluded from the
fresh held-out evaluation.

## Database Structure

SQLite database: `data/support.db`

| Table | Purpose |
|---|---|
| `users` | Authentication identity, role, customer link and department |
| `auth_tokens` | SHA-256 bearer-token hashes and expiry |
| `customers` | Synthetic customer records |
| `orders` | Synthetic order records |
| `payments` | Synthetic payment records |
| `refunds` | Synthetic refund records |
| `tickets` | Ticket state, classification, response and processing fields |
| `tickets.email_subject` | Optional subject for simulated email tickets |
| `ticket_messages` | Persistent customer-visible and internal conversation records |
| `action_requests` | Pending sensitive-operation approval records |
| `audit_logs` | Ticket action and review audit trail |

Database initialization and seeding are repeatable and non-destructive.

## Clean Project Structure

```text
Intelligent-Customer-Support/
|-- src/
|   |-- api.py                     FastAPI application and routes
|   |-- api_schemas.py             API request schemas
|   |-- auth.py                    Password hashing and bearer sessions
|   |-- database.py                SQLite schema and migrations
|   |-- seed_database.py           Repeatable synthetic database seed
|   |-- customer_support_service.py Background processing and recovery
|   |-- ticket_service.py          Ticket persistence and transitions
|   |-- approval_service.py        Manager approval review
|   |-- classifier.py              Prompt-based classification
|   |-- schemas.py                 Classification validation
|   |-- constants.py               Intent/category mappings
|   |-- business_rules.py          Priority, department and routing rules
|   |-- support_agent.py           LangGraph graph and execution
|   |-- agent_nodes.py             Agent routing and node behavior
|   |-- agent_state.py             LangGraph state type
|   |-- llm_client.py              Ollama API client
|   |-- tool_registry.py           Registered native tool definitions
|   |-- tool_executor.py           Tool argument/ownership validation
|   |-- support_tools.py           Customer/order/payment/refund tools
|   |-- eligibility_tools.py       Cancellation/refund eligibility tools
|   |-- knowledge_tools.py         Policy lookup
|-- frontend/
|   |-- src/                       React role workspaces and API client
|   |-- package.json
|   `-- vite.config.js
|-- scripts/
|   |-- verification/             Development/live verification scripts
|   `-- data_preparation/          Dataset preparation scripts
|-- tests/                        Automated backend tests
|-- evaluation/                   Classification evaluation runner
|-- data/
|   |-- raw/                       Original Kaggle CSV
|   |-- processed/                 Cleaned/development/test datasets
|   |-- knowledge_base/            Policy JSON
|   `-- support.db                 Local demonstration database
|-- outputs/                      Evaluation evidence
|-- requirements.txt
|-- README.md
`-- IMPLEMENTATION_STATUS.md
```

Development verification scripts are not runtime application modules.

## Installation (Windows CMD)

Create and activate a virtual environment:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

Install Ollama separately and download the model:

```cmd
ollama pull qwen3:4b
```

Create the local environment file:

```cmd
copy .env.example .env
```

Initialize or repeatably migrate/seed the database:

```cmd
python src\seed_database.py
```

Install frontend dependencies:

```cmd
cd frontend
npm install
cd ..
```

## Exact Windows CMD Startup Commands

Check Ollama and the Qwen3 model:

```cmd
ollama ps
ollama list
```

Start Ollama if it is not already running:

```cmd
ollama serve
```

Terminal 1 - FastAPI:

```cmd
python -m uvicorn api:app --app-dir src --host 127.0.0.1 --port 8000
```

Terminal 2 - React frontend:

```cmd
cd frontend
npm run dev
```


Application URLs:

- React: `http://127.0.0.1:5173`
- FastAPI docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`

Open the React application:

```cmd
start http://127.0.0.1:5173
```

The React frontend uses `/api` and the Vite proxy. `VITE_API_URL` may override
the API base URL.

## Demo Login Credentials

These are synthetic local demonstration accounts only.

| Role | Email | Password | Department |
|---|---|---|---|
| Customer | `customer1@example.com` | `Customer1!` | - |
| Customer | `customer2@example.com` | `Customer2!` | - |
| Customer | `customer3@example.com` | `Customer3!` | - |
| Customer | `customer4@example.com` | `Customer4!` | - |
| Customer | `customer5@example.com` | `Customer5!` | - |
| Support Agent | `orders.agent@example.com` | `Support1!` | Order Management |
| Support Agent | `finance.agent@example.com` | `Support2!` | Finance and Billing |
| Support Agent | `account.agent@example.com` | `Support3!` | Account Support |
| Support Agent | `customer.support@example.com` | `Support4!` | Customer Support |
| Support Agent | `relations.agent@example.com` | `Support5!` | Customer Relations |
| Support Agent | `logistics.agent@example.com` | `Support6!` | Logistics |
| Support Agent | `subscription.agent@example.com` | `Support7!` | Subscription Support |
| Manager | `manager@example.com` | `Manager1!` | - |

## API Documentation

Authentication:

- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`
- `POST /auth/logout`

Customer:

- `POST /tickets`
- `GET /tickets`
- `GET /tickets/{ticket_id}`
- `POST /tickets/{ticket_id}/messages`
- `GET /orders`

Support:

- `GET /tickets?status=&category=&priority=`
- `GET /tickets/{ticket_id}`
- `POST /tickets/{ticket_id}/support-response`

Manager:

- `GET /dashboard`
- `GET /approvals?status=PENDING_APPROVAL|APPROVED|REJECTED|ALL`
- `POST /approvals/{request_id}/review`
- `GET /tickets/{ticket_id}/audit`

Protected endpoints require `Authorization: Bearer <access_token>`. The backend
enforces role and department authorization.

## Automated Testing

Run the complete backend suite:

```cmd
python -m pytest tests -q
```

Current final stabilization result: **130 passed, 0 failed**.

Run Python dependency checks:

```cmd
python -m pip check
```

Build the React production bundle:

```cmd
cd frontend
npm run build
cd ..
```

Check SQLite integrity:

```cmd
python -c "import sqlite3; c=sqlite3.connect('data/support.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); c.close()"
```

Check SQLite foreign keys:

```cmd
python -c "import sqlite3; c=sqlite3.connect('data/support.db'); print(c.execute('PRAGMA foreign_key_check').fetchall()); c.close()"
```

## Live Ollama Smoke Test

A targeted live Ollama smoke test is performed with representative guidance,
order tracking, payment verification, invalid/unauthorized order, cancellation
approval and actual placement-action requests. It is intentionally smaller
than the full classification evaluation.

Run the targeted smoke test only when Ollama is running:

```cmd
python -c "import sys; sys.path.insert(0,'src'); from support_agent import run_support_agent; print(run_support_agent('CUST1003','Can you check whether my payment for ORD1003 was successful?'))"
```

Representative actual smoke-test outcomes:

- Ordering guidance: `ANSWERED`
- Payment methods: `ANSWERED`
- Delivery policy: `ANSWERED`
- Authorized order tracking: `ANSWERED`
- Payment verification: `ANSWERED`
- Invalid/unauthorized order: safe `ESCALATED`
- Account compromise: `CRITICAL`, `Account Support`, `ESCALATED`
- Cancellation action: `PENDING_APPROVAL`
- Actual placement action: safe `ESCALATED`

## Classification Evaluation Evidence

Original preserved evidence:

| Metric | Result |
|---|---:|
| Intent accuracy | 75.31% |
| Category accuracy | 86.42% |
| Department accuracy | 86.42% |
| Intent macro F1 | 72.16% |
| Category macro F1 | 84.04% |
| Department macro F1 | 86.80% |
| Correct intent predictions | 61/81 |
| Unknown predictions | 7 |

The original evidence is preserved in `outputs/`. It is not reinterpreted as
proof of improved accuracy.

Run the original evaluation command only when live Ollama inference is
desired:

```cmd
python evaluation\evaluate_classifier.py
```

Run a reproducible fresh held-out evaluation that excludes previously evaluated
sample IDs:

```cmd
python evaluation\evaluate_classifier.py --fresh
```

The fresh command writes separate `fresh_*` evidence files under `outputs/`.
The fresh 81-record evaluation was executed using Qwen3:4b on the local
Ollama runtime. Actual results:

| Metric | Fresh result |
|---|---:|
| Intent accuracy | 79.01% |
| Category accuracy | 86.42% |
| Department accuracy | 86.42% |
| Intent macro F1 | 77.47% |
| Category macro F1 | 85.37% |
| Department macro F1 | 87.58% |
| Average latency | 9.06 seconds |
| Median latency | 9.06 seconds |
| P95 latency | 10.66 seconds |
| Unknown predictions | 10 |
| Execution errors | 0 |

The current evaluation script does not separately record retry counts.

The fresh sample differs from the historical 81-record baseline sample, so
the scores are not a strictly paired comparison.

Fresh sample methodology: 3 examples per intent, random seed 43, excluding
the original evaluated sample IDs where available.

## Dataset Preparation and Verification

Prepare the datasets:

```cmd
python -m scripts.data_preparation.preprocess_bitext
```

Run a development verification script:

```cmd
python -m scripts.verification.check_langgraph
```

Live Ollama verification scripts are under `scripts/verification/`; they are
not part of the automated test suite.

## Known Limitations

- The project is a local demonstration, not production security.
- Bearer tokens are stored as hashes but the local prototype has not undergone
  independent production security review.
- Background processing uses in-process daemon threads, not a durable external
  worker.
- Interrupted processing recovery occurs at startup or by explicit invocation.
- No live email, CRM or enterprise integration is implemented.
- Approval does not execute a sensitive operation.
- The LLM remains prompt-based and is not fine-tuned.
- Fresh held-out evidence is saved in `outputs/fresh_*`; it is not a
  classification-resolution accuracy result.
- The original evaluation covers 81 of 4,854 held-out records.
- Browser UI automation is not included; frontend verification is based on the
  production build and manual acceptance testing.
- Continuous typing and filter focus are verified through code review/build;
  the project does not currently include a browser UI test framework.
- Some closely related intents remain difficult to distinguish.
- Priority and sentiment accuracy have not been independently evaluated.
- The application has no durable external job queue or production deployment.

## Deployment Readiness

The project is ready for local demonstration and release preparation. Actual
cloud deployment is not performed. Local Ollama inference requires a CPU/RAM
capacity appropriate for Qwen3 4B and a persistent local model runtime.
Free hosting platforms may not provide sufficient RAM or persistent local
model storage. Configure `OLLAMA_BASE_URL`, `OLLAMA_MODEL`,
`OLLAMA_TIMEOUT`, `OLLAMA_KEEP_ALIVE`, `OLLAMA_RETRY_ATTEMPTS`,
`OLLAMA_RETRY_DELAY`, `VITE_API_URL`, `FRONTEND_ORIGINS` and SQLite paths for
the target environment. The local demo authentication model is not production
security.

## Future Enhancements

- Durable external job queue and processing workers.
- Production-grade identity, secrets management and TLS.
- External email, CRM and enterprise integration.
- Production database and horizontally scalable deployment.
- Broader live evaluation and task-specific prompt tuning.
- Browser UI automation for repeatable acceptance testing.
