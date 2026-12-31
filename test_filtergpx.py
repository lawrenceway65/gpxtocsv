import csv
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from gpxpy.gpx import GPXTrackPoint

from filtergpx import GPXcsv, MILE, MetadataCSV, Splits, TrackData, get_activity_type


def point(seconds):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return GPXTrackPoint(time=start + timedelta(seconds=seconds))


class ElapsedTimeTests(unittest.TestCase):
    def test_point_speed_uses_fractional_seconds(self):
        points = GPXcsv(point(0))
        points.process_point(point(0.5), 3)
        row = next(csv.DictReader(points.csv_data.splitlines()))
        self.assertEqual(float(row['Incr Time']), 0.5)
        self.assertEqual(float(row['Speed(m/s)']), 6)

    def test_duplicate_time_keeps_distance_and_next_speed(self):
        points = GPXcsv(point(0))
        points.process_point(point(0), 2)
        points.process_point(point(2), 8)
        first, second = csv.DictReader(points.csv_data.splitlines())
        self.assertEqual(first['Speed(m/s)'], '')
        self.assertEqual(float(second['Total Distance']), 10)
        self.assertEqual(float(second['Speed(m/s)']), 4)

    def test_out_of_order_point_has_no_speed(self):
        points = GPXcsv(point(1))
        points.process_point(point(0), 3)
        row = next(csv.DictReader(points.csv_data.splitlines()))
        self.assertEqual(float(row['Incr Time']), -1)
        self.assertEqual(row['Speed(m/s)'], '')

    def test_pace_includes_whole_days(self):
        start = point(0)
        finish = point(24 * 3600 + 60)
        track = TrackData(start)
        track.last_point = finish
        track.track_distance = 100 * MILE
        self.assertEqual(get_activity_type(track), 'Hike')

        splits = Splits(start)
        splits.process_point(finish, MILE, MILE)
        row = next(csv.DictReader(splits.csv_data.splitlines()))
        self.assertEqual(row['Split Time'], '1 day, 0:01:00')
        self.assertEqual(row['Total Time'], '1 day, 0:01:00')
        self.assertEqual(float(row['Pace']), 1441)

    def test_multiday_metadata_keeps_location_in_its_column(self):
        track = TrackData(point(0))
        track.last_point = point(86460)
        track.track_distance = MILE
        track._locality_string = 'London'
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'metadata.csv'
            metadata = MetadataCSV()
            metadata.metadata_csv_filename = str(path)
            metadata.write('123', 'Hike', track)
            row = next(csv.DictReader(path.read_text().splitlines()))
            self.assertEqual(row['Duration'], '1 day, 0:01:00')
            self.assertEqual(row['Location'], 'London')
