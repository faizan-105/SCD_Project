#!/usr/bin/env sh
set -eu
registry=${1:?Usage: build_images.sh REGISTRY TAG}
tag=${2:?Usage: build_images.sh REGISTRY TAG}
docker build -t "$registry/idea-verdict:$tag" -f services/verdict/Dockerfile .
docker build -t "$registry/idea-tool-layer:$tag" services/tool_layer
docker build -t "$registry/idea-knowledge:$tag" services/knowledge
docker build -t "$registry/idea-analyst:$tag" services/analyst
docker build -t "$registry/idea-ideation:$tag" services/ideation
docker build -t "$registry/idea-agentops:$tag" services/agentops
docker build -t "$registry/idea-scorer:$tag" services/scorer
docker build -t "$registry/idea-critic:$tag" services/critic
docker build -t "$registry/idea-orchestrator:$tag" services/orchestrator
docker build -t "$registry/idea-gateway:$tag" services/gateway
docker build -t "$registry/idea-ingestion:$tag" jobs/ingestion
docker build -t "$registry/idea-verdict-eval:$tag" -f jobs/verdict-evaluation/Dockerfile .
