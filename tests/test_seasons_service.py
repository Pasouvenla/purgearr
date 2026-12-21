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
    def __init__(self, saisons, torrents=None, prend_les_nouvelles=True,
                 echec_unmonitor=(), echec_suppression=()):
        self.saisons = saisons
        self.torrents = {} if torrents is None else torrents
        self.prend_les_nouvelles = prend_les_nouvelles
        self.echec_unmonitor = set(echec_unmonitor)
        self.echec_suppression = set(echec_suppression)
        self.journal = []

    def get_seasons(self, sonarr_id):
        return self.saisons

    def takes_new_seasons(self, sonarr_id):
        return self.prend_les_nouvelles

    def get_download_ids_by_season(self, sonarr_id):
        if self.torrents is None:
            return None
        return {n: set(ids) for n, ids in self.torrents.items()}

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
    def __init__(self, ok=True, presents=(), complet=True):
        self.ok = ok
        self.presents = list(presents)
        self.last_listing_complete = complet
        self.supprimes = None

    def find_torrents_by_hashes(self, hashes):
        voulus = {h.lower() for h in hashes}
        return [{"hash": h, "name": f"nom-{h}"} for h in self.presents if h in voulus]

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


def test_the_next_season_is_not_promised_when_sonarr_will_not_take_it():
    arr = FauxSonarr([saison(1)], prend_les_nouvelles=False)

    assert seasons.plan(arr, 12, [1]).takes_new_seasons is False


def test_a_sonarr_that_does_not_answer_is_not_taken_for_a_yes():
    arr = FauxSonarr([saison(1)], prend_les_nouvelles=None)

    assert seasons.plan(arr, 12, [1]).takes_new_seasons is False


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


# --- Les torrents sont confrontes au client ---------------------------------

def test_the_hashes_come_back_the_way_the_client_writes_them():
    # Sonarr les donne en majuscules, qBittorrent en minuscules, et QUI
    # repond "success" a un infohash qu'il ne trouve pas.
    arr = FauxSonarr([saison(1), saison(2)], torrents={1: ["AAA"], 2: ["BBB"]})
    qbit = FauxQbit(presents=["aaa", "bbb"])
    p = seasons.plan(arr, 12, [2], with_torrents=True, qbit=qbit)

    seasons.execute(arr, qbit, 12, p, delete_torrent=True)

    assert qbit.supprimes[0] == ["bbb"]


def test_a_shared_pack_is_recognised_across_the_two_spellings():
    # Le cas reel : majuscules cote Sonarr, minuscules cote client. Sans les
    # ramener l'un a l'autre, le pack de la saison gardee partirait.
    arr = FauxSonarr([saison(1), saison(2)], torrents={1: ["PACK"], 2: ["PACK", "S02"]})
    p = seasons.plan(arr, 12, [2], with_torrents=True, qbit=FauxQbit(presents=["pack", "s02"]))

    assert p.torrents == ["s02"]
    assert p.shared_torrents == ["pack"]


def test_a_torrent_already_gone_from_the_client_is_not_announced():
    arr = FauxSonarr([saison(1), saison(2)], torrents={1: ["parti"], 2: ["parti", "s02"]})
    p = seasons.plan(arr, 12, [2], with_torrents=True, qbit=FauxQbit(presents=["s02"]))

    assert p.torrents == ["s02"]
    assert p.shared_torrents == []
    assert p.warnings == []
    assert "nom-s02" in p.actions[1]


def test_the_shared_pack_is_named_with_the_season_that_holds_it():
    arr = FauxSonarr([saison(1), saison(2), saison(3)],
                     torrents={1: ["pack"], 2: ["pack"], 3: ["pack"]})
    p = seasons.plan(arr, 12, [2, 3], with_torrents=True, qbit=FauxQbit(presents=["pack"]))

    assert p.shared_with == [1]
    assert p.shared_note in p.warnings
    assert "also covers season 1, which you are keeping" in p.shared_note


def test_without_the_history_no_torrent_goes():
    arr = FauxSonarr([saison(1), saison(2)])
    arr.torrents = None
    qbit = FauxQbit(presents=["s02"])
    p = seasons.plan(arr, 12, [2], with_torrents=True, qbit=qbit)

    resultat = seasons.execute(arr, qbit, 12, p, delete_torrent=True)

    assert p.torrents == []
    assert qbit.supprimes is None
    assert resultat["success"] is False
    assert "did not return its download history" in resultat["errors"][0]


def test_a_season_sonarr_never_downloaded_is_said_so(arr):
    p = seasons.plan(arr, 12, [2], with_torrents=True, qbit=FauxQbit())

    assert "recorded no download for season 2" in p.warnings[0]


def test_a_cut_listing_is_not_read_as_an_absence():
    arr = FauxSonarr([saison(1)], torrents={1: ["a", "b"]})
    p = seasons.plan(arr, 12, [1], with_torrents=True, qbit=FauxQbit(presents=["a"], complet=False))

    assert p.torrents == ["a"]
    assert "only returned part" in p.warnings[0]


def test_a_season_that_could_not_go_keeps_its_torrents():
    arr = FauxSonarr([saison(1), saison(2), saison(3)], torrents={1: ["s01"], 2: ["s02"], 3: ["s03"]},
                     echec_unmonitor=[2])
    qbit = FauxQbit(presents=["s01", "s02", "s03"])
    p = seasons.plan(arr, 12, [2, 3], with_torrents=True, qbit=qbit)

    resultat = seasons.execute(arr, qbit, 12, p, delete_torrent=True)

    assert qbit.supprimes[0] == ["s03"]
    assert resultat["torrents_deleted"] == ["s03"]


# --- Ce que l'ecran peut affirmer -------------------------------------------

def test_only_the_files_really_deleted_count_as_freed(arr):
    arr.echec_suppression = {2}

    resultat = seasons.execute(arr, None, 12, seasons.plan(arr, 12, [1, 2]))

    assert resultat["freed_bytes"] == 10 * 1024 ** 3


def test_nothing_is_freed_when_the_files_are_kept(arr):
    p = seasons.plan(arr, 12, [2], with_files=False)

    assert seasons.execute(arr, None, 12, p, delete_files=False)["freed_bytes"] == 0
    assert p.actions == ["Sonarr: stop monitoring season 2, keep its files"]


def test_a_series_that_takes_no_new_season_is_flagged():
    arr = FauxSonarr([saison(1)], prend_les_nouvelles=False)

    assert "not set to pick up new seasons" in seasons.plan(arr, 12, [1]).warnings[0]


@pytest.mark.parametrize("numeros, attendu", [
    ([2], "season 2"),
    ([3, 2], "seasons 2 and 3"),
    ([1, 2, 4], "seasons 1, 2 and 4"),
    ([0], "the specials"),
    ([0, 1], "season 1 and the specials"),
])
def test_seasons_read_like_a_sentence(numeros, attendu):
    assert seasons.season_list(numeros) == attendu
