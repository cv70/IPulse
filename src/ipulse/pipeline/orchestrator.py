"""Pipeline orchestrator - wires all stages together."""
from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from ipulse.pipeline.context import PipelineContext, ScoredTopic
from ipulse.pipeline.stages import PipelineStage, StageAbort
from ipulse.utils.logging import get_logger

if TYPE_CHECKING:
    from ipulse.config import Config
    from ipulse.models.factory import ModelFactory
    from ipulse.state.repository import Repository

logger = get_logger("orchestrator")


class ContentPipelineOrchestrator:
    """Orchestrates the content pipeline through all stages.

    The pipeline runs:
    1. Discovery - fetch topics from sources
    2. Ranking - score and select the best topic
    3. Generation - generate draft content
    4. Adaptation - adapt content for target platform
    5. Quality Gate - validate content
    6. Publishing - publish to platform
    """

    def __init__(
        self,
        stages: list[PipelineStage],
        config: Config,
        model_factory: ModelFactory,
        repository: Repository,
        dry_run: bool = False,
    ):
        self.stages = stages
        self.config = config
        self.model_factory = model_factory
        self.repository = repository
        self.dry_run = dry_run

    async def run(self, context: PipelineContext) -> PipelineContext:
        """Run the full pipeline.

        Args:
            context: Initial pipeline context with persona set

        Returns:
            The completed context with all outputs populated
        """
        logger.info(
            f"Starting pipeline run {context.run_id} for persona '{context.persona}'",
            extra={"run_id": context.run_id, "persona": context.persona},
        )

        # Record run start
        self.repository.start_run(context.run_id, context.persona)

        for stage in self.stages:
            stage_name = stage.name
            logger.info(f"Starting stage: {stage_name}", extra={"run_id": context.run_id})

            try:
                context = await stage.execute(context)
                context.mark_stage_complete(stage_name)

                # Checkpoint after each stage
                self._checkpoint(context)

                logger.info(
                    f"Completed stage: {stage_name}",
                    extra={"run_id": context.run_id, "stage": stage_name},
                )

            except StageAbort as e:
                logger.error(
                    f"Pipeline aborted at stage {stage_name}: {e.reason}",
                    extra={"run_id": context.run_id, "stage": stage_name},
                )
                context.add_error(stage_name, e.reason, recoverable=False)
                break

            except Exception as e:
                logger.error(
                    f"Stage {stage_name} failed: {e}",
                    extra={"run_id": context.run_id, "stage": stage_name},
                )
                context.add_error(stage_name, str(e), recoverable=True)
                # Continue to next stage on recoverable errors

        # Record run completion
        status = "COMPLETED" if not context.errors or all(e.recoverable for e in context.errors) else "FAILED"
        self.repository.complete_run(
            context.run_id,
            status,
            context.stages_completed,
            [{"stage": e.stage, "message": e.message} for e in context.errors],
            context.to_snapshot(),
        )

        logger.info(
            f"Pipeline run {context.run_id} finished with status: {status}",
            extra={"run_id": context.run_id},
        )

        return context

    def _checkpoint(self, context: PipelineContext) -> None:
        """Persist pipeline context after each stage for crash recovery."""
        try:
            self.repository.complete_run(
                context.run_id,
                "RUNNING",  # Still running
                context.stages_completed,
                [{"stage": e.stage, "message": e.message} for e in context.errors],
                context.to_snapshot(),
            )
        except Exception as e:
            logger.warning(f"Failed to checkpoint pipeline state: {e}")


class DiscoveryStage(PipelineStage):
    """Stage 1: Discover topics from configured sources."""

    def __init__(self, aggregator: Any, repository: Repository | None = None):
        self.aggregator = aggregator
        self.repository = repository

    @property
    def name(self) -> str:
        return "discovery"

    async def execute(self, context: PipelineContext) -> PipelineContext:
        from ipulse.pipeline.context import ScoredTopic

        topics = await self.aggregator.fetch_and_store(limit_per_source=30)

        if not topics:
            from ipulse.pipeline.stages import StageSkip
            raise StageSkip("No topics discovered")

        context.scored_topics = topics
        return context


class RankingStage(PipelineStage):
    """Stage 2: Rank topics and select the best one."""

    def __init__(self, content_generator: Any, persona: dict[str, Any]):
        self.content_generator = content_generator
        self.persona = persona

    @property
    def name(self) -> str:
        return "ranking"

    async def execute(self, context: PipelineContext) -> PipelineContext:
        from ipulse.pipeline.context import ScoredTopic

        if not context.scored_topics:
            from ipulse.pipeline.stages import StageSkip
            raise StageSkip("No topics available for ranking")

        # Use LLM to rank topics
        topic_dicts = [
            {
                "title": t.title,
                "url": t.url,
                "source": t.source,
                "heat_score": t.heat_score,
            }
            for t in context.scored_topics
        ]

        try:
            ranked = await self.content_generator.rank_topics(topic_dicts, self.persona)
        except Exception as e:
            logger.warning(f"LLM ranking failed, using heat score fallback: {e}")
            ranked = [
                {"title": t.title, "score": t.heat_score * 10, "reasoning": "Fallback"}
                for t in context.scored_topics
            ]

        # Re-score topics with LLM scores
        title_to_score = {r["title"]: r["score"] for r in ranked}

        for topic in context.scored_topics:
            if topic.title in title_to_score:
                topic.relevance_score = title_to_score[topic.title] / 10.0

        # Sort by relevance score
        context.scored_topics.sort(key=lambda x: x.relevance_score, reverse=True)

        # Select top topic
        context.selected_topic = context.scored_topics[0]

        logger.info(
            f"Selected topic: {context.selected_topic.title[:50]}... (score={context.selected_topic.relevance_score:.2f})"
        )

        return context


