# Coding Workshop

The goal of this coding workshop is to enable and assess the hands-on skills
of participants through development of a practical technical solution that
solves a theoretical business problem.

## Getting Started

Navigate to [Coding Workshop - Main Guide](./docs/README.md) to get started.

## Coding Workshop Example

Coding workshop organizer(s) will provide instructions to follow by email. Here
below is a real example of requirements and expectations for participant(s):

### Requirements: Business Problem

Our company ACME Inc. is going through a massive organizational transformation
to become a more data-driven organization. Information about teams structure
and performance is currently scattered across multiple systems, making it
difficult to get a comprehensive view of team dynamics and achievements.

We are struggling to answer simple questions like:

* Who are the members of each team?
* Where are the teams located?
* What are the key achievements of each team on a monthly basis?
* How many teams have team leader not co-located with team members?
* How many teams have team leader as a non-direct staff?
* How many teams have non-direct staff to employees ratio above 20%?
* How many teams are reporting to an organization leader?

### Requirements: Technical Solution

As part of this transformation, we are looking to build a centralized team
management tool that will allow us to track team members, team locations,
monthly team achievements, as well as individual-level and team-level metadata.
Initial focus is to provide a self-service capability without any integrations
with other tools such as Employee Directory, Project Tracking, or Performance
Management.

The technical solution involves developing a stand-alone web application using
modern technologies. The application will have the following features:

* User authentication and authorization
* Role-based access control
* CRUD operations for individuals, teams, achievements and metadata
* Search and filter functionality
* Responsive design for mobile and desktop usage

### Requirements: Technology Stack

The following technologies are required to build the application:

* Frontend: HTML, CSS, React.js with React Responsive and Material UI Components
* Backend: Python
* Database: PostgreSQL

The following technologies are good to know, as they are used to manage and
deploy code:

* Version Control: Git, GitHub
* Infrastructure: Terraform
* Deployment Mode: Shell Scripts
* Deployment Target: AWS Serverless (e.g., S3, CloudFront, Lambda, DocumentDB)

### Expectations: Value-Based Outcomes

By the end of the workshop, participants will have developed a functional
web application that meets the requirements outlined above. The application
will be deployed to a cloud environment and accessible via a web browser.
Participants will also gain hands-on experience with modern web development
technologies and best practices.

## The Solution: ACME Talent & Performance

This repository contains a working implementation of the business problem above:
a **talent & performance management** web app. It keeps the workshop's required
shape — a React frontend, independent Python Lambda services, PostgreSQL, and
deployment via shell scripts / Terraform.

### Architecture

```
frontend/                React (Vite) SPA — role-aware pages + charts
  └── calls /api/{service-name}  ──►  proxy / CloudFront
backend/
  ├── login-service/                 register + login, issues signed bearer tokens
  ├── user-service/                  employee directory + org analytics (HR/manager)
  ├── performance-review-service/    reviews CRUD + review analytics
  ├── development-plan-service/      development plans CRUD + analytics
  ├── training-record-service/       training CRUD + completion analytics
  └── competency-service/            skill catalog, employee skills, skill gaps
infra/                   Terraform (Lambda Function URLs, S3/CloudFront, RDS, ...)
bin/                     setup / start / deploy / cleanup scripts
```

* **Authentication & RBAC** — the login service issues an HMAC-signed, expiring
  bearer token carrying the user's role and linked `employee_id`. Every other
  service verifies it (`auth.py`) and enforces a role hierarchy
  (`employee < manager < hr`).
* **Analytics / reports** — `GET /stats` on the user, review, training and plan
  services returns aggregates that power the **Reports** page charts. HR sees the
  whole organization; managers see their own team.
* **Health checks** — every service answers `GET /api/{service-name}/health`
  with `{"status": "ok"}` (no authentication required) for uptime probes.
* **Validation & errors** — all services return a consistent
  `{"error": "..."}` JSON body with the right status code (`400` validation,
  `401` unauthenticated, `403` forbidden, `404` not found, `409` conflict).

### Demo accounts

After seeding (see below), all accounts use the password **`password123`**:

| Role        | Email              |
| ----------- | ------------------ |
| HR / Admin  | `hr@acme.com`      |
| Manager     | `manager@acme.com` |
| Employee    | `employee@acme.com`|

## Local Development

### Option A — full stack (LocalStack + Lambda)

Mirrors the cloud deployment. Requires PostgreSQL, MongoDB, Docker, LocalStack
and Node.js (the script checks and starts each):

```sh
./bin/start-dev.sh
```

Frontend: <http://localhost:3000> · API (via proxy): <http://localhost:3001>

### Option B — lightweight (no LocalStack)

For machines that can't run the full stack, a small dev server invokes the real
service handlers directly on the same `/api/{service-name}` routes and port the
frontend expects. Requires only PostgreSQL and Python.

```sh
# 1. Install the PostgreSQL driver used by the services
pip install "psycopg[binary]"

# 2. Seed PostgreSQL with demo accounts and data
python backend/_seed.py

# 3. Run the backend dev server (serves /api/* on :3001)
python backend/_local_dev_server.py

# 4. In another terminal, run the frontend
cd frontend && npm install && npm run dev
```

Both options preserve the `./bin/start-dev.sh` workflow and the
`/api/{service-name}` routing, so frontend code is identical in either mode.

## Testing

### Backend (pytest)

Unit tests cover authentication/login, role-based access control, CRUD field
rules, validation, and the analytics/report endpoints. They stub the database
driver and mock the data-access layer, so **no PostgreSQL or `psycopg` is
required** — only pytest:

```sh
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest
```

### Frontend (build + lint)

```sh
cd frontend
npm install
npm run build      # type/transform check + production bundle
npm run lint       # ESLint
```

### Manual API checks

```sh
# Health check (no auth)
curl http://localhost:3001/api/user-service/health

# Log in and capture a token
TOKEN=$(curl -s -X POST http://localhost:3001/api/login-service/login \
  -H "Content-Type: application/json" \
  -d '{"email":"hr@acme.com","password":"password123"}' | python -c "import sys,json;print(json.load(sys.stdin)['token'])")

# Organization analytics (HR only)
curl http://localhost:3001/api/user-service/stats -H "Authorization: Bearer $TOKEN"
```

## Contributing

See the [CONTRIBUTING](./CONTRIBUTING.md) resource for more details.

## License

This library is licensed under the MIT-0 License.
See the [LICENSE](./LICENSE) resource for more details.

## Roadmap

See the
[open issues](https://github.com/citi/coding-workshop-participant/issues)
for a list of proposed roadmap features (and known issues).

## Security

See the
[Security Issue Notifications](./CONTRIBUTING.md#security-issue-notifications)
resource for more details.

## Authors

The following people have contributed to this workshop:

* Colin Heilman - [@heilmancs](https://github.com/heilmancs)
* Eugene Istrati - [@eistrati](https://github.com/eistrati)
* Isaiah Cornelius Smith - [@corneliusmith](https://github.com/corneliusmith)
* Juan Arevalo - [@jparevalo27](https://github.com/jparevalo27)
* Michael Annucci - [@michael-annucci](https://github.com/michael-annucci)

## Feedback

We'd love to hear your feedback! Please:

* ⭐ Star the repository if you find it helpful
* 🐛 Report issues on GitHub
* 💡 Suggest improvements
* 📝 Share your experience
