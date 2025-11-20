"""
Learning Orchestrator - Multi-Agent Coordinator

This module implements the orchestration layer that coordinates multiple agents
to provide comprehensive educational support. It demonstrates three multi-agent patterns:

1. Sequential Agents: Tutor → Assessment → Progress (one after another)
2. Parallel Agents: Content generation + Analytics running simultaneously
3. Loop Agents: Reteach → Quiz → Check mastery → Repeat if needed

Architecture Pattern: Workflow Orchestration with Conditional Routing

The orchestrator acts as a "conductor" that:
- Routes student requests to appropriate agents
- Manages data flow between agents
- Implements retry logic for adaptive learning (loop pattern)
- Maintains orchestration state across agent transitions

Author: [Your Name]
"""

import asyncio
from typing import Dict, Any, List
from dataclasses import dataclass
import time

from google.adk.orchestration import Graph, Node, Edge, ConditionalEdge
from google.genai.types import Content, Part


@dataclass
class OrchestrationState:
    """
    State object passed between agents during orchestration.
    
    This maintains context as control flows from one agent to another,
    enabling agents to build on each other's work.
    
    Attributes:
        question: Original student question
        student_context: Student profile and session state
        tutor_response: Explanation from tutor agent
        quiz: Generated quiz from assessment agent
        quiz_score: Student's quiz performance
        progress_analysis: Learning progress analysis
        topic: Identified topic from question
        iteration: Loop iteration counter (for adaptive reteaching)
        mastery_score: Current mastery level (0.0-1.0)
    """
    question: str
    student_context: Dict[str, Any]
    tutor_response: str = ""
    quiz: Dict[str, Any] = None
    quiz_score: float = 0.0
    progress_analysis: str = ""
    topic: str = ""
    iteration: int = 0
    mastery_score: float = 0.0


