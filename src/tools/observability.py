"""
Observability Module - Logging, Tracing, and Metrics

This module sets up comprehensive observability for the agent system:
- Structured logging with JSON format and trace correlation
- Distributed tracing with OpenTelemetry
- Custom metrics collection

Demonstrates Feature #5: Observability

Author: [Your Name]
Date: November 2025
"""

import logging
import json
from datetime import datetime
from typing import Dict, Any
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
from opentelemetry.exporter.cloud_monitoring import CloudMonitoringMetricsExporter


def setup_structured_logging(log_level: str = "INFO") -> logging.Logger:
    """
    Set up structured JSON logging with trace correlation.
    
    Benefits:
    - Machine-parseable logs for analysis
    - Automatic trace ID inclusion for correlation
    - Contextual information with each log entry
    - Cloud Logging integration
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("learning_companion")
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Create console handler with JSON formatting
    handler = logging.StreamHandler()
    handler.setLevel(logging.DEBUG)
    
    # JSON formatter
    class JSONFormatter(logging.Formatter):
        """Format logs as JSON for structured logging."""
        
        def format(self, record):
            log_data = {
                "timestamp": datetime.utcnow().isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "module": record.module,
                "function": record.funcName,
                "line": record.lineno
            }
            
            # Add trace context if available
            span = trace.get_current_span()
            if span.get_span_context().is_valid:
                ctx = span.get_span_context()
                log_data["trace_id"] = format(ctx.trace_id, '032x')
                log_data["span_id"] = format(ctx.span_id, '016x')
            
            # Add any extra fields from log call
            if hasattr(record, 'extra_data'):
                log_data.update(record.extra_data)
            
            # Add exception info if present
            if record.exc_info:
                log_data["exception"] = self.formatException(record.exc_info)
            
            return json.dumps(log_data)
    
    handler.setFormatter(JSONFormatter())
    logger.addHandler(handler)
    
    logger.info("Structured logging initialized", extra={
        "log_level": log_level
    })
    
    return logger


def setup_distributed_tracing(project_id: str = None) -> trace.Tracer:
    """
    Set up OpenTelemetry distributed tracing.
    
    Enables:
    - End-to-end request tracing across all agents
    - Latency breakdown by component
    - Tool call tracking
    - Error attribution
    
    Args:
        project_id: Google Cloud project ID (if using Cloud Trace)
    
    Returns:
        Tracer instance
    """
    # Set up tracer provider
    provider = TracerProvider()
    
    # Add Cloud Trace exporter if project ID provided
    if project_id:
        try:
            cloud_exporter = CloudTraceSpanExporter(project_id=project_id)
            provider.add_span_processor(BatchSpanProcessor(cloud_exporter))
        except Exception as e:
            print(f"Warning: Could not initialize Cloud Trace exporter: {e}")
            print("Falling back to console-only tracing")
    
    trace.set_tracer_provider(provider)
    
    # Get tracer for this application
    tracer = trace.get_tracer("learning_companion", "1.0.0")
    
    return tracer


class MetricsCollector:
    """
    Collect and export custom metrics.
    
    Metrics tracked:
    - Interaction latency (p50, p95, p99)
    - Token usage (input, output)
    - Success rate
    - Quiz scores
    - Tool usage frequency
    """
    
    def __init__(self, project_id: str = None):
        """
        Initialize metrics collector.
        
        Args:
            project_id: Google Cloud project ID (if using Cloud Monitoring)
        """
        # Set up meter provider
        provider = MeterProvider()
        
        # Add Cloud Monitoring exporter if project ID provided
        if project_id:
            try:
                cloud_exporter = CloudMonitoringMetricsExporter(project_id=project_id)
                # Note: Would add metric reader here in production
            except Exception as e:
                print(f"Warning: Could not initialize Cloud Monitoring exporter: {e}")
        
        metrics.set_meter_provider(provider)
        
        # Get meter for this application
        self.meter = metrics.get_meter("learning_companion", "1.0.0")
        
        # Create metric instruments
        self._create_instruments()
    
    def _create_instruments(self):
        """Create metric instruments for tracking."""
        # Counter: Total interactions
        self.interaction_counter = self.meter.create_counter(
            name="interactions_total",
            description="Total number of student interactions",
            unit="1"
        )
        
        # Histogram: Latency distribution
        self.latency_histogram = self.meter.create_histogram(
            name="interaction_latency",
            description="Distribution of interaction latencies",
            unit="ms"
        )
        
        # Counter: Token usage
        self.token_counter = self.meter.create_counter(
            name="tokens_used",
            description="Total tokens used (input + output)",
            unit="1"
        )
        
        # Histogram: Quiz scores
        self.quiz_score_histogram = self.meter.create_histogram(
            name="quiz_scores",
            description="Distribution of quiz scores",
            unit="1"
        )
        
        # Counter: Tool calls
        self.tool_counter = self.meter.create_counter(
            name="tool_calls",
            description="Number of tool calls by type",
            unit="1"
        )
    
    def record_interaction_start(self, student_id: str):
        """Record the start of an interaction."""
        self.interaction_counter.add(1, {
            "student_id": student_id,
            "status": "started"
        })
    
    def record_interaction_success(
        self,
        student_id: str,
        latency: float,
        quiz_score: float = None
    ):
        """Record successful interaction completion."""
        self.interaction_counter.add(1, {
            "student_id": student_id,
            "status": "success"
        })
        
        self.latency_histogram.record(latency, {
            "status": "success"
        })
        
        if quiz_score is not None:
            self.quiz_score_histogram.record(quiz_score, {
                "student_id": student_id
            })
    
    def record_error(self, student_id: str, error_type: str):
        """Record an error."""
        self.interaction_counter.add(1, {
            "student_id": student_id,
            "status": "error",
            "error_type": error_type
        })
    
    def record_tool_call(self, tool_name: str, success: bool):
        """Record a tool call."""
        self.tool_counter.add(1, {
            "tool_name": tool_name,
            "success": str(success).lower()
        })
    
    def record_tokens(self, input_tokens: int, output_tokens: int):
        """Record token usage."""
        self.token_counter.add(input_tokens, {"type": "input"})
        self.token_counter.add(output_tokens, {"type": "output"})


# Example usage
if __name__ == "__main__":
    # Set up observability
    logger = setup_structured_logging("INFO")
    tracer = setup_distributed_tracing()
    metrics = MetricsCollector()
    
    # Example: Log with trace context
    with tracer.start_as_current_span("example_operation") as span:
        span.set_attribute("operation", "demo")
        
        logger.info("Processing request", extra={
            "student_id": "student_123",
            "topic": "quadratic_equations"
        })
        
        # Simulate work
        import time
        start = time.time()
        time.sleep(0.1)  # Simulate processing
        latency = (time.time() - start) * 1000  # Convert to ms
        
        # Record metrics
        metrics.record_interaction_start("student_123")
        metrics.record_interaction_success(
            student_id="student_123",
            latency=latency,
            quiz_score=0.85
        )
        
        logger.info("Request completed", extra={
            "latency_ms": latency,
            "quiz_score": 0.85
        })
