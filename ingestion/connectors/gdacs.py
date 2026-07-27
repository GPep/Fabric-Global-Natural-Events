"""
GDACS (Global Disaster Alert and Coordination System) Connector
API: https://www.gdacs.org/xml/rss.xml (RSS/XML feed)
Free, no API key required.
"""
import logging
import xml.etree.ElementTree as ET
from typing import Any

import aiohttp

from . import BaseConnector

logger = logging.getLogger("ingestion.connectors.gdacs")

# GDACS XML namespaces
GDACS_NS = {
    "gdacs": "http://www.gdacs.org",
    "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#",
    "dc": "http://purl.org/dc/elements/1.1/",
}


class GdacsConnector(BaseConnector):
    SOURCE_API = "gdacs"
    BASE_URL = "https://www.gdacs.org/xml/rss.xml"

    def __init__(self, lakehouse_path: str = "/lakehouse/default/Tables"):
        super().__init__(lakehouse_path)

    async def fetch_and_store(self) -> int:
        """Fetch GDACS RSS feed and store in Bronze."""
        # GDACS returns XML, not JSON
        timeout = aiohttp.ClientTimeout(total=self.REQUEST_TIMEOUT)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(self.BASE_URL) as response:
                response.raise_for_status()
                xml_text = await response.text()

        records = self.parse_xml_response(xml_text)
        return self.write_to_bronze(records, "gdacs_raw")

    def parse_xml_response(self, xml_text: str) -> list[dict[str, Any]]:
        """Parse GDACS RSS/XML feed into Bronze records."""
        records = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as e:
            logger.error(f"Failed to parse GDACS XML: {e}")
            return records

        channel = root.find("channel")
        if channel is None:
            logger.warning("No channel element in GDACS feed")
            return records

        for item in channel.findall("item"):
            try:
                record = self._parse_item(item, xml_text)
                if record:
                    records.append(record)
            except Exception as e:
                logger.warning(f"Failed to parse GDACS item: {e}")
                continue

        logger.info(f"Parsed {len(records)} GDACS events")
        return records

    def _parse_item(self, item: ET.Element, raw_xml: str) -> dict[str, Any] | None:
        """Parse a single GDACS RSS item."""
        title = item.findtext("title", "")
        description = item.findtext("description", "")
        link = item.findtext("link", "")
        pub_date = item.findtext("pubDate", "")

        # GDACS-specific fields
        event_type = item.findtext("gdacs:eventtype", "", GDACS_NS)
        alert_level = item.findtext("gdacs:alertlevel", "", GDACS_NS)
        event_id = item.findtext("gdacs:eventid", "", GDACS_NS)
        country = item.findtext("gdacs:country", "", GDACS_NS)
        severity_value = item.findtext("gdacs:severity", "", GDACS_NS)
        population = item.findtext("gdacs:population", "", GDACS_NS)

        # Geographic coordinates
        lat_text = item.findtext("geo:lat", "0", GDACS_NS)
        lon_text = item.findtext("geo:long", "0", GDACS_NS)

        try:
            latitude = float(lat_text) if lat_text else 0.0
            longitude = float(lon_text) if lon_text else 0.0
        except (ValueError, TypeError):
            latitude, longitude = 0.0, 0.0

        try:
            sev_val = float(severity_value) if severity_value else None
        except (ValueError, TypeError):
            sev_val = None

        try:
            pop_affected = int(population.replace(",", "")) if population else None
        except (ValueError, TypeError):
            pop_affected = None

        record = {
            "event_id": event_id or self.generate_dedup_key(title, pub_date),
            "event_type": event_type,
            "alert_level": alert_level,
            "title": title,
            "description": description[:3000],
            "country": country,
            "latitude": latitude,
            "longitude": longitude,
            "event_date": pub_date,
            "severity_value": sev_val,
            "population_affected": pop_affected,
            "link": link,
            "_raw_payload": raw_xml[:3000],
        }
        self.add_provenance(record)
        return record

    def parse_response(self, raw_data: dict) -> list[dict[str, Any]]:
        """Not used for GDACS (XML-based). See parse_xml_response."""
        return []
