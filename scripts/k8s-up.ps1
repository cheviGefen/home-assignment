<#
.SYNOPSIS
Builds the whole Kubernetes part of the assignment on this machine.

.DESCRIPTION
A kind cluster with RabbitMQ, the docker-lister app, the worker, metrics-server and KEDA.
Needs Docker Desktop running, and kind, kubectl and helm on the PATH.
Safe to run again: every step skips or updates what already exists.

.EXAMPLE
.\scripts\k8s-up.ps1
Remove everything with: kind delete cluster --name docker-lister
#>

$ClusterName = 'docker-lister'
$MetricsServerChartVersion = '3.14.0'
$KedaChartVersion = '2.21.1'
# The k8s folder of the repository, wherever the script is started from.
$K8s = Join-Path (Split-Path $PSScriptRoot -Parent) 'k8s'

function Invoke-Native([scriptblock]$Command) {
    # Windows PowerShell does not stop when a program fails, so check its exit code.
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Command" }
}

# Stop early with a clear message, instead of failing halfway through.
foreach ($tool in 'docker', 'kind', 'kubectl', 'helm') {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool is not installed or not on the PATH" }
}

Write-Host '== Cluster' -ForegroundColor Cyan
if ((kind get clusters 2>$null) -contains $ClusterName) {
    Write-Host "Cluster $ClusterName already exists"
} else {
    Invoke-Native { kind create cluster --config "$K8s/kind-config.yaml" }
}
Invoke-Native { kubectl config use-context "kind-$ClusterName" }

Write-Host '== RabbitMQ credentials' -ForegroundColor Cyan
# Created here and not kept in a file, so no password is in the repository.
kubectl get secret rabbitmq-credentials 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host 'Secret rabbitmq-credentials already exists'
} else {
    $password = [guid]::NewGuid().ToString('N')  # random, hex only: KEDA's RabbitMQ trigger rejects special characters
    Invoke-Native { kubectl create secret generic rabbitmq-credentials --from-literal=username=docker-lister --from-literal=password=$password }
}

Write-Host '== metrics-server and KEDA (Helm)' -ForegroundColor Cyan
Invoke-Native { helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ --force-update }
Invoke-Native { helm repo add kedacore https://kedacore.github.io/charts --force-update }
Invoke-Native { helm upgrade --install metrics-server metrics-server/metrics-server --version $MetricsServerChartVersion --namespace kube-system --values "$K8s/helm/metrics-server.yaml" --wait }
Invoke-Native { helm upgrade --install keda kedacore/keda --version $KedaChartVersion --namespace keda --create-namespace --wait }

Write-Host '== RabbitMQ, app, worker and scaling rules' -ForegroundColor Cyan
Invoke-Native { kubectl apply -f "$K8s/rabbitmq.yaml" -f "$K8s/app.yaml" -f "$K8s/worker.yaml" -f "$K8s/keda.yaml" }
# Up to 5 minutes: a new cluster first downloads the images from Docker Hub.
Invoke-Native { kubectl rollout status statefulset/rabbitmq --timeout=300s }
Invoke-Native { kubectl rollout status deployment/docker-lister --timeout=300s }

Write-Host '== Ready' -ForegroundColor Green
Write-Host 'App:          http://localhost:8090/containers'
Write-Host 'RabbitMQ UI:  http://localhost:15672  (user docker-lister)'
Write-Host "  password:   kubectl get secret rabbitmq-credentials -o go-template='{{.data.password | base64decode}}'"
Write-Host 'Add load:     .\scripts\k8s-load.ps1  (prints the pods as KEDA scales them up and down)'
