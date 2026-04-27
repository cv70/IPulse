-- IPulse SQLite Schema

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_id TEXT,
    title TEXT NOT NULL,
    url TEXT,
    summary TEXT,
    heat_score REAL DEFAULT 0,
    raw_metadata TEXT,
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    title_hash TEXT NOT NULL,
    UNIQUE(source, source_id)
);

CREATE INDEX IF NOT EXISTS idx_topics_discovered ON topics(discovered_at DESC);
CREATE INDEX IF NOT EXISTS idx_topics_source ON topics(source);
CREATE INDEX IF NOT EXISTS idx_topics_hash ON topics(title_hash);

CREATE TABLE IF NOT EXISTS content (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER REFERENCES topics(id),
    persona TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFTED',
    draft_content TEXT,
    draft_model TEXT,
    draft_tokens INTEGER,
    adapted_content TEXT,
    adaptation_type TEXT,
    platform TEXT,
    quality_score REAL,
    quality_issues TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP,
    UNIQUE(topic_id, persona, adaptation_type, platform)
);

CREATE INDEX IF NOT EXISTS idx_content_status ON content(status);
CREATE INDEX IF NOT EXISTS idx_content_persona ON content(persona);
CREATE INDEX IF NOT EXISTS idx_content_published ON content(published_at DESC);

CREATE TABLE IF NOT EXISTS publications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id INTEGER REFERENCES content(id),
    platform TEXT NOT NULL,
    platform_post_id TEXT,
    platform_url TEXT,
    published_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'PUBLISHED',
    error_message TEXT,
    publish_metadata TEXT
);

CREATE INDEX IF NOT EXISTS idx_publications_platform ON publications(platform);
CREATE INDEX IF NOT EXISTS idx_publications_content ON publications(content_id);

CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    publication_id INTEGER REFERENCES publications(id),
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    likes INTEGER DEFAULT 0,
    retweets INTEGER DEFAULT 0,
    replies INTEGER DEFAULT 0,
    impressions INTEGER DEFAULT 0,
    clicks INTEGER DEFAULT 0,
    raw_metrics TEXT
);

CREATE INDEX IF NOT EXISTS idx_metrics_publication ON metrics(publication_id);
CREATE INDEX IF NOT EXISTS idx_metrics_collected ON metrics(collected_at DESC);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id TEXT PRIMARY KEY,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    persona TEXT NOT NULL,
    stages_completed TEXT,
    errors TEXT,
    status TEXT NOT NULL DEFAULT 'RUNNING',
    context_snapshot TEXT
);

CREATE INDEX IF NOT EXISTS idx_runs_status ON pipeline_runs(status);
CREATE INDEX IF NOT EXISTS idx_runs_started ON pipeline_runs(started_at DESC);
