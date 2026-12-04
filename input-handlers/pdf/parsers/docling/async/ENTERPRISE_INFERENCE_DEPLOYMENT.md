# Enterprise Inference Deployment Notes

This note records how the async Docling PDF pipeline was made compatible with
the Enterprise Inference stack on the single-node Kubernetes deployment.

## Target Architecture

External users call the PDF pipeline API. The PDF pipeline then calls the
LightOnOCR model served by vLLM inside Enterprise Inference.

```text
external user
  -> PDF pipeline API
  -> Docling VLM pipeline
  -> internal Kubernetes Service for LightOnOCR vLLM
  -> lightonai/LightOnOCR-3-4B model pod
```

The PDF pipeline remains the public workflow API. The LightOnOCR vLLM endpoint is
used as an internal model backend.

## Why Docker Was Not Used

This Enterprise Inference node was provisioned as a Kubernetes node using
containerd as the container runtime. Docker was not installed.

Relevant runtime tools available on the node:

```bash
nerdctl
buildctl
buildkitd
ctr
crictl
containerd
```

Kubernetes uses the system containerd image store, specifically the `k8s.io`
namespace. That means a local image must be built or imported into that
namespace for Kubernetes to use it with:

```yaml
image: pdf-pipeline:latest
imagePullPolicy: IfNotPresent
```

For this single-node cluster, building directly into containerd is enough. For a
multi-node or production cluster, push the image to a registry and update the
Deployment image to that registry path.

## Why BuildKit Was Needed

`nerdctl build` uses BuildKit as its build backend. `containerd` stores and runs
images, but it does not build Dockerfiles by itself.

The first build attempt failed because `buildkitd` was installed but not
running. Starting `buildkitd` created the Unix socket that `nerdctl build` uses:

```bash
sudo buildkitd --addr unix:///run/buildkit/buildkitd.sock
```

This can run in a separate terminal while the image build runs. After the image
is built and loaded into containerd, the temporary `buildkitd` process can be
stopped.

## Image Build Flow

From this directory:

```bash
cd /home/ubuntu/ecasteli/AIComps/input-handlers/pdf/parsers/docling/async
```

Start BuildKit in one terminal:

```bash
sudo buildkitd --addr unix:///run/buildkit/buildkitd.sock
```

Build the image into the Kubernetes containerd namespace:

```bash
sudo nerdctl --namespace k8s.io build -t pdf-pipeline:latest .
```

Confirm the image is visible to Kubernetes/containerd:

```bash
sudo nerdctl --namespace k8s.io images | grep pdf-pipeline
```

Expected image name:

```text
docker.io/library/pdf-pipeline:latest
```

## VLM Endpoint Wiring

The async pipeline reads the VLM endpoint from `VLM_URL` in
`manifests/configmap.yaml`.

For Enterprise Inference, the PDF pipeline should call the internal Kubernetes
Service for the LightOnOCR vLLM deployment:

```yaml
VLM_URL: "http://vllm-lighton-ocr-cpu-service.default.svc.cluster.local/v1/chat/completions"
```

The relevant application code is in `server/worker.py`:

```python
VLM_URL = os.environ.get("VLM_URL", "http://localhost:8007/v1/chat/completions")

ApiVlmOptions(
    url=VLM_URL,
    params=dict(model="lightonai/LightOnOCR-3-4B", max_tokens=8192),
    response_format="lightonocr_markdown",
    concurrency=64,
)
```

This works because the LightOnOCR vLLM service exposes an OpenAI-compatible
`/v1/chat/completions` API.

The pipeline calls the model through the internal ClusterIP service, not through
APISIX or Keycloak. This avoids needing a bearer token for service-to-service
traffic inside the cluster. External authentication can be added later in front
of the PDF pipeline API if needed.

## Kubernetes Deployment Flow

Apply the manifests:

```bash
kubectl apply -k manifests/
```

This creates:

```text
namespace/pdf-pipeline
configmap/pdf-pipeline-config
persistentvolumeclaim/pdf-pipeline-db
persistentvolumeclaim/pdf-pipeline-outputs
deployment.apps/pdf-pipeline
service/pdf-pipeline
service/pdf-pipeline-nodeport
```

Check rollout status:

```bash
kubectl rollout status deploy/pdf-pipeline -n pdf-pipeline --timeout=300s
```

Check resources:

```bash
kubectl get pods,pvc,svc -n pdf-pipeline -o wide
```

Check logs:

```bash
kubectl logs -f -n pdf-pipeline deploy/pdf-pipeline
```

## Connectivity Checks

Verify the LightOnOCR service exists:

```bash
kubectl get svc -n default vllm-lighton-ocr-cpu-service
```

Verify the PDF pipeline namespace can reach the VLM service:

```bash
kubectl run curl-lighton-check -n pdf-pipeline --rm -i \
  --image=curlimages/curl --restart=Never -- \
  curl -s -o /dev/null -w '%{http_code}\n' \
  http://vllm-lighton-ocr-cpu-service.default.svc.cluster.local/v1/models
```

Expected result:

```text
200
```

## External Access

The current manifests expose the PDF pipeline with a NodePort service:

```text
http://<node-ip>:30010
```

On this single-node cluster, the node internal IP was:

```text
172.18.128.17
```

Docs endpoint:

```bash
curl http://172.18.128.17:30010/docs
```

Submit a PDF:

```bash
curl -F user=test \
     -F file=@/path/to/document.pdf \
     http://172.18.128.17:30010/api/convert
```

Poll a task:

```bash
curl http://172.18.128.17:30010/api/poll/<task_id>
```

Download results:

```bash
curl -OJ http://172.18.128.17:30010/api/results/<task_id>/markdown
curl -OJ http://172.18.128.17:30010/api/results/<task_id>/tree
curl -s  http://172.18.128.17:30010/api/results/<task_id>/images | jq
```

## Current Flow Summary

```text
User request
  -> http://172.18.128.17:30010/api/convert
  -> pdf-pipeline pod in namespace pdf-pipeline
  -> Docling VlmPipeline
  -> VLM_URL
  -> http://vllm-lighton-ocr-cpu-service.default.svc.cluster.local/v1/chat/completions
  -> LightOnOCR vLLM pod in namespace default
  -> markdown/tree/images written to pipeline PVCs
```

## Future Production Option

For a more Enterprise Inference-native external endpoint, add Ingress/APISIX in
front of the PDF pipeline and route a path such as:

```text
https://api.example.com/parse-pdf-v1/api/convert
```

to:

```text
pdf-pipeline.pdf-pipeline.svc.cluster.local:8010
```

The internal VLM call can still stay on the private ClusterIP service. In that
shape, APISIX/Keycloak protect the PDF pipeline API, while the PDF pipeline
privately calls LightOnOCR inside the cluster.