class LearningOrchestrator:
    """
    Coordinates tutor, assessment, and progress tracker agents.
    
    Multi-Agent Patterns Implemented:
    
    1. Sequential Pattern:
       Student Question → Tutor Explains → Assessment Quizzes → Progress Updates
       
       Each agent runs in sequence, with output of one becoming input to next.
       Example: Tutor explanation is used by Assessment to create relevant quiz.
    
    2. Parallel Pattern:
       Tutor generates detailed content + Progress analyzes historical patterns
       
       Independent agents run simultaneously for efficiency.
       Example: While tutor prepares explanation, progress agent analyzes
       student's past performance on similar topics.
    
    3. Loop Pattern:
       Tutor explains → Assessment quizzes → Check mastery
       If mastery < threshold: Reteach with different approach → Repeat
       
       Implements adaptive learning: keep teaching until student demonstrates understanding.
       Example: If student scores < 80% on quadratics quiz, tutor explains again
       using different examples, then quiz again.
    
    This orchestrator demonstrates sophisticated agent coordination beyond simple
    "chat with one LLM" - it shows how multiple specialized agents can work together
    to accomplish complex educational tasks.
    """
    
    def __init__(self, tutor_agent, assessment_agent, progress_agent, logger, tracer):
        """
        Initialize orchestrator with agent instances.
        
        Args:
            tutor_agent: TutorAgent instance for explanations
            assessment_agent: AssessmentAgent instance for quizzes
            progress_agent: ProgressTrackerAgent instance for analytics
            logger: Structured logger for observability
            tracer: Distributed tracer for observability
        """
        self.tutor = tutor_agent
        self.assessment = assessment_agent
        self.progress = progress_agent
        self.logger = logger
        self.tracer = tracer
        
        # Mastery threshold: quiz score needed to consider topic "learned"
        self.MASTERY_THRESHOLD = 0.80  # 80% correct
        
        # Max iterations: prevent infinite loops if student struggles
        self.MAX_ITERATIONS = 3
    
    async def handle_interaction(
        self,
        question: str,
        student_context: Dict[str, Any],
        session: Any
    ) -> Dict[str, Any]:
        """
        Main orchestration method - coordinates all agents to handle student interaction.
        
        This method demonstrates all three multi-agent patterns in one workflow:
        
        1. Parallel: Fetch student history while processing question
        2. Sequential: Tutor → Assessment → Progress
        3. Loop: Reteach if mastery not achieved
        
        Flow:
        ┌─────────────────────────────────────────────────┐
        │ START: Student asks question                    │
        └────────────────┬────────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────────────────────┐
        │ PARALLEL: Tutor processes + Progress analyzes  │
        │ - Tutor: Generate explanation                  │
        │ - Progress: Analyze past performance on topic  │
        └────────────────┬───────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────────────────────┐
        │ SEQUENTIAL: Assessment creates quiz            │
        │ Based on tutor's explanation and topic         │
        └────────────────┬───────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────────────────────┐
        │ Student takes quiz (simulated or real)         │
        └────────────────┬───────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────────────────────┐
        │ Check mastery: Score >= 80%?                   │
        └────┬───────────────────────────┬───────────────┘
             │ YES                       │ NO
             ▼                           ▼
        ┌─────────┐          ┌────────────────────────┐
        │ SUCCESS │          │ LOOP: Reteach (max 3x) │
        │ Done!   │          │ - Different approach   │
        └─────────┘          │ - Simpler examples     │
                             │ - Quiz again           │
                             └────────┬───────────────┘
                                      │
                                      └──► Back to assessment
        
        Args:
            question: Student's question
            student_context: Profile and session state
            session: Current session object
        
        Returns:
            Dict with explanation, quiz, progress update, mastery status
        """
        # Start distributed trace for entire orchestration
        with self.tracer.start_as_current_span("orchestration") as span:
            span.set_attribute("question", question)
            span.set_attribute("student_id", student_context["student_id"])
            
            # Initialize orchestration state
            state = OrchestrationState(
                question=question,
                student_context=student_context
            )
            
            # Execute orchestration workflow
            iteration = 0
            while iteration < self.MAX_ITERATIONS:
                iteration += 1
                state.iteration = iteration
                
                self.logger.info(f"Orchestration iteration {iteration}", extra={
                    "iteration": iteration,
                    "student_id": student_context["student_id"]
                })
                
                # STEP 1: PARALLEL EXECUTION
                # Run tutor explanation and progress analysis simultaneously
                # This is more efficient than running sequentially
                with self.tracer.start_as_current_span("parallel_execution"):
                    state = await self._parallel_tutor_and_progress(state)
                
                # STEP 2: SEQUENTIAL EXECUTION
                # Assessment creates quiz based on tutor's explanation
                with self.tracer.start_as_current_span("sequential_assessment"):
                    state = await self._sequential_assessment(state)
                
                # STEP 3: EVALUATE MASTERY
                # Check if student demonstrated understanding
                mastered = state.mastery_score >= self.MASTERY_THRESHOLD
                
                if mastered:
                    # Success! Student understands the concept
                    self.logger.info("Student achieved mastery", extra={
                        "student_id": student_context["student_id"],
                        "topic": state.topic,
                        "iterations": iteration,
                        "final_score": state.mastery_score
                    })
                    break
                
                elif iteration < self.MAX_ITERATIONS:
                    # LOOP PATTERN: Reteach with different approach
                    self.logger.info("Mastery not achieved, reteaching", extra={
                        "student_id": student_context["student_id"],
                        "current_score": state.mastery_score,
                        "iteration": iteration
                    })
                    
                    # Update student context to indicate reteaching needed
                    state.student_context["reteach_mode"] = True
                    state.student_context["previous_score"] = state.mastery_score
                    # Loop back to tutor with instruction to use different approach
                
                else:
                    # Max iterations reached - student needs human intervention
                    self.logger.warning("Max iterations reached without mastery", extra={
                        "student_id": student_context["student_id"],
                        "final_score": state.mastery_score
                    })
                    break
            
            # Return final results
            return {
                "explanation": state.tutor_response,
                "quiz": state.quiz,
                "quiz_score": state.quiz_score,
                "progress_update": state.progress_analysis,
                "topic": state.topic,
                "mastered": state.mastery_score >= self.MASTERY_THRESHOLD,
                "iterations": iteration
            }
    
    async def _parallel_tutor_and_progress(self, state: OrchestrationState) -> OrchestrationState:
        """
        Execute tutor and progress agents in parallel.
        
        Pattern: Parallel Agent Execution
        
        Why parallel?
        - Tutor explanation doesn't depend on progress analysis
        - Progress analysis doesn't depend on tutor explanation
        - Running simultaneously reduces total latency
        
        Example timing:
        Sequential: Tutor (2s) + Progress (1.5s) = 3.5s total
        Parallel:   max(Tutor 2s, Progress 1.5s) = 2s total
        
        This demonstrates efficient multi-agent orchestration.
        """
        self.logger.info("Starting parallel execution: Tutor + Progress")
        
        # Create async tasks for both agents
        async with asyncio.TaskGroup() as tg:
            # Task 1: Tutor generates explanation
            tutor_task = tg.create_task(
                self.tutor.process(state.question, state.student_context)
            )
            
            # Task 2: Progress analyzes historical performance on this topic
            progress_task = tg.create_task(
                self.progress.analyze_topic_history(
                    topic=state.topic or self._extract_topic(state.question),
                    student_context=state.student_context
                )
            )
        
        # Both tasks complete simultaneously - get results
        tutor_result = tutor_task.result()
        progress_result = progress_task.result()
        
        # Update state with results
        state.tutor_response = tutor_result["explanation"]
        state.topic = tutor_result.get("topic", "")
        state.progress_analysis = progress_result["analysis"]
        
        self.logger.info("Parallel execution complete", extra={
            "tutor_tools_used": tutor_result.get("tools_used", []),
            "topic_identified": state.topic
        })
        
        return state
    
    async def _sequential_assessment(self, state: OrchestrationState) -> OrchestrationState:
        """
        Execute assessment agent sequentially after tutor.
        
        Pattern: Sequential Agent Execution
        
        Why sequential?
        - Assessment needs tutor's explanation to create relevant quiz
        - Quiz questions should align with what was just taught
        - Dependency: Assessment depends on Tutor's output
        
        This demonstrates agent chaining where output of one agent
        becomes input to the next.
        """
        self.logger.info("Starting sequential execution: Assessment")
        
        # Assessment creates quiz based on topic and difficulty
        difficulty = self._calculate_adaptive_difficulty(state)
        
        quiz_result = await self.assessment.create_quiz(
            topic=state.topic,
            difficulty=difficulty,
            num_questions=5,
            student_context=state.student_context
        )
        
        state.quiz = quiz_result["quiz"]
        
        # Simulate student taking quiz (in production, this would be real student input)
        # For demonstration, we'll simulate based on difficulty and student level
        state.quiz_score = self._simulate_quiz_performance(
            quiz=state.quiz,
            student_context=state.student_context,
            difficulty=difficulty
        )
        
        # Calculate mastery score (0.0 to 1.0)
        state.mastery_score = state.quiz_score
        
        self.logger.info("Sequential execution complete", extra={
            "quiz_questions": len(state.quiz.get("questions", [])),
            "quiz_score": state.quiz_score,
            "mastery_score": state.mastery_score
        })
        
        return state
    
    def _calculate_adaptive_difficulty(self, state: OrchestrationState) -> int:
        """
        Calculate adaptive quiz difficulty based on student performance.
        
        Adaptive Learning Logic:
        - First iteration: Use student's historical performance level
        - Subsequent iterations: Adjust based on previous quiz score
          - If score < 60%: Decrease difficulty
          - If score 60-80%: Keep same difficulty
          - If score > 80%: Increase difficulty
        
        Returns:
            Difficulty level (1-5)
        """
        if state.iteration == 1:
            # First attempt - use historical performance
            return state.student_context.get("difficulty_level", 3)
        else:
            # Adaptive: Adjust based on previous performance
            prev_score = state.student_context.get("previous_score", 0.7)
            current_diff = state.student_context.get("difficulty_level", 3)
            
            if prev_score < 0.6:
                # Struggling - make easier
                return max(1, current_diff - 1)
            elif prev_score > 0.8:
                # Excelling - make harder
                return min(5, current_diff + 1)
            else:
                # Appropriate level
                return current_diff
    
    def _simulate_quiz_performance(
        self,
        quiz: Dict[str, Any],
        student_context: Dict[str, Any],
        difficulty: int
    ) -> float:
        """
        Simulate student quiz performance for demonstration.
        
        In production, this would be replaced with actual student answers.
        For the capstone demo, we simulate realistic performance based on:
        - Student's mastery of topic
        - Quiz difficulty
        - Random variation
        
        Returns:
            Score (0.0 to 1.0)
        """
        # Base score from student's mastery of topic
        mastered_topics = student_context.get("mastered_topics", [])
        topic = quiz.get("topic", "")
        
        if topic in mastered_topics:
            base_score = 0.85  # Student knows this well
        else:
            base_score = 0.65  # Still learning
        
        # Adjust for difficulty
        difficulty_penalty = (difficulty - 3) * 0.05  # Harder = lower score
        adjusted_score = base_score - difficulty_penalty
        
        # Add some random variation (±10%)
        import random
        variation = random.uniform(-0.1, 0.1)
        final_score = max(0.0, min(1.0, adjusted_score + variation))
        
        return final_score
    
    def _extract_topic(self, question: str) -> str:
        """
        Extract topic from student question.
        
        Simple keyword-based extraction for demonstration.
        In production, would use NLP or LLM to classify topic.
        """
        question_lower = question.lower()
        
        # Simple keyword matching
        topics = {
            "quadratic": "quadratic_equations",
            "linear": "linear_equations",
            "calculus": "calculus",
            "derivative": "calculus",
            "python": "python_programming",
            "loop": "python_programming",
            "biology": "biology",
            "cell": "biology"
        }
        
        for keyword, topic in topics.items():
            if keyword in question_lower:
                return topic
        
        return "general"


