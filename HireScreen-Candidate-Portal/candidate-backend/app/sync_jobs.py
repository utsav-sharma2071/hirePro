"""Pull jobs from HR once from the command line:   python -m app.sync_jobs"""
from .config import load_settings
from .database import make_engine, make_session_factory
from .hr_client import FileHrClient
from .job_sync import sync_jobs


def main() -> None:
    settings = load_settings()
    engine = make_engine(settings.database_url)
    db = make_session_factory(engine)()
    try:
        client = FileHrClient(settings.jobs_source_file, settings.hr_inbox_dir)
        print(sync_jobs(db, client, settings.job_location_keywords).to_dict())
    finally:
        db.close()


if __name__ == "__main__":
    main()
