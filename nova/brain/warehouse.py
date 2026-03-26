"""
Data Warehouse — Snowflake
Central truth store for all nurse data. Every agent reads and writes here.
dbt transforms raw events into clean agent-queryable tables.
"""
import structlog
from datetime import datetime, timezone
from typing import Any

import snowflake.connector

from nova.config import SnowflakeConfig

log = structlog.get_logger()


class DataWarehouse:
    """Snowflake-backed data warehouse — the persistent audit trail and analytics layer."""

    def __init__(self, config: SnowflakeConfig):
        self.config = config
        self._conn = None

    def _get_conn(self):
        if self._conn is None or self._conn.is_closed():
            self._conn = snowflake.connector.connect(
                account=self.config.account,
                user=self.config.user,
                password=self.config.password,
                warehouse=self.config.warehouse,
                database=self.config.database,
                schema=self.config.schema,
                role=self.config.role,
            )
        return self._conn

    async def execute(self, sql: str, params: tuple | None = None) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.cursor(snowflake.connector.DictCursor)
        try:
            cursor.execute(sql, params or ())
            return cursor.fetchall()
        finally:
            cursor.close()

    async def execute_many(self, sql: str, data: list[tuple]) -> int:
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            cursor.executemany(sql, data)
            return cursor.rowcount
        finally:
            cursor.close()

    # --- Agent Run Logging ---

    async def log_agent_run(
        self,
        agent_name: str,
        version: str,
        status: str,
        metrics: dict[str, Any],
        duration_seconds: float,
    ) -> None:
        await self.execute(
            """INSERT INTO nova_agent_runs
               (agent_name, version, status, metrics, duration_seconds, run_at)
               VALUES (%s, %s, %s, PARSE_JSON(%s), %s, %s)""",
            (agent_name, version, status, str(metrics), duration_seconds,
             datetime.now(timezone.utc).isoformat()),
        )

    # --- Content Tracking ---

    async def store_content(
        self,
        content_id: str,
        content_text: str,
        platform: str,
        persona: str,
        content_type: str,
        created_by: str,
        status: str = "draft",
    ) -> None:
        await self.execute(
            """INSERT INTO nova_content
               (content_id, content_text, platform, persona, content_type, created_by, status, created_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (content_id, content_text, platform, persona, content_type, created_by, status,
             datetime.now(timezone.utc).isoformat()),
        )

    async def update_content_metrics(
        self,
        content_id: str,
        metrics: dict[str, float],
    ) -> None:
        await self.execute(
            """UPDATE nova_content
               SET impressions = %s, clicks = %s, saves = %s, shares = %s,
                   comments = %s, ctr = %s, save_rate = %s, share_rate = %s,
                   updated_at = %s
               WHERE content_id = %s""",
            (
                metrics.get("impressions", 0), metrics.get("clicks", 0),
                metrics.get("saves", 0), metrics.get("shares", 0),
                metrics.get("comments", 0), metrics.get("ctr", 0),
                metrics.get("save_rate", 0), metrics.get("share_rate", 0),
                datetime.now(timezone.utc).isoformat(), content_id,
            ),
        )

    # --- Movement Entry Tracking ---

    async def store_entry(
        self,
        entry_id: str,
        nurse_id: str,
        platform: str,
        content_url: str,
        detected_by: str,
        is_organic: bool,
    ) -> None:
        await self.execute(
            """INSERT INTO nova_movement_entries
               (entry_id, nurse_id, platform, content_url, detected_by, is_organic, detected_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (entry_id, nurse_id, platform, content_url, detected_by, is_organic,
             datetime.now(timezone.utc).isoformat()),
        )

    async def get_entry_count(self, days: int = 30) -> int:
        result = await self.execute(
            """SELECT COUNT(*) as cnt FROM nova_movement_entries
               WHERE detected_at >= DATEADD(day, -%s, CURRENT_TIMESTAMP())""",
            (days,),
        )
        return result[0]["CNT"] if result else 0

    # --- Nurse Profiles ---

    async def get_nurse_profile(self, nurse_id: str) -> dict | None:
        result = await self.execute(
            "SELECT * FROM nova_nurse_profiles WHERE nurse_id = %s", (nurse_id,)
        )
        return result[0] if result else None

    async def get_nurses_by_persona(self, persona: str, limit: int = 1000) -> list[dict]:
        return await self.execute(
            "SELECT * FROM nova_nurse_profiles WHERE persona = %s LIMIT %s",
            (persona, limit),
        )

    # --- Ad Performance ---

    async def store_ad_performance(
        self,
        ad_id: str,
        platform: str,
        creative_id: str,
        audience_pool: str,
        spend: float,
        impressions: int,
        clicks: int,
        conversions: int,
        cpl: float,
        ctr: float,
        roas: float,
    ) -> None:
        await self.execute(
            """INSERT INTO nova_ad_performance
               (ad_id, platform, creative_id, audience_pool, spend, impressions,
                clicks, conversions, cpl, ctr, roas, recorded_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (ad_id, platform, creative_id, audience_pool, spend, impressions,
             clicks, conversions, cpl, ctr, roas,
             datetime.now(timezone.utc).isoformat()),
        )

    # --- Scholarship ---

    async def get_scholarship_entries(self, month: str) -> list[dict]:
        return await self.execute(
            """SELECT * FROM nova_movement_entries
               WHERE TO_CHAR(detected_at, 'YYYY-MM') = %s
               ORDER BY share_count DESC""",
            (month,),
        )

    # --- Analytics Queries ---

    async def get_pilot_metrics(self) -> dict:
        """Get all metrics needed for pilot go/no-go gates."""
        result = await self.execute("""
            SELECT
                COUNT(*) as total_entries,
                COUNT(CASE WHEN is_organic THEN 1 END) as organic_entries,
                AVG(save_rate) as avg_save_rate,
                AVG(share_rate) as avg_share_rate,
                AVG(cpl) as avg_cpl,
                AVG(ctr) as avg_ctr
            FROM nova_content c
            LEFT JOIN nova_ad_performance a ON c.content_id = a.creative_id
            WHERE c.created_at >= DATEADD(day, -14, CURRENT_TIMESTAMP())
        """)
        return result[0] if result else {}

    async def get_scale_gate_metrics(self, phase: int) -> dict:
        """Get metrics for scale gate decisions."""
        if phase == 1:
            return await self.execute("""
                SELECT
                    (SELECT COUNT(*) FROM nova_movement_entries WHERE is_organic) as organic_entries,
                    (SELECT COUNT(DISTINCT nurse_id) FROM nova_nurse_profiles
                     WHERE lookalike_seed = TRUE) as seed_size,
                    (SELECT AVG(cpl) FROM nova_ad_performance
                     WHERE recorded_at >= DATEADD(day, -7, CURRENT_TIMESTAMP())) as recent_cpl,
                    (SELECT AVG(roas) FROM nova_ad_performance
                     WHERE recorded_at >= DATEADD(day, -7, CURRENT_TIMESTAMP())) as recent_roas
            """)
        return {}

    def close(self):
        if self._conn and not self._conn.is_closed():
            self._conn.close()
