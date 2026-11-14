from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.db import AppSetting, AuditLog, AdminUser
from app.schemas.settings import WidgetSettingsSchema
from app.api.deps import require_permission, get_current_admin
from app.core.logging import logger

router = APIRouter()

SETTING_KEY_WIDGET = "widget_configuration"


@router.get("/widget", response_model=WidgetSettingsSchema)
async def get_widget_settings(db: AsyncSession = Depends(get_db)):
    """
    Publicly accessible endpoint for retrieving active widget styling and branding configuration.
    Used by the embeddable chat widget script and the administration customization panel.
    """
    result = await db.execute(select(AppSetting).where(AppSetting.key == SETTING_KEY_WIDGET))
    setting = result.scalars().first()

    if setting and setting.value_json:
        try:
            return WidgetSettingsSchema(**setting.value_json)
        except Exception as e:
            logger.warning(f"Failed to parse stored widget settings: {e}. Falling back to default.")

    return WidgetSettingsSchema()


@router.put("/widget", response_model=WidgetSettingsSchema)
async def update_widget_settings(
    settings_in: WidgetSettingsSchema,
    request: Request,
    admin: AdminUser = Depends(require_permission("system:settings")),
    db: AsyncSession = Depends(get_db)
):
    """
    Update chatbot widget customization (color theme, titles, master avatar, welcome text).
    Enforces administrator role verification and logs tamper-evident audit record.
    """
    client_ip = request.client.host if request.client else "unknown"
    req_id = request.headers.get("x-request-id", "-")

    result = await db.execute(select(AppSetting).where(AppSetting.key == SETTING_KEY_WIDGET))
    setting = result.scalars().first()

    now = datetime.now(timezone.utc)
    new_data = settings_in.model_dump()

    if setting:
        setting.value_json = new_data
        setting.updated_at = now
        setting.updated_by = admin.email
    else:
        setting = AppSetting(
            key=SETTING_KEY_WIDGET,
            value_json=new_data,
            category="widget",
            description="Visitor chatbot widget theme, title, avatar and branding configuration",
            updated_at=now,
            updated_by=admin.email
        )
        db.add(setting)

    # Immutable Audit Log
    audit = AuditLog(
        actor_id=admin.id,
        actor_email=admin.email,
        action="settings:update_widget",
        target_resource=SETTING_KEY_WIDGET,
        reason=f"Updated widget customization: title='{settings_in.bot_title}', primary={settings_in.primary_color}",
        ip_address=client_ip,
        request_id=req_id,
        outcome="SUCCESS"
    )
    db.add(audit)

    await db.commit()
    await db.refresh(setting)

    logger.info(f"Widget settings updated successfully by {admin.email}.")
    return WidgetSettingsSchema(**setting.value_json)
