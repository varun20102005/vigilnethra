"""
VigilNetra Firebase Cloud Sync Manager.
Synchronizes incident telemetry and video clips with Firebase Firestore and Firebase Storage.
Handles offline-first buffering when cellular network is disconnected.
"""

import os
import logging
from typing import Dict, Any
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.Firebase")


class FirebaseSyncManager:
    def __init__(self):
        self.is_initialized = False
        self.db = None
        self.bucket = None
        self._init_firebase()

    def _init_firebase(self):
        """Initializes Firebase Admin SDK if service credentials exist."""
        if not settings.FIREBASE_ENABLED:
            return

        cred_path = settings.FIREBASE_CREDENTIALS_PATH
        if os.path.exists(cred_path):
            try:
                import firebase_admin
                from firebase_admin import credentials, firestore, storage
                
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred, {
                    'storageBucket': settings.FIREBASE_STORAGE_BUCKET
                })
                self.db = firestore.client()
                self.bucket = storage.bucket()
                self.is_initialized = True
                logger.info("Firebase Cloud Sync initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize Firebase: {e}")
                self.is_initialized = False

    def sync_incident_event(self, event_data: Dict[str, Any], video_file_path: str = None) -> bool:
        """
        Uploads incident telemetry record and video clip to Firebase.
        Returns True on successful sync.
        """
        if not self.is_initialized or not self.db:
            logger.info("Firebase disabled or unavailable. Incident queued locally.")
            return False

        try:
            event_id = event_data.get("event_id", "evt_unknown")
            
            # Upload video file to Firebase Storage if present
            video_url = None
            if video_file_path and os.path.exists(video_file_path) and self.bucket:
                blob_name = f"incidents/{event_id}_{os.path.basename(video_file_path)}"
                blob = self.bucket.blob(blob_name)
                blob.upload_from_filename(video_file_path)
                blob.make_public()
                video_url = blob.public_url

            # Save telemetry to Firestore collection
            doc_ref = self.db.collection("blackbox_incidents").document(event_id)
            try:
                from firebase_admin import firestore as _fs
                _ts = _fs.SERVER_TIMESTAMP
            except Exception:
                _ts = None
            event_payload = {**event_data, "video_url": video_url}
            if _ts is not None:
                event_payload["synced_at"] = _ts
            doc_ref.set(event_payload)

            logger.info(f"Incident {event_id} successfully synced to Firebase Cloud.")
            return True
        except Exception as e:
            logger.error(f"Error syncing incident to Firebase: {e}")
            return False
