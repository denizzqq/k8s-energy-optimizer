cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: teastore-jaeger-config
  namespace: default
data:
  JAEGER_SAMPLER_TYPE: "const"
  JAEGER_SAMPLER_PARAM: "1"
  JAEGER_ENDPOINT: "http://jaeger-query.observability.svc:14268/api/traces"
  JAEGER_REPORTER_LOG_SPANS: "true"
  JAEGER_SERVICE_NAME: "teastore"
  OTEL_TRACES_EXPORTER: "jaeger"
  OTEL_EXPORTER_JAEGER_ENDPOINT: "http://jaeger-query.observability.svc:14268/api/traces"
  OTEL_EXPORTER_JAEGER_TIMEOUT: "10000"
  OTEL_SERVICE_NAME: "teastore"
  OTEL_LOG_LEVEL: "debug"
EOF

for service in webui auth image persistence recommender; do
  kubectl patch deployment teastore-$service -p '{
    "spec": {
      "template": {
        "spec": {
          "containers": [
            {
              "name": "teastore-'$service'",
              "envFrom": [
                {
                  "configMapRef": {
                    "name": "teastore-jaeger-config"
                  }
                }
              ]
            }
          ]
        }
      }
    }
  }'
  
  kubectl rollout restart deployment teastore-$service
done

kubectl rollout status deployment/teastore-webui