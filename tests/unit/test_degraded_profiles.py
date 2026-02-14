from dataclasses import asdict

from simulator.profiles.base_profile import REGION_BASELINES


class TestBufferingSpike:
    def test_elevated_buffer_ratio(self, degraded_buffering_events):
        mean_buffer = sum(e.buffer_ratio for e in degraded_buffering_events) / len(
            degraded_buffering_events
        )
        baseline = REGION_BASELINES["us-east-1"].buffer_ratio_mean
        # BufferingSpike should produce mean buffer_ratio >> baseline
        assert mean_buffer > 5 * baseline

    def test_elevated_rebuffer_count(self, degraded_buffering_events):
        mean_rebuffer = sum(e.rebuffer_count for e in degraded_buffering_events) / len(
            degraded_buffering_events
        )
        # Normally rebuffer_count is ~0.18, during spike should be 3-8
        assert mean_rebuffer > 2.0


class TestErrorStorm:
    def test_elevated_error_rate(self, degraded_error_events):
        error_count = sum(1 for e in degraded_error_events if e.error_code is not None)
        error_rate = error_count / len(degraded_error_events)
        baseline = REGION_BASELINES["us-east-1"].error_rate
        # ErrorStorm should produce error_rate >> baseline
        assert error_rate > 3 * baseline

    def test_error_codes_are_expected(self, degraded_error_events):
        codes = {e.error_code for e in degraded_error_events if e.error_code}
        assert codes.issubset({"cdn_timeout", "origin_error", "abr_failure"})


class TestBitrateCollapse:
    def test_low_bitrate_dominance(self, degraded_bitrate_events):
        low_bitrate = sum(
            1 for e in degraded_bitrate_events if e.bitrate_kbps <= 480
        )
        ratio = low_bitrate / len(degraded_bitrate_events)
        # 80% should be at 360/480
        assert ratio > 0.50  # Conservative threshold accounting for baseline mix

    def test_elevated_bitrate_switches(self, degraded_bitrate_events):
        mean_switches = sum(
            e.bitrate_switches for e in degraded_bitrate_events
        ) / len(degraded_bitrate_events)
        # Normal ~0.3, during collapse should be 3-6
        assert mean_switches > 2.0


class TestStartupDegradation:
    def test_elevated_startup_time(self, degraded_startup_events):
        session_starts = [
            e for e in degraded_startup_events if e.is_session_start
        ]
        if session_starts:
            mean_startup = sum(e.startup_time_ms for e in session_starts) / len(
                session_starts
            )
            # Normal ~180ms, during degradation should be 2000-5000ms
            assert mean_startup > 1000

    def test_non_starts_unaffected(self, degraded_startup_events):
        non_starts = [
            e for e in degraded_startup_events if not e.is_session_start
        ]
        if non_starts:
            # Non-session-starts should have startup_time_ms == 0
            for e in non_starts:
                assert e.startup_time_ms == 0
