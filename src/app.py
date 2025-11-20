"""
Personalized Learning Companion - Main Application Entry Point

This module initializes and runs the multi-agent educational support system.
It demonstrates all 6 required features for the Kaggle Agents Intensive Capstone:

1. Multi-agent system (Sequential, Parallel, Loop agents)
2. Tools (MCP + Custom + Built-in)
3. Long-running operations (Pause/Resume)
4. Sessions & Memory
5. Observability (Logging, Tracing, Metrics)
6. Agent Evaluation

Author: [Your Name]
Date: November 2025
"""

import asyncio
import os
from typing import Dict, Any

# Google ADK imports for agent orchestration
from google.adk.agents import LlmAgent
from google.adk.sessions import DatabaseSessionService, InMemorySessionService
from google.adk.memory import VertexAiRagMemoryService, InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.tools import Tool
from google.genai.types import Content, Part

# MCP imports for Model Context Protocol integration
from google.adk.mcp import MCPServerStdio, MCPServerStreamableHttp

# OpenTelemetry imports for observability
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
from opentelemetry.exporter.cloud_monitoring import CloudMonitoringMetricsExporter

# Local imports
from src.agents.tutor_agent import TutorAgent
from src.agents.assessment_agent import AssessmentAgent
from src.agents.progress_tracker import ProgressTrackerAgent
from src.tools.knowledge_base import KnowledgeBaseTool
from src.tools.learning_analytics import LearningAnalyticsTool
from src.orchestrator.learning_orchestrator import LearningOrchestrator
from src.observability.logger import setup_structured_logging
from src.observability.tracer import setup_distributed_tracing
from src.observability.metrics import MetricsCollector
from src.evaluation.evaluator import AgentEvaluator

# Constants
APP_NAME = "learning_companion"
MODEL = "gemini-2.0-flash"  # Using Gemini 2.0 Flash for Bonus Points
GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
GOOGLE_CLOUD_LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")


