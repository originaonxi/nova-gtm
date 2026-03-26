"""
NOVA GTM Agent System — Master Configuration
All Fortune 500 APIs, all environments, all agent settings.
"""
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AnthropicConfig:
    api_key: str = field(default_factory=lambda: os.environ["ANTHROPIC_API_KEY"])
    orchestrator_model: str = "claude-opus-4-6"
    strategy_model: str = "claude-opus-4-6"
    mid_tier_model: str = "claude-sonnet-4-6"
    scale_model: str = "claude-haiku-4-5-20251001"
    max_tokens: int = 8192


@dataclass
class OpenAIConfig:
    api_key: str = field(default_factory=lambda: os.environ["OPENAI_API_KEY"])
    creative_model: str = "gpt-4o"
    embedding_model: str = "text-embedding-3-large"
    embedding_dimensions: int = 3072


@dataclass
class XAIConfig:
    api_key: str = field(default_factory=lambda: os.environ["XAI_API_KEY"])
    model: str = "grok-3"


@dataclass
class PerplexityConfig:
    api_key: str = field(default_factory=lambda: os.environ["PERPLEXITY_API_KEY"])
    model: str = "sonar-pro"


# --- Data Infrastructure ---

@dataclass
class SnowflakeConfig:
    account: str = field(default_factory=lambda: os.environ["SNOWFLAKE_ACCOUNT"])
    user: str = field(default_factory=lambda: os.environ["SNOWFLAKE_USER"])
    password: str = field(default_factory=lambda: os.environ["SNOWFLAKE_PASSWORD"])
    warehouse: str = "NOVA_WH"
    database: str = "NOVA_DB"
    schema: str = "PUBLIC"
    role: str = "NOVA_AGENT_ROLE"


@dataclass
class KafkaConfig:
    bootstrap_servers: str = field(default_factory=lambda: os.environ["KAFKA_BOOTSTRAP_SERVERS"])
    security_protocol: str = "SASL_SSL"
    sasl_mechanism: str = "PLAIN"
    sasl_username: str = field(default_factory=lambda: os.environ.get("KAFKA_USERNAME", ""))
    sasl_password: str = field(default_factory=lambda: os.environ.get("KAFKA_PASSWORD", ""))
    # Event topics
    topic_social_events: str = "nova.social.events"
    topic_email_events: str = "nova.email.events"
    topic_ad_events: str = "nova.ads.events"
    topic_product_events: str = "nova.product.events"
    topic_agent_actions: str = "nova.agent.actions"
    topic_brain_updates: str = "nova.brain.updates"


@dataclass
class RedisConfig:
    url: str = field(default_factory=lambda: os.environ["REDIS_URL"])
    ttl_working_memory: int = 86400  # 24 hours
    ttl_rate_limit: int = 14400  # 4 hours (nurse contact cooldown)
    ttl_budget_state: int = 86400


@dataclass
class PineconeConfig:
    api_key: str = field(default_factory=lambda: os.environ["PINECONE_API_KEY"])
    environment: str = field(default_factory=lambda: os.environ.get("PINECONE_ENV", "us-east-1"))
    index_name: str = "nova-nurse-memory"
    dimensions: int = 3072  # text-embedding-3-large
    metric: str = "cosine"


@dataclass
class Mem0Config:
    api_key: str = field(default_factory=lambda: os.environ["MEM0_API_KEY"])
    org_id: str = field(default_factory=lambda: os.environ.get("MEM0_ORG_ID", "simplenursing"))


@dataclass
class ElasticsearchConfig:
    cloud_id: str = field(default_factory=lambda: os.environ["ELASTICSEARCH_CLOUD_ID"])
    api_key: str = field(default_factory=lambda: os.environ["ELASTICSEARCH_API_KEY"])
    index_content: str = "nova-content"
    index_nurses: str = "nova-nurses"
    index_patterns: str = "nova-patterns"


# --- Customer Data & Identity ---

@dataclass
class HubSpotConfig:
    api_key: str = field(default_factory=lambda: os.environ["HUBSPOT_API_KEY"])
    portal_id: str = field(default_factory=lambda: os.environ.get("HUBSPOT_PORTAL_ID", ""))


