<#
.SYNOPSIS
Puts load on the cluster, so KEDA scales the worker and the app up, then back down.

.DESCRIPTION
1. Adds tasks to the RabbitMQ queue: KEDA starts workers, one per 10 waiting tasks, up to 5.
2. Sends requests to the app for a while, from a pod inside the cluster: its CPU rises and KEDA adds pods, up to 3.
3. Every few seconds prints the queue length and the number of pods, until everything is back down.

.EXAMPLE
.\scripts\k8s-load.ps1
.\scripts\k8s-load.ps1 -Tasks 200 -Seconds 90
#>
param(
    [ValidateRange(0, 1000)][int]$Tasks = 100,   # 0: no tasks
    [ValidateRange(0, 600)][int]$Seconds = 60    # 0: no requests to the app
)

$LoadImage = 'busybox:1.38.0'

function Invoke-Native([scriptblock]$Command) {
    # Windows PowerShell does not stop when a program fails, so check its exit code.
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Command" }
}

# A number from kubectl, or 0 when Kubernetes leaves the field out (it does when the count is zero).
function Get-Count([string]$Text) { if ($Text) { [int]$Text } else { 0 } }

if ($Tasks -gt 0) {
    Write-Host "== Adding $Tasks tasks to the queue" -ForegroundColor Cyan
    # Inside the RabbitMQ pod, with the user and password it already has from the Secret.
    $publish = ('for i in $(seq {0}); do rabbitmqadmin -u $RABBITMQ_DEFAULT_USER -p $RABBITMQ_DEFAULT_PASS ' +
        'publish message --routing-key tasks --payload task-$i >/dev/null; done') -f $Tasks
    Invoke-Native { kubectl exec deploy/rabbitmq -- sh -c $publish }
}

if ($Seconds -gt 0) {
    Write-Host "== Sending requests to the app for $Seconds seconds" -ForegroundColor Cyan
    # One request loop in a pod inside the cluster, which reaches the app by its Service name.
    # /request-info is worked out by the app itself; /containers would mostly wait for Docker, outside the pod.
    $requests = ('end=$(( $(date +%s) + {0} )); ' +
        'while [ $(date +%s) -lt $end ]; do wget -q -O /dev/null http://docker-lister:5000/request-info; done') -f $Seconds
    kubectl delete pod app-load --ignore-not-found | Out-Null  # left over from a run stopped with Ctrl+C
    Invoke-Native { kubectl run app-load --image=$LoadImage --restart=Never -- sh -c $requests | Out-Null }
}

Write-Host '== Every few seconds, until everything is back down (Ctrl+C stops watching)' -ForegroundColor Cyan
Write-Host ' time  queue  workers  app pods  app CPU (target 50%)'
$start = Get-Date
try {
    do {
        Start-Sleep -Seconds 5  # the kubectl calls below add a few seconds more
        # RabbitMQ's HTTP API answers in about a second; rabbitmqctl starts a whole Erlang runtime and takes 7.
        $answer = kubectl exec deploy/rabbitmq -- sh -c ('wget -q -O - http://$RABBITMQ_DEFAULT_USER:$RABBITMQ_DEFAULT_PASS@' +
            'localhost:15672/api/queues/%2F/tasks?columns=messages')
        # {"messages":12}; nothing when the read failed, shown as "?" and never taken for an empty queue.
        $queue = if ("$answer" -match '"messages":(\d+)') { [int]$Matches[1] } else { '?' }
        $workers = Get-Count (kubectl get deployment worker -o jsonpath='{.status.readyReplicas}')
        $appPods = Get-Count (kubectl get deployment docker-lister -o jsonpath='{.status.readyReplicas}')
        $appCpu = Get-Count (kubectl get hpa keda-hpa-docker-lister -o jsonpath='{.status.currentMetrics[0].resource.current.averageUtilization}')
        $loading = (kubectl get pod app-load -o jsonpath='{.status.phase}' 2>$null) -in 'Pending', 'Running'
        '{0,4}s  {1,5}  {2,7}  {3,8}  {4,6}%' -f [int]((Get-Date) - $start).TotalSeconds, $queue, $workers, $appPods, $appCpu
    } until (-not $loading -and $queue -eq 0 -and $workers -eq 0 -and $appPods -eq 1)
} finally {
    kubectl delete pod app-load --ignore-not-found --wait=false | Out-Null
}
Write-Host '== Back down: no workers, one app pod' -ForegroundColor Green
