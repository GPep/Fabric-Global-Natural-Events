"""
Contoso Global Natural Events — Ingestion Unit Tests
Tests for API connectors using mocked responses.
"""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from connectors.nasa_eonet import NasaEonetConnector
from connectors.usgs_earthquakes import UsgsEarthquakeConnector
from connectors.noaa_alerts import NoaaAlertsConnector


class TestNasaEonetConnector(unittest.TestCase):
    """Tests for NASA EONET connector."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.connector = NasaEonetConnector(lakehouse_path=self.tmp_dir)

    def test_parse_response_valid(self):
        """Test parsing a valid EONET response."""
        sample_response = {
            "events": [
                {
                    "id": "EONET_001",
                    "title": "Test Wildfire",
                    "description": "A test wildfire event",
                    "categories": [{"id": 8, "title": "Wildfires"}],
                    "sources": [{"id": "test", "url": "http://test.com"}],
                    "geometries": [{"date": "2024-01-01", "type": "Point", "coordinates": [-120, 38]}],
                    "link": "http://test.com/event/1",
                    "closed": None,
                }
            ]
        }

        records = self.connector.parse_response(sample_response)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event_id"], "EONET_001")
        self.assertEqual(records[0]["title"], "Test Wildfire")
        self.assertEqual(records[0]["category_title"], "Wildfires")
        self.assertEqual(records[0]["_source_api"], "nasa_eonet")
        self.assertIn("_ingestion_timestamp", records[0])

    def test_parse_response_empty(self):
        """Test parsing empty response."""
        records = self.connector.parse_response({"events": []})
        self.assertEqual(len(records), 0)

    def test_parse_response_missing_fields(self):
        """Test graceful handling of missing fields."""
        sample = {"events": [{"id": "EONET_002"}]}
        records = self.connector.parse_response(sample)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["title"], "")

    @patch("connectors.nasa_eonet.NasaEonetConnector.fetch_json")
    def test_fetch_and_store(self, mock_fetch):
        """Test full fetch and store flow."""
        mock_fetch.return_value = {
            "events": [
                {
                    "id": "EONET_003",
                    "title": "Test Storm",
                    "description": "",
                    "categories": [{"id": 10, "title": "Severe Storms"}],
                    "sources": [],
                    "geometries": [],
                    "link": "",
                    "closed": "2024-01-05T00:00:00Z",
                }
            ]
        }

        count = asyncio.run(self.connector.fetch_and_store())
        self.assertEqual(count, 1)

        # Verify file was written
        output_dir = os.path.join(self.tmp_dir, "nasa_eonet_raw")
        self.assertTrue(os.path.exists(output_dir))
        files = os.listdir(output_dir)
        self.assertEqual(len(files), 1)


class TestUsgsEarthquakeConnector(unittest.TestCase):
    """Tests for USGS Earthquake connector."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.connector = UsgsEarthquakeConnector(lakehouse_path=self.tmp_dir)

    def test_parse_response_valid(self):
        """Test parsing a valid USGS GeoJSON response."""
        sample_response = {
            "features": [
                {
                    "id": "us7000test",
                    "properties": {
                        "mag": 5.5,
                        "place": "100 km NW of Test City",
                        "time": 1720000000000,
                        "updated": 1720086400000,
                        "url": "http://earthquake.usgs.gov/test",
                        "detail": "http://test.com/detail",
                        "felt": 200,
                        "cdi": 4.5,
                        "mmi": 5.0,
                        "alert": "green",
                        "status": "reviewed",
                        "tsunami": 0,
                        "sig": 500,
                        "net": "us",
                        "code": "7000test",
                        "type": "earthquake",
                    },
                    "geometry": {"type": "Point", "coordinates": [-120.5, 35.2, 10.0]},
                }
            ]
        }

        records = self.connector.parse_response(sample_response)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["earthquake_id"], "us7000test")
        self.assertEqual(records[0]["magnitude"], 5.5)
        self.assertEqual(records[0]["longitude"], -120.5)
        self.assertEqual(records[0]["latitude"], 35.2)
        self.assertEqual(records[0]["depth"], 10.0)
        self.assertEqual(records[0]["_source_api"], "usgs_earthquakes")

    def test_parse_response_missing_geometry(self):
        """Test handling of missing geometry."""
        sample = {
            "features": [
                {
                    "id": "us_nogeom",
                    "properties": {"mag": 3.0, "place": "Unknown"},
                    "geometry": {"coordinates": []},
                }
            ]
        }
        records = self.connector.parse_response(sample)
        self.assertEqual(len(records), 1)
        self.assertIsNone(records[0]["longitude"])


class TestNoaaAlertsConnector(unittest.TestCase):
    """Tests for NOAA Alerts connector."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.connector = NoaaAlertsConnector(lakehouse_path=self.tmp_dir)

    def test_parse_response_valid(self):
        """Test parsing a valid NOAA alerts response."""
        sample_response = {
            "features": [
                {
                    "properties": {
                        "id": "urn:oid:2.49.0.1.840.0.test001",
                        "event": "Tornado Warning",
                        "severity": "Extreme",
                        "certainty": "Observed",
                        "urgency": "Immediate",
                        "headline": "Test tornado warning",
                        "description": "A test tornado has been observed.",
                        "instruction": "Take cover now!",
                        "areaDesc": "Test County",
                        "affectedZones": ["https://api.weather.gov/zones/test"],
                        "onset": "2024-07-15T15:00:00-05:00",
                        "expires": "2024-07-15T16:00:00-05:00",
                        "senderName": "NWS Test",
                    }
                }
            ]
        }

        records = self.connector.parse_response(sample_response)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event_type"], "Tornado Warning")
        self.assertEqual(records[0]["severity"], "Extreme")
        self.assertEqual(records[0]["_source_api"], "noaa_alerts")


class TestBaseConnector(unittest.TestCase):
    """Tests for BaseConnector shared functionality."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.connector = NasaEonetConnector(lakehouse_path=self.tmp_dir)

    def test_generate_dedup_key(self):
        """Test dedup key generation is deterministic."""
        key1 = self.connector.generate_dedup_key("a", "b", "c")
        key2 = self.connector.generate_dedup_key("a", "b", "c")
        key3 = self.connector.generate_dedup_key("a", "b", "d")

        self.assertEqual(key1, key2)
        self.assertNotEqual(key1, key3)
        self.assertEqual(len(key1), 32)

    def test_add_provenance(self):
        """Test provenance metadata is added correctly."""
        record = {"test": "value"}
        result = self.connector.add_provenance(record)

        self.assertIn("_ingestion_timestamp", result)
        self.assertIn("_ingestion_date", result)
        self.assertEqual(result["_source_api"], "nasa_eonet")

    def test_write_to_bronze_creates_file(self):
        """Test writing records creates JSONL file."""
        records = [
            {"id": "1", "value": "test1"},
            {"id": "2", "value": "test2"},
        ]

        count = self.connector.write_to_bronze(records, "test_table")

        self.assertEqual(count, 2)
        output_dir = os.path.join(self.tmp_dir, "test_table")
        self.assertTrue(os.path.exists(output_dir))
        files = os.listdir(output_dir)
        self.assertEqual(len(files), 1)

        # Verify JSONL format
        with open(os.path.join(output_dir, files[0])) as f:
            lines = f.readlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["id"], "1")

    def test_write_to_bronze_empty(self):
        """Test writing empty records returns 0."""
        count = self.connector.write_to_bronze([], "empty_table")
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
