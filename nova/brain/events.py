"""
Event Bus — Apache Kafka
Every event from every source streams here in real time.
Agents subscribe. World changes. Agents react within seconds.
"""
import json
import structlog
from datetime import datetime, timezone
from typing import Any, Callable, Awaitable

from confluent_kafka import Producer, Consumer, KafkaError
from confluent_kafka.admin import AdminClient, NewTopic

from nova.config import KafkaConfig

log = structlog.get_logger()


class EventBus:
    """Kafka-backed event bus for real-time agent coordination."""

    def __init__(self, config: KafkaConfig):
        self.config = config
        self._producer_config = {
            "bootstrap.servers": config.bootstrap_servers,
            "security.protocol": config.security_protocol,
            "sasl.mechanisms": config.sasl_mechanism,
            "sasl.username": config.sasl_username,
            "sasl.password": config.sasl_password,
        }
        self._producer = Producer(self._producer_config)

    def _delivery_report(self, err, msg):
        if err:
            log.error("kafka.delivery_failed", error=str(err), topic=msg.topic())
        else:
            log.debug("kafka.delivered", topic=msg.topic(), partition=msg.partition())

    async def publish(self, topic: str, event: dict[str, Any]) -> None:
        """Publish an event to a Kafka topic."""
        event["_published_at"] = datetime.now(timezone.utc).isoformat()
        event["_topic"] = topic
        self._producer.produce(
            topic=topic,
            value=json.dumps(event).encode("utf-8"),
            callback=self._delivery_report,
        )
        self._producer.poll(0)

    async def flush(self) -> None:
        self._producer.flush()

    def create_consumer(self, group_id: str, topics: list[str]) -> "EventConsumer":
        """Create a consumer for an agent to subscribe to event topics."""
        return EventConsumer(self.config, group_id, topics)

    # --- Convenience publishers for common events ---

    async def emit_social_event(self, platform: str, event_type: str, data: dict) -> None:
        await self.publish(self.config.topic_social_events, {
            "platform": platform, "event_type": event_type, **data,
        })

    async def emit_email_event(self, event_type: str, data: dict) -> None:
        await self.publish(self.config.topic_email_events, {
            "event_type": event_type, **data,
        })

    async def emit_ad_event(self, platform: str, event_type: str, data: dict) -> None:
        await self.publish(self.config.topic_ad_events, {
            "platform": platform, "event_type": event_type, **data,
        })

    async def emit_product_event(self, event_type: str, data: dict) -> None:
        await self.publish(self.config.topic_product_events, {
            "event_type": event_type, **data,
        })

    async def emit_agent_action(self, agent_name: str, action: str, data: dict) -> None:
        await self.publish(self.config.topic_agent_actions, {
            "agent": agent_name, "action": action, **data,
        })

    async def emit_brain_update(self, update_type: str, data: dict) -> None:
        await self.publish(self.config.topic_brain_updates, {
            "update_type": update_type, **data,
        })


class EventConsumer:
    """Kafka consumer for agents to subscribe to events."""

    def __init__(self, config: KafkaConfig, group_id: str, topics: list[str]):
        self._consumer = Consumer({
            "bootstrap.servers": config.bootstrap_servers,
            "security.protocol": config.security_protocol,
            "sasl.mechanisms": config.sasl_mechanism,
            "sasl.username": config.sasl_username,
            "sasl.password": config.sasl_password,
            "group.id": group_id,
            "auto.offset.reset": "latest",
            "enable.auto.commit": True,
        })
        self._consumer.subscribe(topics)
        self._running = False

    async def consume(
        self,
        handler: Callable[[dict], Awaitable[None]],
        poll_timeout: float = 1.0,
    ) -> None:
        """Consume events and pass to handler. Runs until stopped."""
        self._running = True
        while self._running:
            msg = self._consumer.poll(poll_timeout)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("kafka.consumer_error", error=msg.error())
                continue
            try:
                event = json.loads(msg.value().decode("utf-8"))
                await handler(event)
            except Exception as e:
                log.error("kafka.handler_error", error=str(e), topic=msg.topic())

    def stop(self):
        self._running = False
        self._consumer.close()
