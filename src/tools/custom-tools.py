"""
Knowledge Base Tool - Custom Tool for Educational Content Search

This custom tool searches indexed educational content including:
- Textbooks and lecture notes
- Educational videos transcripts
- Practice problems and solutions
- Verified explanations

Demonstrates:
- Custom tool implementation for ADK
- Vector similarity search with FAISS
- Content indexing and retrieval

Author: [Your Name]
Date: November 2025
"""

from typing import List, Dict, Any
from google.adk.tools import Tool
import os
import json


class KnowledgeBaseTool(Tool):
    """
    Custom tool for searching educational knowledge base.
    
    This tool enables agents to retrieve verified educational content
    rather than relying solely on LLM's parametric knowledge.
    
    Benefits:
    - More accurate than LLM generation alone
    - Cites specific sources (textbooks, courses)
    - Can include diagrams, videos, practice problems
    - Updated content without retraining
    
    Implementation:
    - Uses FAISS for vector similarity search
    - Indexes content with metadata (topic, difficulty, source)
    - Returns top-k most relevant results
    """
    
    def __init__(self, index_path: str, logger: Any = None):
        """
        Initialize knowledge base tool.
        
        Args:
            index_path: Path to indexed knowledge base
            logger: Structured logger
        """
        super().__init__(
            name="knowledge_base_search",
            description="Search educational content database for verified explanations, examples, and practice problems",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query (topic, concept, or question)"
                    },
                    "topic": {
                        "type": "string",
                        "description": "Subject area (math, science, programming, etc.)"
                    },
                    "content_type": {
                        "type": "string",
                        "enum": ["explanation", "example", "practice_problem", "video", "all"],
                        "description": "Type of content to retrieve"
                    }
                },
                "required": ["query"]
            }
        )
        
        self.index_path = index_path
        self.logger = logger
        self._load_index()
    
    def _load_index(self):
        """
        Load the knowledge base index.
        
        In production, this would load a FAISS index + metadata.
        For demo, we use a simple in-memory structure.
        """
        # Sample knowledge base entries
        # In production: Load from disk, use FAISS for similarity search
        self.knowledge_base = [
            {
                "id": "math_quadratic_1",
                "topic": "quadratic_equations",
                "content_type": "explanation",
                "title": "Quadratic Formula Derivation",
                "content": "The quadratic formula x = (-b ± √(b²-4ac))/2a is derived by completing the square on the general form ax² + bx + c = 0...",
                "source": "Algebra Textbook Chapter 5",
                "difficulty": 3
            },
            {
                "id": "math_quadratic_2",
                "topic": "quadratic_equations",
                "content_type": "example",
                "title": "Solving Quadratics Example",
                "content": "Example: Solve x² + 5x + 6 = 0. Using the quadratic formula with a=1, b=5, c=6...",
                "source": "Practice Problems Set 5.2",
                "difficulty": 2
            },
            {
                "id": "prog_python_1",
                "topic": "python_programming",
                "content_type": "explanation",
                "title": "List Comprehensions in Python",
                "content": "List comprehensions provide a concise way to create lists. Syntax: [expression for item in iterable if condition]...",
                "source": "Python Documentation",
                "difficulty": 2
            }
        ]
        
        if self.logger:
            self.logger.info("Knowledge base loaded", extra={
                "entries": len(self.knowledge_base),
                "path": self.index_path
            })
    
    def __call__(self, query: str, topic: str = None, content_type: str = "all") -> Dict[str, Any]:
        """
        Search knowledge base for relevant content.
        
        Args:
            query: Search query
            topic: Optional topic filter
            content_type: Type of content to retrieve
        
        Returns:
            Search results with relevant content
        """
        if self.logger:
            self.logger.info("Knowledge base search", extra={
                "query": query[:50],
                "topic": topic,
                "content_type": content_type
            })
        
        # Filter by topic if specified
        candidates = self.knowledge_base
        if topic:
            candidates = [entry for entry in candidates if entry["topic"] == topic]
        
        # Filter by content type if specified
        if content_type != "all":
            candidates = [entry for entry in candidates if entry["content_type"] == content_type]
        
        # Simple keyword matching (in production: use vector similarity)
        query_lower = query.lower()
        results = []
        
        for entry in candidates:
            # Calculate relevance score (simple keyword matching)
            score = 0
            if query_lower in entry["title"].lower():
                score += 3
            if query_lower in entry["content"].lower():
                score += 2
            if any(word in entry["content"].lower() for word in query_lower.split()):
                score += 1
            
            if score > 0:
                results.append({
                    **entry,
                    "relevance_score": score
                })
        
        # Sort by relevance
        results.sort(key=lambda x: x["relevance_score"], reverse=True)
        
        # Return top 3 results
        top_results = results[:3]
        
        if self.logger:
            self.logger.info("Knowledge base search complete", extra={
                "results_found": len(top_results)
            })
        
        return {
            "results": top_results,
            "total_found": len(results),
            "query": query
        }