@dataclass
class SalesforceDataCloudConfig:
    instance_url: str = field(default_factory=lambda: os.environ["SFDC_INSTANCE_URL"])
    client_id: str = field(default_factory=lambda: os.environ["SFDC_CLIENT_ID"])
    client_secret: str = field(default_factory=lambda: os.environ["SFDC_CLIENT_SECRET"])


@dataclass
class SegmentConfig:
    write_key: str = field(default_factory=lambda: os.environ["SEGMENT_WRITE_KEY"])
    space_id: str = field(default_factory=lambda: os.environ.get("SEGMENT_SPACE_ID", ""))


@dataclass
class LiveRampConfig:
    api_key: str = field(default_factory=lambda: os.environ["LIVERAMP_API_KEY"])


@dataclass
class SixSenseConfig:
    api_key: str = field(default_factory=lambda: os.environ["SIXSENSE_API_KEY"])


@dataclass
class BomboraConfig:
    api_key: str = field(default_factory=lambda: os.environ["BOMBORA_API_KEY"])


# --- Paid Media & Attribution ---

@dataclass
class MetaAdsConfig:
    access_token: str = field(default_factory=lambda: os.environ["META_ACCESS_TOKEN"])
    app_id: str = field(default_factory=lambda: os.environ.get("META_APP_ID", ""))
    app_secret: str = field(default_factory=lambda: os.environ.get("META_APP_SECRET", ""))
    ad_account_id: str = field(default_factory=lambda: os.environ["META_AD_ACCOUNT_ID"])
    pixel_id: str = field(default_factory=lambda: os.environ.get("META_PIXEL_ID", ""))


@dataclass
class TikTokAdsConfig:
    access_token: str = field(default_factory=lambda: os.environ["TIKTOK_ACCESS_TOKEN"])
    advertiser_id: str = field(default_factory=lambda: os.environ["TIKTOK_ADVERTISER_ID"])
    pixel_id: str = field(default_factory=lambda: os.environ.get("TIKTOK_PIXEL_ID", ""))


@dataclass
class GoogleAdsConfig:
    developer_token: str = field(default_factory=lambda: os.environ["GOOGLE_ADS_DEVELOPER_TOKEN"])
    client_id: str = field(default_factory=lambda: os.environ["GOOGLE_ADS_CLIENT_ID"])
    client_secret: str = field(default_factory=lambda: os.environ["GOOGLE_ADS_CLIENT_SECRET"])
    refresh_token: str = field(default_factory=lambda: os.environ["GOOGLE_ADS_REFRESH_TOKEN"])
    customer_id: str = field(default_factory=lambda: os.environ["GOOGLE_ADS_CUSTOMER_ID"])


@dataclass
class NorthbeamConfig:
    api_key: str = field(default_factory=lambda: os.environ["NORTHBEAM_API_KEY"])


# --- Content & Creative ---

@dataclass
class ElevenLabsConfig:
    api_key: str = field(default_factory=lambda: os.environ["ELEVENLABS_API_KEY"])


@dataclass
class RunwayConfig:
    api_key: str = field(default_factory=lambda: os.environ["RUNWAY_API_KEY"])


@dataclass
class HeyGenConfig:
    api_key: str = field(default_factory=lambda: os.environ["HEYGEN_API_KEY"])


@dataclass
class CanvaConfig:
    api_key: str = field(default_factory=lambda: os.environ["CANVA_API_KEY"])


# --- Social & Monitoring ---

@dataclass
class SprinklrConfig:
    api_key: str = field(default_factory=lambda: os.environ["SPRINKLR_API_KEY"])
    environment: str = field(default_factory=lambda: os.environ.get("SPRINKLR_ENV", "prod2"))


# --- Influencer & PR ---

@dataclass
class ModashConfig:
    api_key: str = field(default_factory=lambda: os.environ["MODASH_API_KEY"])


@dataclass
class CisionConfig:
    api_key: str = field(default_factory=lambda: os.environ["CISION_API_KEY"])


# --- Email & Messaging ---

@dataclass
class KlaviyoConfig:
    api_key: str = field(default_factory=lambda: os.environ["KLAVIYO_API_KEY"])