# Example usage showing all three patterns
async def example_orchestration():
    """
    Demonstrates the three multi-agent patterns.
    """
    # Initialize agents (simplified for example)
    from src.agents.tutor_agent import TutorAgent
    from src.agents.assessment_agent import AssessmentAgent
    from src.agents.progress_tracker import ProgressTrackerAgent
    
    tutor = TutorAgent(model="gemini-2.0-flash", knowledge_base_tool=None, mcp_servers=[], logger=None)
    assessment = AssessmentAgent(model="gemini-2.0-flash", analytics_tool=None, logger=None)
    progress = ProgressTrackerAgent(model="gemini-2.0-flash", analytics_tool=None, memory_service=None, logger=None)
    
    orchestrator = LearningOrchestrator(
        tutor_agent=tutor,
        assessment_agent=assessment,
        progress_agent=progress,
        logger=None,
        tracer=None
    )
    
    # Student question
    result = await orchestrator.handle_interaction(
        question="How do I solve quadratic equations?",
        student_context={
            "student_id": "student_123",
            "learning_style": "visual",
            "mastered_topics": ["linear_equations"],
            "struggling_areas": [],
            "difficulty_level": 3
        },
        session=None
    )
    
    print(f"Explanation: {result['explanation'][:100]}...")
    print(f"Quiz Score: {result['quiz_score']:.2%}")
    print(f"Mastered: {result['mastered']}")
    print(f"Iterations: {result['iterations']}")
