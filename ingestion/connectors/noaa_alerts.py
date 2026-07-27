"""
NOAA Weather Alerts Connector
API Docs: https://www.weather.gov/documentation/services-web-api
Free, no API key required. Requires User-Agent header.
"""
import logging
from typing import Any

from . import BaseConnector

logger = logging.getLogger("ingestion.connectors.noaa_alerts")


class NoaaAlertsConnector(BaseConnector):
    SOURCE_API = "noaa_alerts"
    BASE_URL = "https://api.weather.gov/alerts/active"

    def __init__(self, lakehouse_path: str = "/lakehouse/default/Tables"):
        super().__init__(lakehouse_path)
        self.headers = {
            "User-Agent": "(ContosoNaturalEvents, contoso-events@example.com)",
            "Accept": "application/geo+json",
        }

    async def fetch_and_store(self) -> int:
        """Fetch active NOAA alerts and store in Bronze."""
        params = {
            "status": "actual",
            "message_type": "alert",
            "limit": 500,
        }
        raw_data = await self.fetch_json(self.BASE_URL, params=params, headers=self.headers)
        records = self.parse_response(raw_data)
        return self.write_to_bronze(records, "noaa_alerts_raw")

    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Parse NOAA GeoJSON alerts response into Bronze records."""
        features = raw_data.get("features", [])
        records = []

        for feature in features:
            props = feature.get("properties", {})

            record = {
                "alert_id": props.get("id", ""),
                "event_type": props.get("event", ""),
                "severity": props.get("severity", ""),
                "certainty": props.get("certainty", ""),
                "urgency": props.get("urgency", ""),
                "headline": props.get("headline", ""),
                "description": props.get("description", "")[:5000],
                "instruction": props.get("instruction"),
                "area_desc": props.get("areaDesc", ""),
                "affected_zones": str(props.get("affectedZones", [])),
                "onset": props.get("onset"),
                "expires": props.get("expires"),
                "sender": props.get("senderName", ""),
                "_raw_payload": str(feature)[:5000],
            }
            self.add_provenance(record)
            records.append(record)

        logger.info(f"Parsed {len(records)} NOAA alerts")
        return records
