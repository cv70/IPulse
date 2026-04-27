"""Pipeline context - the data object that flows through all pipeline stages."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class PipelineError:
    """Represents an error that occurred during pipeline execution."""

    stage: str
    message: str
    recoverable: bool = True
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class PublishResult:
    """Result of publishing content to a platform."""

    platform: str
    post_id: str
    url: str
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "success"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoredTopic:
    """A topic with a relevance score."""

    source: str
    source_id: str
    title: str
    url: str | None = None
    summary: str | None = None
    heat_score: float = 0.0
    relevance_score: float = 0.0
    raw_metadata: dict[str, Any] = field(default_factory=dict)
    topic_id: int | None = None  # Database ID, set after insertion


@dataclass
class PipelineContext:
    """Context object that flows through all pipeline stages.

    Each stage reads what it needs from the context and writes its outputs back.
    The context is persisted after each stage for crash recovery.
    """

    # Identity
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    persona: str = "tech_ai"

    # Discovery stage outputs
    raw_topics: list[dict[str, Any]] = field(default_factory=list)
    scored_topics: list[ScoredTopic] = field(default_factory=list)

    # Selection stage outputs
    selected_topic: ScoredTopic | None = None

    # Generation stage outputs
    draft_content: str | None = None
    draft_metadata: dict[str, Any] = field(default_factory=dict)

    # Adaptation stage outputs
    adaptations: dict[str, str] = field(default_factory=dict)  # platform -> content

    # Quality stage outputs
    quality_score: float = 0.0
    quality_passed: bool = False
    quality_issues: list[str] = field(default_factory=list)

    # Publishing stage outputs
    published: dict[str, PublishResult] = field(default_factory=dict)

    # Content database ID (set after insertion)
    content_id: int | None = None

    # Error tracking
    errors: list[PipelineError] = field(default_factory=list)
    stages_completed: list[str] = field(default_factory=list)

    def add_error(self, stage: str, message: str, recoverable: bool = True, **details: Any) -> None:
        """Add an error to the context."""
        self.errors.append(PipelineError(stage, message, recoverable, details))
        # Also log it
        from ipulse.utils.logging import get_logger
        logger = get_logger("pipeline.context")
        log_fn = logger.warning if recoverable else logger.error
        log_fn(f"[{stage}] {message}", extra={"run_id": self.run_id, "stage": stage})

    def mark_stage_complete(self, stage: str) -> None:
        """Mark a stage as completed."""
        if stage not in self.stages_completed:
            self.stages_completed.append(stage)

    def to_snapshot(self) -> dict[str, Any]:
        """Convert context to a serializable snapshot for storage."""
        return {
            "run_id": self.run_id,
            "timestamp": self.timestamp.isoformat(),
            "persona": self.persona,
            "stages_completed": self.stages_completed,
            "errors": [
                {
                    "stage": e.stage,
                    "message": e.message,
                    "recoverable": e.recoverable,
                    "details": e.details,
                }
                for e in self.errors
            ],
            "selected_topic": (
                {
                    "source": self.selected_topic.source,
                    "source_id": self.selected_topic.source_id,
                    "title": self.selected_topic.title,
                }
                if self.selected_topic
                else None
            ),
            "content_id": self.content_id,
            "draft_content": self.draft_content,
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> PipelineContext:
        """Reconstruct a context from a snapshot."""
        ctx = cls(
            run_id=data["run_id"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            persona=data["persona"],
            stages_completed=data.get("stages_completed", []),
            content_id=data.get("content_id"),
            draft_content=data.get("draft_content"),
        )
        for err_data in data.get("errors", []):
            ctx.errors.append(PipelineError(**err_data))
        return ctx
