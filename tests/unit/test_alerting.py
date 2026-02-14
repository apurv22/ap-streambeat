from models.serving import AnomalyResult
from processor.alerting import AlertingEngine


class TestAlertingEngine:
    def setup_method(self):
        self.engine = AlertingEngine()

    def test_no_alert_when_not_anomalous(self):
        result = AnomalyResult(
            is_anomaly=False, score=0.0, severity="low", contributing_features=[]
        )
        alert = self.engine.generate_alert("us-east-1", result, {})
        assert alert is None

    def test_alert_generated_for_anomaly(self):
        result = AnomalyResult(
            is_anomaly=True,
            score=-0.3,
            severity="high",
            contributing_features=["buffer_ratio_p95", "error_rate"],
        )
        metrics = {
            "buffer_ratio_p95": 0.30,
            "error_rate": 0.10,
            "startup_ms_p95": 200,
        }
        alert = self.engine.generate_alert("us-east-1", result, metrics)
        assert alert is not None
        assert alert["cdn_region"] == "us-east-1"
        assert alert["severity"] == "high"
        assert alert["anomaly_score"] == -0.3
        assert "buffer_ratio" in alert["message"].lower() or "Buffer" in alert["message"]

    def test_alert_severity_matches(self):
        result = AnomalyResult(
            is_anomaly=True,
            score=-0.5,
            severity="critical",
            contributing_features=["error_rate"],
        )
        metrics = {"error_rate": 0.15}
        alert = self.engine.generate_alert("eu-west-1", result, metrics)
        assert alert["severity"] == "critical"

    def test_alert_has_required_fields(self):
        result = AnomalyResult(
            is_anomaly=True,
            score=-0.2,
            severity="high",
            contributing_features=["startup_ms_p95"],
        )
        metrics = {"startup_ms_p95": 3000}
        alert = self.engine.generate_alert("ap-southeast-1", result, metrics)
        assert "cdn_region" in alert
        assert "severity" in alert
        assert "anomaly_score" in alert
        assert "contributing_features" in alert
        assert "message" in alert
        assert "created_at" in alert

    def test_alert_message_uses_template(self):
        result = AnomalyResult(
            is_anomaly=True,
            score=-0.15,
            severity="high",
            contributing_features=["error_rate"],
        )
        metrics = {"error_rate": 0.10}
        alert = self.engine.generate_alert("us-east-1", result, metrics)
        assert "Error rate" in alert["message"] or "error" in alert["message"].lower()