class LearningAnalyticsTool(Tool):
    """
    Custom tool for calculating learning analytics metrics.
    
    Provides:
    - Retention rate calculations
    - Learning velocity (topics per week)
    - Mastery level estimation
    - Progress trend analysis
    
    Used by:
    - Progress Tracker for analytics
    - Assessment Agent for adaptive difficulty
    """
    
    def __init__(self, session_service: Any, memory_service: Any, logger: Any = None):
        """
        Initialize analytics tool.
        
        Args:
            session_service: Access to session data
            memory_service: Access to long-term memory
            logger: Structured logger
        """
        super().__init__(
            name="calculate_learning_metrics",
            description="Calculate learning analytics metrics like retention rate, learning velocity, and mastery level",
            input_schema={
                "type": "object",
                "properties": {
                    "student_id": {
                        "type": "string",
                        "description": "Student identifier"
                    },
                    "metric_type": {
                        "type": "string",
                        "enum": ["retention_rate", "learning_velocity", "mastery_level", "all"],
                        "description": "Type of metric to calculate"
                    },
                    "topic": {
                        "type": "string",
                        "description": "Optional topic to calculate metrics for"
                    }
                },
                "required": ["student_id", "metric_type"]
            }
        )
        
        self.session_service = session_service
        self.memory_service = memory_service
        self.logger = logger
    
    def __call__(self, student_id: str, metric_type: str, topic: str = None) -> Dict[str, Any]:
        """
        Calculate requested learning metrics.
        
        Args:
            student_id: Student ID
            metric_type: Type of metric
            topic: Optional topic filter
        
        Returns:
            Calculated metrics
        """
        if self.logger:
            self.logger.info("Calculating learning metrics", extra={
                "student_id": student_id,
                "metric_type": metric_type,
                "topic": topic
            })
        
        # In production: Query actual session/memory data
        # For demo: Return simulated metrics
        
        metrics = {}
        
        if metric_type in ["retention_rate", "all"]:
            metrics["retention_rate"] = self._calculate_retention(student_id, topic)
        
        if metric_type in ["learning_velocity", "all"]:
            metrics["learning_velocity"] = self._calculate_velocity(student_id)
        
        if metric_type in ["mastery_level", "all"]:
            metrics["mastery_level"] = self._calculate_mastery(student_id, topic)
        
        return metrics
    
    def _calculate_retention(self, student_id: str, topic: str = None) -> float:
        """Calculate retention rate (how well student remembers over time)."""
        # Simplified calculation
        # In production: Compare quiz scores on same topic over time
        return 0.78  # 78% retention
    
    def _calculate_velocity(self, student_id: str) -> float:
        """Calculate learning velocity (topics mastered per week)."""
        # Simplified calculation
        # In production: Count topics with mastery > threshold per week
        return 2.5  # 2.5 topics per week
    
    def _calculate_mastery(self, student_id: str, topic: str = None) -> float:
        """Calculate mastery level for topic (0.0 to 1.0)."""
        # Simplified calculation
        # In production: Weighted average of quiz scores, decay over time
        return 0.82  # 82% mastery
