"""Background Ingestion and Crawler Worker Process.

Continuously monitors the PostgreSQL database for queued ingestion jobs
and executes Docling document processing, table chunking, and local embedding indexing.
"""

import asyncio
import signal
import sys
from datetime import datetime, timezone
from sqlalchemy.future import select
from sqlalchemy import desc

from app.core.database import async_session_factory
from app.core.logging import logger
from app.models.db import IngestionJob, DocumentVersion, Document
from app.services.ingestion.pipeline import IngestionPipeline


class BackgroundWorker:
    def __init__(self, poll_interval: float = 3.0):
        self.poll_interval = poll_interval
        self._running = True

    def stop(self, *args):
        logger.info("Received termination signal. Shutting down worker...")
        self._running = False

    async def run(self):
        logger.info("College RAG Background Worker initialized and polling for jobs...")
        while self._running:
            try:
                await self._process_next_job()
            except Exception as e:
                logger.error(f"Unexpected error in background worker loop: {e}")

            await asyncio.sleep(self.poll_interval)

    async def _process_next_job(self):
        async with async_session_factory() as db:
            # Look for oldest queued job
            stmt = (
                select(IngestionJob)
                .where(IngestionJob.status == "queued")
                .order_by(IngestionJob.created_at)
                .limit(1)
            )
            result = await db.execute(stmt)
            job = result.scalar_one_or_none()

            if not job:
                return

            logger.info(f"Worker picked up IngestionJob {job.id} for version {job.version_id}")

            job.status = "processing"
            job.started_at = datetime.now(timezone.utc)
            await db.commit()

            try:
                # Retrieve document and version
                version = await db.get(DocumentVersion, job.version_id)
                if not version:
                    raise ValueError(f"DocumentVersion {job.version_id} not found.")

                doc = await db.get(Document, version.document_id)
                if not doc:
                    raise ValueError(f"Document {version.document_id} not found.")

                pipeline = IngestionPipeline(db)
                await pipeline.process_version(doc, version, job)

                job.status = "completed"
                job.finished_at = datetime.now(timezone.utc)
                await db.commit()
                logger.info(f"IngestionJob {job.id} completed successfully.")

            except Exception as e:
                logger.error(f"IngestionJob {job.id} failed: {e}")
                job.status = "failed"
                job.error_message = str(e)
                job.finished_at = datetime.now(timezone.utc)
                await db.commit()


def main():
    worker = BackgroundWorker(poll_interval=3.0)

    # Signal handlers
    if sys.platform != "win32":
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, worker.stop)

    try:
        asyncio.run(worker.run())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Worker stopped by user.")


if __name__ == "__main__":
    main()
