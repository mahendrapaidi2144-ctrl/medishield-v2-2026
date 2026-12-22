#!/usr/bin/env bash
# Sends random claims so Grafana has data to show.
# Usage: ./scripts/load-test.sh [count] [api_url]
#   local:      ./scripts/load-test.sh 50
#   kubernetes: ./scripts/load-test.sh 50 http://<web-ip>/api
COUNT=${1:-50}
API=${2:-http://localhost:8000}
DIR="$(cd "$(dirname "$0")/../samples" && pwd)"
POLICIES=(MS-1001 MS-1002 MS-1003 MS-1004 MS-1005 MS-9999)
FILES=("$DIR"/*.txt)
TMP=/tmp/medishield-load-claim.txt
for i in $(seq 1 "$COUNT"); do
  f=${FILES[$RANDOM % ${#FILES[@]}]}
  p=${POLICIES[$RANDOM % ${#POLICIES[@]}]}
  amt=$(( (RANDOM % 200 + 5) * 1000 ))
  # add a unique line so every claim is not flagged as a duplicate report
  { cat "$f"; echo "visit $i $RANDOM"; } > "$TMP"
  code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/claims" \
    --form-string "patient_name=Load Test $i" --form-string "policy_number=$p" \
    --form-string "treatment_date=$(date +%F)" --form-string "claim_amount=$amt" \
    -F "report=@$TMP;filename=report-$i.txt")
  echo "claim $i policy=$p amount=$amt -> HTTP $code"
done
