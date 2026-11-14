from abc import ABC, abstractmethod
from typing import Optional
from app.services.parser.models import ParsedDocument


class DocumentParser(ABC):
    """Abstract interface for all document parsers in the platform."""

    @abstractmethod
    def can_parse(self, file_format: str) -> bool:
        """Return True if this parser supports the given extension/format."""
        pass

    @abstractmethod
    def parse(self, file_path: str, title: Optional[str] = None) -> ParsedDocument:
        """Parse a document file into a structured internal content model."""
        pass
