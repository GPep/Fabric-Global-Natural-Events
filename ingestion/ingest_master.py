"""
Contoso Global Natural Events — Ingestion Orchestrator
Coordinates all API connectors, manages scheduling, retries, and writes to Bronze.
"""
import asyncio
import logging
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S%z",
)
logger = logging.getLogger("ingestion.orchestrator")


class IngestionConfig:
    """Configuration loaded from environment variables."""

    def __init__(self):
        self.openweathermap_api_key = os.environ.get("OPENWEATHERMAP_API_KEY", "")
        self.gfw_api_key = os.environ.get("GFW_API_KEY", "")
        self.key_vault_url = os.environ.get("KEY_VAULT_URL", "")
        self.lakehouse_path = os.environ.get(
            "LAKEHOUSE_BRONZE_PATH", "/lakehouse/default/Tables"
        )
        self.max_retries = int(os.environ.get("MAX_RETRIES", "3"))
        self.retry_base_delay = float(os.environ.get("RETRY_BASE_DELAY", "2.0"))
        self.batch_size = int(os.environ.get("BATCH_SIZE", "1000"))
        self.concurrency_limit = int(os.environ.get("CONCURRENCY_LIMIT", "3"))
        self.app_insights_connection_string = os.environ.get(
            "APPLICATIONINSIGHTS_CONNECTION_STRING", ""
        )

    def validate(self) -> list[str]:
        """Return list of configuration warnings."""
        warnings = []
        if not self.openweathermap_api_key:
            warnings.append("OPENWEATHERMAP_API_KEY not set — OpenWeatherMap connector will be skipped")
        if not self.gfw_api_key:
            warnings.append("GFW_API_KEY not set — GFW Fires connector will be skipped")
        return warnings


class IngestionMetrics:
    """Track ingestion run metrics."""

    def __init__(self):
        self.start_time = time.time()
        self.records_ingested: dict[str, int] = {}
        self.errors: dict[str, list[str]] = {}
        self.connector_durations: dict[str, float] = {}

    def record_success(self, connector: str, count: int, duration: float):
        self.records_ingested[connector] = count
        self.connector_durations[connector] = duration

    def record_error(self, connector: str, error: str):
        self.errors.setdefault(connector, []).append(error)

    def summary(self) -> dict[str, Any]:
        return {
            "total_duration_seconds": round(time.time() - self.start_time, 2),
            "total_records": sum(self.records_ingested.values()),
            "records_by_source": self.records_ingested,
            "errors": self.errors,
            "connector_durations": self.connector_durations,
        }


async def run_connector_with_retry(
    connector_name: str,
    connector_func,
    config: IngestionConfig,
    metrics: IngestionMetrics,
):
    """Execute a connector with exponential backoff retry logic."""
    for attempt in range(1, config.max_retries + 1):
        try:
            logger.info(f"[{connector_name}] Starting (attempt {attempt}/{config.max_retries})")
            start = time.time()
            count = await connector_func(config)
            duration = time.time() - start
            metrics.record_success(connector_name, count, round(duration, 2))
            logger.info(f"[{connector_name}] Complete: {count} records in {duration:.1f}s")
            return
        except Exception as e:
            delay = config.retry_base_delay * (2 ** (attempt - 1))
            logger.warning(
                f"[{connector_name}] Attempt {attempt} failed: {e}. "
                f"{'Retrying' if attempt < config.max_retries else 'Giving up'} "
                f"(delay={delay:.1f}s)"
            )
            metrics.record_error(connector_name, f"Attempt {attempt}: {str(e)}")
            if attempt < config.max_retries:
                await asyncio.sleep(delay)

    logger.error(f"[{connector_name}] All {config.max_retries} attempts failed")


async def ingest_nasa_eonet(config: IngestionConfig) -> int:
    """Ingest NASA EONET events."""
    from connectors.nasa_eonet import NasaEonetConnector

    connector = NasaEonetConnector(lakehouse_path=config.lakehouse_path)
    return await connector.fetch_and_store()


