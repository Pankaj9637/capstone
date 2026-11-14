import re
from typing import Dict, Tuple, List, Optional
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import PIIVaultEntry
from app.core.security import encrypt_pii, decrypt_pii
from app.core.config import settings
from app.core.logging import logger


class PIIRedactionService:
    """
    Privacy-first PII identification, redaction, and isolated vault storage.
    Ensures sensitive personal identifiers never reach LLMs or standard logs.
    """

    PATTERNS = {
        "STUDENT_ID": re.compile(r"\b(?:STU|APP|ROLL|ENR|PRN|REG)[-_]?\d{4,12}\b", re.IGNORECASE),
        "EMAIL": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
        "GOVT_ID": re.compile(r"\b[2-9]\d{3}[\s\-]\d{4}[\s\-]\d{4}\b|\b[A-Za-z]{5}\d{4}[A-Za-z]\b|\b\d{3}-\d{2}-\d{4}\b"),
        "PHONE": re.compile(r"(?:(?:\+?1[-.\s]?)?\(?[2-9]\d{2}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b|(?:\+91[\-\s]?|\b0|\b)[6789]\d{9}\b)")
    }

    def detect_and_redact(self, raw_text: str) -> Tuple[str, Dict[str, Tuple[str, str]]]:
        """
        Scans text for sensitive spans and replaces them with turn-scoped tokens.
        Handles non-overlapping token spans and avoids duplicate tokens for identical values.

        Returns:
            redacted_text: Text with placeholders (e.g. [EMAIL_1], [PHONE_1], [GOVT_ID_1])
            vault_items: Dict mapping placeholder -> (raw_value, entity_type)
        """
        matches = []
        for entity_type, pattern in self.PATTERNS.items():
            for m in pattern.finditer(raw_text):
                matches.append((m.start(), m.end(), entity_type, m.group(0)))

        if not matches:
            return raw_text, {}

        # Sort matches by start position, longest span first
        matches.sort(key=lambda x: (x[0], -(x[1] - x[0])))

        # Filter out overlapping sub-spans
        non_overlapping = []
        last_end = 0
        for start, end, etype, val in matches:
            if start >= last_end:
                non_overlapping.append({
                    "start": start,
                    "end": end,
                    "etype": etype,
                    "val": val
                })
                last_end = end

        # Assign placeholders in left-to-right reading order
        vault_items: Dict[str, Tuple[str, str]] = {}
        entity_counters: Dict[str, int] = {}
        for item in non_overlapping:
            etype = item["etype"]
            val = item["val"]
            existing = next((k for k, v in vault_items.items() if v[0] == val), None)
            if existing:
                item["placeholder"] = existing
            else:
                cnt = entity_counters.get(etype, 0) + 1
                entity_counters[etype] = cnt
                placeholder = f"[{etype}_{cnt}]"
                item["placeholder"] = placeholder
                vault_items[placeholder] = (val, etype.lower())

        # Replace spans from back to front to preserve string indices
        redacted = raw_text
        for item in sorted(non_overlapping, key=lambda x: x["start"], reverse=True):
            redacted = redacted[:item["start"]] + item["placeholder"] + redacted[item["end"]:]

        return redacted, vault_items

    async def persist_vault_entries(
        self,
        db: AsyncSession,
        message_id: str,
        vault_items: Dict[str, Tuple[str, str]]
    ) -> None:
        """Stores original sensitive values in the isolated encrypted PII Vault."""
        if not vault_items:
            return

        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=90)  # 90 days vault retention policy

        for placeholder, (raw_val, entity_type) in vault_items.items():
            entry = PIIVaultEntry(
                message_id=message_id,
                placeholder_token=placeholder,
                encrypted_value=encrypt_pii(raw_val),
                entity_type=entity_type,
                created_at=now,
                expires_at=expires
            )
            db.add(entry)
        await db.commit()
        logger.info(f"Safely encrypted and vaulted {len(vault_items)} PII entities for message {message_id}.")


pii_service = PIIRedactionService()