class GenerationStage(PipelineStage):
    """Stage 3: Generate draft content from selected topic."""

    def __init__(self, content_generator: Any, persona: dict[str, Any]):
        self.content_generator = content_generator
        self.persona = persona

    @property
    def name(self) -> str:
        return "generation"

    async def execute(self, context: PipelineContext) -> PipelineContext:
        if not context.selected_topic:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("No topic selected for generation")

        topic = context.selected_topic

        # Generate tweet content
        content, metadata = await self.content_generator.generate_tweet(topic, self.persona)
        context.draft_content = content
        context.draft_metadata = metadata

        logger.info(
            f"Generated content ({len(content)} chars): {content[:50]}...",
            extra={"run_id": context.run_id},
        )

        return context


class AdaptationStage(PipelineStage):
    """Stage 4: Adapt content for target platforms."""

    def __init__(self, adapters: dict[str, Any]):
        self.adapters = adapters  # platform_name -> adapter

    @property
    def name(self) -> str:
        return "adaptation"

    async def execute(self, context: PipelineContext) -> PipelineContext:
        if not context.draft_content:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("No draft content to adapt")

        if not context.selected_topic:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("No topic selected")

        for platform_name, adapter in self.adapters.items():
            adapted = adapter.adapt(
                draft_content=context.draft_content,
                topic_title=context.selected_topic.title,
                topic_url=context.selected_topic.url,
            )

            # Validate
            valid, error = adapter.validate(adapted)
            if not valid:
                logger.warning(f"Adaptation for {platform_name} failed validation: {error}")
                continue

            context.adaptations[platform_name] = adapted
            logger.info(f"Adapted content for {platform_name}: {adapted[:50]}...")

        if not context.adaptations:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("No valid adaptations produced")

        return context


class QualityGateStage(PipelineStage):
    """Stage 5: Quality gate validation."""

    def __init__(self, quality_gate: Any, repository: Repository):
        self.quality_gate = quality_gate
        self.repository = repository

    @property
    def name(self) -> str:
        return "quality_gate"

    async def execute(self, context: PipelineContext) -> PipelineContext:
        if not context.adaptations:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("No adaptations to quality check")

        # Check each adaptation
        for platform, content in list(context.adaptations.items()):
            # Check similarity against recent content
            if self.repository.check_content_similarity(content, context.persona):
                context.add_error(
                    self.name,
                    f"Content too similar to recent posts on {platform}",
                    recoverable=False,
                )
                # Remove the similar content
                del context.adaptations[platform]
                continue

            # Run quality gate
            passed, score, issues = await self.quality_gate.check(content, context)
            context.quality_score = score

            if not passed:
                context.quality_issues.extend(issues)
                context.add_error(
                    self.name,
                    f"{platform} quality check failed: {', '.join(issues)}",
                    recoverable=False,
                )
                del context.adaptations[platform]

        if not context.adaptations:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("All adaptations failed quality gate")

        context.quality_passed = True
        return context


class PublishingStage(PipelineStage):
    """Stage 6: Publish to configured platforms."""

    def __init__(
        self,
        platforms: dict[str, Any],  # platform_name -> platform_instance
        repository: Repository,
        dry_run: bool = False,
    ):
        self.platforms = platforms
        self.repository = repository
        self.dry_run = dry_run

    @property
    def name(self) -> str:
        return "publishing"

    async def execute(self, context: PipelineContext) -> PipelineContext:
        if not context.adaptations:
            from ipulse.pipeline.stages import StageAbort
            raise StageAbort("No content to publish")

        if context.dry_run:
            logger.info("Dry run mode - skipping actual publishing")
            for platform_name in context.adaptations:
                from ipulse.pipeline.context import PublishResult
                context.published[platform_name] = PublishResult(
                    platform=platform_name,
                    post_id="dry_run",
                    url="dry_run://" + platform_name,
                    status="dry_run",
                )
            return context

        for platform_name, content in context.adaptations.items():
            platform = self.platforms.get(platform_name)
            if not platform:
                logger.warning(f"Platform {platform_name} not configured, skipping")
                continue

            try:
                result = await platform.publish(content)
                context.published[platform_name] = result

                # Store publication record
                if context.content_id:
                    self.repository.insert_publication(
                        content_id=context.content_id,
                        platform=platform_name,
                        platform_post_id=result.post_id,
                        platform_url=result.url,
                        status=result.status,
                        publish_metadata=result.metadata,
                    )

                logger.info(
                    f"Published to {platform_name}: {result.url}",
                    extra={"run_id": context.run_id},
                )

            except Exception as e:
                logger.error(f"Failed to publish to {platform_name}: {e}")
                context.add_error(self.name, f"Publishing to {platform_name} failed: {e}")

        return context
