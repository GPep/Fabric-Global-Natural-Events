"""
USGS Earthquake API Connector
API Docs: https://earthquake.usgs.gov/fdsnws/event/1/
Free, no API key required.
"""
import logging
from typing import Any

from . import BaseConnector

logger = logging.getLogger("ingestion.connectors.usgs_earthquakes")


class UsgsEarthquakeConnector(BaseConnector):
    SOURCE_API = "usgs_earthquakes"
    BASE_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"

    def __init__(
        self,
        lakehouse_path: str = "/lakehouse/default/Tables",
        min_magnitude: float = 2.5,
        days_back: int = 7,
    ):
        super().__init__(lakehouse_path)
        self.min_magnitude = min_magnitude
        self.days_back = days_back

    async def fetch_and_store(self) -> int:
        """Fetch recent earthquakes and store in Bronze."""
        from datetime import timedelta

        end_time = self.ingestion_timestamp
        start_time = end_time - timedelta(days=self.days_back)

        params = {
            "format": "geojson",
            "starttime": start_time.strftime("%Y-%m-%d"),
            "endtime": end_time.strftime("%Y-%m-%d"),
            "minmagnitude": self.min_magnitude,
            "orderby": "time",
            "limit": 1000,
        }
        raw_data = await self.fetch_json(self.BASE_URL, params=params)
        records = self.parse_response(raw_data)
        return self.write_to_bronze(records, "usgs_earthquakes_raw")

    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Parse USGS GeoJSON response into Bronze records."""
        features = raw_data.get("features", [])
        records = []

        for feature in features:
            props = feature.get("properties", {})
            geometry = feature.get("geometry", {})
            coordinates = geometry.get("coordinates", [0, 0, 0])

            record = {
                "earthquake_id": feature.get("id", ""),
                "magnitude": props.get("mag"),
                "place": props.get("place", ""),
                "time": props.get("time", 0),
                "updated": props.get("updated", 0),
                "url": props.get("url", ""),
                "detail_url": props.get("detail", ""),
                "felt": props.get("felt"),
                "cdi": props.get("cdi"),
                "mmi": props.get("mmi"),
                "alert": props.get("alert"),
                "status": props.get("status", ""),
                "tsunami": props.get("tsunami", 0),
                "sig": props.get("sig", 0),
                "net": props.get("net", ""),
                "code": props.get("code", ""),
                "type": props.get("type", ""),
                "longitude": coordinates[0] if len(coordinates) > 0 else None,
                "latitude": coordinates[1] if len(coordinates) > 1 else None,
                "depth": coordinates[2] if len(coordinates) > 2 else None,
                "_raw_payload": str(feature)[:5000],
            }
            self.add_provenance(record)
            records.append(record)

        logger.info(f"Parsed {len(records)} earthquakes (M{self.min_magnitude}+)")
        return records
