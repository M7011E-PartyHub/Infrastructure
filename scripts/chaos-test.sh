#!/usr/bin/env bash
# PartyHub — Chaos Engineering Script
# Randomly deletes a running microservice pod in the partyhub namespace every N seconds
# while external load hits the API, verifying Kubernetes self-healing without cascading failures.
#
# Usage:
#   ./scripts/chaos-test.sh                         # 4 kills, 20s apart (defaults)
#   INTERVAL=15 ROUNDS=5 ./scripts/chaos-test.sh    # custom interval & rounds

set -euo pipefail

export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/config}"
NAMESPACE="${NAMESPACE:-partyhub}"
INTERVAL="${INTERVAL:-20}"
ROUNDS="${ROUNDS:-4}"
LABEL_SELECTOR="${LABEL_SELECTOR:-app.kubernetes.io/instance}"

echo "=== PartyHub Chaos Test ==="
echo "Namespace:      $NAMESPACE"
echo "Selector:       ${LABEL_SELECTOR:-<all pods>}"
echo "Interval:       ${INTERVAL}s"
echo "Rounds:         $ROUNDS"
echo "Started at:     $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
echo "==========================="

for ((i = 1; i <= ROUNDS; i++)); do
  if [[ -n "$LABEL_SELECTOR" ]]; then
    PODS=$(kubectl get pods -n "$NAMESPACE" -l "$LABEL_SELECTOR" \
      --field-selector=status.phase=Running \
      -o jsonpath='{.items[*].metadata.name}')
  else
    PODS=$(kubectl get pods -n "$NAMESPACE" \
      --field-selector=status.phase=Running \
      -o jsonpath='{.items[*].metadata.name}')
  fi

  if [[ -z "$PODS" ]]; then
    echo "[$(date '+%H:%M:%S')] Round $i/$ROUNDS: No running pods matched — skipping."
  else
    TARGET=$(tr ' ' '\n' <<< "$PODS" | shuf -n 1)
    echo ""
    echo "[$(date '+%H:%M:%S')] Round $i/$ROUNDS: Deleting random pod -> $TARGET"
    kubectl delete pod "$TARGET" -n "$NAMESPACE" --wait=false
  fi

  if ((i < ROUNDS)); then
    echo "[$(date '+%H:%M:%S')] Waiting ${INTERVAL}s before next chaos event..."
    sleep "$INTERVAL"
  fi
done

echo ""
echo "[$(date '+%H:%M:%S')] Chaos rounds complete. Waiting 20s for self-healing..."
sleep 20

echo ""
echo "=== Post-Chaos Pod Status ($NAMESPACE) ==="
kubectl get pods -n "$NAMESPACE" -l "${LABEL_SELECTOR:-app.kubernetes.io/instance}"
echo "Finished at: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"