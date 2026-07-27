"""
NASA EONET (Earth Observatory Natural Event Tracker) Connector
API Docs: https://eonet.gsfc.nasa.gov/docs/v3
Free, no API key required.
"""
import logging
from typing import Any

from . import BaseConnector

logger = logging.getLogger("ingestion.connectors.nasa_eonet")


class NasaEonetConnector(BaseConnector):
    SOURCE_API = "nasa_eonet"
    BASE_URL = "https://eonet.gsfc.nasa.gov/api/v3/events"

    def __init__(self, lakehouse_path: str = "/lakehouse/default/Tables", days: int = 30):
        super().__init__(lakehouse_path)
        self.days = days

    async def fetch_and_store(self) -> int:
        """Fetch recent EONET events and store in Bronze."""
        params = {
            "days": self.days,
            "status": "all",
            "limit": 500,
        }
        raw_data = await self.fetch_json(self.BASE_URL, params=params)
        records = self.parse_response(raw_data)
        return self.write_to_bronze(records, "nasa_eonet_raw")

    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Parse EONET API response into Bronze records."""
        events = raw_data.get("events", [])
        records = []

        for event in events:
            categories = event.get("categories", [{}])
            category = categories[0] if categories else {}
            geometries = event.get("geometries", [])
            sources = event.get("sources", [])

            record = {
                "event_id": event.get("id", ""),
                "title": event.get("title", ""),
                "description": event.get("description", ""),
                "category_id": category.get("id", 0),
                "category_title": category.get("title", ""),
                "sources": str(sources),
                "geometries": str(geometries),
                "link": event.get("link", ""),
                "closed": event.get("closed"),
                "_raw_payload": str(raw_data)[:10000],  # Truncate for large payloads
            }
            self.add_provenance(record)
            records.append(record)

        logger.info(f"Parsed {len(records)} EONET events")
        return records
