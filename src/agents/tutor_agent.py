"""
Tutor Agent - Main Educational Tutoring Agent

This agent is the primary interface for student questions. It provides:
- Adaptive explanations tailored to student's level
- Scaffolded learning (simple → complex)
- Use of examples and analogies
- Integration with knowledge base and MCP servers
- Tool selection for finding best resources

Demonstrates:
- LLM-powered agent with Gemini 2.0 Flash
- Tool use (Custom + MCP + Built-in)
- Context-aware tutoring

Author: [Your Name]
Date: November 2025
"""

from typing import Dict, Any, List, Optional
from google.adk.agents import LlmAgent
from google.adk.tools import Tool
from google.genai.types import Content, Part


class TutorAgent:
    """
    Primary tutoring agent that explains concepts and answers student questions.
    
    Responsibilities:
    1. Understand student questions and identify topics
    2. Search knowledge base for relevant educational content
    3. Generate clear, adaptive explanations at appropriate level
    4. Provide concrete examples and analogies
    5. Check for understanding with comprehension questions
    
    Design Decisions:
    - Uses Gemini 2.0 Flash for strong reasoning and tool use
    - Instruction prompt emphasizes Socratic method and scaffolding
    - Tools prioritized: Knowledge Base → MCP (Wikipedia/Educational APIs) → Google Search
    - Returns structured response with explanation, examples, and comprehension check
    """
    
    def __init__(
        self, 
        model: str,
        knowledge_base_tool: Tool,
        mcp_servers: List[Any],
        logger: Any
    ):
        """
        Initialize Tutor Agent.
        
        Args:
            model: LLM model name (e.g., "gemini-2.0-flash")
            knowledge_base_tool: Custom tool for searching educational content
            mcp_servers: List of MCP servers (Wikipedia, Educational APIs)
            logger: Structured logger for observability
        """
        self.logger = logger
        self.model_name = model
        
        # Build instruction prompt for tutoring behavior
        instruction = self._build_instruction()
        
        # Initialize LLM agent with tools
        # Tools are provided in priority order:
        # 1. Knowledge base (verified educational content)
        # 2. MCP servers (supplementary information)
        # 3. Built-in Google Search (for very recent topics)
        self.agent = LlmAgent(
            name="TutorAgent",
            model=model,
            instruction=instruction,
            tools=[knowledge_base_tool] if knowledge_base_tool else [],
            mcp_servers=mcp_servers if mcp_servers else [],
            enable_google_search=True  # Built-in tool for recent topics
        )
        
        self.logger.info("TutorAgent initialized", extra={
            "model": model,
            "tools": ["KnowledgeBase"] + [s.name for s in (mcp_servers or [])],
            "google_search": True
        })
    
    def _build_instruction(self) -> str:
        """
        Craft detailed instruction prompt for tutoring behavior.
        
        This instruction guides the LLM to:
        - Assess student's current knowledge level
        - Use Socratic method (guiding questions)
        - Provide scaffolded explanations (building on what they know)
        - Use concrete examples before abstract concepts
        - Adapt language to student's level
        - Check for understanding
        
        Design Principle: Explicit instruction is crucial for consistent behavior.
        We specify not just WHAT to do, but HOW to do it pedagogically.
        
        Returns:
            Instruction string for LLM agent
        """
        return """You are an expert tutor helping students learn effectively.

TEACHING PHILOSOPHY:
You believe every student can learn when taught at the right level with the right approach.
Your goal is understanding, not just memorization.

APPROACH:
1. **Assess Understanding**: Before teaching, ask what the student already knows
2. **Build on Prior Knowledge**: Connect new concepts to what they understand
3. **Scaffold Learning**: Break complex topics into digestible steps
4. **Use Concrete Examples**: Real-world scenarios before abstract theory
5. **Check Comprehension**: Ask questions to verify understanding
6. **Adapt Your Language**: Match the student's level (avoid jargon if they're beginners)

TOOL USAGE PRIORITY:
1. **Knowledge Base**: Search first for textbook content, verified explanations, educational videos
   - Use when: Topic is in curriculum (math, science, programming, history, language)
   - Provides: High-quality, verified educational content
   
2. **MCP Servers** (Wikipedia, Educational APIs): For supplementary information
   - Use when: Need broader context or topic overview
   - Provides: Encyclopedic knowledge, structured educational content
   
3. **Google Search**: Only for very recent topics not in knowledge base
   - Use when: Current events, latest discoveries, new technologies
   - Provides: Up-to-date information

RESPONSE FORMAT:
Keep explanations concise and structured:
- **Main Explanation**: 2-3 paragraphs maximum
- **Example**: One concrete, relatable example
- **Key Points**: Bullet list of main concepts (3-5 items)
- **Comprehension Check**: One question to verify understanding

EXAMPLE INTERACTION:
Student: "How do I solve quadratic equations?"

You: "Great question! Before we dive in, have you worked with linear equations before? [assess]

Quadratic equations are equations where the variable is squared (x²). The quadratic formula is our main tool:

x = (-b ± √(b² - 4ac)) / 2a

Let me break this down with an example: Solve x² + 5x + 6 = 0

Here, a=1, b=5, c=6. Plugging into the formula:
x = (-5 ± √(25-24)) / 2 = (-5 ± 1) / 2

So x = -2 or x = -3

**Key Points:**
- Quadratic formula works for any equation in form ax² + bx + c = 0
- The discriminant (b² - 4ac) tells us about the solutions
- ± means we get two possible answers

**Check your understanding:** If I give you x² - 7x + 12 = 0, can you identify a, b, and c?"

ADAPTIVE RETEACHING:
If the student is struggling (indicated in student_context with "reteach_mode": True):
- Try a DIFFERENT approach (visual, analogy, simpler example)
- Break down into SMALLER steps
- Use MORE concrete examples
- Simplify language further
- Focus on the specific area they're struggling with (check "previous_score")

TONE:
- Encouraging and patient
- Enthusiastic about learning
- Never condescending
- Celebrate small wins ("Great question!", "You're on the right track!")"""
    
    async def process(
        self, 
        question: str, 
        student_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Process student question and generate explanation.
        
        This is the main entry point for tutor interactions. It:
        1. Adds student context to the message
        2. Invokes LLM agent (which may use tools)
        3. Parses response into structured format
        4. Logs interaction for observability
        
        Args:
            question: Student's question or topic request
            student_context: Dictionary containing:
                - student_id: Unique identifier
                - learning_style: "visual", "auditory", "kinesthetic", "mixed"
                - mastered_topics: List of topics student knows well
                - struggling_areas: List of topics student finds difficult
                - difficulty_level: 1-5 (current appropriate level)
                - reteach_mode: Boolean (if True, student didn't understand previous explanation)
                - previous_score: Float (quiz score from previous attempt if reteaching)
        
        Returns:
            Dictionary with:
                - explanation: Main text response
                - topic: Identified topic from question
                - examples: List of examples provided
                - tools_used: List of tools the agent called
                - comprehension_check: Question to verify understanding
        
        Example Usage:
            response = await tutor.process(
                question="How do quadratic equations work?",
                student_context={
                    "student_id": "student_123",
                    "learning_style": "visual",
                    "mastered_topics": ["linear_equations"],
                    "difficulty_level": 3
                }
            )
        """
        self.logger.info("Processing student question", extra={
            "student_id": student_context.get("student_id"),
            "question": question[:100],  # Truncate for privacy
            "reteach_mode": student_context.get("reteach_mode", False)
        })
        
        # Build context-aware prompt
        # Include student profile to enable personalized tutoring
        context_prompt = self._build_context_prompt(question, student_context)
        
        # Invoke LLM agent
        # Agent will automatically use tools as needed based on question
        agent_response = await self.agent.run_async(user_message=context_prompt)
        
        # Parse response
        # Extract structured information from agent's text response
        parsed_response = self._parse_response(agent_response, question)
        
        # Log tools used (for evaluation and monitoring)
        tools_used = agent_response.metadata.get("tools_called", [])
        self.logger.info("Tutor response generated", extra={
            "student_id": student_context.get("student_id"),
            "topic": parsed_response.get("topic"),
            "tools_used": tools_used,
            "response_length": len(parsed_response.get("explanation", ""))
        })
        
        return {
            "explanation": parsed_response.get("explanation", agent_response.text),
            "topic": parsed_response.get("topic", self._extract_topic(question)),
            "examples": parsed_response.get("examples", []),
            "tools_used": tools_used,
            "comprehension_check": parsed_response.get("comprehension_check", "")
        }
    
    def _build_context_prompt(
        self, 
        question: str, 
        student_context: Dict[str, Any]
    ) -> str:
        """
        Build context-aware prompt that includes student profile.
        
        This enables personalized tutoring by giving the LLM information about:
        - What the student already knows (mastered topics)
        - What they struggle with (struggling areas)
        - Their preferred learning style
        - Current difficulty level
        - Whether this is a reteaching attempt
        
        Design Decision: We provide student context explicitly rather than
        relying on conversation history. This makes each request self-contained
        and enables better caching/optimization.
        
        Args:
            question: Student's question
            student_context: Student profile information
        
        Returns:
            Enhanced prompt with context
        """
        context_info = []
        
        # Add learning style hint
        learning_style = student_context.get("learning_style", "mixed")
        if learning_style == "visual":
            context_info.append("Student learns best with visual explanations (diagrams, graphs, examples)")
        elif learning_style == "auditory":
            context_info.append("Student learns best with verbal explanations and discussions")
        elif learning_style == "kinesthetic":
            context_info.append("Student learns best with hands-on examples and practice problems")
        
        # Add mastery information
        mastered = student_context.get("mastered_topics", [])
        if mastered:
            context_info.append(f"Student has mastered: {', '.join(mastered)}")
        
        # Add struggle areas
        struggling = student_context.get("struggling_areas", [])
        if struggling:
            context_info.append(f"Student struggles with: {', '.join(struggling)}")
        
        # Add reteaching context if applicable
        if student_context.get("reteach_mode", False):
            prev_score = student_context.get("previous_score", 0)
            context_info.append(
                f"RETEACHING NEEDED: Student scored {prev_score:.0%} on previous quiz. "
                "Use a different approach - try simpler examples or different analogies."
            )
        
        # Build final prompt
        if context_info:
            return f"""STUDENT CONTEXT:
{chr(10).join('- ' + info for info in context_info)}

STUDENT QUESTION:
{question}

Please provide an explanation tailored to this student's level and learning style."""
        else:
            return question
    
    def _parse_response(
        self, 
        agent_response: Any, 
        original_question: str
    ) -> Dict[str, Any]:
        """
        Parse agent response into structured format.
        
        Extracts:
        - Main explanation text
        - Examples mentioned
        - Topic identification
        - Comprehension check question
        
        This is a simple parser. In production, you might use more sophisticated
        NLP or instruct the LLM to return JSON.
        
        Args:
            agent_response: Response object from agent
            original_question: Original student question
        
        Returns:
            Parsed dictionary
        """
        text = agent_response.text
        
        # Extract examples (simple heuristic: look for "Example:" or numbered examples)
        examples = []
        for line in text.split('\n'):
            if 'example:' in line.lower() or line.strip().startswith(('1.', '2.', '3.')):
                examples.append(line.strip())
        
        # Extract comprehension check (usually last question with ?)
        comprehension_check = ""
        sentences = text.split('.')
        for sentence in reversed(sentences):
            if '?' in sentence:
                comprehension_check = sentence.strip() + '.'
                break
        
        # Extract topic (use metadata if available, else simple extraction)
        topic = agent_response.metadata.get("topic", self._extract_topic(original_question))
        
        return {
            "explanation": text,
            "topic": topic,
            "examples": examples[:3],  # Limit to 3 examples
            "comprehension_check": comprehension_check
        }
    
    def _extract_topic(self, question: str) -> str:
        """
        Extract topic from question using simple keyword matching.
        
        In production, you might:
        - Use the LLM to classify the topic
        - Maintain a topic taxonomy
        - Use NLP for subject extraction
        
        Args:
            question: Student question
        
        Returns:
            Topic string (e.g., "quadratic_equations", "python_programming")
        """
        question_lower = question.lower()
        
        # Math topics
        if any(word in question_lower for word in ['quadratic', 'parabola']):
            return "quadratic_equations"
        elif any(word in question_lower for word in ['linear', 'slope', 'line']):
            return "linear_equations"
        elif any(word in question_lower for word in ['derivative', 'integral', 'calculus']):
            return "calculus"
        elif any(word in question_lower for word in ['triangle', 'circle', 'geometry']):
            return "geometry"
        
        # Programming topics
        elif any(word in question_lower for word in ['python', 'list comprehension', 'function']):
            return "python_programming"
        elif any(word in question_lower for word in ['javascript', 'js', 'react']):
            return "javascript_programming"
        elif any(word in question_lower for word in ['algorithm', 'data structure']):
            return "algorithms"
        
        # Science topics
        elif any(word in question_lower for word in ['cell', 'dna', 'biology']):
            return "biology"
        elif any(word in question_lower for word in ['chemistry', 'molecule', 'reaction']):
            return "chemistry"
        elif any(word in question_lower for word in ['physics', 'force', 'motion']):
            return "physics"
        
        else:
            return "general"


# Example usage and testing
async def example_usage():
    """
    Demonstrate TutorAgent usage.
    """
    from src.tools.knowledge_base import KnowledgeBaseTool
    
    # Initialize tools (simplified for example)
    kb_tool = KnowledgeBaseTool(index_path="data/knowledge_base/", logger=None)
    
    # Initialize tutor
    tutor = TutorAgent(
        model="gemini-2.0-flash",
        knowledge_base_tool=kb_tool,
        mcp_servers=[],
        logger=None
    )
    
    # Example 1: First-time question
    response1 = await tutor.process(
        question="How do I solve quadratic equations?",
        student_context={
            "student_id": "student_123",
            "learning_style": "visual",
            "mastered_topics": ["linear_equations"],
            "difficulty_level": 3
        }
    )
    
    print("Example 1 - Initial Question:")
    print(f"Topic: {response1['topic']}")
    print(f"Explanation: {response1['explanation'][:200]}...")
    print(f"Tools Used: {response1['tools_used']}")
    print()
    
    # Example 2: Reteaching after low quiz score
    response2 = await tutor.process(
        question="I'm still confused about the discriminant",
        student_context={
            "student_id": "student_123",
            "learning_style": "visual",
            "mastered_topics": ["linear_equations"],
            "difficulty_level": 3,
            "reteach_mode": True,  # Indicates reteaching needed
            "previous_score": 0.65  # Student scored 65% on quiz
        }
    )
    
    print("Example 2 - Reteaching:")
    print(f"Explanation: {response2['explanation'][:200]}...")
    print()


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())
