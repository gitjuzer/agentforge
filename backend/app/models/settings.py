from sqlalchemy import Column, String, Text

from app.models.database import Base


class AppSettings(Base):
    __tablename__ = "app_settings"

    key = Column(String, primary_key=True)   # single key: "app_config"
    value = Column(Text, nullable=False)      # JSON string