@dataclass
class TwilioConfig:
    account_sid: str = field(default_factory=lambda: os.environ["TWILIO_ACCOUNT_SID"])
    auth_token: str = field(default_factory=lambda: os.environ["TWILIO_AUTH_TOKEN"])


# --- Payments & Legal ---

@dataclass
class StripeConfig:
    api_key: str = field(default_factory=lambda: os.environ["STRIPE_API_KEY"])


@dataclass
class DocuSignConfig:
    integration_key: str = field(default_factory=lambda: os.environ["DOCUSIGN_INTEGRATION_KEY"])
    account_id: str = field(default_factory=lambda: os.environ["DOCUSIGN_ACCOUNT_ID"])
    base_url: str = field(default_factory=lambda: os.environ.get("DOCUSIGN_BASE_URL", ""))


@dataclass
class JumioConfig:
    api_token: str = field(default_factory=lambda: os.environ["JUMIO_API_TOKEN"])
    api_secret: str = field(default_factory=lambda: os.environ["JUMIO_API_SECRET"])


# --- Collaboration & Observability ---

@dataclass
class TeamsConfig:
    webhook_content_approval: str = field(default_factory=lambda: os.environ["TEAMS_WEBHOOK_CONTENT_APPROVAL"])
    webhook_budget_gate: str = field(default_factory=lambda: os.environ["TEAMS_WEBHOOK_BUDGET_GATE"])
    webhook_scholarship: str = field(default_factory=lambda: os.environ["TEAMS_WEBHOOK_SCHOLARSHIP"])
    webhook_daily_report: str = field(default_factory=lambda: os.environ["TEAMS_WEBHOOK_DAILY_REPORT"])
    webhook_crisis_alert: str = field(default_factory=lambda: os.environ["TEAMS_WEBHOOK_CRISIS_ALERT"])
    webhook_kill_switch: str = field(default_factory=lambda: os.environ["TEAMS_WEBHOOK_KILL_SWITCH"])


@dataclass
class JiraConfig:
    url: str = field(default_factory=lambda: os.environ["JIRA_URL"])
    email: str = field(default_factory=lambda: os.environ["JIRA_EMAIL"])
    api_token: str = field(default_factory=lambda: os.environ["JIRA_API_TOKEN"])
    project_key: str = "NOVA"


@dataclass
class ConfluenceConfig:
    url: str = field(default_factory=lambda: os.environ["CONFLUENCE_URL"])
    email: str = field(default_factory=lambda: os.environ["CONFLUENCE_EMAIL"])
    api_token: str = field(default_factory=lambda: os.environ["CONFLUENCE_API_TOKEN"])
    space_key: str = "NOVA"


@dataclass
class LookerConfig:
    base_url: str = field(default_factory=lambda: os.environ["LOOKER_BASE_URL"])
    client_id: str = field(default_factory=lambda: os.environ["LOOKER_CLIENT_ID"])
    client_secret: str = field(default_factory=lambda: os.environ["LOOKER_CLIENT_SECRET"])


@dataclass
class PagerDutyConfig:
    api_key: str = field(default_factory=lambda: os.environ["PAGERDUTY_API_KEY"])
    service_id: str = field(default_factory=lambda: os.environ.get("PAGERDUTY_SERVICE_ID", ""))


@dataclass
class WandBConfig:
    api_key: str = field(default_factory=lambda: os.environ["WANDB_API_KEY"])
    project: str = "nova-gtm"
    entity: str = "simplenursing"


# --- ML ---

@dataclass
class SageMakerConfig:
    region: str = field(default_factory=lambda: os.environ.get("AWS_REGION", "us-east-1"))
    endpoint_propensity: str = "nova-nurse-propensity"
    role_arn: str = field(default_factory=lambda: os.environ.get("SAGEMAKER_ROLE_ARN", ""))


@dataclass
class DatabricksConfig:
    host: str = field(default_factory=lambda: os.environ["DATABRICKS_HOST"])
    token: str = field(default_factory=lambda: os.environ["DATABRICKS_TOKEN"])


# --- Master Config ---

