from celery import Celery
from kombu import Queue

from betor.settings import celery_settings

celery_app = Celery(
    "tasks",
    broker=celery_settings.broker_url,
    backend=celery_settings.backend_url,
    include=["betor.celery.tasks"],
)
celery_app.conf.task_queues = [
    Queue("items"),
]
celery_app.conf.task_routes = {
    "process_raw_item": {"queue": "items"},
    "update_item_languages_info": {"queue": "items"},
    "update_item_episodes_info": {"queue": "items"},
    "sync_item_torrent_info": {"queue": "items"},
    "admin_bulk_update_item": {"queue": "items"},
}
