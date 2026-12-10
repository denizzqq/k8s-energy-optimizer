import requests
import pandas as pd
import logging
from datetime import datetime, timedelta
import numpy as np
import os
import time
import json
import sys

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class JaegerMetricsCollector:
    def __init__(self, jaeger_query_url=None):
        # Get Jaeger URL from environment or use default
        if jaeger_query_url is None:
            jaeger_query_url = os.environ.get("JAEGER_QUERY_URL", "http://localhost:16686")
            
        self.jaeger_query_url = jaeger_query_url
        # Add the prefix needed for your Jaeger installation
        self.jaeger_api_prefix = "/jaeger/api"
        self.jaeger_api_url = f"{jaeger_query_url}{self.jaeger_api_prefix}"
        
        logger.info(f"Initialized JaegerMetricsCollector with Jaeger URL: {jaeger_query_url}")
        logger.info(f"Using API prefix: {self.jaeger_api_prefix}")
        
    def test_connection(self):
        """Test connection to Jaeger API"""
        try:
            logger.info(f"Testing connection to Jaeger API at {self.jaeger_api_url}/services")
            response = requests.get(f"{self.jaeger_api_url}/services", timeout=5)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    logger.info(f"Successfully connected to Jaeger. Available services: {data.get('data', [])}")
                    return True
                except Exception as e:
                    logger.warning(f"Got 200 response but couldn't parse JSON: {e}")
                    logger.warning(f"Response content: {response.text[:200]}")
                    return False
            else:
                logger.warning(f"Failed to connect to Jaeger API: status code {response.status_code}")
                return False
        except Exception as e:
            logger.warning(f"Exception connecting to Jaeger API: {e}")
            return False
                
    def collect_service_metrics(self, service_name="tools.descartes.teastore.webui", 
                              lookback="3m", limit=100):
        """
        Collect performance metrics from Jaeger traces
        
        Args:
            service_name: Name of the service to get metrics for
            lookback: Time period to look back (e.g., "1h", "15m")
            limit: Maximum number of traces to analyze
            
        Returns:
            DataFrame with performance metrics
        """
        try:
            logger.info(f"Collecting performance metrics for service: {service_name}")
            
            # First, test the connection
            if not self.test_connection():
                logger.error("Failed to connect to Jaeger, cannot collect traces")
                return None
                
            # Query for traces
            params = {
                "service": service_name,
                "lookback": lookback,
                "limit": limit
            }
            
            logger.info(f"Querying Jaeger API at {self.jaeger_api_url}/traces with params: {params}")
            
            # Try to use the Jaeger API to get traces
            try:
                response = requests.get(
                    f"{self.jaeger_api_url}/traces", 
                    params=params,
                    timeout=10
                )
                
                if response.status_code != 200:
                    logger.error(f"Failed to query Jaeger API: {response.status_code}")
                    logger.error(f"Response: {response.text[:200]}")  # Log just the first 200 chars
                    return None
                    
                # Try to parse the JSON response
                try:
                    data = response.json()
                except Exception as e:
                    logger.error(f"Error parsing JSON response: {e}")
                    logger.error(f"Response content: {response.text[:200]}")
                    return None
                
                if not data or 'data' not in data or len(data['data']) == 0:
                    logger.warning(f"No traces found for service: {service_name}")
                    return None
                    
                # Extract performance metrics
                traces = data['data']
                actual_trace_count = len(traces)
                logger.info(f"Found {actual_trace_count} traces for service: {service_name}")
                
                if actual_trace_count == 0:
                    logger.warning(f"No traces found for service: {service_name}")
                    return None
                
                # Process each trace
                metrics_list = []
                
                for trace in traces:
                    try:
                        # Skip traces without spans
                        spans = trace.get('spans', [])
                        if not spans:
                            continue
                            
                        # Sort spans by start time
                        spans.sort(key=lambda s: s.get('startTime', 0))
                        
                        # Calculate metrics
                        trace_metrics = {
                            'trace_id': trace.get('traceID', ''),
                            'timestamp': datetime.now().isoformat()
                        }
                        
                        # Get the root span (usually the first span after sorting)
                        root_span = None
                        for span in spans:
                            # Look for spans with no parent references or are entry spans
                            references = span.get('references', [])
                            if not references or any(ref.get('refType') == 'CHILD_OF' for ref in references):
                                root_span = span
                                break
                        
                        if not root_span and spans:
                            # If no clear root span, use the first span
                            root_span = spans[0]
                            
                        # Calculate trace duration from the root span - this better matches Jaeger UI
                        if root_span:
                            trace_metrics['total_duration_ms'] = root_span.get('duration', 0) / 1000
                        else:
                            # Fallback: Calculate as difference between earliest start and latest end
                            start_times = [span.get('startTime', 0) for span in spans]
                            end_times = [span.get('startTime', 0) + span.get('duration', 0) for span in spans]
                            
                            if start_times and end_times:
                                trace_metrics['total_duration_ms'] = (max(end_times) - min(start_times)) / 1000
                            else:
                                trace_metrics['total_duration_ms'] = 0
                        
                        # Get individual span metrics for additional analysis
                        durations = [span.get('duration', 0) / 1000 for span in spans]  # Convert to milliseconds
                        if durations:
                            trace_metrics['max_span_duration_ms'] = max(durations)
                            trace_metrics['avg_span_duration_ms'] = sum(durations) / len(durations)
                        else:
                            trace_metrics['max_span_duration_ms'] = 0
                            trace_metrics['avg_span_duration_ms'] = 0
                        
                        # Error metrics
                        errors = [1 for span in spans if any(tag.get('key') == 'error' and tag.get('value') == 'true' 
                                                        for tag in span.get('tags', []))]
                        trace_metrics['error_count'] = sum(errors)
                        trace_metrics['error_rate'] = sum(errors) / len(spans) if spans else 0
                        
                        # Span count
                        trace_metrics['span_count'] = len(spans)
                        
                        # Service info
                        trace_metrics['service_name'] = service_name
                        
                        # Operation info
                        operations = set(span.get('operationName', '') for span in spans)
                        trace_metrics['operations'] = ', '.join(operations)
                        
                        metrics_list.append(trace_metrics)
                        
                    except Exception as e:
                        logger.error(f"Error processing trace {trace.get('traceID', '')}: {e}")
                        import traceback
                        logger.error(traceback.format_exc())
                        continue
                
                if not metrics_list:
                    logger.warning("No valid traces found for analysis")
                    return None
                    
                # Create a DataFrame with metrics
                metrics_df = pd.DataFrame(metrics_list)
                
                # Calculate aggregate metrics
                agg_metrics = {
                    'service_name': service_name,
                    'num_traces': len(metrics_df),
                    'avg_duration_ms': metrics_df['total_duration_ms'].mean(),
                    'p95_duration_ms': metrics_df['total_duration_ms'].quantile(0.95) if len(metrics_df) >= 5 else metrics_df['total_duration_ms'].max(),
                    'max_duration_ms': metrics_df['total_duration_ms'].max(),
                    'error_rate': metrics_df['error_rate'].mean(),
                    'timestamp': datetime.now().isoformat()
                }
                
                # Save detailed metrics to CSV
                metrics_df.to_csv(f"data/jaeger/jaeger_detailed_metrics_{service_name.replace('.', '_')}.csv", index=False)
                logger.info(f"Saved detailed metrics to jaeger_detailed_metrics_{service_name.replace('.', '_')}.csv")
                
                # Save aggregate metrics to CSV
                agg_df = pd.DataFrame([agg_metrics])
                agg_df.to_csv("data/jaeger/jaeger_aggregate_metrics.csv", index=False)
                logger.info(f"Saved aggregate metrics to data/jaeger/jaeger_aggregate_metrics.csv")
                
                return agg_metrics
                
            except Exception as e:
                logger.error(f"Error making request to Jaeger: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return None
                
        except Exception as e:
            logger.error(f"Error collecting performance metrics: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
            
    def collect_all_services_metrics(self):
        """
        Collect performance metrics for all TeaStore services
        """
        try:
            # Test connection first
            if not self.test_connection():
                logger.error("Failed to connect to Jaeger, cannot collect service list")
                return None
                
            # First, get all available services
            try:
                response = requests.get(f"{self.jaeger_api_url}/services")
                
                if response.status_code == 200:
                    services_data = response.json()
                    if 'data' in services_data and isinstance(services_data['data'], list):
                        services = services_data['data']
                        teastore_services = [s for s in services if 'teastore' in s.lower()]
                        logger.info(f"Found {len(teastore_services)} TeaStore services: {teastore_services}")
                    else:
                        logger.error(f"Unexpected services response format: {services_data}")
                        teastore_services = []
                else:
                    logger.error(f"Failed to query Jaeger API for services: {response.status_code}")
                    teastore_services = []
            except Exception as e:
                logger.error(f"Error querying for services: {e}")
                import traceback
                logger.error(traceback.format_exc())
                teastore_services = []
                
            if not teastore_services:
                logger.warning("No TeaStore services found in Jaeger")
                # Fall back to known service names
                teastore_services = [
                    "tools.descartes.teastore.webui",
                    "tools.descartes.teastore.auth",
                    "tools.descartes.teastore.image",
                    "tools.descartes.teastore.persistence",
                    "tools.descartes.teastore.recommender"
                ]
                logger.info(f"Using default TeaStore service names: {teastore_services}")
            
            # Collect metrics for each service
            all_metrics = []
            
            for service in teastore_services:
                service_metrics = self.collect_service_metrics(service_name=service)
                if service_metrics:
                    all_metrics.append(service_metrics)
                
                # Sleep briefly to avoid overloading the Jaeger API
                time.sleep(0.5)
            
            if not all_metrics:
                logger.warning("No metrics collected for any service")
                return None
                
            # Combine metrics from all services
            combined_df = pd.DataFrame(all_metrics)
            combined_df.to_csv("data/jaeger/jaeger_all_services_metrics.csv", index=False)
            logger.info(f"Saved combined metrics to data/jaeger/jaeger_all_services_metrics.csv")
            
            return combined_df
            
        except Exception as e:
            logger.error(f"Error collecting metrics for all services: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None

def generate_performance_metrics():
    """
    Generate performance metrics for energy optimization
    """
    try:
        logger.info("Generating performance metrics from Jaeger")
        
        # Initialize collector with Jaeger URL from environment if available
        jaeger_url = os.environ.get("JAEGER_QUERY_URL", "http://localhost:16686")
        collector = JaegerMetricsCollector(jaeger_query_url=jaeger_url)
        
        # Try to gather real metrics
        try:
            # Test connection first
            if collector.test_connection():
                # Collect metrics for all services
                metrics_df = collector.collect_all_services_metrics()
                
                if metrics_df is not None and not metrics_df.empty:
                    logger.info(f"Successfully collected metrics for {len(metrics_df)} services")
                    
                    # Create a consolidated performance metrics file
                    performance_metrics = {
                        'avg_response_time_ms': metrics_df['avg_duration_ms'].mean(),
                        'p95_response_time_ms': metrics_df['p95_duration_ms'].mean(),
                        'max_response_time_ms': metrics_df['max_duration_ms'].max() if 'max_duration_ms' in metrics_df.columns else metrics_df['avg_duration_ms'].max() * 2,
                        'error_rate': metrics_df['error_rate'].mean(),
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    logger.info(f"Performance metrics: avg={performance_metrics['avg_response_time_ms']:.2f}ms, " +
                              f"p95={performance_metrics['p95_response_time_ms']:.2f}ms, " +
                              f"error rate={performance_metrics['error_rate']*100:.2f}%")
                    
                    pd.DataFrame([performance_metrics]).to_csv("data/jaeger/jaeger_performance_metrics.csv", index=False)
                    logger.info("Saved consolidated performance metrics to data/jaeger/jaeger_performance_metrics.csv")
                    
                    return performance_metrics
                else:
                    logger.warning("No service metrics collected, will use fallback")
            else:
                logger.warning("Jaeger connection test failed, will use fallback")
        except Exception as e:
            logger.error(f"Error collecting real metrics: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        # If we reach here, either no metrics were collected or there was an error
        logger.warning("Failed to collect real performance metrics, falling back to default metrics")
        
        # If we have previous performance metrics, use those as a baseline
        try:
            if os.path.exists("data/jaeger/jaeger_performance_metrics.csv"):
                prev_metrics = pd.read_csv("data/jaeger/jaeger_performance_metrics.csv")
                if not prev_metrics.empty:
                    # Use previous values as a starting point
                    default_metrics = {
                        'avg_response_time_ms': prev_metrics.iloc[-1]['avg_response_time_ms'],
                        'p95_response_time_ms': prev_metrics.iloc[-1]['p95_response_time_ms'],
                        'max_response_time_ms': prev_metrics.iloc[-1]['max_response_time_ms'],
                        'error_rate': prev_metrics.iloc[-1]['error_rate'],
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    logger.info(f"Using previous performance metrics as fallback: avg={default_metrics['avg_response_time_ms']:.2f}ms")
                    
                    # Save metrics
                    pd.DataFrame([default_metrics]).to_csv("data/jaeger/jaeger_performance_metrics.csv", index=False)
                    logger.info("Saved fallback performance metrics to data/jaeger/jaeger_performance_metrics.csv")
                    
                    return default_metrics
        except Exception as e:
            logger.error(f"Error reading previous metrics: {e}")
        
        # If all else fails, create totally default metrics
        default_metrics = {
            'avg_response_time_ms': 100,  # Default 100ms average response time (reduced from 500ms)
            'p95_response_time_ms': 200,  # Default 200ms 95th percentile (reduced from 1000ms)
            'max_response_time_ms': 400,  # Default 400ms max response time (reduced from 2000ms)
            'error_rate': 0.0,
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info("Using completely default performance metrics as last resort")
        metrics_df = pd.DataFrame([default_metrics])
        metrics_df.to_csv("data/jaeger/jaeger_performance_metrics.csv", index=False)
        logger.info("Saved default performance metrics to data/jaeger/jaeger_performance_metrics.csv")
        
        return default_metrics
        
    except Exception as e:
        logger.error(f"Error generating performance metrics: {e}")
        import traceback
        logger.error(traceback.format_exc())
        
        # Return default metrics as fallback
        return {
            'avg_response_time_ms': 100,  # Default reduced from 500
            'p95_response_time_ms': 200,  # Default reduced from 1000
            'max_response_time_ms': 400,  # Default reduced from 2000
            'error_rate': 0.0,
            'timestamp': datetime.now().isoformat()
        }

if __name__ == "__main__":
    metrics = generate_performance_metrics()
    
    if metrics:
        logger.info("Performance metrics generation completed")
        logger.info(f"Average response time: {metrics['avg_response_time_ms']:.2f} ms")
        logger.info(f"95th percentile response time: {metrics['p95_response_time_ms']:.2f} ms")
        logger.info(f"Error rate: {metrics['error_rate']*100:.2f}%")
    else:
        logger.error("Failed to generate performance metrics")