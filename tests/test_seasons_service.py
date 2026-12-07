"""
Tests for removing seasons while the series keeps being watched for new ones.

The gesture only works if three states move in the right order: the season is
unmonitored first, its files go second, and the series is never touched. Do it
the other way round and Sonarr grabs back what is being deleted; turn the
series off instead and the future seasons the user wanted stop coming.

The torrents carry their own trap. A complete series pack belongs to every
season at once, so deleting it because one season is going takes the kept ones
with it. These tests pin that such a torrent is held back, and that the fact
is reported rather than swallowed.
"""
import pytest

from app.services import seasons


class FauxSonarr:
    def __init__(self, saisons, torrents=None, serie_surveillee=True,
                 echec_unmonitor=(), echec_suppression=()):
        self.saisons = saisons
        self.torrents = torrents or {}
        self.serie_surveillee = serie_surveillee
        self.echec_unmonitor = set(echec_unmonitor)
        self.echec_suppression = set(echec_suppression)
        self.journal = []

    def get_seasons(self, sonarr_id):
        return self.saisons

    def is_series_monitored(self, sonarr_id):
        return self.serie_surveillee

    def get_download_ids(self, sonarr_id, season_number=None):
        return list(self.torrents.get(season_number, []))

    def unmonitor_season(self, sonarr_id, season_number):
        if season_number in self.echec_unmonitor:
            return False
        self.journal.append(("unmonitor", season_number))
        return True

    def delete_season_files(self, sonarr_id, season_number):
        if season_number in self.echec_suppression:
            return False
        self.journal.append(("fichiers", season_number))
        return True


class FauxQbit:
    def __init__(self, ok=True):
        self.ok = ok
        self.supprimes = None

    def delete_torrents(self, hashes, delete_files=False):
        self.supprimes = (list(hashes), delete_files)
        return self.ok


def saison(numero, episodes=10, octets=10 * 1024 ** 3, surveillee=True):
    return {"season_number": numero, "episode_count": episodes,
            "size_on_disk": octets, "monitored": surveillee}


@pytest.fixture
def arr():
    return FauxSonarr([saison(1), saison(2), saison(3)])


# --- Ce que le plan annonce ------------------------------------------------

def test_the_plan_adds_up_only_the_seasons_asked_for(arr):
    p = seasons.plan(arr, 12, [2, 3])

    assert p.season_numbers == [2, 3]
    assert [s["season_number"] for s in p.kept] == [1]
    assert p.size_bytes == 20 * 1024 ** 3
    assert p.episode_count == 20


def test_a_season_sonarr_does_not_know_is_reported_not_ignored(arr):
    p = seasons.plan(arr, 12, [2, 9])

    assert p.season_numbers == [2]
    assert p.unknown == [9]


def test_a_torrent_a_kept_season_needs_is_held_back():
    # "pack-complet" couvre les trois saisons : il doit survivre a la
    # suppression des saisons 2 et 3, puisque la 1 en depend encore.
    arr = FauxSonarr(
        [saison(1), saison(2), saison(3)],
        torrents={1: ["pack-complet"], 2: ["pack-complet", "s02"], 3: ["s03"]},
    )

    p = seasons.plan(arr, 12, [2, 3], with_torrents=True)

    assert p.torrents == ["s02", "s03"]
    assert p.shared_torrents == ["pack-complet"]


def test_the_torrents_are_only_looked_up_when_asked(arr):
    p = seasons.plan(arr, 12, [1])

    assert p.torrents == []
    assert p.shared_torrents == []


def test_a_series_switched_off_elsewhere_is_not_promised_as_monitored():
    arr = FauxSonarr([saison(1)], serie_surveillee=False)

    assert seasons.plan(arr, 12, [1]).series_monitored is False


def test_a_sonarr_that_does_not_answer_is_not_taken_for_a_yes():
    arr = FauxSonarr([saison(1)], serie_surveillee=None)

    assert seasons.plan(arr, 12, [1]).series_monitored is False


# --- Ce que l'execution fait ----------------------------------------------

def test_the_season_is_unmonitored_before_its_files_go(arr):
    # L'ordre inverse laisse a Sonarr une fenetre pour relancer une recherche
    # sur la saison qu'on est en train de vider.
    seasons.execute(arr, None, 12, seasons.plan(arr, 12, [2]))

    assert arr.journal == [("unmonitor", 2), ("fichiers", 2)]


def test_the_series_itself_is_never_touched(arr):
    # Aucune methode de serie n'existe sur le double : un appel leverait.
    resultat = seasons.execute(arr, None, 12, seasons.plan(arr, 12, [1, 2]))

    assert resultat["success"] is True
    assert {n for _, n in arr.journal} == {1, 2}


def test_files_are_left_alone_when_the_season_stays_monitored():
    # Si la desurveillance echoue, supprimer les fichiers ferait retelecharger.
    arr = FauxSonarr([saison(1), saison(2)], echec_unmonitor=[2])

    resultat = seasons.execute(arr, None, 12, seasons.plan(arr, 12, [2]))

    assert ("fichiers", 2) not in arr.journal
    assert resultat["success"] is False
    assert "could not be unmonitored" in resultat["errors"][0]


def test_a_failed_file_deletion_is_reported(arr):
    arr.echec_suppression = {2}

    resultat = seasons.execute(arr, None, 12, seasons.plan(arr, 12, [2]))

    assert resultat["success"] is False
    assert resultat["seasons"][0]["unmonitored"] is True
    assert resultat["seasons"][0]["files_deleted"] is False


def test_only_the_unshared_torrents_are_deleted():
    arr = FauxSonarr(
        [saison(1), saison(2)],
        torrents={1: ["pack-complet"], 2: ["pack-complet", "s02"]},
    )
    qbit = FauxQbit()
    p = seasons.plan(arr, 12, [2], with_torrents=True)

    resultat = seasons.execute(arr, qbit, 12, p, delete_torrent=True)

    assert qbit.supprimes[0] == ["s02"]
    assert resultat["torrents_held"] == ["pack-complet"]


def test_torrents_are_left_alone_unless_the_option_is_set():
    arr = FauxSonarr([saison(1)], torrents={1: ["s01"]})
    qbit = FauxQbit()
    p = seasons.plan(arr, 12, [1], with_torrents=True)

    seasons.execute(arr, qbit, 12, p, delete_torrent=False)

    assert qbit.supprimes is None


def test_a_missing_qbittorrent_is_an_error_not_a_silent_skip():
    arr = FauxSonarr([saison(1)], torrents={1: ["s01"]})
    p = seasons.plan(arr, 12, [1], with_torrents=True)

    resultat = seasons.execute(arr, None, 12, p, delete_torrent=True)

    assert resultat["success"] is False
    assert "qBittorrent is not configured" in resultat["errors"]
