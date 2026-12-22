"""Keeps help requests and saved answers.

With FIREBASE_CREDENTIALS_PATH set, they live in Firestore. Without it, they live in memory and start
with a few sample answers, so anyone can run the project without an account.
"""

import os
from uuid import uuid4

HELP_REQUESTS = "help_requests"
PREDEFINED = "knowledge_base"  # answers the salon wrote
LEARNED = "learned_knowledge"  # answers a supervisor gave during a call

SAMPLE_ANSWERS = {
    "What are your opening hours?": "We're open Tuesday to Saturday, 9 a.m. to 7 p.m.",
    "How much does a haircut cost?": "Haircuts start at $45 for short hair and $65 for long hair.",
    "Do you take walk-ins?": "Yes, if a stylist is free. Booking ahead is safer, especially on Saturday.",
    "What is your cancellation policy?": "Cancel at least 24 hours ahead and there's no charge.",
}


class MemoryStore:
    def __init__(self):
        self._items = {HELP_REQUESTS: {}, PREDEFINED: {}, LEARNED: {}}
        for question, answer in SAMPLE_ANSWERS.items():
            self.add(PREDEFINED, {"question": question, "answer": answer})

    def all(self, collection):
        return [dict(item) for item in self._items[collection].values()]

    def get(self, collection, item_id):
        item = self._items[collection].get(item_id)
        return dict(item) if item else None

    def add(self, collection, item):
        item = {**item, "id": uuid4().hex}
        self._items[collection][item["id"]] = item
        return dict(item)

    def update(self, collection, item_id, changes):
        if item_id not in self._items[collection]:
            return None
        self._items[collection][item_id].update(changes)
        return self.get(collection, item_id)

    def delete(self, collection, item_id):
        return self._items[collection].pop(item_id, None) is not None


class FirestoreStore:
    def __init__(self, db):
        self._db = db

    def all(self, collection):
        return [{**doc.to_dict(), "id": doc.id} for doc in self._db.collection(collection).stream()]

    def get(self, collection, item_id):
        doc = self._db.collection(collection).document(item_id).get()
        return {**doc.to_dict(), "id": doc.id} if doc.exists else None

    def add(self, collection, item):
        doc = self._db.collection(collection).document()
        doc.set(item)
        return {**item, "id": doc.id}

    def update(self, collection, item_id, changes):
        if self.get(collection, item_id) is None:
            return None
        self._db.collection(collection).document(item_id).update(changes)
        return self.get(collection, item_id)

    def delete(self, collection, item_id):
        if self.get(collection, item_id) is None:
            return False
        self._db.collection(collection).document(item_id).delete()
        return True


def open_store():
    credentials_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
    if not credentials_path:
        return MemoryStore()

    import firebase_admin
    from firebase_admin import credentials, firestore

    firebase_admin.initialize_app(credentials.Certificate(credentials_path))
    return FirestoreStore(firestore.client())
