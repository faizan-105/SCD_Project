pipeline {
  agent any
  triggers { cron('H 2 * * *') }
  options { timestamps(); disableConcurrentBuilds() }
  environment {
    REGISTRY = "${env.REGISTRY ?: 'local'}"
    TAG = "${env.GIT_COMMIT ?: 'dev'}"
    NAMESPACE = "idea-validator"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Checks') {
      steps {
        sh 'python -m pip install -r services/verdict/requirements.txt -r services/tool_layer/requirements.txt -r services/knowledge/requirements.txt -r services/analyst/requirements.txt -r services/ideation/requirements.txt -r services/agentops/requirements.txt -r services/scorer/requirements.txt -r services/critic/requirements.txt -r services/orchestrator/requirements.txt -r services/gateway/requirements.txt -r jobs/ingestion/requirements.txt pytest==8.3.5'
        sh 'cd services/verdict && python -m pytest tests -q'
        sh 'cd services/tool_layer && python -m pytest tests -q'
        sh 'cd services/knowledge && python -m pytest tests -q'
        sh 'python -m compileall -q services/analyst services/ideation'
        sh 'cd services/agentops && python -m pytest tests -q'
        sh 'python -m pytest jobs/finetuning/tests -q'
        sh 'cd services/scorer && python -m pytest tests -q'
        sh 'cd services/critic && python -m pytest tests -q'
        sh 'cd services/ideation && python -m pytest tests -q'
        sh 'cd services/gateway && python -m pytest tests -q'
        sh 'cd jobs/ingestion && python -m pytest tests -q'
        sh 'python -m compileall -q services jobs'
      }
    }
    stage('Build and tag') {
      steps { sh 'sh ./scripts/build_images.sh "$REGISTRY" "$TAG"' }
    }
    stage('Push') {
      when { branch 'main' }
      steps {
        sh '[ "$REGISTRY" != local ] || { echo "Set Jenkins REGISTRY and registry credentials"; exit 1; }'
        sh 'sh ./scripts/push_images.sh "$REGISTRY" "$TAG"'
      }
    }
    stage('Deploy to test') {
      when { branch 'main' }
      steps {
        sh 'kubectl set image deployment/verdict verdict="$REGISTRY/idea-verdict:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/tool-layer tool-layer="$REGISTRY/idea-tool-layer:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/knowledge knowledge="$REGISTRY/idea-knowledge:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/analyst analyst="$REGISTRY/idea-analyst:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/ideation ideation="$REGISTRY/idea-ideation:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/agentops agentops="$REGISTRY/idea-agentops:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/scorer scorer="$REGISTRY/idea-scorer:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/critic critic="$REGISTRY/idea-critic:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/orchestrator orchestrator="$REGISTRY/idea-orchestrator:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image deployment/gateway gateway="$REGISTRY/idea-gateway:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image cronjob/public-scout scout="$REGISTRY/idea-ingestion:$TAG" -n "$NAMESPACE"'
        sh 'kubectl set image cronjob/m11-verdict-evaluation evaluate="$REGISTRY/idea-verdict-eval:$TAG" -n "$NAMESPACE"'
        sh 'kubectl rollout status deployment/verdict -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/tool-layer -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/knowledge -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/analyst -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/ideation -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/agentops -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/scorer -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/critic -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/orchestrator -n "$NAMESPACE" --timeout=180s'
        sh 'kubectl rollout status deployment/gateway -n "$NAMESPACE" --timeout=180s'
      }
      post {
        unsuccessful {
          sh '''
            set +e
            for deployment in gateway orchestrator critic scorer agentops knowledge analyst ideation tool-layer verdict; do
              kubectl rollout undo "deployment/$deployment" -n "$NAMESPACE"
            done
          '''
        }
      }
    }
    stage('Smoke') {
      when { branch 'main' }
      steps {
        sh '''
          set -eu
          kubectl port-forward service/verdict 18000:8000 -n "$NAMESPACE" >/tmp/idea-verdict-port-forward.log 2>&1 &
          PF_PID=$!
          trap 'kill "$PF_PID" 2>/dev/null || true' EXIT
          sleep 2
          VERDICT_URL=http://127.0.0.1:18000 sh ./scripts/smoke_test.sh
        '''
      }
    }
    stage('Nightly verdict evaluation') {
      when { allOf { triggeredBy 'TimerTrigger'; branch 'main' } }
      steps {
        script {
          if (sh(returnStatus: true, script: 'kubectl get configmap m11-evaluation-cases -n "$NAMESPACE" >/dev/null 2>&1') != 0) {
            echo 'Skipping nightly M11 evaluation: ConfigMap m11-evaluation-cases is not configured.'
          } else {
            sh '''
              set -eu
              kubectl create job --from=cronjob/m11-verdict-evaluation "m11-eval-${BUILD_NUMBER}" -n "$NAMESPACE"
              kubectl wait --for=condition=complete "job/m11-eval-${BUILD_NUMBER}" -n "$NAMESPACE" --timeout=20m
              kubectl logs "job/m11-eval-${BUILD_NUMBER}" -n "$NAMESPACE"
            '''
          }
        }
      }
    }
  }
  post { failure { echo 'Pipeline failed; inspect the failing stage. Rollback runs only if the deployment stage fails.' } }
}
