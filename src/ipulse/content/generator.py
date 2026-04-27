"""Content generator using LangChain LCEL chains."""
from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from ipulse.models.factory import ModelFactory
from ipulse.utils.logging import get_logger

if TYPE_CHECKING:
    from ipulse.pipeline.context import ScoredTopic

logger = get_logger("content.generator")


class ContentGenerator:
    """Generates content using LangChain LCEL chains.

    This is the core content generation engine that uses persona-specific
    prompts to transform topics into publishable content.
    """

    def __init__(self, model_factory: ModelFactory):
        self.mf = model_factory

    async def generate_tweet(
        self,
        topic: ScoredTopic,
        persona: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        """Generate a tweet from a topic using the configured persona.

        Args:
            topic: The selected topic to write about
            persona: The persona configuration dict

        Returns:
            Tuple of (generated_content, metadata_dict)
        """
        model = self.mf.get_model("content_generation")

        system_prompt = persona.get("system_prompt", "")
        user_template = persona.get("tone_instruction", "") + "\n\n" + self._get_tweet_user_template(persona)

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", user_template),
        ])

        chain = prompt | model | StrOutputParser()

        metadata: dict[str, Any] = {
            "model": self.mf.get_model("content_generation"),
            "persona": persona.get("name", "unknown"),
        }

        try:
            result = await chain.ainvoke({
                "title": topic.title,
                "summary": topic.summary or "",
                "source": topic.url or topic.source,
                "language": persona.get("language", "en"),
            })
            metadata["success"] = True
            return result.strip(), metadata
        except Exception as e:
            logger.error(f"Content generation failed: {e}")
            metadata["success"] = False
            metadata["error"] = str(e)
            raise

    async def rank_topics(
        self,
        topics: list[dict[str, Any]],
        persona: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Score and rank discovered topics using LLM.

        Args:
            topics: List of topic dicts with title, url, heat_score, etc.
            persona: The persona configuration

        Returns:
            List of topics with added relevance_score
        """
        model = self.mf.get_model("topic_ranking")

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a content strategist. Score topics for social media relevance on a scale of 0-10. Consider: novelty, relevance to AI/tech, discussion potential, and whether it's something your audience would find valuable."),
            ("human", """Score these topics for the persona: {persona_name}
Focus area: {focus_area}

Topics (title | source | heat):
{topics_list}

Return a JSON array of objects with: title, score (0-10), reasoning (one sentence)
Sort by score descending. Return ONLY the JSON array, no markdown formatting."""),
        ])

        chain = prompt | model | StrOutputParser()

        focus_area = persona.get("focus_area", "")
        persona_name = persona.get("display_name", persona.get("name", ""))

        # Format topics for the prompt
        topics_list = "\n".join(
            f"- {t['title']} | {t.get('source', 'unknown')} | heat={t.get('heat_score', 0):.1f}"
            for t in topics[:20]
        )

        result = await chain.ainvoke({
            "persona_name": persona_name,
            "focus_area": focus_area,
            "topics_list": topics_list,
        })

        # Parse JSON result
        try:
            # Try to extract JSON from the response
            result = result.strip()
            if result.startswith("```"):
                result = result.split("```")[1]
                if result.startswith("json"):
                    result = result[4:]
                result = result.strip()

            scored = json.loads(result)
            return scored
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM ranking response: {e}. Using heat score as fallback.")
            return [
                {"title": t["title"], "score": t.get("heat_score", 0), "reasoning": "Fallback: using heat score"}
                for t in topics
            ]

    def _get_tweet_user_template(self, persona: dict[str, Any]) -> str:
        """Get the tweet user prompt template based on persona language."""
        language = persona.get("language", "en")

        if language == "zh":
            return """根据以下话题创建一条推文：

标题：{title}
摘要：{summary}
来源：{source}

要求：
- 最多270个字符（为链接留出空间）
- 专业精炼，数据驱动
- 包含1-2个相关话题标签
- 用中文写作
- 让读者想要点击链接了解更多"""
        else:
            return """Create an engaging tweet about this topic:

Title: {title}
Summary: {summary}
Source: {source}

Requirements:
- Maximum 270 characters (leave room for a link)
- Be insightful but concise. Avoid hype. Focus on significance.
- Include 1-2 relevant hashtags
- Write in English
- Do not use emoji
- The tweet should make someone want to click the link"""