class LearningCompanionApp:
    """
    Main application class that orchestrates the entire learning companion system.
    
    This class initializes all agents, tools, services, and observability components.
    It serves as the entry point for student interactions and demonstrates all
    required capstone features.
    
    Architecture:
    - 3 specialized agents (Tutor, Assessment, Progress Tracker)
    - Multi-agent orchestration (Sequential, Parallel, Loop)
    - Session management for conversation state
    - Long-term memory for student profiles
    - MCP integration for educational content
    - Custom tools for knowledge base and analytics
    - Comprehensive observability (logs, traces, metrics)
    """
    
    def __init__(self, use_production_services: bool = False):
        """
        Initialize the Learning Companion application.
        
        Args:
            use_production_services: If True, use Cloud SQL, Vertex AI Memory, etc.
                                    If False, use in-memory services for local dev/testing
        """
        # Setup observability FIRST to capture all initialization events
        self.logger = setup_structured_logging()
        self.tracer = setup_distributed_tracing(GOOGLE_CLOUD_PROJECT)
        self.metrics = MetricsCollector()
        
        self.logger.info("Initializing Learning Companion App", extra={
            "app_name": APP_NAME,
            "model": MODEL,
            "production_mode": use_production_services
        })
        
        # Initialize services (sessions and memory)
        self._init_services(use_production_services)
        
        # Initialize tools (custom + MCP)
        self._init_tools()
        
        # Initialize agents
        self._init_agents()
        
        # Initialize orchestrator (multi-agent coordination)
        self.orchestrator = LearningOrchestrator(
            tutor_agent=self.tutor_agent,
            assessment_agent=self.assessment_agent,
            progress_agent=self.progress_agent,
            logger=self.logger,
            tracer=self.tracer
        )
        
        # Initialize evaluator
        self.evaluator = AgentEvaluator(
            orchestrator=self.orchestrator,
            logger=self.logger
        )
        
        self.logger.info("Learning Companion App initialized successfully")
    
    def _init_services(self, use_production: bool):
        """
        Initialize session and memory services.
        
        Feature #4: Sessions & Memory
        
        Session Management:
        - Maintains conversation state for current learning session
        - Stores current topic, difficulty level, quiz scores
        - Enables pause/resume functionality
        
        Long-Term Memory:
        - Stores student profile across sessions
        - Tracks learning style, mastered topics, struggling areas
        - Enables personalized tutoring based on history
        
        Production vs. Development:
        - Production: DatabaseSessionService (Cloud SQL) + VertexAiRagMemoryService
        - Development: InMemorySessionService + InMemoryMemoryService
        """
        with self.tracer.start_as_current_span("init_services") as span:
            span.set_attribute("production_mode", use_production)
            
            if use_production:
                # Production: Persistent storage
                # Cloud SQL connection string format: project:region:instance
                db_connection_name = os.getenv("DB_CONNECTION_NAME")
                
                # DatabaseSessionService stores session state in Cloud SQL
                # Enables pause/resume: student can leave and come back days later
                self.session_service = DatabaseSessionService(
                    db_url=f"postgresql+psycopg2:///{db_connection_name}?host=/cloudsql/{db_connection_name}"
                )
                
                # VertexAiRagMemoryService stores long-term student profiles
                # Uses Vertex AI Vector Search for semantic memory retrieval
                self.memory_service = VertexAiRagMemoryService(
                    project_id=GOOGLE_CLOUD_PROJECT,
                    location=GOOGLE_CLOUD_LOCATION
                )
                
                self.logger.info("Initialized production services (Cloud SQL + Vertex AI Memory)")
            else:
                # Development: In-memory storage (resets on restart)
                self.session_service = InMemorySessionService()
                self.memory_service = InMemoryMemoryService()
                
                self.logger.info("Initialized development services (In-Memory)")
    
    def _init_tools(self):
        """
        Initialize tools for agents to use.
        
        Feature #2: Tools (MCP + Custom + Built-in)
        
        Custom Tools:
        - KnowledgeBaseTool: Search indexed educational content (textbooks, videos)
        - LearningAnalyticsTool: Calculate learning metrics (retention, progress)
        
        MCP Servers:
        - Wikipedia: Encyclopedic content for supplementary information
        - Educational APIs: Khan Academy, Coursera, etc. for curated content
        
        Built-in Tools:
        - Google Search: For very recent topics not in knowledge base
        - Code Execution: For running programming examples in CS tutoring
        """
        with self.tracer.start_as_current_span("init_tools"):
            # Custom Tool #1: Knowledge Base Search
            # Searches indexed educational content (textbooks, lecture notes, videos)
            self.knowledge_base_tool = KnowledgeBaseTool(
                index_path="data/knowledge_base/",
                logger=self.logger
            )
            
            # Custom Tool #2: Learning Analytics
            # Calculates metrics like retention rate, learning velocity, mastery level
            self.analytics_tool = LearningAnalyticsTool(
                session_service=self.session_service,
                memory_service=self.memory_service,
                logger=self.logger
            )
            
            # MCP Server #1: Wikipedia (STDIO-based MCP server)
            # Provides encyclopedic content for broad topic coverage
            self.wikipedia_mcp = MCPServerStdio(
                name="wikipedia",
                params={
                    "command": "npx",
                    "args": ["-y", "@modelcontextprotocol/server-wikipedia"]
                },
                cache_tools_list=True  # Cache tool list for performance
            )
            
            # MCP Server #2: Educational Content API (HTTP-based MCP server)
            # Example: Khan Academy, Coursera, or custom educational API
            # This demonstrates Streamable HTTP MCP integration
            api_key = os.getenv("EDU_API_KEY", "demo_key")
            self.edu_content_mcp = MCPServerStreamableHttp(
                name="educational_content",
                params={
                    "url": os.getenv("EDU_MCP_URL", "https://api.example-edu.com/mcp"),
                    "headers": {"Authorization": f"Bearer {api_key}"},
                    "timeout": 10
                },
                cache_tools_list=True,
                max_retry_attempts=3
            )
            
            self.logger.info("Initialized tools", extra={
                "custom_tools": ["KnowledgeBaseTool", "LearningAnalyticsTool"],
                "mcp_servers": ["wikipedia", "educational_content"]
            })
    
    def _init_agents(self):
        """
        Initialize the three specialized agents.
        
        Feature #1: Multi-Agent System
        
        Agent Roles:
        1. Tutor Agent: Explains concepts, answers questions, provides examples
        2. Assessment Agent: Creates quizzes, evaluates answers, provides feedback
        3. Progress Tracker: Analyzes learning patterns, recommends next steps
        
        Each agent is powered by Gemini 2.0 Flash and has access to relevant tools.
        """
        with self.tracer.start_as_current_span("init_agents"):
            # Tutor Agent: Primary interface for student questions
            # Tools: Knowledge base, MCP servers, Google Search
            self.tutor_agent = TutorAgent(
                model=MODEL,
                knowledge_base_tool=self.knowledge_base_tool,
                mcp_servers=[self.wikipedia_mcp, self.edu_content_mcp],
                logger=self.logger
            )
            
            # Assessment Agent: Creates quizzes and evaluates responses
            # Tools: Quiz generator, analytics (for adaptive difficulty)
            self.assessment_agent = AssessmentAgent(
                model=MODEL,
                analytics_tool=self.analytics_tool,
                logger=self.logger
            )
            
            # Progress Tracker Agent: Analyzes learning patterns
            # Tools: Analytics, memory search (for historical context)
            self.progress_agent = ProgressTrackerAgent(
                model=MODEL,
                analytics_tool=self.analytics_tool,
                memory_service=self.memory_service,
                logger=self.logger
            )
            
            self.logger.info("Initialized agents", extra={
                "agents": ["TutorAgent", "AssessmentAgent", "ProgressTrackerAgent"]
            })
    
    async def handle_student_question(
        self, 
        student_id: str, 
        question: str,
        session_id: str = None
    ) -> Dict[str, Any]:
        """
        Main entry point for student interactions.
        
        This method demonstrates all 6 required features:
        1. Multi-agent orchestration (Sequential → Parallel → Loop)
        2. Tool usage (Knowledge base, MCP, Analytics)
        3. Long-running operations (Pause/resume via session)
        4. Session & Memory management
        5. Observability (Logging, tracing, metrics)
        6. Evaluation metrics collected
        
        Args:
            student_id: Unique identifier for the student
            question: Student's question or topic request
            session_id: Optional session ID for resuming previous session
        
        Returns:
            Dict containing:
            - explanation: Tutor's response
            - quiz: Generated quiz (if applicable)
            - progress: Learning progress update
            - session_id: ID for resuming later (pause/resume support)
        """
        # Start distributed trace for entire interaction
        with self.tracer.start_as_current_span("student_interaction") as span:
            span.set_attribute("student_id", student_id)
            span.set_attribute("question", question)
            span.set_attribute("session_id", session_id or "new")
            
            # Record metric: interaction started
            self.metrics.record_interaction_start(student_id)
            
            # Log interaction
            self.logger.info("Processing student question", extra={
                "student_id": student_id,
                "question": question[:100],  # Truncate for privacy
                "session_id": session_id
            })
            
            try:
                # Feature #3: Long-running operations (Pause/Resume)
                # If session_id provided, resume existing session
                # If not, create new session
                if session_id:
                    # Resume existing session - student can continue from where they left off
                    session = await self.session_service.get_session(
                        app_name=APP_NAME,
                        user_id=student_id,
                        session_id=session_id
                    )
                    self.logger.info("Resumed existing session", extra={"session_id": session_id})
                else:
                    # Create new session
                    session_id = f"{student_id}_{int(asyncio.get_event_loop().time())}"
                    session = await self.session_service.create_session(
                        app_name=APP_NAME,
                        user_id=student_id,
                        session_id=session_id
                    )
                    self.logger.info("Created new session", extra={"session_id": session_id})
                
                # Feature #4: Memory - Retrieve student profile from long-term memory
                with self.tracer.start_as_current_span("retrieve_student_profile"):
                    student_profile = await self.memory_service.search_memory(
                        query=f"student_id:{student_id} learning_preferences",
                        user_id=student_id,
                        top_k=5
                    )
                    
                    # Build student context from memory
                    student_context = {
                        "student_id": student_id,
                        "learning_style": student_profile.get("learning_style", "mixed"),
                        "mastered_topics": student_profile.get("mastered_topics", []),
                        "struggling_areas": student_profile.get("struggling_areas", []),
                        "session_state": session.state
                    }
                
                # Feature #1: Multi-Agent Orchestration
                # Orchestrator coordinates Tutor, Assessment, and Progress agents
                # Implements Sequential, Parallel, and Loop patterns
                with self.tracer.start_as_current_span("orchestrator_execution"):
                    response = await self.orchestrator.handle_interaction(
                        question=question,
                        student_context=student_context,
                        session=session
                    )
                
                # Update session state with latest interaction
                session.state.update({
                    "last_question": question,
                    "last_topic": response.get("topic"),
                    "quiz_scores": session.state.get("quiz_scores", []) + [response.get("quiz_score", 0)]
                })
                
                await self.session_service.update_session(session)
                
                # Update long-term memory with learning outcome
                await self.memory_service.add_memory({
                    "student_id": student_id,
                    "topic": response.get("topic"),
                    "quiz_score": response.get("quiz_score"),
                    "timestamp": asyncio.get_event_loop().time()
                })
                
                # Feature #5: Metrics - Record success metrics
                self.metrics.record_interaction_success(
                    student_id=student_id,
                    latency=span.get_context().span_id,  # Get trace timing
                    quiz_score=response.get("quiz_score", 0)
                )
                
                self.logger.info("Successfully processed student question", extra={
                    "student_id": student_id,
                    "session_id": session_id,
                    "topic": response.get("topic"),
                    "quiz_score": response.get("quiz_score")
                })
                
                return {
                    "explanation": response["explanation"],
                    "quiz": response.get("quiz"),
                    "progress": response["progress_update"],
                    "session_id": session_id,  # Return for resuming later
                    "mastered": response.get("mastered", False)
                }
                
            except Exception as e:
                # Record error metric
                self.metrics.record_error(student_id=student_id, error_type=type(e).__name__)
                
                # Log error with trace context
                self.logger.error("Error processing student question", extra={
                    "student_id": student_id,
                    "question": question,
                    "error": str(e),
                    "trace_id": span.get_context().trace_id
                }, exc_info=True)
                
                raise
    
    async def run_evaluation(self) -> Dict[str, Any]:
        """
        Run comprehensive agent evaluation.
        
        Feature #6: Agent Evaluation
        
        Evaluates:
        - Task success rate (correct answers)
        - Explanation quality (LLM-as-judge)
        - Tool selection accuracy
        - Learning effectiveness (quiz improvement)
        - Response latency
        
        Returns:
            Evaluation results with scores for each metric
        """
        self.logger.info("Starting agent evaluation")
        
        with self.tracer.start_as_current_span("agent_evaluation"):
            results = await self.evaluator.evaluate_all()
        
        self.logger.info("Evaluation complete", extra={
            "task_success_rate": results["task_success_rate"],
            "avg_explanation_quality": results["avg_explanation_quality"],
            "tool_accuracy": results["tool_selection_accuracy"]
        })
        
        return results