async def ingest_usgs_earthquakes(config: IngestionConfig) -> int:
    """Ingest USGS earthquake data."""
    from connectors.usgs_earthquakes import UsgsEarthquakeConnector

    connector = UsgsEarthquakeConnector(lakehouse_path=config.lakehouse_path)
    return await connector.fetch_and_store()


async def ingest_noaa_alerts(config: IngestionConfig) -> int:
    """Ingest NOAA weather alerts."""
    from connectors.noaa_alerts import NoaaAlertsConnector

    connector = NoaaAlertsConnector(lakehouse_path=config.lakehouse_path)
    return await connector.fetch_and_store()


async def ingest_gdacs(config: IngestionConfig) -> int:
    """Ingest GDACS hazard events."""
    from connectors.gdacs import GdacsConnector

    connector = GdacsConnector(lakehouse_path=config.lakehouse_path)
    return await connector.fetch_and_store()


async def ingest_gfw_fires(config: IngestionConfig) -> int:
    """Ingest GFW satellite fire detections."""
    from connectors.gfw_fires import GfwFiresConnector

    connector = GfwFiresConnector(
        api_key=config.gfw_api_key, lakehouse_path=config.lakehouse_path
    )
    return await connector.fetch_and_store()


async def ingest_openweathermap(config: IngestionConfig) -> int:
    """Ingest OpenWeatherMap alerts."""
    from connectors.openweathermap import OpenWeatherMapConnector

    connector = OpenWeatherMapConnector(
        api_key=config.openweathermap_api_key, lakehouse_path=config.lakehouse_path
    )
    return await connector.fetch_and_store()


async def run_orchestrator():
    """Main orchestration loop."""
    logger.info("=" * 60)
    logger.info("Contoso Natural Events — Ingestion Orchestrator Starting")
    logger.info("=" * 60)

    config = IngestionConfig()
    metrics = IngestionMetrics()

    # Validate configuration
    warnings = config.validate()
    for w in warnings:
        logger.warning(w)

    # Define connectors to run
    connectors = [
        ("nasa_eonet", ingest_nasa_eonet),
        ("usgs_earthquakes", ingest_usgs_earthquakes),
        ("noaa_alerts", ingest_noaa_alerts),
        ("gdacs", ingest_gdacs),
    ]

    # Conditionally add connectors that require API keys
    if config.gfw_api_key:
        connectors.append(("gfw_fires", ingest_gfw_fires))
    if config.openweathermap_api_key:
        connectors.append(("openweathermap", ingest_openweathermap))

    # Run connectors with bounded concurrency
    semaphore = asyncio.Semaphore(config.concurrency_limit)

    async def limited_run(name, func):
        async with semaphore:
            await run_connector_with_retry(name, func, config, metrics)

    tasks = [limited_run(name, func) for name, func in connectors]
    await asyncio.gather(*tasks)

    # Log summary
    summary = metrics.summary()
    logger.info("=" * 60)
    logger.info("Ingestion Complete")
    logger.info(f"  Total records: {summary['total_records']}")
    logger.info(f"  Duration: {summary['total_duration_seconds']}s")
    logger.info(f"  Sources: {list(summary['records_by_source'].keys())}")
    if summary["errors"]:
        logger.warning(f"  Errors: {len(summary['errors'])} connector(s) had failures")
        for src, errs in summary["errors"].items():
            logger.warning(f"    {src}: {errs[-1]}")
    logger.info("=" * 60)

    return summary


def main():
    """Entry point."""
    try:
        summary = asyncio.run(run_orchestrator())
        # Exit with error code if any connector completely failed
        failed = [k for k, v in summary["records_by_source"].items() if v == 0]
        if failed and summary["errors"]:
            logger.error(f"Connectors with zero records: {failed}")
            sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Ingestion interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.critical(f"Orchestrator crashed: {e}", exc_info=True)
        sys.exit(2)


if __name__ == "__main__":
    main()
