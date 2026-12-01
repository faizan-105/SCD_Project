#!/usr/bin/env sh
set -eu
registry=${1:?Usage: push_images.sh REGISTRY TAG}
tag=${2:?Usage: push_images.sh REGISTRY TAG}
docker push "$registry/idea-verdict:$tag"
docker push "$registry/idea-tool-layer:$tag"
docker push "$registry/idea-knowledge:$tag"
docker push "$registry/idea-analyst:$tag"
docker push "$registry/idea-ideation:$tag"
docker push "$registry/idea-agentops:$tag"
docker push "$registry/idea-scorer:$tag"
docker push "$registry/idea-critic:$tag"
docker push "$registry/idea-orchestrator:$tag"
docker push "$registry/idea-gateway:$tag"
docker push "$registry/idea-ingestion:$tag"
docker push "$registry/idea-verdict-eval:$tag"
