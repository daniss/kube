#!/bin/sh
set -eu
export KUBECONFIG=/opt/data/.kube/config
kubectl=/opt/data/.local/bin/kubectl
mkdir -p /opt/data/health
report=$(mktemp /opt/data/health/.cluster-health.XXXXXX)
trap 'rm -f "$report"' EXIT
{
  printf 'Cluster health at %s\n\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')"
  printf '%s\n' 'Nodes'
  "$kubectl" --context contabo-k3s --request-timeout=15s get nodes -o wide
  printf '\n%s\n' 'Node resource usage'
  "$kubectl" --context contabo-k3s --request-timeout=15s top nodes || printf '%s\n' 'Node metrics are unavailable.'
  printf '\n%s\n' 'Worker storage'
  df -h /opt/data
  printf '\n%s\n' 'Argo CD Applications'
  "$kubectl" --context contabo-k3s --request-timeout=15s -n argocd get applications
  printf '\n%s\n' 'Workloads'
  "$kubectl" --context contabo-k3s --request-timeout=15s get deployments -A
} > "$report"
mv "$report" /opt/data/health/cluster-health.txt
trap - EXIT
printf '%s\n' 'Cluster health report updated.'
