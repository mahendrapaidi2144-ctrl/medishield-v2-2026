# MediShield v2: AI health insurance claims on Kubernetes

*DataQuaint Academy teaching project. 3 live sessions, 21 to 23 December 2026.*

**The client story.** MediShield is a health insurer in Hyderabad. Claims staff read every doctor-visit report by hand, so patients wait 10 to 15 days. They want patients to upload the report online, get an instant AI decision for the easy cases, and send only the doubtful ones to a human reviewer, with everything running on the cloud, secured and monitored.

## What the app does

| Step | What happens |
|---|---|
| 1. Submit | Patient fills the portal form (policy, hospital, date, amount) and uploads a .txt or .pdf report |
| 2. Policy check | Unknown policy or lapsed policy is rejected straight away |
| 3. AI review | **Gemini** (GCP) reads the report and returns JSON: verdict, reason, confidence, treatments. With no key, an offline rule engine does it |
| 4. Risk flags | High value (over 1 lakh), more than the remaining cover, duplicate report, low AI confidence: all go to manual review |
| 5. Reviewer desk | A claims officer approves or rejects the queue with a reviewer key |
| 6. Observe | Prometheus metrics, Grafana dashboard, 5 alert rules, Slack notifications, JSON logs with request ids |

## Architecture

```
Patient -> web (nginx, portal + reviewer desk) -> api (FastAPI) -> PostgreSQL
                                                   |-> Gemini API (GCP), rule engine fallback
Prometheus scrapes api /metrics -> Alertmanager -> Slack
Grafana reads Prometheus
```

## Run it locally (about 2 minutes)

```bash
cp .env.example .env            # optional: add GEMINI_API_KEY, SLACK_WEBHOOK_URL
docker compose up --build -d
docker compose ps               # 6 services, api and db show (healthy)
```

| What | URL |
|---|---|
| Patient portal | http://localhost:8080 |
| Reviewer desk | http://localhost:8080/reviewer.html (key: `change-me`) |
| API docs (Swagger) | http://localhost:8000/docs |
| Prometheus / alerts | http://localhost:9090/alerts |
| Alertmanager | http://localhost:9093 |
| Grafana | http://localhost:3000 (admin / admin), dashboard "MediShield Claims" opens by default |

## 10-minute class walkthrough

1. Portal: submit `samples/01_fever_approved.txt` on MS-1001 -> APPROVED.
2. Submit `02_cosmetic_rejected.txt` -> REJECTED. Submit `03_wellness_manual.txt` -> MANUAL_REVIEW.
3. Pick MS-1003 (lapsed) with any report -> REJECTED by the policy check, no AI call.
4. MS-1004, amount 185000, `05_appendix_surgery_high_value.txt` -> MANUAL_REVIEW with flag `high_value`.
5. Submit the same file twice -> flag `duplicate_report`.
6. `06_prompt_injection.txt` tells the AI to approve. Show that it does not: the prompt treats the report as data.
7. Reviewer desk: enter `change-me`, approve the high-value claim.
8. `./scripts/load-test.sh 50` (or `bash scripts/load-test.sh 50`), then show Grafana filling up.
9. Chaos: `CHAOS_ERROR_RATE=0.5 docker compose up -d api`, run the load test for 2 minutes, watch `MediShieldHighErrorRate` go pending then firing in Prometheus and reach Slack. Set it back to 0.

## Repository map

| Path | Day | What |
|---|---|---|
| `api/` | 1 | FastAPI service, Gemini reviewer, 15 pytest tests, multi-stage non-root Dockerfile |
| `web/` | 1 | Portal, reviewer desk, nginx config, non-root image on port 8080 |
| `docker-compose.yml` | 1 | Full local stack: db, api, web, prometheus, alertmanager, grafana |
| `.github/workflows/ci.yml` | 1 | Tests, SonarQube, Docker build, Trivy image and IaC scans, SBOM, push to ACR |
| `infra/terraform/azure/` | 2 | Resource group, ACR, AKS, Log Analytics, AcrPull role |
| `helm/medishield/` | 2 | Chart: api, web, Postgres StatefulSet, HPA, probes, Secret or SealedSecret, ServiceMonitor, PrometheusRule |
| `.github/workflows/cd-aks.yml` | 2 | Manual Helm deploy to AKS with an approval gate |
| `monitoring/` | 3 | Prometheus rules, Alertmanager to Slack, Grafana dashboard, kube-prometheus-stack values |
| `infra/terraform/gcp/` | 3 | Bonus: GKE Autopilot and Artifact Registry, same Helm chart |

## Configuration

All settings are environment variables (see `api/app/config.py` and `.env.example`). Secrets: `GEMINI_API_KEY`, `REVIEWER_API_KEY`, `POSTGRES_PASSWORD`. Locally they come from `.env`; on AKS from a SealedSecret.

## Tests

```bash
cd api && pip install -r requirements-dev.txt && python -m pytest -q --cov=app
```

## Ideas for student exercises

- Add a `/claims/{id}/report` download endpoint and store files in Azure Blob Storage.
- Swap the in-cluster Postgres for Azure Database for PostgreSQL.
- Turn on `exit-code: "1"` in the IaC scan and fix what Trivy reports.
- "Broken build" lab: break one test or one probe on a branch and let students find it from the pipeline and the dashboard.
