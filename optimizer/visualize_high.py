import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os
import logging
from datetime import datetime

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def create_visualization():
    """Create visualization comparing original and optimized HIGH LOAD configurations"""
    try:
        # Check if we have baseline metrics for HIGH LOAD
        if not os.path.exists("data/high-load/teastore_baseline_high_metrics.csv"):
            logger.warning("No dedicated HIGH LOAD baseline metrics file found, looking for historical data")
            
            if not os.path.exists("data/high-load/teastore_historical_combined_high_metrics.csv"):
                logger.error("No historical HIGH LOAD metrics found either")
                return False
                
            # Use first entry in historical data as baseline
            historical_df = pd.read_csv("data/high-load/teastore_historical_combined_high_metrics.csv")
            if len(historical_df) < 1:
                logger.error("Historical HIGH LOAD data file is empty")
                return False
                
            baseline = historical_df.iloc[0]
            logger.info("Using first entry in historical HIGH LOAD data as baseline")
        else:
            # Load baseline metrics from dedicated file
            baseline_df = pd.read_csv("data/high-load/teastore_baseline_high_metrics.csv")
            if baseline_df.empty:
                logger.error("HIGH LOAD baseline metrics file is empty")
                return False
                
            baseline = baseline_df.iloc[0]
            logger.info("Using dedicated HIGH LOAD baseline metrics file")
            
        # Check for recently collected metrics after optimization
        if os.path.exists("data/high-load/teastore_combined_high_metrics.csv"):
            # Use the most recently collected metrics for optimization result
            optimized_df = pd.read_csv("data/high-load/teastore_combined_high_metrics.csv")
            if optimized_df.empty:
                logger.error("Optimized HIGH LOAD metrics file is empty")
                return False
                
            optimized = optimized_df.iloc[0]
            logger.info("Using most recent metrics collection for optimized HIGH LOAD configuration")
        else:
            # Fall back to using the last entry in historical data
            if not os.path.exists("data/high-load/teastore_historical_combined_high_metrics.csv"):
                logger.error("No historical HIGH LOAD metrics found for optimization comparison")
                return False
                
            historical_df = pd.read_csv("data/high-load/teastore_historical_combined_high_metrics.csv")
            if len(historical_df) < 2:
                logger.error("Not enough historical HIGH LOAD data points for comparison")
                return False
                
            optimized = historical_df.iloc[-1]
            logger.info("Using last entry in historical HIGH LOAD data for optimized configuration")
            
        # Print comparison details to console
        print("\n" + "="*80)
        print("HIGH LOAD CONFIGURATION COMPARISON (ORIGINAL VALUES)")
        print("="*80)
        print(f"{'Parameter':<20} {'Baseline':<15} {'Optimized':<15} {'Change':<15} {'% Change':<15}")
        print("-"*80)
        
        config_params = ['buffer_size', 'thread_pool_size', 'cache_size', 
                        'io_timeout', 'connection_pool_size']
        
        for param in config_params:
            baseline_val = baseline[param]
            optimized_val = optimized[param]
            
            if baseline_val > 0:
                change = optimized_val - baseline_val
                percent_change = (change / baseline_val) * 100
                print(f"{param:<20} {baseline_val:<15.2f} {optimized_val:<15.2f} {change:<+15.2f} {percent_change:<+15.2f}%")
            else:
                print(f"{param:<20} {baseline_val:<15.2f} {optimized_val:<15.2f} {'-':<15} {'-':<15}")
        
        print("-"*80)
        print("HIGH LOAD PERFORMANCE AND ENERGY METRICS")
        print("-"*80)
        
        energy_baseline = baseline['energy_consumption']
        energy_optimized = optimized['energy_consumption']
        energy_change = energy_optimized - energy_baseline
        
        if energy_baseline > 0:
            energy_percent = (energy_change / energy_baseline) * 100
        else:
            energy_percent = 0
            
        print(f"{'Energy Consumption':<20} {energy_baseline:<15.2f} {energy_optimized:<15.2f} " + 
              f"{energy_change:<+15.2f} {energy_percent:<+15.2f}%")
        
        rt_baseline = baseline['avg_response_time_ms']
        rt_optimized = optimized['avg_response_time_ms']
        rt_change = rt_optimized - rt_baseline
        
        if rt_baseline > 0:
            rt_percent = (rt_change / rt_baseline) * 100
        else:
            rt_percent = 0
            
        print(f"{'Response Time (ms)':<20} {rt_baseline:<15.2f} {rt_optimized:<15.2f} " + 
              f"{rt_change:<+15.2f} {rt_percent:<+15.2f}%")
        
        print("="*80)
        
        # Calculate improvement percentage for energy
        if energy_baseline > 0:
            improvement = ((energy_baseline - energy_optimized) / energy_baseline) * 100
        else:
            improvement = 0
        
        # Create figure with two subplots
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))
        
        # Plot 1: Energy consumption comparison
        labels = ['Baseline', 'Optimized']
        energy_values = [energy_baseline, energy_optimized]
            
        ax1.bar(labels, energy_values, color='steelblue')
        ax1.set_ylabel('Energy Consumption (joules/s)')
        ax1.set_title(f'HIGH LOAD Energy Consumption (joules/s)\nImprovement: {improvement:.2f}%')
        
        # Add values on top of bars
        for i, v in enumerate(energy_values):
            ax1.text(i, v + 0.01*max(energy_values), f'{v:.2f}', ha='center')
        
        # Plot a bar chart comparing configurations
        x = np.arange(len(config_params))
        width = 0.35
        
        # Get values from baseline and optimized configs
        baseline_values = [baseline[param] for param in config_params]
        optimized_values = [optimized[param] for param in config_params]
        
        # Normalize values for better visualization
        max_values = {}
        for param in config_params:
            max_values[param] = max(baseline[param], optimized[param], 1)  # Ensure non-zero
        
        baseline_normalized = [baseline[param] / max_values[param] for param in config_params]
        optimized_normalized = [optimized[param] / max_values[param] for param in config_params]
        
        # Create the bar chart
        ax2.bar(x - width/2, baseline_normalized, width, label='Baseline', color='blue', alpha=0.6)
        ax2.bar(x + width/2, optimized_normalized, width, label='Optimized', color='red', alpha=0.6)
        
        # Add labels and title
        ax2.set_xticks(x)
        ax2.set_xticklabels(config_params, rotation=45, ha='right')
        ax2.set_ylim(0, 1.2)
        ax2.set_title('HIGH LOAD Configuration Comparison\n(Normalized Values)')
        ax2.legend()
        
        plt.tight_layout()
        plt.savefig('results/energy_optimization_high_comparison.png', dpi=300)
        logger.info("HIGH LOAD visualization saved to results/energy_optimization_high_comparison.png")
        
        # Also save a text report
        with open('results/optimization_report_high.txt', 'w') as f:
            f.write("TeaStore Energy Optimization Report - HIGH LOAD\n")
            f.write("=================================\n\n")
            f.write(f"Energy Consumption Improvement: {improvement:.2f}%\n")
            f.write(f"Baseline Energy: {energy_baseline:.4f} joules/s\n")
            f.write(f"Optimized Energy: {energy_optimized:.4f} joules/s\n\n")
            
            f.write("Configuration Changes:\n")
            f.write("-----------------------\n")
            for param in config_params:
                f.write(f"{param}: {baseline[param]} → {optimized[param]} ")
                
                if baseline[param] > 0:
                    change = ((optimized[param] - baseline[param]) / baseline[param]) * 100
                    f.write(f"({change:+.2f}%)\n")
                else:
                    f.write("(N/A)\n")
                    
            f.write("\nPerformance Metrics:\n")
            f.write("-------------------\n")
            f.write(f"Baseline Response Time: {baseline['avg_response_time_ms']:.2f} ms\n")
            f.write(f"Optimized Response Time: {optimized['avg_response_time_ms']:.2f} ms\n")
            if baseline['avg_response_time_ms'] > 0:
                perf_change = ((optimized['avg_response_time_ms'] - baseline['avg_response_time_ms']) / 
                              baseline['avg_response_time_ms']) * 100
                f.write(f"Response Time Change: {perf_change:+.2f}%\n")
                
            # Add timestamp to report
            f.write(f"\nReport generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            
        logger.info("HIGH LOAD report saved to results/optimization_report_high.txt")
        return True
        
    except Exception as e:
        logger.error(f"Error creating HIGH LOAD visualization: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

if __name__ == "__main__":
    logger.info("Creating HIGH LOAD energy optimization visualization")
    success = create_visualization()
    
    if success:
        logger.info("HIGH LOAD visualization completed successfully")
    else:
        logger.error("Failed to create HIGH LOAD visualization")
