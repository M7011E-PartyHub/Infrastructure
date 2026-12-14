# Argo CD Setup (Private `Infrastructure` Repository)

Because `M7011E-PartyHub/Infrastructure` is private, Argo CD needs a read-only GitHub Personal Access Token (PAT) stored as a Kubernetes Secret in the `argocd` namespace before it can sync `applications.yaml`.

> **Never commit this Secret or token to Git.** Create it directly on the K3s cluster.

## 1. Create a Read-Only GitHub PAT
In GitHub (**Settings → Developer settings → Personal access tokens → Fine-grained tokens**):
- **Resource owner:** `M7011E-PartyHub`
- **Repository access:** Only `Infrastructure`
- **Repository permissions:** `Contents: Read-only`

## 2. Create the Repo Secret in K3s
Run this on the Ubuntu VM, replacing `<READ_ONLY_PAT>` with your token:

```bash
kubectl --kubeconfig ~/.kube/config create secret generic repo-infrastructure \
  -n argocd \
  --from-literal=type=git \
  --from-literal=url=[https://github.com/M7011E-PartyHub/Infrastructure.git](https://github.com/M7011E-PartyHub/Infrastructure.git) \
  --from-literal=username=git \
  --from-literal=password=<READ_ONLY_PAT>

kubectl --kubeconfig ~/.kube/config label secret repo-infrastructure \
  -n argocd \
  argocd.argoproj.io/secret-type=repository