# Monitoring Stack (Prometheus & Grafana)

PartyHub uses `kube-prometheus-stack` in the `monitoring` namespace with modest resource limits sized for the single K3s VM.

## Install / Upgrade (on the Ubuntu VM)
```bash
helm repo add prometheus-community [https://prometheus-community.github.io/helm-charts](https://prometheus-community.github.io/helm-charts)
helm repo update
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --kubeconfig ~/.kube/config \
  -f values.yaml
```