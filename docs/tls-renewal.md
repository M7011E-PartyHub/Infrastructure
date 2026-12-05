# TLS Certificate Management & Automatic Renewal (REQ22 & REQ23)

All public traffic to PartyHub (`https://group-16-m7011e-ltu.se`) is encrypted using TLS certificates issued by **Let's Encrypt** and managed automatically by **cert-manager** on our K3s cluster.

## 1. How TLS Works in Our Cluster

* **Ingress Controller:** Traefik (`ingressClassName: traefik`) terminates TLS at the cluster edge for `partyhub-ingress` in the `partyhub` namespace.
* **HTTPS Enforcement:** A Traefik `Middleware` (`redirect-https` in `manifests/ingress/https-redirect-middleware.yaml`) permanently redirects (`301`) all HTTP (`:80`) requests to HTTPS (`:443`).
* **Certificate Automation:** `cert-manager` watches `partyhub-ingress` for the annotation `cert-manager.io/cluster-issuer: letsencrypt-prod` and manages the corresponding `Certificate` and Kubernetes `Secret` (`partyhub-prod-tls`) in the `partyhub` namespace.
* **Challenge Type:** Let's Encrypt verifies domain ownership via an **ACME HTTP-01 challenge**. `cert-manager` temporarily creates a solver pod and Ingress for `http://group-16-m7011e-ltu.se/.well-known/acme-challenge/<token>` (which bypasses our `redirect-https` middleware so Let's Encrypt can reach it over port 80).

### Staging vs. Production Issuers
Two cluster-wide `ClusterIssuer` resources are configured on K3s:
* **`letsencrypt-staging`:** Used for testing new Ingress or TLS setups. Issues untrusted certificates with high rate limits.
* **`letsencrypt-prod`:** Used for production (`partyhub-prod-tls`). Issues browser-trusted certificates with strict Let's Encrypt rate limits.

> **Important:** Always test new domains or major Ingress changes against `letsencrypt-staging` first. Never repeatedly delete `Certificate` or `Secret` resources on `letsencrypt-prod` to force retries, as this can trigger Let's Encrypt rate limits.

---

## 2. Certificate Lifecycle & Automatic Renewal

* **Validity Period:** Let's Encrypt certificates are valid for **90 days**.
* **Automatic Renewal:** `cert-manager` continuously monitors certificate expiration dates and automatically initiates renewal **30 days before expiry** (at roughly day 60, two-thirds of the certificate's lifetime).
* **Zero-Downtime Rollover:** When Let's Encrypt issues the renewed certificate, `cert-manager` updates the `partyhub-prod-tls` Secret in place. Traefik automatically detects the updated Secret and starts serving the new certificate with no pod restarts or downtime.

---

## 3. Verifying Certificate Status

Run these commands over SSH on the Ubuntu VM to check certificate health and renewal dates.

### Check Certificate Readiness & Expiry
```bash
kubectl --kubeconfig ~/.kube/config get certificate -n partyhub
```
Expected output shows `READY: True` for `partyhub-prod-tls`.

### Inspect Renewal Time & Events
```bash
kubectl --kubeconfig ~/.kube/config describe certificate partyhub-prod-tls -n partyhub
```
Look at the `Status` section:
* `Not Before` / `Not After`: The 90-day validity window.
* `Renewal Time`: The exact timestamp (~30 days before `Not After`) when `cert-manager` will automatically renew the certificate.
* `Events`: Shows recent issuance or renewal activity.

### Inspect Issuers & Active ACME Challenges (During Issuance/Renewal)
```bash
kubectl --kubeconfig ~/.kube/config get clusterissuers
kubectl --kubeconfig ~/.kube/config get certificaterequest,order,challenge -n partyhub
```

### Verify Live HTTPS & Expiry From Any Machine
```bash
curl -I [https://group-16-m7011e-ltu.se/](https://group-16-m7011e-ltu.se/)
openssl s_client -connect group-16-m7011e-ltu.se:443 -servername group-16-m7011e-ltu.se </dev/null 2>/dev/null | openssl x509 -noout -issuer -dates
```

---

## 4. Troubleshooting Renewal Failures

If `kubectl get certificate -n partyhub` shows `READY: False`, inspect the `Certificate`, `Order`, and `Challenge` events:
```bash
kubectl --kubeconfig ~/.kube/config describe certificate partyhub-prod-tls -n partyhub
kubectl --kubeconfig ~/.kube/config describe challenge -n partyhub
```

### Common Causes & Fixes

1. **Port 80 Is Blocked or Unreachable (HTTP-01 Failure)**
   * **Symptom:** Challenge stays `Pending` or fails with a timeout / connection refused error from Let's Encrypt.
   * **Fix:** Confirm port `80` (and `443`) are open in the VM firewall/cloud security group and that Traefik is running and bound to port `80`:
     ```bash
     kubectl --kubeconfig ~/.kube/config get pods,svc -n kube-system | grep traefik
     ```

2. **DNS Record Missing or Pointing to the Wrong IP**
   * **Symptom:** Challenge fails with `NXDOMAIN` or connects to the wrong host.
   * **Fix:** Verify that `group-16-m7011e-ltu.se` resolves to our VM's public IP (`130.240.200.31`):
     ```bash
     dig +short group-16-m7011e-ltu.se
     ```

3. **Conflicting Ingress Resources on the Same Host**
   * **Symptom:** Traefik routes `/.well-known/acme-challenge/` or `/` unexpectedly.
   * **Fix:** Check all namespaces for duplicate Ingresses claiming `group-16-m7011e-ltu.se` and remove any old test Ingresses:
     ```bash
     kubectl --kubeconfig ~/.kube/config get ingress -A
     ```

4. **`cert-manager` Controller or `ClusterIssuer` Unhealthy**
   * **Symptom:** No `CertificateRequest` or `Order` is created at all.
   * **Fix:** Confirm all three `cert-manager` pods are `Running` and `letsencrypt-prod` shows `READY: True`:
     ```bash
     kubectl --kubeconfig ~/.kube/config get pods -n cert-manager
     kubectl --kubeconfig ~/.kube/config describe clusterissuer letsencrypt-prod
     ```