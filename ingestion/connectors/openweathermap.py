"""
OpenWeatherMap Weather Alerts Connector
API Docs: https://openweathermap.org/api/one-call-3
Requires API key (free tier available).
"""
import logging
from typing import Any

from . import BaseConnector

logger = logging.getLogger("ingestion.connectors.openweathermap")

# Major world cities for alert monitoring (lat, lon, name)
MONITORING_LOCATIONS = [
    (51.5074, -0.1278, "London"),
    (40.7128, -74.0060, "New York"),
    (35.6762, 139.6503, "Tokyo"),
    (48.8566, 2.3522, "Paris"),
    (-33.8688, 151.2093, "Sydney"),
    (55.7558, 37.6173, "Moscow"),
    (28.6139, 77.2090, "New Delhi"),
    (-23.5505, -46.6333, "São Paulo"),
    (31.2304, 121.4737, "Shanghai"),
    (30.0444, 31.2357, "Cairo"),
    (1.3521, 103.8198, "Singapore"),
    (-1.2921, 36.8219, "Nairobi"),
    (19.4326, -99.1332, "Mexico City"),
    (37.5665, 126.9780, "Seoul"),
    (41.0082, 28.9784, "Istanbul"),
    (34.0522, -118.2437, "Los Angeles"),
    (25.2048, 55.2708, "Dubai"),
    (52.5200, 13.4050, "Berlin"),
    (-34.6037, -58.3816, "Buenos Aires"),
    (6.5244, 3.3792, "Lagos"),
]


class OpenWeatherMapConnector(BaseConnector):
    SOURCE_API = "openweathermap"
    BASE_URL = "https://api.openweathermap.org/data/3.0/onecall"

    def __init__(
        self,
        api_key: str = "",
        lakehouse_path: str = "/lakehouse/default/Tables",
        locations: list[tuple[float, float, str]] | None = None,
    ):
        super().__init__(lakehouse_path)
        self.api_key = api_key
        self.locations = locations or MONITORING_LOCATIONS

    async def fetch_and_store(self) -> int:
        """Fetch weather alerts for monitored locations and store in Bronze."""
        if not self.api_key:
            raise ValueError("OpenWeatherMap API key is required")

        all_records = []
        for lat, lon, city_name in self.locations:
            try:
                records = await self._fetch_location_alerts(lat, lon, city_name)
                all_records.extend(records)
            except Exception as e:
                logger.warning(f"Failed to fetch alerts for {city_name}: {e}")
                continue

        return self.write_to_bronze(all_records, "openweathermap_raw")

    async def _fetch_location_alerts(
        self, lat: float, lon: float, city_name: str
    ) -> list[dict[str, Any]]:
        """Fetch alerts for a single location."""
        params = {
            "lat": lat,
            "lon": lon,
            "appid": self.api_key,
            "exclude": "minutely,hourly,daily,current",
        }

        data = await self.fetch_json(self.BASE_URL, params=params)
        alerts = data.get("alerts", [])

        if not alerts:
            return []

        records = []
        for alert in alerts:
            record = {
                "alert_id": self.generate_dedup_key(
                    alert.get("sender_name", ""),
                    alert.get("event", ""),
                    str(alert.get("start", "")),
                ),
                "sender_name": alert.get("sender_name", ""),
                "event": alert.get("event", ""),
                "start_time": alert.get("start", 0),
                "end_time": alert.get("end", 0),
                "description": alert.get("description", "")[:5000],
                "tags": str(alert.get("tags", [])),
                "latitude": lat,
                "longitude": lon,
                "location_name": city_name,
                "_raw_payload": str(alert)[:3000],
            }
            self.add_provenance(record)
            records.append(record)

        logger.debug(f"Found {len(records)} alerts for {city_name}")
        return records

    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Parse response — used internally by _fetch_location_alerts."""
        return []