@dataclass
class NovaConfig:
    """Master configuration — every Fortune 500 API in one place."""
    # AI
    anthropic: AnthropicConfig = field(default_factory=AnthropicConfig)
    openai: OpenAIConfig = field(default_factory=OpenAIConfig)
    xai: XAIConfig = field(default_factory=XAIConfig)
    perplexity: PerplexityConfig = field(default_factory=PerplexityConfig)
    # Data infra
    snowflake: SnowflakeConfig = field(default_factory=SnowflakeConfig)
    kafka: KafkaConfig = field(default_factory=KafkaConfig)
    redis: RedisConfig = field(default_factory=RedisConfig)
    pinecone: PineconeConfig = field(default_factory=PineconeConfig)
    mem0: Mem0Config = field(default_factory=Mem0Config)
    elasticsearch: ElasticsearchConfig = field(default_factory=ElasticsearchConfig)
    # Customer data
    hubspot: HubSpotConfig = field(default_factory=HubSpotConfig)
    salesforce_dc: SalesforceDataCloudConfig = field(default_factory=SalesforceDataCloudConfig)
    segment: SegmentConfig = field(default_factory=SegmentConfig)
    liveramp: LiveRampConfig = field(default_factory=LiveRampConfig)
    sixsense: SixSenseConfig = field(default_factory=SixSenseConfig)
    bombora: BomboraConfig = field(default_factory=BomboraConfig)
    # Paid media
    meta_ads: MetaAdsConfig = field(default_factory=MetaAdsConfig)
    tiktok_ads: TikTokAdsConfig = field(default_factory=TikTokAdsConfig)
    google_ads: GoogleAdsConfig = field(default_factory=GoogleAdsConfig)
    northbeam: NorthbeamConfig = field(default_factory=NorthbeamConfig)
    # Content
    elevenlabs: ElevenLabsConfig = field(default_factory=ElevenLabsConfig)
    runway: RunwayConfig = field(default_factory=RunwayConfig)
    heygen: HeyGenConfig = field(default_factory=HeyGenConfig)
    canva: CanvaConfig = field(default_factory=CanvaConfig)
    # Social
    sprinklr: SprinklrConfig = field(default_factory=SprinklrConfig)
    # Influencer
    modash: ModashConfig = field(default_factory=ModashConfig)
    cision: CisionConfig = field(default_factory=CisionConfig)
    # Email
    klaviyo: KlaviyoConfig = field(default_factory=KlaviyoConfig)
    twilio: TwilioConfig = field(default_factory=TwilioConfig)
    # Payments
    stripe: StripeConfig = field(default_factory=StripeConfig)
    docusign: DocuSignConfig = field(default_factory=DocuSignConfig)
    jumio: JumioConfig = field(default_factory=JumioConfig)
    # Collaboration
    teams: TeamsConfig = field(default_factory=TeamsConfig)
    jira: JiraConfig = field(default_factory=JiraConfig)
    confluence: ConfluenceConfig = field(default_factory=ConfluenceConfig)
    # Observability
    looker: LookerConfig = field(default_factory=LookerConfig)
    pagerduty: PagerDutyConfig = field(default_factory=PagerDutyConfig)
    wandb: WandBConfig = field(default_factory=WandBConfig)
    # ML
    sagemaker: SageMakerConfig = field(default_factory=SageMakerConfig)
    databricks: DatabricksConfig = field(default_factory=DatabricksConfig)

    # --- NOVA System Settings ---
    version: str = "v1_pilot"  # v1_pilot | v2_single_persona | v3_all_personas | v4_autonomous
    daily_budget_cap: float = 500.0
    budget_gate_threshold: float = 500.0  # $ increase that requires human approval
    nurse_contact_cooldown_hours: int = 4
    reply_sla_minutes: int = 60
    crisis_keywords: list = field(default_factory=lambda: [
        "suicide", "kill myself", "end it", "can't go on", "give up on life",
        "self harm", "cutting", "overdose", "burnout crisis", "mental breakdown",
    ])
    movement_hashtag: str = "#WhyNursingMoment"
    brand_handle: str = "@SimpleNursing"
    scholarship_amount: float = 10000.0
    personas: list = field(default_factory=lambda: [
        "pre_nursing", "nursing_student", "nclex_prepper",
        "new_grad_rn", "experienced_rn", "travel_nurse",
    ])
    platforms: list = field(default_factory=lambda: [
        "tiktok", "instagram", "facebook", "youtube", "x", "pinterest", "spotify",
    ])
