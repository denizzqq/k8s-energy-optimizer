import pandas as pd
import numpy as np
import logging
from src.models.bayesian_network import EnergyOptimizingBN

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def train_model():
    try:
        # Load synthetic data
        try:
            data = pd.read_csv("teastore_synthetic_data.csv")
            logger.info(f"Loaded {len(data)} data points from teastore_synthetic_data.csv")
        except FileNotFoundError:
            logger.error("Synthetic data file not found. Please run generate_synthetic_data.py first.")
            return
        
        # Drop non-numeric columns if any
        if 'config_id' in data.columns:
            data = data.drop('config_id', axis=1)
        
        # Initialize the model
        logger.info("Initializing Bayesian Network model")
        bn_model = EnergyOptimizingBN()
        
        # Train the model
        logger.info("Training model with combined real and synthetic data")
        bn_model.train(data)
        
        # Get recommended configuration
        logger.info("Generating optimal configuration recommendation")
        optimal_config = bn_model.predict_optimal_config('energy_consumption_0')
        
        # The values returned are already in the correct units, not normalized 0-1
        # Let's print them directly
        logger.info("Recommended optimal configuration:")
        for param, value in optimal_config.items():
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
        
        # Save recommended configuration
        config_df = pd.DataFrame([optimal_config])
        config_df.to_csv("teastore_recommended_config.csv", index=False)
        logger.info("Saved recommended configuration to teastore_recommended_config.csv")
        
        return optimal_config
    except Exception as e:
        logger.error(f"Error training model: {e}", exc_info=True)
        return None

if __name__ == "__main__":
    train_model()