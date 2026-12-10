# Persistent Jenkins build agent for trade-bot-mcrs

**Status:** Approved design, awaiting specification review

**Date:** 2026-12-11

## Goal

Run the entire `trade-bot-mcrs` master pipeline on one always-on Jenkins inbound agent, so each build does not provision a new Kubernetes agent pod. Keep Maven dependencies on local pod storage between builds, and preserve the existing test, image-push, and deployment steps.

## Current state

- Jenkins runs in namespace `cicd-jenkins`; its controller is a one-replica StatefulSet.
- The existing `jenkins-agent` ClusterIP Service exposes the controller's inbound agent port 50000. The persistent agent must connect through this service; it must not replace it or create a same-name Service.
- The live cluster has no persistent build-agent Deployment or Jenkins computer named `jenkins-agent-0`.
- The local Jenkins Helm values contain an older static-node definition with a generic label and normal scheduling mode; the live JCasC ConfigMap does not contain that node. Update the Helm-managed configuration rather than assuming the local node definition is active.
- The current trade-bot Jenkinsfile uses a top-level Kubernetes agent with separate `builder`, `kaniko`, and `kubectl` containers. It provisions one new pod for the full pipeline and uses the Jenkins Kubernetes `container(...)` step.
- Run #34 was aborted after the `kaniko` container terminated. The current pod template starts that container with `sleep 1500`, a 25-minute lifetime.
- A prior static-agent manifest exists, but it conflicts with the controller's `jenkins-agent` Service name and contains an inline agent secret. It is not safe to apply as-is.
- The current Maven cache is a Longhorn PVC. During the slow compile, javac's main thread was blocked reading JAR archives from that cache. The new agent uses pod-local ephemeral storage for Maven cache; losing the pod may cause a cold dependency download, but builds avoid Longhorn archive reads while the pod remains alive.

## Selected architecture

Create a one-replica Kubernetes `Deployment` in `cicd-jenkins` for a long-running inbound agent. Use a `Recreate` rollout strategy so an update cannot briefly run two pods with the same Jenkins computer identity. Jenkins configuration-as-code defines one permanent computer with the exclusive label `trade-bot-persistent-build` and one executor. The agent connects to Jenkins through the existing service on port 50000.

Build a dedicated agent image based on the Jenkins inbound-agent JDK 21 image. Include Maven 3.9.x, Kaniko, kubectl compatible with the cluster, Git, and `envsubst`. Run the inbound-agent process as the container command; do not use a timed sleep. The agent image runs as the non-root Jenkins user and does not use privileged mode or a Docker daemon.

The agent pod has separate `emptyDir` volumes for the Jenkins workspace and Maven cache. The Jenkinsfile cleans the workspace before checkout while retaining `.m2` between builds for the life of the pod. A Deployment restart or node replacement may clear this cache; dependencies can be downloaded again. Set explicit resource requests and limits that fit a 4-CPU/8-GiB worker and monitor the first build; current node-level usage metrics are unavailable.

## Pipeline changes

Use the `trade-bot-persistent-build` label for the complete pipeline. Remove the Kubernetes-plugin `container('builder')`, `container('kaniko')`, and `container('kubectl')` wrappers because this is a permanent inbound agent rather than a dynamically provisioned Kubernetes-plugin agent. Invoke Maven, Kaniko, and kubectl directly from the agent image while preserving the current stage order and deployment scripts.

Keep `./mvnw -B clean verify`, image tagging, Kaniko registry caching, secret validation, ConfigMap rendering, rollout wait, and rollback behavior. Use the existing Jenkins `github-jenkins` credential through credentials binding to provide Maven access to the private GitHub package repository; write settings only for the build and remove the temporary settings file afterward. Keep Docker registry credentials in the existing Kubernetes Secret mount.

Configure the Jenkins computer as exclusive and set the pipeline to one build at a time. This prevents unrelated jobs from consuming the agent and prevents concurrent builds from sharing one workspace. Concurrent builds queue until the current run finishes.

## Deployment permissions and secrets

Create a dedicated ServiceAccount for the build agent. Bind it to a Role in `dev-tool-application` with only the permissions needed by the current scripts:

- Read the `trade-bot-mcrs-secret` key names for the existing secret check.
- Create, read, patch, and update the `trade-bot-mcrs-config` ConfigMap.
- Read, create, patch, and update the `trade-bot-mcrs` Deployment; read and watch its rollout resources and events for status and rollback.

Do not mount the broad `kubeconfig-jenkins` credential into the agent. Use in-cluster ServiceAccount authentication. Store the Jenkins inbound-agent secret in a Kubernetes Secret provisioned outside Git and reference it with `secretKeyRef`. Keep the existing Docker config Secret projected to the Kaniko path. No credential values are added to manifests, image layers, or the Jenkinsfile.

## Rollout and recovery

1. Build and publish the agent image, then apply the agent Deployment and its ServiceAccount/RBAC resources.
2. Apply Jenkins configuration-as-code for the exclusive permanent computer through the existing Helm release workflow.
3. Provision the inbound-agent secret out of band, then wait until Jenkins reports the computer online with the expected label.
4. Update the trade-bot Jenkinsfile to select the permanent label and run the pipeline.
5. If the agent is offline or the pipeline fails, leave the Jenkinsfile label change reversible and restore the previous Kubernetes-agent Jenkinsfile. The dynamic pod template remains available as the fallback until the first successful pipeline run.

The agent Deployment does not create or modify a Service named `jenkins-agent`; the existing Jenkins controller service remains the inbound listener.

## Acceptance criteria

- Exactly one agent pod is available in `cicd-jenkins` and Jenkins shows one online permanent computer with label `trade-bot-persistent-build` and one executor.
- A `trade-bot-mcrs` master build uses that computer and does not create a Kubernetes-plugin agent pod.
- The agent runs the existing verification and image-push stages, then deploys and waits for rollout using the existing scripts.
- The second build reuses Maven dependencies from the pod-local cache while the pod remains alive.
- The agent identity and Docker registry authentication are referenced from Kubernetes Secrets; no secret value is committed.
- The agent ServiceAccount cannot manage resources outside the intended application namespace and resource set.
- The existing `jenkins-agent` ClusterIP Service remains unchanged and reachable on port 50000.
- The permanent agent starts with one executor and the Jenkins multibranch master job is the only pipeline assigned the exclusive label.

## Limits and operational trade-offs

- One executor serializes builds. Add a second independent agent only if build concurrency becomes a requirement and worker capacity is measured.
- The single agent is a shared build, image-push, and deploy boundary. Its exclusive label, one executor, namespace-scoped RBAC, and restricted job assignment are required.
- Pod-local Maven cache is not durable across Deployment replacement. This avoids the observed Longhorn read path but accepts a cold cache after restart.
- Cluster Metrics API was unavailable during investigation, so resource requests and limits must be checked against worker allocatable capacity before rollout.
