from typing import Optional
from pydantic import BaseModel, Field


class WidgetSettingsSchema(BaseModel):
    bot_title: str = Field(default="RT-MSSU Campus Assistant", max_length=100)
    bot_subtitle: str = Field(default="Official University Assistant", max_length=120)
    primary_color: str = Field(default="#0f2b5c", max_length=30)
    accent_color: str = Field(default="#2563eb", max_length=30)
    bot_avatar_url: Optional[str] = Field(default=None, max_length=500)
    welcome_message: str = Field(
        default="Hello! Welcome to RT-MSSU Campus Assistant. How can I assist you with admissions, courses, or campus information today?",
        max_length=600
    )
    placeholder_text: str = Field(default="Ask anything about RT-MSSU...", max_length=120)
    position: str = Field(default="bottom-right", max_length=20)
    theme_mode: str = Field(default="light", max_length=20)
