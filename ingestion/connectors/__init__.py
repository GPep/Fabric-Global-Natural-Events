"""
Contoso Global Natural Events — Base Connector
Abstract base class for all API connectors.
"""
import hashlib
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

import aiohttp

logger = logging.getLogger("ingestion.connectors.base")


class BaseConnector(ABC):
    """Abstract base connector with shared functionality."""

    SOURCE_API: str = "unknown"
    BASE_URL: str = ""
    REQUEST_TIMEOUT: int = 30

    def __init__(self, lakehouse_path: str = "/lakehouse/default/Tables"):
        self.lakehouse_path = lakehouse_path
        self.ingestion_timestamp = datetime.now(timezone.utc)
        self.ingestion_date = self.ingestion_timestamp.date()

    @abstractmethod
    async def fetch_and_store(self) -> int:
        """Fetch data from API and store in Bronze. Returns record count."""
        ...

    @abstractmethod
    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Parse raw API response into list of Bronze records."""
        ...

    async def fetch_json(self, url: str, params: dict | None = None, headers: dict | None = None) -> dict:
        """Fetch JSON from URL with timeout and error handling."""
        timeout = aiohttp.ClientTimeout(total=self.REQUEST_TIMEOUT)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            logger.debug(f"GET {url} params={params}")
            async with session.get(url, params=params, headers=headers) as response:
                response.raise_for_status()
                return await response.json(content_type=None)

    def generate_dedup_key(self, *parts: str) -> str:
        """Generate a deterministic deduplication key from composite parts."""
        composite = "|".join(str(p) for p in parts)
        return hashlib.sha256(composite.encode()).hexdigest()[:32]

    def add_provenance(self, record: dict) -> dict:
        """Add standard provenance metadata to a record."""
        record["_ingestion_timestamp"] = self.ingestion_timestamp.isoformat()
        record["_ingestion_date"] = str(self.ingestion_date)
        record["_source_api"] = self.SOURCE_API
        return record

    def write_to_bronze(self, records: list[dict], table_name: str) -> int:
        """
        Write records to Bronze lakehouse table.
        In Fabric notebooks, this would use spark.createDataFrame().
        For standalone execution, writes JSON lines to the target path.
        """
        if not records:
            logger.warning(f"No records to write for {table_name}")
            return 0

        import os

        output_dir = os.path.join(self.lakehouse_path, table_name)
        os.makedirs(output_dir, exist_ok=True)

        filename = f"{self.SOURCE_API}_{self.ingestion_date}_{self.ingestion_timestamp.strftime('%H%M%S')}.jsonl"
        output_path = os.path.join(output_dir, filename)

        with open(output_path, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, default=str) + "\n")

        logger.info(f"Wrote {len(records)} records to {output_path}")
        return len(records)
