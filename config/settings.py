from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    kafka_brokers: str = "localhost:9092"
    kafka_topic: str = "cdn-telemetry"
    kafka_group_id: str = "streambeat-processor-v1"

    postgres_url: str = "postgresql://streambeat:streambeat@localhost:5432/streambeat"

    redis_url: str = "redis://localhost:6379/0"

    s3_bucket: str = "ap-streambeat-models"
    s3_prefix: str = "models/isolation_forest"
    aws_region: str = "us-east-1"

    window_sizes: str = "60,300,3600"
    anomaly_contamination: float = 0.05
    anomaly_threshold: float = -0.1

    simulator_events_per_second: int = 100
    simulator_regions: str = "us-east-1,eu-west-1,ap-southeast-1"

    model_eval_min_recall: float = 0.80
    model_eval_max_fpr: float = 0.10

    @property
    def window_sizes_list(self) -> list[int]:
        return [int(w) for w in self.window_sizes.split(",")]

    @property
    def simulator_regions_list(self) -> list[str]:
        return [r.strip() for r in self.simulator_regions.split(",")]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
