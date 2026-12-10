import pandas as pd
import numpy as np
import logging
from src.models.bayesian_network import EnergyOptimizingBN

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def update_model():
    try:
        # Load original baseline metrics
        baseline_df = pd.read_csv("teastore_baseline_metrics.csv")
        logger.info("Loaded baseline metrics")
        
        # Load optimized metrics
        optimized_df = pd.read_csv("teastore_after_metrics.csv")
        logger.info("Loaded optimized metrics")
        
        # Combine real data points
        real_data = pd.concat([baseline_df, optimized_df], ignore_index=True)
        logger.info(f"Combined {len(real_data)} real data points")
        
        # Load synthetic data
        synthetic_df = pd.read_csv("teastore_synthetic_data.csv")
        logger.info(f"Loaded {len(synthetic_df)} synthetic data points")
        
        # Combine all data (real + synthetic)
        all_data = pd.concat([real_data, synthetic_df], ignore_index=True)
        logger.info(f"Total training data: {len(all_data)} points")
        
        # Initialize the model
        logger.info("Initializing Bayesian Network model")
        bn_model = EnergyOptimizingBN()
        
        # Train the model with combined data
        logger.info("Training model with updated data")
        bn_model.train(all_data)
        
        # Generate updated recommendation
        logger.info("Generating updated configuration recommendation")
        updated_config = bn_model.predict_optimal_config('energy_consumption_0')
        
        # Format and display recommendation
        logger.info("Updated recommended configuration:")
        for param, value in updated_config.items():
            if param in ['buffer_size', 'cache_size']:
                if value >= 1024*1024:
                    logger.info(f"  {param}: {value/(1024*1024):.2f} MB")
                elif value >= 1024:
                    logger.info(f"  {param}: {value/1024:.2f} KB")
                else:
                    logger.info(f"  {param}: {value:.0f} bytes")
            elif param == 'io_timeout':
                logger.info(f"  {param}: {value:.0f} ms")
            else:
                logger.info(f"  {param}: {value:.0f}")
        
        # Save updated recommendation
        update_df = pd.DataFrame([updated_config])
        update_df.to_csv("teastore_updated_recommendation.csv", index=False)
        logger.info("Saved updated recommendation to teastore_updated_recommendation.csv")
        
        return updated_config
    except Exception as e:
        logger.error(f"Error updating model: {e}", exc_info=True)
        return None

if __name__ == "__main__":
    update_model()