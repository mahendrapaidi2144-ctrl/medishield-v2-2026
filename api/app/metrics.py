"""Prometheus metrics. These names are used by the Grafana dashboard and the alert rules."""
from prometheus_client import Counter, Gauge, Histogram

CLAIMS = Counter("medishield_claims_total", "Claims reviewed", ["verdict", "engine"])
REVIEW_SECONDS = Histogram("medishield_review_seconds", "Time to review a claim", ["engine"],
                           buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20))
AI_FALLBACK = Counter("medishield_ai_fallback_total", "Gemini calls that failed and fell back to rules", ["reason"])
CLAIM_AMOUNT = Histogram("medishield_claim_amount_inr", "Claim amounts in INR",
                         buckets=(1000, 5000, 10000, 25000, 50000, 100000, 250000, 500000))
MANUAL_QUEUE = Gauge("medishield_manual_review_queue", "Claims waiting for a human reviewer")
REVIEWER_DECISIONS = Counter("medishield_reviewer_decisions_total", "Decisions made at the reviewer desk", ["decision"])
HTTP_REQUESTS = Counter("medishield_http_requests_total", "HTTP requests", ["method", "path", "status"])
HTTP_SECONDS = Histogram("medishield_http_request_seconds", "HTTP request latency", ["method", "path"])
