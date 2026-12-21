"""
Tests for the endpoint behind the season step of the deletion window.

The guards matter more than the happy path here: the endpoint is the only
thing between a click and files leaving the disk, and the version it replaces
answered "success" to a request it had not acted on. What it refuses, and what
it says when it refuses, is therefore pinned.
"""
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

import app.main as main
import app.routes.actions as actions
from app.database import Base
from app.models.media import MediaItem

GO = 1024 ** 3


@pytest.fixture
def db():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    session = sessionmaker(bind=eng)()
    yield session
    session.close()


def requete():
    return Request({
        "type": "http", "method": "POST", "path": "/actions/delete-season",
        "headers": [], "query_string": b"", "app": main.app, "router": main.app.router,
    })


class FauxSonarr:
    def __init__(self, saisons=None, torrents=None):
        self.saisons = saisons if saisons is not None else [
            {"season_number": 1, "episode_count": 10, "size_on_disk": 10 * GO, "monitored": True},
            {"season_number": 2, "episode_count": 10, "size_on_disk": 20 * GO, "monitored": True},
        ]
        self.torrents = torrents or {}
        self.journal = []

    def get_seasons(self, sonarr_id):
        return self.saisons

    def takes_new_seasons(self, sonarr_id):
        return True

    def get_download_ids_by_season(self, sonarr_id):
        return {n: set(ids) for n, ids in self.torrents.items()}

    def unmonitor_season(self, sonarr_id, numero):
        self.journal.append(("unmonitor", numero))
        return True

    def delete_season_files(self, sonarr_id, numero):
        self.journal.append(("fichiers", numero))
        return True


@pytest.fixture
def serie(db):
    item = MediaItem(source="plex", source_id="s1", media_type="series",
                     title="JUJUTSU KAISEN", sonarr_id=12, file_size_bytes=30 * GO)
    db.add(item)
    db.commit()
    return item


@pytest.fixture
def branche(monkeypatch):
    arr = FauxSonarr()
    monkeypatch.setattr(actions, "require_auth",
                        lambda request, db: SimpleNamespace(username="essai"))
    monkeypatch.setattr(actions, "_get_sonarr", lambda db: arr)
    monkeypatch.setattr(actions, "_get_qbit", lambda db: None)
    return arr


def appel(db, **champs):
    corps = actions.DeleteSeasonRequest(**champs)
    return actions.delete_season(corps, requete(), db)


def corps_de(reponse):
    import json
    return json.loads(reponse.body.decode())


# --- Ce que l'endpoint refuse ---------------------------------------------

def test_a_movie_is_refused(db, branche):
    film = MediaItem(source="plex", source_id="m1", media_type="movie",
                     title="Dune", radarr_id=5)
    db.add(film)
    db.commit()

    r = appel(db, item_id=film.id, season_numbers=[1])
    assert r.status_code == 400
    assert "not a series" in corps_de(r)["error"]


def test_a_series_sonarr_does_not_manage_is_refused(db, branche):
    orpheline = MediaItem(source="plex", source_id="s2", media_type="series", title="Sans arr")
    db.add(orpheline)
    db.commit()

    assert appel(db, item_id=orpheline.id, season_numbers=[1]).status_code == 400


def test_an_empty_selection_is_refused(db, serie, branche):
    r = appel(db, item_id=serie.id, season_numbers=[])
    assert r.status_code == 400
    assert corps_de(r)["error"] == "No season selected"


def test_seasons_sonarr_never_heard_of_are_refused(db, serie, branche):
    r = appel(db, item_id=serie.id, season_numbers=[8, 9])
    assert r.status_code == 400
    assert "knows none" in corps_de(r)["error"]


def test_an_unknown_item_is_refused(db, branche):
    assert appel(db, item_id=4242, season_numbers=[1]).status_code == 404


# --- Ce que l'essai a blanc rend ------------------------------------------

def test_the_dry_run_touches_nothing(db, serie, branche):
    r = appel(db, item_id=serie.id, season_numbers=[2], dry_run=True)

    corps = corps_de(r)
    assert corps["dry_run"] is True
    assert corps["plan"]["size_bytes"] == 20 * GO
    assert branche.journal == []


def test_the_dry_run_names_the_torrents_it_would_hold_back(db, serie, monkeypatch):
    arr = FauxSonarr(torrents={1: ["pack-complet"], 2: ["pack-complet", "s02"]})
    monkeypatch.setattr(actions, "require_auth",
                        lambda request, db: SimpleNamespace(username="essai"))
    monkeypatch.setattr(actions, "_get_sonarr", lambda db: arr)

    corps = corps_de(appel(db, item_id=serie.id, season_numbers=[2],
                           delete_torrent=True, dry_run=True))

    assert corps["plan"]["torrents"] == ["s02"]
    assert corps["plan"]["shared_torrents"] == ["pack-complet"]


# --- Ce que l'execution laisse derriere -----------------------------------

def test_the_run_is_written_to_the_history(db, serie, branche):
    from app.models.action_log import ActionLog

    appel(db, item_id=serie.id, season_numbers=[1, 2])

    trace = db.query(ActionLog).one()
    assert trace.action == "delete_season"
    assert trace.success is True


def test_both_seasons_are_unmonitored_before_their_files_go(db, serie, branche):
    appel(db, item_id=serie.id, season_numbers=[1, 2])

    assert branche.journal == [
        ("unmonitor", 1), ("fichiers", 1),
        ("unmonitor", 2), ("fichiers", 2),
    ]


def test_the_library_shows_the_new_size_without_waiting_for_a_sync(db, serie, branche):
    from app.models.action_log import ActionLog

    corps = corps_de(appel(db, item_id=serie.id, season_numbers=[2]))

    assert db.query(MediaItem).one().file_size_bytes == 10 * GO
    assert db.query(ActionLog).one().freed_bytes == corps["freed_bytes"] == 20 * GO


def test_keeping_the_files_frees_nothing(db, serie, branche):
    from app.models.action_log import ActionLog

    appel(db, item_id=serie.id, season_numbers=[2], delete_files=False)

    assert db.query(MediaItem).one().file_size_bytes == 30 * GO
    assert db.query(ActionLog).one().freed_bytes is None
    assert branche.journal == [("unmonitor", 2)]


def test_the_freed_figure_is_an_estimate_while_a_torrent_may_hold_the_files(db, serie, branche):
    from app.models.action_log import ActionLog

    assert corps_de(appel(db, item_id=serie.id, season_numbers=[2]))["freed_is_estimate"] is True
    assert db.query(ActionLog).one().freed_is_estimate is True


def test_the_media_server_is_asked_to_look_again(db, serie, branche, monkeypatch):
    appels = []
    serveur = SimpleNamespace(forget_missing_files=lambda: appels.append("relecture") or [])
    monkeypatch.setattr(actions, "_get_media_server", lambda db: (serveur, "Plex"))

    appel(db, item_id=serie.id, season_numbers=[2], delete_files=False)
    assert appels == []
    appel(db, item_id=serie.id, season_numbers=[2])
    assert appels == ["relecture"]


def test_the_season_list_says_whether_new_seasons_will_come(db, serie, branche):
    corps = corps_de(actions.get_seasons(serie.id, requete(), db))

    assert corps["takes_new_seasons"] is True
    assert [s["season_number"] for s in corps["seasons"]] == [1, 2]
