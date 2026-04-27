"""Data access layer for IPulse state."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from ipulse.state.database import Database
from ipulse.utils.logging import get_logger

logger = get_logger("repository")


class Repository:
    """Data access layer for IPulse state management."""

    def __init__(self, db: Database):
        self._db = db

    # --- Topics ---

    def insert_topic(
        self,
        source: str,
        source_id: str,
        title: str,
        url: str | None = None,
        summary: str | None = None,
        heat_score: float = 0.0,
        raw_metadata: dict[str, Any] | None = None,
    ) -> int:
        """Insert a new topic and return its ID."""
        title_hash = hashlib.sha256(title.encode()).hexdigest()
        conn = self._db.connect()
        cursor = conn.execute(
            """
            INSERT INTO topics (source, source_id, title, url, summary, heat_score, raw_metadata, title_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, source_id) DO UPDATE SET
                heat_score = excluded.heat_score,
                summary = excluded.summary,
                raw_metadata = excluded.raw_metadata
            """,
            (
                source,
                source_id,
                title,
                url,
                summary,
                heat_score,
                json.dumps(raw_metadata) if raw_metadata else None,
                title_hash,
            ),
        )
        self._db.commit()
        return cursor.lastrowid or cursor.lastrowid  # type: ignore[return-value]

    def is_duplicate_topic(self, title_hash: str, window_hours: int = 48) -> bool:
        """Check if a topic with the same title hash exists within the window."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        conn = self._db.connect()
        cursor = conn.execute(
            "SELECT 1 FROM topics WHERE title_hash = ? AND discovered_at > ? LIMIT 1",
            (title_hash, cutoff.isoformat()),
        )
        return cursor.fetchone() is not None

    def get_recent_topics(
        self,
        limit: int = 50,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get recent topics, optionally filtered by source."""
        conn = self._db.connect()
        if source:
            cursor = conn.execute(
                "SELECT * FROM topics WHERE source = ? ORDER BY discovered_at DESC LIMIT ?",
                (source, limit),
            )
        else:
            cursor = conn.execute(
                "SELECT * FROM topics ORDER BY discovered_at DESC LIMIT ?",
                (limit,),
            )
        return [dict(row) for row in cursor.fetchall()]

    def get_topics_by_status(
        self,
        status: str,
        persona: str,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Get topics that are selected for a given persona."""
        conn = self._db.connect()
        cursor = conn.execute(
            """
            SELECT t.* FROM topics t
            JOIN content c ON c.topic_id = t.id
            WHERE c.persona = ? AND c.status = ?
            ORDER BY c.created_at DESC
            LIMIT ?
            """,
            (persona, status, limit),
        )
        return [dict(row) for row in cursor.fetchall()]

    # --- Content ---

    def insert_content(
        self,
        topic_id: int,
        persona: str,
        draft_content: str | None = None,
        draft_model: str | None = None,
        draft_tokens: int | None = None,
        adaptation_type: str | None = None,
        platform: str | None = None,
        adapted_content: str | None = None,
    ) -> int:
        """Insert content record and return its ID."""
        conn = self._db.connect()
        cursor = conn.execute(
            """
            INSERT INTO content (
                topic_id, persona, draft_content, draft_model, draft_tokens,
                adaptation_type, platform, adapted_content
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(topic_id, persona, adaptation_type, platform)
            DO UPDATE SET
                draft_content = excluded.draft_content,
                draft_model = excluded.draft_model,
                adapted_content = excluded.adapted_content,
                status = 'DRAFTED'
            """,
            (
                topic_id,
                persona,
                draft_content,
                draft_model,
                draft_tokens,
                adaptation_type,
                platform,
                adapted_content,
            ),
        )
        self._db.commit()
        return cursor.lastrowid or 0  # type: ignore[return-value]

    def update_content_status(
        self,
        content_id: int,
        status: str,
        **fields: Any,
    ) -> None:
        """Update content status and optional additional fields."""
        allowed_fields = {
            "draft_content",
            "draft_model",
            "draft_tokens",
            "adapted_content",
            "quality_score",
            "quality_issues",
            "published_at",
        }
        set_clauses: list[str] = ["status = ?"]
        params: list[Any] = [status]

        for key, value in fields.items():
            if key in allowed_fields:
                if key == "quality_issues" and isinstance(value, list):
                    value = json.dumps(value)
                set_clauses.append(f"{key} = ?")
                params.append(value)

        params.append(content_id)
        conn = self._db.connect()
        conn.execute(
            f"UPDATE content SET {', '.join(set_clauses)} WHERE id = ?",
            tuple(params),
        )
        self._db.commit()

    def get_published_content(
        self,
        persona: str,
        limit: int = 50,
        platform: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get recently published content for a persona."""
        conn = self._db.connect()
        if platform:
            cursor = conn.execute(
                """
                SELECT c.* FROM content c
                JOIN publications p ON p.content_id = c.id
                WHERE c.persona = ? AND p.platform = ?
                ORDER BY c.published_at DESC LIMIT ?
                """,
                (persona, platform, limit),
            )
        else:
            cursor = conn.execute(
                """
                SELECT * FROM content
                WHERE persona = ? AND status = 'PUBLISHED'
                ORDER BY published_at DESC LIMIT ?
                """,
                (persona, limit),
            )
        return [dict(row) for row in cursor.fetchall()]

    def check_content_similarity(
        self,
        new_text: str,
        persona: str,
        threshold: float = 0.85,
        limit: int = 50,
    ) -> bool:
        """Simple text similarity check against recent published content."""
        recent = self.get_published_content(persona, limit)
        if not recent:
            return False

        new_words = set(new_text.lower().split())
        for item in recent:
            content = item.get("adapted_content") or item.get("draft_content") or ""
            existing_words = set(content.lower().split())
            if not existing_words:
                continue

            intersection = len(new_words & existing_words)
            union = len(new_words | existing_words)
            similarity = intersection / union if union > 0 else 0

            if similarity > threshold:
                logger.info(f"Content similarity {similarity:.2f} exceeds threshold {threshold}")
                return True
        return False

    # --- Publications ---

    def insert_publication(
        self,
        content_id: int,
        platform: str,
        platform_post_id: str,
        platform_url: str,
        status: str = "PUBLISHED",
        error_message: str | None = None,
        publish_metadata: dict[str, Any] | None = None,
    ) -> int:
        """Insert a publication record."""
        conn = self._db.connect()
        cursor = conn.execute(
            """
            INSERT INTO publications (content_id, platform, platform_post_id, platform_url, status, error_message, publish_metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                content_id,
                platform,
                platform_post_id,
                platform_url,
                status,
                error_message,
                json.dumps(publish_metadata) if publish_metadata else None,
            ),
        )
        self._db.commit()
        return cursor.lastrowid or 0  # type: ignore[return-value]

    def get_publication(self, content_id: int, platform: str) -> dict[str, Any] | None:
        """Get a publication by content ID and platform."""
        conn = self._db.connect()
        cursor = conn.execute(
            "SELECT * FROM publications WHERE content_id = ? AND platform = ?",
            (content_id, platform),
        )
        row = cursor.fetchone()
        return dict(row) if row else None

    # --- Metrics ---

    def insert_metrics(
        self,
        publication_id: int,
        likes: int = 0,
        retweets: int = 0,
        replies: int = 0,
        impressions: int = 0,
        clicks: int = 0,
        raw_metrics: dict[str, Any] | None = None,
    ) -> int:
        """Insert metrics for a publication."""
        conn = self._db.connect()
        cursor = conn.execute(
            """
            INSERT INTO metrics (publication_id, likes, retweets, replies, impressions, clicks, raw_metrics)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                publication_id,
                likes,
                retweets,
                replies,
                impressions,
                clicks,
                json.dumps(raw_metrics) if raw_metrics else None,
            ),
        )
        self._db.commit()
        return cursor.lastrowid or 0  # type: ignore[return-value]

    def get_metrics_for_content(self, content_id: int) -> list[dict[str, Any]]:
        """Get all metric snapshots for a piece of content."""
        conn = self._db.connect()
        cursor = conn.execute(
            """
            SELECT m.* FROM metrics m
            JOIN publications p ON p.id = m.publication_id
            WHERE p.content_id = ?
            ORDER BY m.collected_at DESC
            """,
            (content_id,),
        )
        return [dict(row) for row in cursor.fetchall()]

    # --- Pipeline Runs ---

    def start_run(self, run_id: str, persona: str) -> None:
        """Mark the start of a pipeline run."""
        conn = self._db.connect()
        conn.execute(
            "INSERT INTO pipeline_runs (id, persona, status) VALUES (?, ?, 'RUNNING')",
            (run_id, persona),
        )
        self._db.commit()

    def complete_run(
        self,
        run_id: str,
        status: str,
        stages_completed: list[str],
        errors: list[dict[str, Any]] | None = None,
        context_snapshot: dict[str, Any] | None = None,
    ) -> None:
        """Mark completion of a pipeline run."""
        conn = self._db.connect()
        conn.execute(
            """
            UPDATE pipeline_runs
            SET status = ?, completed_at = CURRENT_TIMESTAMP,
                stages_completed = ?, errors = ?, context_snapshot = ?
            WHERE id = ?
            """,
            (
                status,
                json.dumps(stages_completed),
                json.dumps(errors) if errors else None,
                json.dumps(context_snapshot) if context_snapshot else None,
                run_id,
            ),
        )
        self._db.commit()

    def get_recent_runs(self, limit: int = 10) -> list[dict[str, Any]]:
        """Get recent pipeline runs."""
        conn = self._db.connect()
        cursor = conn.execute(
            "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]
