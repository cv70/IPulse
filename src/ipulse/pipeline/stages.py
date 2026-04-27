"""Pipeline stage definitions and base class."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ipulse.pipeline.context import PipelineContext


class PipelineStage(ABC):
    """Abstract base class for all pipeline stages.

    Each stage transforms the PipelineContext and returns it.
    Stages are executed sequentially by the Orchestrator.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable stage name for logging."""
        ...

    @abstractmethod
    async def execute(self, context: PipelineContext) -> PipelineContext:
        """Execute the stage transformation.

        Args:
            context: The current pipeline context

        Returns:
            The transformed context (may be the same object or a new one)
        """
        ...


class StageSkip(Exception):
    """Raised by a stage to signal that it should be skipped.

    This is used when a stage determines that there's nothing to do
    (e.g., no new topics discovered).
    """

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


class StageAbort(Exception):
    """Raised by a stage to signal that the pipeline should abort.

    This is used for fatal errors that should stop the entire pipeline.
    """

    def __init__(self, reason: str, context: "PipelineContext | None" = None):
        self.reason = reason
        self.context = context
        super().__init__(reason)
