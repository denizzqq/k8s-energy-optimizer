#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/.." || exit 1
echo "Starting load generation to create Jaeger traces..."

SERVICE_IP=$(kubectl get service teastore-webui -o jsonpath='{.spec.clusterIP}')
if [ -z "$SERVICE_IP" ]; then
    echo "Error: Could not get TeaStore WebUI service IP!"
    exit 1
fi

echo "TeaStore WebUI service IP: $SERVICE_IP"

PATHS=(
  "/"
  "/tools.descartes.teastore.webui/status"
  "/tools.descartes.teastore.webui/login"
  "/tools.descartes.teastore.webui/cart"
  "/tools.descartes.teastore.webui/profile"
  "/tools.descartes.teastore.webui/category?category=1&page=1"
  "/tools.descartes.teastore.webui/product?id=7"
)

echo "Creating load generator pod..."
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: curl-load-generator
  labels:
    app: curl-load-generator
spec:
  containers:
  - name: curl
    image: curlimages/curl:latest
    command:
    - /bin/sh
    - -c
    - |
      while true; do
        # Randomly select a path
        PATHS=("/" "/tools.descartes.teastore.webui/status" "/tools.descartes.teastore.webui/login" "/tools.descartes.teastore.webui/cart" "/tools.descartes.teastore.webui/profile" "/tools.descartes.teastore.webui/category?category=1&page=1" "/tools.descartes.teastore.webui/product?id=7")
        PATH_INDEX=\$((RANDOM % \${#PATHS[@]}))
        SELECTED_PATH=\${PATHS[\$PATH_INDEX]}
        
        echo "Sending request to TeaStore WebUI: \$SELECTED_PATH"
        curl -s "http://${SERVICE_IP}\$SELECTED_PATH" > /dev/null
        sleep \$((RANDOM % 3 + 1))
      done
EOF

echo "Load generator started. It will run continuously sending requests to different endpoints."
echo "Wait for a few minutes to generate Jaeger traces..."

echo "To check Jaeger traces, visit: http://localhost:16686"
echo "To stop the load generator, run: kubectl delete pod curl-load-generator"

echo "Waiting 60 seconds for traces to be generated..."
sleep 60

echo "Testing Jaeger API connection..."
python -c "
import requests
try:
    response = requests.get('http://localhost:16686/api/services')
    print(f'Status code: {response.status_code}')
    if response.status_code == 200:
        services = response.json()
        print(f'Available services: {services}')
    else:
        print(f'Error: {response.text}')
except Exception as e:
    print(f'Connection error: {e}')
"

echo "Load generation will continue. You can now run the optimization workflow again."