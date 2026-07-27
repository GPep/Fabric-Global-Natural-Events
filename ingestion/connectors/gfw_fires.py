"""
GFW (Global Forest Watch) Fires Connector
API Docs: https://www.globalforestwatch.org/
Uses FIRMS (Fire Information for Resource Management System) active fires data.
Requires API key for higher rate limits (free registration).
"""
import logging
from datetime import timedelta
from typing import Any

from . import BaseConnector

logger = logging.getLogger("ingestion.connectors.gfw_fires")


class GfwFiresConnector(BaseConnector):
    SOURCE_API = "gfw_fires"
    BASE_URL = "https://data-api.globalforestwatch.org/dataset/nasa_viirs_fire_alerts/latest/query"
    # Alternative: FIRMS API
    FIRMS_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"

    def __init__(
        self,
        api_key: str = "",
        lakehouse_path: str = "/lakehouse/default/Tables",
        days_back: int = 2,
    ):
        super().__init__(lakehouse_path)
        self.api_key = api_key
        self.days_back = days_back

    async def fetch_and_store(self) -> int:
        """Fetch recent fire detections and store in Bronze."""
        if not self.api_key:
            logger.warning("GFW API key not provided — using sample FIRMS endpoint")
            return await self._fetch_firms_sample()

        # Use GFW data API with spatial query for global coverage
        end_date = self.ingestion_timestamp
        start_date = end_date - timedelta(days=self.days_back)

        params = {
            "sql": (
                f"SELECT latitude, longitude, bright_ti4 as brightness, "
                f"scan, track, acq_date, acq_time, satellite, instrument, "
                f"confidence, frp, daynight "
                f"FROM data "
                f"WHERE acq_date >= '{start_date.strftime('%Y-%m-%d')}' "
                f"LIMIT 10000"
            ),
        }
        headers = {"x-api-key": self.api_key}

        raw_data = await self.fetch_json(self.BASE_URL, params=params, headers=headers)
        records = self.parse_response(raw_data)
        return self.write_to_bronze(records, "gfw_fires_raw")

    async def _fetch_firms_sample(self) -> int:
        """Fallback: fetch from NASA FIRMS CSV endpoint (limited to recent 24h)."""
        # FIRMS provides CSV; for this connector we use a JSON summary endpoint
        url = "https://firms.modaps.eosdis.nasa.gov/api/country/csv/MODIS_NRT/world/1"
        logger.info("Using FIRMS fallback (no GFW API key)")

        try:
            import aiohttp

            timeout = aiohttp.ClientTimeout(total=60)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        logger.warning(f"FIRMS returned status {response.status}")
                        return 0
                    csv_text = await response.text()

            records = self._parse_csv(csv_text)
            return self.write_to_bronze(records, "gfw_fires_raw")
        except Exception as e:
            logger.error(f"FIRMS fallback failed: {e}")
            raise

    def _parse_csv(self, csv_text: str) -> list[dict[str, Any]]:
        """Parse FIRMS CSV data into Bronze records."""
        import csv
        import io

        records = []
        reader = csv.DictReader(io.StringIO(csv_text))

        for row in reader:
            try:
                lat = float(row.get("latitude", 0))
                lon = float(row.get("longitude", 0))
                record = {
                    "fire_id": self.generate_dedup_key(
                        str(lat), str(lon),
                        row.get("acq_date", ""),
                        row.get("satellite", ""),
                    ),
                    "latitude": lat,
                    "longitude": lon,
                    "brightness": float(row.get("brightness", 0)),
                    "scan": float(row.get("scan", 0)),
                    "track": float(row.get("track", 0)),
                    "acq_date": row.get("acq_date", ""),
                    "acq_time": row.get("acq_time", ""),
                    "satellite": row.get("satellite", ""),
                    "instrument": row.get("instrument", ""),
                    "confidence": row.get("confidence", ""),
                    "frp": float(row.get("frp", 0)),
                    "daynight": row.get("daynight", ""),
                    "_raw_payload": str(row)[:2000],
                }
                self.add_provenance(record)
                records.append(record)
            except (ValueError, TypeError) as e:
                logger.debug(f"Skipping malformed fire row: {e}")
                continue

        logger.info(f"Parsed {len(records)} fire detections")
        return records

    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Parse GFW API JSON response into Bronze records."""
        data = raw_data.get("data", [])
        records = []

        for row in data:
            try:
                lat = float(row.get("latitude", 0))
                lon = float(row.get("longitude", 0))
                record = {
                    "fire_id": self.generate_dedup_key(
                        str(lat), str(lon),
                        row.get("acq_date", ""),
                        row.get("satellite", ""),
                    ),
                    "latitude": lat,
                    "longitude": lon,
                    "brightness": float(row.get("brightness", 0)),
                    "scan": float(row.get("scan", 0)),
                    "track": float(row.get("track", 0)),
                    "acq_date": row.get("acq_date", ""),
                    "acq_time": row.get("acq_time", ""),
                    "satellite": row.get("satellite", ""),
                    "instrument": row.get("instrument", ""),
                    "confidence": row.get("confidence", ""),
                    "frp": float(row.get("frp", 0)),
                    "daynight": row.get("daynight", ""),
                    "_raw_payload": str(row)[:2000],
                }
                self.add_provenance(record)
                records.append(record)
            except (ValueError, TypeError) as e:
                logger.debug(f"Skipping malformed fire record: {e}")
                continue

        logger.info(f"Parsed {len(records)} fire detections from GFW API")
        return records
