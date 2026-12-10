# Create a file named visualize_final.py
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def visualize_all_configs():
    try:
        # Load all metrics
        baseline_df = pd.read_csv("teastore_baseline_metrics.csv")
        first_opt_df = pd.read_csv("teastore_first_optimization.csv")
        second_opt_df = pd.read_csv("teastore_after_metrics.csv")
        
        # Extract energy consumption
        baseline_energy = baseline_df.iloc[0]['energy_consumption']
        first_opt_energy = first_opt_df.iloc[0]['energy_consumption']
        second_opt_energy = second_opt_df.iloc[0]['energy_consumption']
        
        # Create comparison bar chart
        plt.figure(figsize=(12, 7))
        
        # Bar chart
        labels = ['Default Config', 'First Optimization', 'Second Optimization']
        values = [baseline_energy, first_opt_energy, second_opt_energy]
        
        # Calculate improvements
        first_improvement = ((baseline_energy - first_opt_energy) / baseline_energy) * 100
        second_improvement = ((baseline_energy - second_opt_energy) / baseline_energy) * 100
        incremental = ((first_opt_energy - second_opt_energy) / first_opt_energy) * 100
        
        bars = plt.bar(labels, values, color=['#3498db', '#2ecc71', '#f39c12'])
        
        # Add values on top of bars
        for bar in bars:
            height = bar.get_height()
            plt.text(bar.get_x() + bar.get_width()/2., height + 1,
                    f'{height:.2f} joules/s',
                    ha='center', va='bottom', fontweight='bold')
        
        # Add improvement percentages
        plt.text(1, values[1]/2, f"-{first_improvement:.1f}%", ha='center', va='center', 
                color='white', fontweight='bold')
        plt.text(2, values[2]/2, f"-{second_improvement:.1f}%", ha='center', va='center', 
                color='white', fontweight='bold')
        
        plt.title('Energy Consumption Optimization Progress', fontsize=16)
        plt.ylabel('Energy Consumption (joules/s)', fontsize=12)
        plt.ylim(0, max(values) * 1.2)  # Add some space at the top
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        
        # Add configuration info as a table
        configs = []
        
        # Format the configuration data
        for df, label in zip([baseline_df, first_opt_df, second_opt_df], labels):
            config = {}
            for key, value in df.iloc[0].items():
                if key in ['buffer_size', 'thread_pool_size', 'cache_size', 'io_timeout', 'connection_pool_size']:
                    if key in ['buffer_size', 'cache_size']:
                        if value >= 1024*1024:
                            config[key] = f"{value/(1024*1024):.2f} MB"
                        elif value >= 1024:
                            config[key] = f"{value/1024:.2f} KB"
                        else:
                            config[key] = f"{value:.0f} B"
                    elif key == 'io_timeout':
                        config[key] = f"{value:.0f} ms"
                    else:
                        config[key] = f"{value:.0f}"
            configs.append(config)
        
        # Add a table with configurations
        param_names = {
            'buffer_size': 'Buffer Size',
            'thread_pool_size': 'Thread Pool',
            'cache_size': 'Cache Size',
            'io_timeout': 'I/O Timeout',
            'connection_pool_size': 'Conn Pool'
        }
        
        table_data = []
        for param in ['buffer_size', 'thread_pool_size', 'cache_size', 'io_timeout', 'connection_pool_size']:
            row = [param_names[param]]
            for config in configs:
                row.append(config[param])
            table_data.append(row)
        
        # Create a table at the bottom
        plt.figtext(0.5, 0.01, 'Configuration Parameters', ha='center', fontsize=12, fontweight='bold')
        
        # Show energy improvement summary
        plt.figtext(0.15, 0.92, f"First optimization: {first_improvement:.1f}% reduction", fontsize=10)
        plt.figtext(0.15, 0.89, f"Second optimization: {second_improvement:.1f}% total reduction", fontsize=10)
        plt.figtext(0.15, 0.86, f"Incremental improvement: {incremental:.1f}%", fontsize=10)
        
        # Save and show
        plt.tight_layout(rect=[0, 0.05, 1, 0.95])
        plt.savefig('energy_optimization_progress.png', dpi=300, bbox_inches='tight')
        logger.info("Visualization saved to energy_optimization_progress.png")
        
        # Print detailed configuration comparison
        logger.info("\nDetailed Configuration Comparison:")
        logger.info("Parameter       | Default Config | First Optimization | Second Optimization")
        logger.info("-" * 75)
        
        for param in ['buffer_size', 'thread_pool_size', 'cache_size', 'io_timeout', 'connection_pool_size']:
            logger.info(f"{param_names[param]:<15} | {configs[0][param]:<14} | {configs[1][param]:<18} | {configs[2][param]}")
        
        logger.info("\nEnergy Consumption Results:")
        logger.info(f"Default:            {baseline_energy:.2f} joules/s")
        logger.info(f"First Optimization: {first_opt_energy:.2f} joules/s (-{first_improvement:.1f}%)")
        logger.info(f"Second Optimization: {second_opt_energy:.2f} joules/s (-{second_improvement:.1f}% total, -{incremental:.1f}% incremental)")
        
    except Exception as e:
        logger.error(f"Error visualizing final comparison: {e}", exc_info=True)

if __name__ == "__main__":
    visualize_all_configs()