async def main():
    """
    Main entry point for running the Learning Companion application.
    
    Demonstrates:
    1. Application initialization
    2. Handling multiple student interactions
    3. Pause/resume functionality
    4. Agent evaluation
    """
    # Initialize app (use production=False for local testing)
    app = LearningCompanionApp(use_production_services=False)
    
    print("=" * 80)
    print("PERSONALIZED LEARNING COMPANION")
    print("AI-Powered Multi-Agent Educational Support System")
    print("=" * 80)
    print()
    
    # Example 1: Student asks a question
    print("Example 1: Student asks a question about quadratic equations")
    print("-" * 80)
    
    response1 = await app.handle_student_question(
        student_id="student_123",
        question="Can you explain how to solve quadratic equations using the quadratic formula?"
    )
    
    print(f"Tutor Explanation: {response1['explanation'][:200]}...")
    print(f"Quiz Generated: {len(response1.get('quiz', {}).get('questions', []))} questions")
    print(f"Session ID: {response1['session_id']}")
    print()
    
    # Example 2: Student pauses and resumes later
    print("Example 2: Student resumes session later (demonstrates pause/resume)")
    print("-" * 80)
    
    # Simulate student leaving and coming back
    session_id_to_resume = response1['session_id']
    
    response2 = await app.handle_student_question(
        student_id="student_123",
        question="I'm still confused about the discriminant part. Can you explain more?",
        session_id=session_id_to_resume  # Resume previous session
    )
    
    print(f"Tutor Explanation: {response2['explanation'][:200]}...")
    print(f"Progress Update: {response2['progress']}")
    print()
    
    # Example 3: Different student, different topic
    print("Example 3: Different student asking about Python programming")
    print("-" * 80)
    
    response3 = await app.handle_student_question(
        student_id="student_456",
        question="How do I use list comprehensions in Python?"
    )
    
    print(f"Tutor Explanation: {response3['explanation'][:200]}...")
    print()
    
    # Run evaluation
    print("Running Agent Evaluation...")
    print("-" * 80)
    
    eval_results = await app.run_evaluation()
    
    print(f"Task Success Rate: {eval_results['task_success_rate']:.2%}")
    print(f"Explanation Quality: {eval_results['avg_explanation_quality']:.2f}/5.0")
    print(f"Tool Selection Accuracy: {eval_results['tool_selection_accuracy']:.2%}")
    print(f"Learning Effectiveness: +{eval_results['avg_quiz_improvement']:.1f}% improvement")
    print(f"Avg Response Latency: {eval_results['avg_latency']:.2f}s")
    print()
    
    print("=" * 80)
    print("Demonstration complete!")
    print("=" * 80)


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())
