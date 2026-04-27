"""CLI entry point for IPulse."""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from ipulse.config import Config
from ipulse.content.adapters.tweet import TweetAdapter
from ipulse.content.generator import ContentGenerator
from ipulse.content.quality import QualityGate
from ipulse.discovery.aggregator import TopicAggregator
from ipulse.discovery.hackernews import HackerNewsSource
from ipulse.discovery.zhihu import ZhihuSource
from ipulse.models.factory import ModelFactory
from ipulse.pipeline.context import PipelineContext
from ipulse.pipeline.orchestrator import (
    AdaptationStage,
    ContentPipelineOrchestrator,
    DiscoveryStage,
    GenerationStage,
    PublishingStage,
    QualityGateStage,
    RankingStage,
)
from ipulse.publishing.twitter import TwitterPlatform
from ipulse.publishing.dry_run import DryRunPlatform
from ipulse.state.database import Database
from ipulse.state.repository import Repository
from ipulse.utils.logging import get_logger, setup_logging

logger = get_logger("cli")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="IPulse - Fully automated personal IP operation system"
    )
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # run command - run the full pipeline
    run_parser = subparsers.add_parser("run", help="Run the content pipeline")
    run_parser.add_argument(
        "--persona",
        default=os.environ.get("IPULSE_PERSONA", "tech_ai"),
        help="Persona to use (default: tech_ai)",
    )
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.environ.get("IPULSE_DRY_RUN", "false").lower() == "true",
        help="Run without actually publishing (dry run mode)",
    )
    run_parser.add_argument(
        "--stage",
        default="full",
        choices=["full", "discover", "generate", "publish"],
        help="Which stage to run (default: full)",
    )

    # discover command - only run topic discovery
    discover_parser = subparsers.add_parser("discover", help="Discover topics only")
    discover_parser.add_argument(
        "--source",
        default="all",
        choices=["all", "hackernews", "zhihu"],
        help="Which source to use (default: all)",
    )

    # analytics command - generate analytics report
    analytics_parser = subparsers.add_parser("analytics", help="Generate analytics report")
    analytics_parser.add_argument(
        "--output",
        default="output/reports/",
        help="Output directory for reports",
    )

    # init command - initialize the database
    init_parser = subparsers.add_parser("init", help="Initialize the database")

    return parser


async def cmd_run(
    persona: str,
    dry_run: bool,
    stage: str,
    config: Config,
) -> None:
    """Run the content pipeline."""
    # Initialize database
    db = Database(config.state()["db_path"])
    db.initialize()
    repo = Repository(db)

    # Initialize model factory
    model_config = config.models()
    mf = ModelFactory(model_config)

    # Get persona config
    persona_config = config.get_persona(persona)
    if not persona_config:
        logger.error(f"Persona '{persona}' not found in configuration")
        sys.exit(1)

    # Initialize components
    content_generator = ContentGenerator(mf)
    quality_gate = QualityGate()

    # Initialize sources based on persona
    sources = []
    for source_name in persona_config.get("sources", []):
        source_config = config.get_source(source_name)
        if source_name == "hackernews":
            sources.append(
                HackerNewsSource(
                    max_stories=source_config.get("fetch", {}).get("max_stories", 30),
                    min_score=source_config.get("filters", {}).get("min_score", 50),
                    exclude_domains=source_config.get("filters", {}).get("exclude_domains", []),
                )
            )
        elif source_name == "zhihu":
            sources.append(
                ZhihuSource(
                    limit=source_config.get("fetch", {}).get("limit", 50),
                    min_heat=source_config.get("filters", {}).get("min_heat", 1000),
                )
            )

    aggregator = TopicAggregator(sources, repo)

    # Initialize adapters
    tweet_adapter = TweetAdapter()
    adapters = {"twitter": tweet_adapter}

    # Initialize platforms
    platforms: dict = {}
    if dry_run:
        platforms["twitter"] = DryRunPlatform({"name": "dry_run"})
    else:
        twitter_config = config.get_platform("twitter")
        if twitter_config and twitter_config.get("enabled", True):
            platforms["twitter"] = TwitterPlatform(twitter_config)

    # Build pipeline stages
    stages = []

    if stage in ("full", "discover"):
        stages.append(DiscoveryStage(aggregator, repo))

    if stage in ("full", "generate"):
        stages.append(RankingStage(content_generator, persona_config))
        stages.append(GenerationStage(content_generator, persona_config))
        stages.append(AdaptationStage(adapters))

    if stage == "full":
        stages.append(QualityGateStage(quality_gate, repo))
        stages.append(PublishingStage(platforms, repo, dry_run))

    if not stages:
        logger.error("No stages to run")
        sys.exit(1)

    # Create orchestrator and run
    orchestrator = ContentPipelineOrchestrator(
        stages=stages,
        config=config,
        model_factory=mf,
        repository=repo,
        dry_run=dry_run,
    )

    # Create initial context
    context = PipelineContext(persona=persona)

    # Run pipeline
    result = await orchestrator.run(context)

    # Report results
    if result.errors:
        logger.warning(f"Pipeline completed with {len(result.errors)} error(s)")
        for error in result.errors:
            logger.warning(f"  [{error.stage}] {error.message}")
    else:
        logger.info("Pipeline completed successfully")

    if result.published:
        logger.info(f"Published {len(result.published)} content(s)")
        for platform, pub_result in result.published.items():
            logger.info(f"  {platform}: {pub_result.url}")


async def cmd_discover(source: str, config: Config) -> None:
    """Discover topics only."""
    db = Database(config.state()["db_path"])
    db.initialize()
    repo = Repository(db)

    sources = []
    if source in ("all", "hackernews"):
        sources.append(HackerNewsSource())
    if source in ("all", "zhihu"):
        sources.append(ZhihuSource())

    aggregator = TopicAggregator(sources, repo)
    topics = await aggregator.fetch_and_store()

    logger.info(f"Discovered {len(topics)} topics")
    for topic in topics[:10]:
        logger.info(f"  [{topic.source}] {topic.title[:60]}... (score={topic.relevance_score:.2f})")


async def cmd_analytics(output: str, config: Config) -> None:
    """Generate analytics report."""
    db = Database(config.state()["db_path"])
    db.initialize()
    repo = Repository(db)

    # Placeholder - would generate a full analytics report
    logger.info(f"Analytics report would be generated in {output}")
    output_path = Path(output)
    output_path.mkdir(parents=True, exist_ok=True)

    # Get recent publications
    publications = repo.get_recent_runs(limit=10)
    logger.info(f"Found {len(publications)} recent pipeline runs")


def cmd_init(config: Config) -> None:
    """Initialize the database."""
    db = Database(config.state()["db_path"])
    db.initialize()
    logger.info(f"Database initialized at {config.state()['db_path']}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Set up logging
    config_dir = os.environ.get("IPULSE_CONFIG_DIR", "config")
    config = Config(config_dir)

    log_level = config.app().get("log_level", "INFO")
    log_format = config.app().get("log_format", "json")
    setup_logging(log_level, log_format)

    # Run command
    if args.command == "run":
        asyncio.run(cmd_run(args.persona, args.dry_run, args.stage, config))
    elif args.command == "discover":
        asyncio.run(cmd_discover(args.source, config))
    elif args.command == "analytics":
        asyncio.run(cmd_analytics(args.output, config))
    elif args.command == "init":
        cmd_init(config)


if __name__ == "__main__":
    main()
