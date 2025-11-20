"""
Progress Tracker Agent - Learning Analytics and Progress Monitoring

This agent analyzes student learning patterns and provides insights.
It:
- Tracks learning progress over time
- Identifies strengths and struggling areas
- Recommends next steps for learning
- Visualizes progress trends

Demonstrates:
- LLM-powered analytical agent
- Memory service integration for historical data
- Learning analytics calculations

Author: [Your Name]
Date: November 2025
"""

from typing import Dict, Any, List
from google.adk.agents import LlmAgent
from google.adk.tools import Tool
from datetime import datetime, timedelta


class ProgressTrackerAgent:
    """
    Analyzes learning patterns and tracks student progress.
    
    Responsibilities:
    1. Analyze quiz performance trends
    2. Identify topics where student excels
    3. Identify topics where student struggles
    4. Recommend next learning steps
    5. Provide progress summaries
    
    Design Decisions:
    - Combines quantitative metrics (quiz scores) with qualitative analysis
    - Uses long-term memory to track progress across weeks/months
    - Provides actionable recommendations, not just status
    - Emphasizes growth mindset in feedback
    """
    
    def __init__(
        self,
        model: str,
        analytics_tool: Tool,
        memory_service: Any,
        logger: Any
    ):
        """
        Initialize Progress Tracker Agent.
        
        Args:
            model: LLM model name (e.g., "gemini-2.0-flash")
            analytics_tool: Custom tool for calculating learning metrics
            memory_service: Long-term memory for historical data
            logger: Structured logger
        """
        self.logger = logger
        self.model_name = model
        self.analytics_tool = analytics_tool
        self.memory_service = memory_service
        
        # Build instruction for progress analysis
        instruction = self._build_instruction()
        
        # Initialize LLM agent
        self.agent = LlmAgent(
            name="ProgressTrackerAgent",
            model=model,
            instruction=instruction,
            tools=[analytics_tool] if analytics_tool else []
        )
        
        self.logger.info("ProgressTrackerAgent initialized", extra={
            "model": model
        })
    
    def _build_instruction(self) -> str:
        """
        Instruction for progress analysis and recommendations.
        
        Returns:
            Instruction string
        """
        return """You are an encouraging learning progress analyst.

YOUR ROLE:
Help students understand their learning journey through data and insights.

ANALYSIS APPROACH:
1. **Identify Trends**: Look for patterns in quiz scores over time
   - Improving: Scores increasing → Student is learning effectively
   - Plateauing: Scores stable → May need new challenges or different approach
   - Declining: Scores decreasing → Needs review or different teaching method

2. **Recognize Strengths**: Point out what student does well
   - Topics with high scores
   - Types of questions they excel at
   - Learning strategies that work for them

3. **Identify Growth Areas**: Frame struggles positively
   - Not "weaknesses" but "opportunities for growth"
   - Not "failing" but "still developing mastery"
   - Focus on specific skills that need practice

4. **Provide Actionable Recommendations**:
   - "Focus on [topic] next - you're ready for it"
   - "Review [concept] - a bit more practice will solidify your understanding"
   - "Try [strategy] - it might help with [struggle area]"

TONE:
- Encouraging and growth-oriented
- Specific and data-driven (reference actual scores/topics)
- Forward-looking (what's next, not just what happened)
- Celebrates progress, even small wins

AVOID:
- Negative comparisons to other students
- Discouraging language ("you're bad at...")
- Vague feedback ("do better")
- Overwhelming with too many recommendations at once (max 3)"""
    
    async def analyze_topic_history(
        self,
        topic: str,
        student_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Analyze student's historical performance on a specific topic.
        
        This runs in parallel with tutor's explanation to provide context
        about whether student has studied this topic before.
        
        Args:
            topic: Topic to analyze
            student_context: Student profile and session state
        
        Returns:
            Dictionary with analysis of past performance
        """
        student_id = student_context.get("student_id")
        
        self.logger.info("Analyzing topic history", extra={
            "student_id": student_id,
            "topic": topic
        })
        
        # Retrieve historical data from memory
        if self.memory_service:
            history = await self._retrieve_topic_history(student_id, topic)
        else:
            # Fallback: use mastered_topics and struggling_areas from context
            history = {
                "previous_attempts": 0,
                "average_score": 0.0,
                "trend": "new_topic"
            }
            
            if topic in student_context.get("mastered_topics", []):
                history = {
                    "previous_attempts": 5,
                    "average_score": 0.85,
                    "trend": "mastered"
                }
            elif topic in student_context.get("struggling_areas", []):
                history = {
                    "previous_attempts": 3,
                    "average_score": 0.55,
                    "trend": "struggling"
                }
        
        # Generate analysis using LLM
        analysis_prompt = f"""Analyze student's history with {topic.replace('_', ' ')}:

Previous attempts: {history.get('previous_attempts', 0)}
Average quiz score: {history.get('average_score', 0):.0%}
Trend: {history.get('trend', 'unknown')}

Provide a brief insight (2-3 sentences) about:
1. What this history tells us
2. How to approach teaching this topic given the history"""
        
        response = await self.agent.run_async(user_message=analysis_prompt)
        
        return {
            "analysis": response.text,
            "history": history,
            "recommendation": self._get_recommendation_from_history(history)
        }
    
    async def update(
        self,
        quiz_results: Dict[str, Any],
        student_context: Dict[str, Any]
    ) -> str:
        """
        Update progress tracking after quiz completion.
        
        Calculates metrics and provides progress summary.
        
        Args:
            quiz_results: Results from assessment agent
            student_context: Student profile
        
        Returns:
            Progress summary text
        """
        student_id = student_context.get("student_id")
        topic = quiz_results.get("topic", "unknown")
        score = quiz_results.get("score", 0.0)
        
        self.logger.info("Updating progress", extra={
            "student_id": student_id,
            "topic": topic,
            "score": score
        })
        
        # Get historical context
        if self.memory_service:
            past_performance = await self._retrieve_past_performance(student_id)
        else:
            past_performance = {
                "total_quizzes": student_context.get("questions_asked", 0),
                "average_score": 0.70,
                "topics_studied": len(student_context.get("mastered_topics", [])) + 1
            }
        
        # Calculate progress metrics
        metrics = self._calculate_metrics(score, past_performance)
        
        # Generate progress summary
        summary_prompt = f"""Generate a progress summary for the student:

LATEST QUIZ:
- Topic: {topic.replace('_', ' ').title()}
- Score: {score:.0%}
- Questions: {quiz_results.get('num_questions', 5)}

OVERALL PROGRESS:
- Total quizzes taken: {metrics['total_quizzes']}
- Overall average: {metrics['overall_average']:.0%}
- Topics studied: {metrics['topics_studied']}
- Improvement trend: {metrics['trend']}

Provide:
1. Celebration of achievement (be specific about the score)
2. One strength to recognize
3. One area for growth (if any)
4. Next recommended topic or action

Keep it encouraging, specific, and actionable (3-4 sentences max)."""
        
        response = await self.agent.run_async(user_message=summary_prompt)
        
        # Update memory with new performance
        if self.memory_service:
            await self._update_memory(student_id, topic, score, metrics)
        
        return response.text
    
    async def _retrieve_topic_history(
        self,
        student_id: str,
        topic: str
    ) -> Dict[str, Any]:
        """
        Retrieve student's history with specific topic from memory.
        
        Args:
            student_id: Student identifier
            topic: Topic name
        
        Returns:
            Historical performance data
        """
        try:
            # Search memory for topic-related interactions
            memories = await self.memory_service.search_memory(
                query=f"student_id:{student_id} topic:{topic}",
                user_id=student_id,
                top_k=10
            )
            
            # Aggregate quiz scores for this topic
            scores = []
            for memory in memories:
                if "quiz_score" in memory:
                    scores.append(memory["quiz_score"])
            
            if scores:
                avg_score = sum(scores) / len(scores)
                trend = self._calculate_trend(scores)
                
                return {
                    "previous_attempts": len(scores),
                    "average_score": avg_score,
                    "trend": trend,
                    "recent_scores": scores[-5:]  # Last 5 scores
                }
            else:
                return {
                    "previous_attempts": 0,
                    "average_score": 0.0,
                    "trend": "new_topic"
                }
        
        except Exception as e:
            self.logger.error("Error retrieving topic history", extra={
                "error": str(e),
                "student_id": student_id,
                "topic": topic
            })
            return {
                "previous_attempts": 0,
                "average_score": 0.0,
                "trend": "unknown"
            }
    
    def _calculate_trend(self, scores: List[float]) -> str:
        """
        Calculate performance trend from score history.
        
        Args:
            scores: List of quiz scores (chronological order)
        
        Returns:
            Trend description: "improving", "stable", "declining", "mastered"
        """
        if len(scores) < 2:
            return "insufficient_data"
        
        # Simple linear regression slope
        n = len(scores)
        x = list(range(n))
        y = scores
        
        x_mean = sum(x) / n
        y_mean = sum(y) / n
        
        numerator = sum((x[i] - x_mean) * (y[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            slope = 0
        else:
            slope = numerator / denominator
        
        # Interpret slope
        if y_mean > 0.85:
            return "mastered"
        elif slope > 0.05:
            return "improving"
        elif slope < -0.05:
            return "declining"
        else:
            return "stable"
    
    def _get_recommendation_from_history(self, history: Dict[str, Any]) -> str:
        """
        Generate recommendation based on topic history.
        
        Args:
            history: Topic performance history
        
        Returns:
            Recommendation string
        """
        trend = history.get("trend", "new_topic")
        avg_score = history.get("average_score", 0.0)
        
        if trend == "mastered":
            return "Student has mastered this topic - can move to more advanced content"
        elif trend == "improving":
            return "Student is making good progress - continue with current approach"
        elif trend == "declining":
            return "Student needs review - consider different teaching method"
        elif trend == "struggling":
            return "Focus on fundamentals - break into smaller concepts"
        elif avg_score < 0.6:
            return "Needs more practice - provide additional examples"
        else:
            return "Continue with standard teaching approach"
    
    async def _retrieve_past_performance(self, student_id: str) -> Dict[str, Any]:
        """
        Retrieve overall past performance from memory.
        
        Args:
            student_id: Student identifier
        
        Returns:
            Overall performance metrics
        """
        try:
            memories = await self.memory_service.search_memory(
                query=f"student_id:{student_id}",
                user_id=student_id,
                top_k=50
            )
            
            # Aggregate all quiz scores
            all_scores = []
            topics = set()
            
            for memory in memories:
                if "quiz_score" in memory:
                    all_scores.append(memory["quiz_score"])
                if "topic" in memory:
                    topics.add(memory["topic"])
            
            return {
                "total_quizzes": len(all_scores),
                "average_score": sum(all_scores) / len(all_scores) if all_scores else 0.0,
                "topics_studied": len(topics),
                "recent_scores": all_scores[-10:] if all_scores else []
            }
        
        except Exception as e:
            self.logger.error("Error retrieving past performance", extra={
                "error": str(e),
                "student_id": student_id
            })
            return {
                "total_quizzes": 0,
                "average_score": 0.0,
                "topics_studied": 0
            }
    
    def _calculate_metrics(
        self,
        current_score: float,
        past_performance: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Calculate progress metrics.
        
        Args:
            current_score: Most recent quiz score
            past_performance: Historical performance data
        
        Returns:
            Calculated metrics
        """
        total_quizzes = past_performance.get("total_quizzes", 0) + 1
        
        # Calculate new average
        old_avg = past_performance.get("average_score", 0.0)
        old_total = past_performance.get("total_quizzes", 0)
        
        if old_total > 0:
            new_avg = ((old_avg * old_total) + current_score) / total_quizzes
        else:
            new_avg = current_score
        
        # Determine trend
        recent_scores = past_performance.get("recent_scores", []) + [current_score]
        trend = self._calculate_trend(recent_scores[-10:])
        
        return {
            "total_quizzes": total_quizzes,
            "overall_average": new_avg,
            "topics_studied": past_performance.get("topics_studied", 1),
            "trend": trend,
            "improvement": new_avg - old_avg if old_total > 0 else 0.0
        }
    
    async def _update_memory(
        self,
        student_id: str,
        topic: str,
        score: float,
        metrics: Dict[str, Any]
    ):
        """
        Update long-term memory with new performance data.
        
        Args:
            student_id: Student identifier
            topic: Topic quizzed on
            score: Quiz score
            metrics: Calculated metrics
        """
        try:
            await self.memory_service.add_memory({
                "student_id": student_id,
                "topic": topic,
                "quiz_score": score,
                "timestamp": datetime.utcnow().isoformat(),
                "overall_average": metrics["overall_average"],
                "total_quizzes": metrics["total_quizzes"]
            })
            
            self.logger.info("Memory updated", extra={
                "student_id": student_id,
                "topic": topic
            })
        
        except Exception as e:
            self.logger.error("Failed to update memory", extra={
                "error": str(e),
                "student_id": student_id
            })


# Example usage
async def example_usage():
    """
    Demonstrate ProgressTrackerAgent usage.
    """
    progress = ProgressTrackerAgent(
        model="gemini-2.0-flash",
        analytics_tool=None,
        memory_service=None,
        logger=None
    )
    
    # Example: Analyze topic history
    print("Example: Analyze Topic History")
    analysis = await progress.analyze_topic_history(
        topic="quadratic_equations",
        student_context={
            "student_id": "student_123",
            "mastered_topics": ["linear_equations"],
            "struggling_areas": ["word_problems"]
        }
    )
    
    print(f"Analysis: {analysis['analysis']}")
    print(f"Recommendation: {analysis['recommendation']}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())
