from dataclasses import asdict

from simulator.event_generator import CDNEventGenerator, CDNTelemetryEvent


class TestCDNEventGenerator:
    def test_event_has_all_fields(self, event_generator):
        event = event_generator.generate_event("us-east-1", current_time=1000000.0)
        assert isinstance(event, CDNTelemetryEvent)
        d = asdict(event)
        expected_fields = {
            "event_id", "session_id", "user_id", "cdn_region", "cdn_node",
            "timestamp", "bitrate_kbps", "buffer_ratio", "startup_time_ms",
            "rebuffer_count", "bitrate_switches", "dropped_frames",
            "error_code", "error_count", "content_type", "resolution",
            "player_type", "is_session_start", "is_session_end",
        }
        assert set(d.keys()) == expected_fields

    def test_buffer_ratio_in_range(self, sample_events):
        for event in sample_events:
            assert 0.0 <= event.buffer_ratio <= 1.0

    def test_startup_time_non_negative(self, sample_events):
        for event in sample_events:
            assert event.startup_time_ms >= 0

    def test_error_code_valid(self, sample_events):
        valid_codes = {None, "cdn_timeout", "origin_error", "abr_failure"}
        for event in sample_events:
            assert event.error_code in valid_codes

    def test_region_valid(self, sample_events):
        for event in sample_events:
            assert event.cdn_region in CDNEventGenerator.REGIONS

    def test_bitrate_valid(self, sample_events):
        valid_bitrates = {360, 480, 720, 1080, 1440, 2160}
        for event in sample_events:
            assert event.bitrate_kbps in valid_bitrates

    def test_resolution_matches_bitrate(self, sample_events):
        for event in sample_events:
            assert event.resolution == f"{event.bitrate_kbps}p"

    def test_content_type_valid(self, sample_events):
        for event in sample_events:
            assert event.content_type in ("live", "vod")

    def test_player_type_valid(self, sample_events):
        for event in sample_events:
            assert event.player_type in ("web", "ios", "android", "smart_tv")

    def test_generate_batch(self, event_generator):
        batch = event_generator.generate_batch(count=50, current_time=1000000.0)
        assert len(batch) >= 3  # At least one per region
        regions = {e.cdn_region for e in batch}
        assert len(regions) >= 2  # Should cover multiple regions

    def test_to_dict(self, event_generator):
        event = event_generator.generate_event("us-east-1", current_time=1000000.0)
        d = CDNEventGenerator.to_dict(event)
        assert isinstance(d, dict)
        assert d["cdn_region"] == "us-east-1"

    def test_to_json(self, event_generator):
        import json
        event = event_generator.generate_event("eu-west-1", current_time=1000000.0)
        j = CDNEventGenerator.to_json(event)
        parsed = json.loads(j)
        assert parsed["cdn_region"] == "eu-west-1"

    def test_deterministic_with_seed(self):
        gen1 = CDNEventGenerator(seed=99)
        gen2 = CDNEventGenerator(seed=99)
        e1 = gen1.generate_event("us-east-1", current_time=1000000.0)
        e2 = gen2.generate_event("us-east-1", current_time=1000000.0)
        assert e1.buffer_ratio == e2.buffer_ratio
        assert e1.bitrate_kbps == e2.bitrate_kbps
