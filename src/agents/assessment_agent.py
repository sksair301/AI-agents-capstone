"""
Assessment Agent - Quiz Generation and Evaluation

This agent creates personalized quizzes and evaluates student responses.
It provides:
- Adaptive quiz generation based on topic and difficulty
- Multiple question types (multiple choice, short answer, problem-solving)
- Detailed answer evaluation with constructive feedback
- Partial credit for partially correct answers

Demonstrates:
- LLM-powered agent for assessment tasks
- Tool integration (analytics for adaptive difficulty)
- Structured output generation (quiz JSON)

Author: [Your Name]
Date: November 2025
"""

from typing import Dict, Any, List
from google.adk.agents import LlmAgent
from google.adk.tools import Tool
import json


class AssessmentAgent:
    """
    Creates quizzes and evaluates student responses.
    
    Responsibilities:
    1. Generate personalized quizzes based on topic covered
    2. Adapt difficulty to student's performance level
    3. Evaluate student answers with partial credit
    4. Provide constructive feedback identifying misconceptions
    5. Track which concepts student has mastered
    
    Design Decisions:
    - Uses structured prompting to generate valid quiz JSON
    - Implements rubric-based evaluation for consistency
    - Provides actionable feedback (not just "wrong")
    - Difficulty scales from 1 (basic recall) to 5 (advanced application)
    """
    
    def __init__(self, model: str, analytics_tool: Tool, logger: Any):
        """
        Initialize Assessment Agent.
        
        Args:
            model: LLM model name (e.g., "gemini-2.0-flash")
            analytics_tool: Custom tool for student performance analytics
            logger: Structured logger
        """
        self.logger = logger
        self.model_name = model
        
        # Build instruction for quiz generation and evaluation
        instruction = self._build_instruction()
        
        # Initialize LLM agent
        # Analytics tool helps adapt difficulty based on student history
        self.agent = LlmAgent(
            name="AssessmentAgent",
            model=model,
            instruction=instruction,
            tools=[analytics_tool] if analytics_tool else []
        )
        
        self.logger.info("AssessmentAgent initialized", extra={
            "model": model,
            "tools": ["LearningAnalytics"] if analytics_tool else []
        })
    
    def _build_instruction(self) -> str:
        """
        Instruction for quiz generation and answer evaluation.
        
        Guides the LLM to:
        - Create balanced quizzes (mix of difficulty)
        - Include multiple question types
        - Write clear, unambiguous questions
        - Evaluate answers fairly with partial credit
        - Identify specific misconceptions
        
        Returns:
            Instruction string
        """
        return """You are an expert educational assessor who creates fair, effective quizzes.

QUIZ GENERATION PRINCIPLES:
1. **Bloom's Taxonomy**: Questions should test different cognitive levels
   - Remembering (recall facts)
   - Understanding (explain concepts)
   - Applying (use in new situations)
   - Analyzing (break down and relate)
   
2. **Question Types Mix**:
   - Multiple Choice: Quick assessment, clear right/wrong
   - Short Answer: Tests understanding beyond memorization
   - Problem-Solving: Tests application skills
   - Real-World Application: Tests transfer of knowledge

3. **Difficulty Scaling** (1-5):
   - Level 1: Basic recall, definitions
   - Level 2: Simple application, one-step problems
   - Level 3: Multi-step problems, conceptual understanding
   - Level 4: Complex application, analysis required
   - Level 5: Synthesis, advanced problem-solving

4. **Fair Assessment**:
   - Questions are clear and unambiguous
   - Only test material that was taught
   - Provide adequate information to answer
   - Avoid trick questions

QUIZ FORMAT (return as JSON):
{
  "topic": "topic_name",
  "difficulty": 1-5,
  "questions": [
    {
      "id": 1,
      "type": "multiple_choice" | "short_answer" | "problem_solving",
      "question": "Question text",
      "options": ["A", "B", "C", "D"],  // Only for multiple choice
      "correct_answer": "Expected answer",
      "rubric": "How to evaluate this answer",
      "points": 1.0
    }
  ]
}

ANSWER EVALUATION PRINCIPLES:
1. **Partial Credit**: Award points for partially correct answers
   - Correct method but calculation error: 70-80%
   - Right idea but incomplete: 50-60%
   - Misconception but some understanding: 20-40%

2. **Identify Misconceptions**: Don't just mark wrong - explain WHY
   - "You confused X with Y"
   - "You're close, but missed that Z"
   - "Your approach would work if..."

3. **Constructive Feedback**: Guide improvement
   - Point out what they got right
   - Explain the error clearly
   - Provide hint for improvement (not full answer)

4. **Encourage Learning**: Assessment is for learning, not just grading
   - Positive tone even for incorrect answers
   - Focus on understanding, not just points

EVALUATION OUTPUT FORMAT:
{
  "score": 0.0-1.0,
  "correct_parts": ["What student understood correctly"],
  "misconceptions": ["Specific errors identified"],
  "feedback": "Constructive guidance for improvement"
}"""
    
    async def create_quiz(
        self,
        topic: str,
        difficulty: int,
        num_questions: int = 5,
        student_context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Generate a personalized quiz for given topic.
        
        Args:
            topic: Subject/concept to assess (e.g., "quadratic_equations")
            difficulty: 1-5 scale (1=basic, 5=advanced)
            num_questions: Number of questions to generate
            student_context: Student profile for personalization
        
        Returns:
            Dictionary with:
                - quiz: Generated quiz object with questions
                - metadata: Generation info (time, difficulty, topic)
        
        Example:
            quiz_result = await assessment.create_quiz(
                topic="quadratic_equations",
                difficulty=3,
                num_questions=5,
                student_context={"student_id": "123", "learning_style": "visual"}
            )
        """
        self.logger.info("Generating quiz", extra={
            "topic": topic,
            "difficulty": difficulty,
            "num_questions": num_questions,
            "student_id": student_context.get("student_id") if student_context else None
        })
        
        # Build quiz generation prompt
        prompt = self._build_quiz_prompt(topic, difficulty, num_questions, student_context)
        
        # Generate quiz using LLM
        response = await self.agent.run_async(user_message=prompt)
        
        # Parse quiz JSON from response
        quiz = self._parse_quiz_response(response.text)
        
        # Validate quiz structure
        quiz = self._validate_quiz(quiz, num_questions)
        
        self.logger.info("Quiz generated", extra={
            "topic": topic,
            "questions_created": len(quiz.get("questions", [])),
            "difficulty": difficulty
        })
        
        return {
            "quiz": quiz,
            "metadata": {
                "topic": topic,
                "difficulty": difficulty,
                "num_questions": len(quiz.get("questions", []))
            }
        }
    
    def _build_quiz_prompt(
        self,
        topic: str,
        difficulty: int,
        num_questions: int,
        student_context: Dict[str, Any]
    ) -> str:
        """
        Build detailed prompt for quiz generation.
        
        Includes:
        - Topic and difficulty specifications
        - Number and types of questions
        - Student learning style for question formatting
        - Example quiz structure
        
        Args:
            topic: Topic to quiz on
            difficulty: Difficulty level
            num_questions: Number of questions
            student_context: Student profile
        
        Returns:
            Formatted prompt string
        """
        # Format topic name for readability
        topic_display = topic.replace('_', ' ').title()
        
        # Determine question type distribution
        # Mix of multiple choice, short answer, and problem-solving
        mc_count = num_questions // 2  # Half multiple choice
        sa_count = num_questions // 3  # Third short answer
        ps_count = num_questions - mc_count - sa_count  # Rest problem-solving
        
        prompt = f"""Create a {num_questions}-question quiz on {topic_display} at difficulty level {difficulty}/5.

REQUIREMENTS:
- {mc_count} Multiple Choice questions
- {sa_count} Short Answer questions  
- {ps_count} Problem-Solving questions

DIFFICULTY LEVEL {difficulty} GUIDELINES:
"""
        
        # Add difficulty-specific guidance
        if difficulty == 1:
            prompt += "- Focus on basic definitions and recall\n- One-step problems only\n- Clear, straightforward questions"
        elif difficulty == 2:
            prompt += "- Simple application of concepts\n- Two-step problems\n- Mix of recall and understanding"
        elif difficulty == 3:
            prompt += "- Multi-step problems\n- Conceptual understanding required\n- Some analysis needed"
        elif difficulty == 4:
            prompt += "- Complex application\n- Requires synthesis of multiple concepts\n- Real-world scenarios"
        else:  # difficulty == 5
            prompt += "- Advanced problem-solving\n- Novel situations\n- Deep understanding required"
        
        # Add learning style hint if available
        if student_context and student_context.get("learning_style") == "visual":
            prompt += "\n\nNOTE: Student is a visual learner - include questions about graphs, diagrams, or visual patterns where appropriate."
        
        prompt += """

Return the quiz in this EXACT JSON format:
{
  "topic": "topic_name",
  "difficulty": difficulty_level,
  "questions": [
    {
      "id": 1,
      "type": "multiple_choice",
      "question": "What is...?",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "correct_answer": "B",
      "rubric": "Correct answer is B because...",
      "points": 1.0
    }
  ]
}

Generate the quiz now:"""
        
        return prompt
    
    def _parse_quiz_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse quiz JSON from LLM response.
        
        Handles:
        - Extracting JSON from markdown code blocks
        - Validating JSON structure
        - Providing default structure if parsing fails
        
        Args:
            response_text: Raw LLM response
        
        Returns:
            Parsed quiz dictionary
        """
        try:
            # Try to extract JSON from code block if present
            if "```json" in response_text:
                json_start = response_text.find("```json") + 7
                json_end = response_text.find("```", json_start)
                json_str = response_text[json_start:json_end].strip()
            elif "```" in response_text:
                json_start = response_text.find("```") + 3
                json_end = response_text.find("```", json_start)
                json_str = response_text[json_start:json_end].strip()
            else:
                json_str = response_text.strip()
            
            # Parse JSON
            quiz = json.loads(json_str)
            return quiz
            
        except json.JSONDecodeError as e:
            self.logger.error("Failed to parse quiz JSON", extra={
                "error": str(e),
                "response_preview": response_text[:200]
            })
            
            # Return minimal valid structure
            return {
                "topic": "unknown",
                "difficulty": 3,
                "questions": []
            }
    
    def _validate_quiz(self, quiz: Dict[str, Any], expected_count: int) -> Dict[str, Any]:
        """
        Validate and fix quiz structure.
        
        Ensures:
        - Required fields present
        - Correct number of questions
        - Each question has necessary fields
        
        Args:
            quiz: Parsed quiz dictionary
            expected_count: Expected number of questions
        
        Returns:
            Validated/fixed quiz
        """
        # Ensure required top-level fields
        if "topic" not in quiz:
            quiz["topic"] = "unknown"
        if "difficulty" not in quiz:
            quiz["difficulty"] = 3
        if "questions" not in quiz or not isinstance(quiz["questions"], list):
            quiz["questions"] = []
        
        # Validate each question
        valid_questions = []
        for q in quiz["questions"]:
            if all(k in q for k in ["id", "type", "question", "correct_answer"]):
                # Ensure points field
                if "points" not in q:
                    q["points"] = 1.0
                # Ensure rubric field
                if "rubric" not in q:
                    q["rubric"] = f"Correct answer is: {q['correct_answer']}"
                valid_questions.append(q)
        
        quiz["questions"] = valid_questions[:expected_count]  # Limit to expected count
        
        return quiz
    
    async def evaluate_answer(
        self,
        question: str,
        student_answer: str,
        correct_answer: str,
        rubric: str = ""
    ) -> Dict[str, Any]:
        """
        Evaluate student answer with detailed feedback.
        
        Uses LLM to:
        - Check correctness (allows partial credit)
        - Identify specific misconceptions
        - Provide constructive feedback
        
        Args:
            question: The question asked
            student_answer: Student's response
            correct_answer: Expected/correct answer
            rubric: Evaluation guidelines
        
        Returns:
            Dictionary with:
                - score: 0.0 to 1.0
                - correct_parts: What student got right
                - misconceptions: Errors identified
                - feedback: Constructive guidance
        
        Example:
            result = await assessment.evaluate_answer(
                question="Solve x² + 5x + 6 = 0",
                student_answer="x = -2 or x = -4",
                correct_answer="x = -2 or x = -3",
                rubric="Must show factoring or use quadratic formula"
            )
        """
        self.logger.info("Evaluating student answer", extra={
            "question": question[:50]
        })
        
        # Build evaluation prompt
        eval_prompt = f"""Evaluate this student answer:

QUESTION: {question}

CORRECT ANSWER: {correct_answer}

STUDENT ANSWER: {student_answer}

RUBRIC: {rubric if rubric else "Standard evaluation - check for correctness and understanding"}

Provide evaluation in this JSON format:
{{
  "score": 0.0-1.0,
  "correct_parts": ["List what student understood correctly"],
  "misconceptions": ["List specific errors or misconceptions"],
  "feedback": "Constructive feedback to help student improve"
}}

Be fair and encouraging. Award partial credit for correct methods even if final answer is wrong."""
        
        # Get evaluation from LLM
        response = await self.agent.run_async(user_message=eval_prompt)
        
        # Parse evaluation
        evaluation = self._parse_evaluation_response(response.text)
        
        self.logger.info("Answer evaluated", extra={
            "score": evaluation.get("score", 0),
            "has_misconceptions": len(evaluation.get("misconceptions", [])) > 0
        })
        
        return evaluation
    
    def _parse_evaluation_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse evaluation JSON from LLM response.
        
        Args:
            response_text: Raw LLM response
        
        Returns:
            Parsed evaluation dictionary
        """
        try:
            # Extract JSON similar to quiz parsing
            if "```json" in response_text:
                json_start = response_text.find("```json") + 7
                json_end = response_text.find("```", json_start)
                json_str = response_text[json_start:json_end].strip()
            elif "```" in response_text:
                json_start = response_text.find("```") + 3
                json_end = response_text.find("```", json_start)
                json_str = response_text[json_start:json_end].strip()
            else:
                json_str = response_text.strip()
            
            evaluation = json.loads(json_str)
            
            # Validate fields
            if "score" not in evaluation:
                evaluation["score"] = 0.5  # Default to 50% if unclear
            if "feedback" not in evaluation:
                evaluation["feedback"] = "Please review the correct answer."
            
            return evaluation
            
        except json.JSONDecodeError:
            # Fallback: try to extract score from text
            self.logger.warning("Failed to parse evaluation JSON, using fallback")
            
            score = 0.5
            if "correct" in response_text.lower() or "right" in response_text.lower():
                score = 1.0
            elif "incorrect" in response_text.lower() or "wrong" in response_text.lower():
                score = 0.0
            
            return {
                "score": score,
                "correct_parts": [],
                "misconceptions": [],
                "feedback": response_text[:200]  # Use first part of response as feedback
            }


# Example usage
async def example_usage():
    """
    Demonstrate AssessmentAgent usage.
    """
    # Initialize assessment agent
    assessment = AssessmentAgent(
        model="gemini-2.0-flash",
        analytics_tool=None,
        logger=None
    )
    
    # Example 1: Generate quiz
    print("Example 1: Generate Quiz")
    quiz_result = await assessment.create_quiz(
        topic="quadratic_equations",
        difficulty=3,
        num_questions=5,
        student_context={"student_id": "123", "learning_style": "visual"}
    )
    
    print(f"Quiz Topic: {quiz_result['quiz']['topic']}")
    print(f"Difficulty: {quiz_result['quiz']['difficulty']}/5")
    print(f"Questions: {len(quiz_result['quiz']['questions'])}")
    print()
    
    # Example 2: Evaluate answer
    print("Example 2: Evaluate Answer")
    evaluation = await assessment.evaluate_answer(
        question="Solve x² + 5x + 6 = 0 using the quadratic formula",
        student_answer="x = -2 or x = -4",
        correct_answer="x = -2 or x = -3",
        rubric="Must show work using quadratic formula or factoring"
    )
    
    print(f"Score: {evaluation['score']:.0%}")
    print(f"Feedback: {evaluation['feedback']}")
    print()


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())
