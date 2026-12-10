#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/../.." || exit 1

set -e  # Exit on error

echo "========================================================"
echo "TeaStore Energy and Performance Optimization Workflow"
echo "========================================================"

echo "[1/5] Checking if TeaStore is running..."
kubectl get pods -l app=teastore > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "Error: TeaStore pods not found. Please ensure TeaStore is deployed."
    exit 1
fi
echo "✓ TeaStore is running."

# Verify service information
echo "Verifying TeaStore services..."
kubectl get svc -l app=teastore
WEBUI_SERVICE="teastore-webui" 
WEBUI_CLUSTER_IP=$(kubectl get svc $WEBUI_SERVICE -o jsonpath='{.spec.clusterIP}')
if [ -z "$WEBUI_CLUSTER_IP" ]; then
    echo "Error: Could not get TeaStore WebUI service IP!"
    exit 1
fi
echo "✓ TeaStore services verified."

echo "[2/5] Collecting baseline metrics..."
echo "This step collects current metrics to establish a baseline for comparison."
echo "Checking if we need to collect baseline metrics..."

if [ ! -f "data/normal-load/teastore_baseline_metrics.csv" ]; then
    echo "No baseline metrics found. Running collection..."
    bash scripts/normal-load/collect_baseline_metric.sh
    if [ $? -ne 0 ]; then
        echo "Error: Failed to collect baseline metrics."
        exit 1
    fi
    echo "✓ Baseline metrics collected."
else
    echo "Baseline metrics already exist. Skipping collection."
    echo "If you want to refresh baseline metrics, delete data/normal-load/teastore_baseline_metrics.csv and run again."
fi

echo "[3/5] Running balanced optimizer to determine optimal configuration..."
echo "This step builds a Bayesian Network model to find optimal configurations."
echo "You can adjust the performance weight (0-1) to prioritize performance vs energy."

read -p "Enter performance weight (0.0-1.0, default 0.3): " perf_weight
if [ -z "$perf_weight" ]; then
    perf_weight=0.3
fi

echo "Running optimizer with performance_weight=$perf_weight"

python -X faulthandler optimizer/balanced_optimizer.py --performance-weight $perf_weight
exit_code=$?

if [ $exit_code -ne 0 ]; then
    echo "Error: Failed to run balanced optimizer (exit code: $exit_code)."
    echo "Checking Python environment..."
    which python
    python --version
    
    echo "Checking if optimizer/balanced_optimizer.py exists..."
    if [ -f "optimizer/balanced_optimizer.py" ]; then
        echo "File exists. Checking file size and permissions:"
        ls -la optimizer/balanced_optimizer.py
    else
        echo "File does not exist in current directory!"
        echo "Current directory: $(pwd)"
        echo "Directory contents:"
        ls -la
    fi
    
    echo "Attempting to run with minimal arguments..."
    python optimizer/balanced_optimizer.py
    
    echo "If the above failed, the Python environment may be corrupted."
    echo "Try recreating your virtual environment or contact support."
    exit 1
fi

echo "✓ Optimal configuration generated."

echo "[4/5] Applying optimal configuration and collecting new metrics..."
echo "This step applies the new configuration to TeaStore and measures the impact."
bash scripts/normal-load/fix_and_run_all.sh
if [ $? -ne 0 ]; then
    echo "Error: Failed to apply configuration and collect new metrics."
    exit 1
fi
echo "✓ Configuration applied and new metrics collected."

echo "[5/5] Optimization process complete!"
echo "========================================================"
echo "RESULTS SUMMARY"
echo "========================================================"

if [ -f "results/optimization_report.txt" ]; then
    cat results/optimization_report.txt
else
    echo "No detailed report found. Check logs for more information."
fi

echo ""
echo "Energy consumption visualization saved to results/energy_optimization_comparison.png"
echo ""
echo "NEXT STEPS:"
echo "1. Review the optimization results."
echo "2. The load generator is still running to provide consistent traffic."
echo "   To stop it, run: kubectl delete pod curl-load-generator"
echo "3. If you're satisfied with the results, keep the new configuration."
echo "   If not, you can try again with a different performance weight."
echo ""
echo "For more information, see the TeaStore Energy Optimization documentation."
echo "========================================================"