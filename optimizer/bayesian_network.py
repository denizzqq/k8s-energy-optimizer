# optimizer/bayesian_network.py
import pandas as pd
import numpy as np
import logging
from pgmpy.models import BayesianNetwork
from pgmpy.factors.discrete import TabularCPD
from pgmpy.estimators import MaximumLikelihoodEstimator, BayesianEstimator
from pgmpy.inference import VariableElimination

class EnergyOptimizingBN:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.logger.info("Initializing EnergyOptimizingBN")
        
        # Define the structure of the Bayesian network based on configuration parameters
        self.model = BayesianNetwork([
            ('buffer_size', 'memory_usage'),
            ('buffer_size', 'cpu_usage'),
            ('thread_pool_size', 'cpu_usage'),
            ('thread_pool_size', 'io_operations'),
            ('cache_size', 'memory_usage'),
            ('cache_size', 'io_operations'),
            ('io_timeout', 'io_operations'),
            ('connection_pool_size', 'cpu_usage'),
            ('connection_pool_size', 'memory_usage'),
            ('memory_usage', 'energy_consumption'),
            ('cpu_usage', 'energy_consumption'),
            ('io_operations', 'energy_consumption'),
            # Add direct connection between metrics and response time
            ('cpu_usage', 'normalized_response_time'),
            ('memory_usage', 'normalized_response_time'),
            ('io_operations', 'normalized_response_time'),
            # Add relationship between performance and energy
            ('normalized_response_time', 'energy_consumption')
        ])
        
        self.parameters = ['buffer_size', 'thread_pool_size', 'cache_size', 
                         'io_timeout', 'connection_pool_size']
        self.metrics = ['memory_usage', 'cpu_usage', 'io_operations']
        self.target = 'energy_consumption'
        
        # Keep reference to the discretized data and value mappings
        self.discretized_data = None
        self.value_mappings = {}
        self.trained = False

    def discretize_data(self, data, num_bins=3):
        """
        Improved discretization that ensures proper handling of limited data.
        
        Args:
            data: DataFrame containing continuous data
            num_bins: Target number of bins for discretization
            
        Returns:
            DataFrame with discretized values
        """
        self.logger.info(f"Discretizing data with {num_bins} bins")
        discretized = pd.DataFrame(index=data.index)
        self.value_mappings = {}
        
        # Make sure all required columns exist
        required_cols = self.parameters + self.metrics + [self.target, 'normalized_response_time']
        missing_cols = [col for col in required_cols if col not in data.columns]
        
        if missing_cols:
            self.logger.warning(f"Missing columns in data: {missing_cols}")
            # Add missing columns with default values
            for col in missing_cols:
                if col == 'io_operations':
                    data[col] = np.random.rand(len(data))
                    self.logger.info(f"Added synthetic {col} data")
        
        # Log columns before discretization
        self.logger.info(f"Columns before discretization: {data.columns.tolist()}")
        
        for column in data.columns:
            try:
                # Skip non-numeric columns if any
                if not np.issubdtype(data[column].dtype, np.number):
                    self.logger.warning(f"Skipping non-numeric column: {column}")
                    continue
                
                unique_values = data[column].nunique()
                labels = [f'{column}_{i}' for i in range(num_bins)]
                
                # Handle based on number of unique values
                if unique_values == 1:
                    # Only one unique value - use a single bin
                    self.logger.warning(f"Column {column} has only one unique value. Using single bin.")
                    discretized[column] = labels[0]
                    self.value_mappings[column] = {labels[0]: data[column].iloc[0]}
                
                elif unique_values < num_bins:
                    # Not enough unique values for desired bins
                    self.logger.warning(f"Column {column} produced fewer than {num_bins} bins with qcut. Using cut instead.")
                    
                    # Use actual unique values as bins
                    unique_vals = sorted(data[column].unique())
                    custom_labels = [f'{column}_{i}' for i in range(len(unique_vals))]
                    
                    # Map values to bins
                    discretized[column] = pd.Categorical(data[column], categories=unique_vals).codes
                    discretized[column] = discretized[column].apply(lambda x: custom_labels[x])
                    
                    # Store mapping
                    for i, val in enumerate(unique_vals):
                        self.value_mappings.setdefault(column, {})[custom_labels[i]] = val
                
                else:
                    # Enough unique values, use quantile-based discretization
                    try:
                        bins = pd.qcut(data[column], q=num_bins, duplicates='drop', labels=False)
                        
                        # If qcut produces fewer bins than expected, use cut
                        if bins.nunique() < num_bins:
                            self.logger.warning(f"Column {column} produced fewer than {num_bins} bins with qcut. Using cut instead.")
                            bins = pd.cut(data[column], bins=num_bins, duplicates='drop', labels=False)
                        
                        # Map numeric labels to string labels
                        discretized[column] = bins.apply(lambda x: labels[int(x)] if pd.notnull(x) else labels[0])
                        
                        # Store mapping of categorical values to representative numeric values
                        for i in range(bins.nunique()):
                            mask = bins == i
                            if mask.any():
                                self.value_mappings.setdefault(column, {})[labels[i]] = data.loc[mask, column].median()
                    except Exception as e:
                        self.logger.error(f"Error in qcut for column {column}: {str(e)}")
                        # Fall back to equal-width bins
                        bins = pd.cut(data[column], bins=num_bins, duplicates='drop', labels=False)
                        discretized[column] = bins.apply(lambda x: labels[int(x)] if pd.notnull(x) else labels[0])
                        
                        # Store mapping
                        for i in range(bins.nunique()):
                            mask = bins == i
                            if mask.any():
                                self.value_mappings.setdefault(column, {})[labels[i]] = data.loc[mask, column].median()
            
            except Exception as e:
                self.logger.error(f"Error discretizing column {column}: {str(e)}")
                # Use a fallback discretization strategy
                discretized[column] = f"{column}_0"
        
        # Drop any rows with NaN values
        discretized = discretized.fillna(discretized.iloc[0])
        
        # Log the shape of discretized data
        self.logger.info(f"Discretized data shape: {discretized.shape}")
        self.logger.info(f"Discretized columns: {discretized.columns.tolist()}")
        
        return discretized

    def train(self, data):
        """
        Train the Bayesian network using the provided data.
        
        Args:
            data: DataFrame containing metrics and configuration parameters
        """
        self.logger.info("Training Bayesian Network model")
        
        try:
            # Discretize the continuous data
            self.discretized_data = self.discretize_data(data)
            
            # Add io_operations if it doesn't exist (in case it was missing)
            if 'io_operations' not in self.discretized_data.columns:
                self.logger.warning("Adding synthetic io_operations to discretized data")
                io_labels = [f'io_operations_{i}' for i in range(3)]
                self.discretized_data['io_operations'] = np.random.choice(io_labels, size=len(self.discretized_data))
            
            # Estimate CPDs using Maximum Likelihood Estimation
            self.logger.info("Estimating conditional probability distributions")
            #mle = MaximumLikelihoodEstimator(model=self.model, data=self.discretized_data)
            estimator = BayesianEstimator(model=self.model, data=self.discretized_data)
            
            # Fit CPDs for each node
            for node in self.model.nodes():
                try:
                    self.logger.info(f"Estimating CPD for {node}")
                    #cpd = mle.estimate_cpd(node)
                    cpd = estimator.estimate_cpd(node)
                    self.model.add_cpds(cpd)
                except Exception as e:
                    self.logger.error(f"Error estimating CPD for {node}: {str(e)}")
                    # Create a simple dummy CPD for this node
                    self._create_dummy_cpd(node)
            
            # Check if the model is valid
            if self.model.check_model():
                self.logger.info("Bayesian Network model successfully trained and validated")
                self.trained = True
            else:
                self.logger.error("Bayesian Network model validation failed")
                self.trained = False
                
        except Exception as e:
            self.logger.error(f"Error in train method: {str(e)}")
            import traceback
            traceback.print_exc()
            self.trained = False

    def _create_dummy_cpd(self, node):
        """
        Create a dummy CPD for a node when estimation fails
        
        Args:
            node: The node to create a dummy CPD for
        """
        self.logger.info(f"Creating dummy CPD for {node}")
        
        # Get parent nodes
        parents = self.model.get_parents(node)
        
        # For leaf nodes (no children)
        unique_values = self.discretized_data[node].unique()
        n_values = len(unique_values)
        
        if not parents:
            # No parents, create a simple distribution
            cpd = TabularCPD(
                variable=node,
                variable_card=n_values,
                values=[[1/n_values] for _ in range(n_values)]
            )
        else:
            # With parents, create a conditional distribution
            parent_cards = []
            for parent in parents:
                parent_values = self.discretized_data[parent].unique()
                parent_cards.append(len(parent_values))
            
            # Create an array of equal probabilities
            total_parent_configs = np.prod(parent_cards)
            values = np.ones((n_values, int(total_parent_configs))) / n_values
            
            cpd = TabularCPD(
                variable=node,
                variable_card=n_values,
                values=values,
                evidence=parents,
                evidence_card=parent_cards
            )
        
        self.model.add_cpds(cpd)

    def predict_optimal_config(self, target_energy_level, target_performance_level=None):
        """
        Predict optimal configuration parameters for target energy consumption.
        
        Args:
            target_energy_level: Target energy consumption level
            target_performance_level: Optional target performance level
            
        Returns:
            Dictionary containing optimal configuration values
        """
        if not self.trained:
            self.logger.warning("Model not trained yet, returning default configuration")
            return self._get_default_config()
        
        try:
            self.logger.info(f"Predicting optimal configuration for {target_energy_level}")
            inference = VariableElimination(self.model)
            
            # Initialize optimal configuration dictionary
            optimal_config = {}
            
            # Evidence to condition on
            evidence = {self.target: target_energy_level}
            
            # If performance level is also provided, include it
            if target_performance_level:
                evidence['normalized_response_time'] = target_performance_level
            
            # For each parameter, find the value that maximizes the probability
            # of achieving the target energy level
            for param in self.parameters:
                try:
                    query_result = inference.query(
                        variables=[param], 
                        evidence=evidence
                    )
                    
                    # Get the parameter value with highest probability
                    param_values = list(query_result.state_names[param])
                    probabilities = query_result.values
                    
                    # Get the index of the maximum probability
                    optimal_idx = np.argmax(probabilities)
                    optimal_value_str = param_values[optimal_idx]
                    
                    # Convert back to original value using the mapping
                    if param in self.value_mappings and optimal_value_str in self.value_mappings[param]:
                        optimal_config[param] = self.value_mappings[param][optimal_value_str]
                    else:
                        # Fallback: extract the index from the value string (e.g., buffer_size_2 -> 2)
                        idx = int(optimal_value_str.split('_')[-1])
                        optimal_config[param] = idx
                        
                except Exception as e:
                    self.logger.error(f"Error querying for {param}: {str(e)}")
                    # Use middle value as default
                    optimal_config[param] = self._get_default_value(param)
            
            return optimal_config
            
        except Exception as e:
            self.logger.error(f"Error in predict_optimal_config: {str(e)}")
            return self._get_default_config()

    def evaluate_config(self, configuration):
        """
        Evaluate the expected energy consumption for a given configuration.
        
        Args:
            configuration: Dictionary containing configuration values
            
        Returns:
            Expected energy consumption level
        """
        if not self.trained:
            self.logger.warning("Model not trained yet, cannot evaluate configuration")
            return "energy_consumption_0"
        
        try:
            # Convert configuration values to discretized values
            evidence = {}
            for param, value in configuration.items():
                # Find the closest mapped value
                if param in self.value_mappings:
                    closest_key = min(
                        self.value_mappings[param].keys(),
                        key=lambda k: abs(self.value_mappings[param][k] - value)
                    )
                    evidence[param] = closest_key
                else:
                    # Default to middle bin
                    evidence[param] = f"{param}_1"
            
            inference = VariableElimination(self.model)
            
            # Query the model for expected energy consumption
            query_result = inference.query(
                variables=[self.target], 
                evidence=evidence
            )
            
            # Return the most likely energy consumption level
            energy_values = list(query_result.state_names[self.target])
            probabilities = query_result.values
            most_likely_idx = np.argmax(probabilities)
            
            return energy_values[most_likely_idx]
            
        except Exception as e:
            self.logger.error(f"Error in evaluate_config: {str(e)}")
            return "energy_consumption_0"

    def _get_default_config(self):
        """
        Return a default configuration with middle values for each parameter
        """
        return {
            'buffer_size': 100 * 1024,         # 100 KB
            'thread_pool_size': 8,             # 8 threads
            'cache_size': 1024 * 1024,         # 1 MB
            'io_timeout': 500,                 # 500 ms
            'connection_pool_size': 10         # 10 connections
        }
        
    def _get_default_value(self, param):
        """
        Return a default value for a specific parameter
        """
        defaults = {
            'buffer_size': 100 * 1024,
            'thread_pool_size': 8,
            'cache_size': 1024 * 1024,
            'io_timeout': 500,
            'connection_pool_size': 10
        }
        return defaults.get(param, 0)

    def update_model(self, new_data):
        """
        Update the model with new observations.
        
        Args:
            new_data: DataFrame containing new observations
        """
        if not self.trained:
            self.logger.info("Model not trained yet, performing initial training")
            self.train(new_data)
            return
            
        try:
            # Discretize the new data
            discrete_data = self.discretize_data(new_data)
            
            # Combine with existing data if available
            if self.discretized_data is not None:
                combined_data = pd.concat([self.discretized_data, discrete_data], ignore_index=True)
            else:
                combined_data = discrete_data
            
            # Use Bayesian estimation for updating CPDs
            estimator = BayesianEstimator(model=self.model, data=combined_data)
            
            # Update CPDs for each node
            for node in self.model.nodes():
                try:
                    cpd = estimator.estimate_cpd(node)
                    self.model.add_cpds(cpd)
                except Exception as e:
                    self.logger.error(f"Error updating CPD for {node}: {str(e)}")
            
            # Update the stored discretized data
            self.discretized_data = combined_data
            
            # Verify the updated model
            if self.model.check_model():
                self.logger.info("Bayesian Network model successfully updated and validated")
            else:
                self.logger.error("Updated Bayesian Network model validation failed")
                
        except Exception as e:
            self.logger.error(f"Error in update_model: {str(e)}")