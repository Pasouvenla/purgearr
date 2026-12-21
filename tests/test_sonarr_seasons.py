"""
Tests for acting on one season without touching the others.

Sonarr ignores seasonNumber on /episodefile: asking for one season's files
returns every file of the series. Measured against a live instance on a three
season show, both requests answered with the same 59 records. The connector
used to hand that whole list to the bulk delete, so the per season button
erased the series. These tests pin the filter that had to move client side,
and the scoping of the torrent lookup that goes with it.
"""
import pytest

from app.connectors.sonarr import SonarrConnector


class FauxSonarr(SonarrConnector):
    """A connector whose HTTP layer is replaced by canned answers."""

    def __init__(self, fichiers=None, historique=None, episodes=None, get_renvoie_none=False,
                 muet_sur=(), serie=None):
        self.url = "http://sonarr.invalid"
        self.fichiers = fichiers if fichiers is not None else []
        self.historique = historique if historique is not None else []
        self.episodes = episodes if episodes is not None else []
        self.get_renvoie_none = get_renvoie_none
        self.muet_sur = set(muet_sur)
        self.serie = serie
        self.supprimes = None
        self.params_vus = {}

    def _get(self, path, params=None):
        self.params_vus[path] = params or {}
        if self.get_renvoie_none or path in self.muet_sur:
            return None
        if path == "/episodefile":
            return self.fichiers
        if path == "/history/series":
            return self.historique
        if path == "/episode":
            return self.episodes
        if path == "/series/12":
            return self.serie
        return None

    def _delete_json(self, path, json=None):
        self.supprimes = (json or {}).get("episodeFileIds")
        return True


def fichier(ident, saison):
    return {"id": ident, "seasonNumber": saison, "seriesId": 12}


def evenement(infohash, episode_id):
    return {"downloadId": infohash, "episodeId": episode_id}


# Episodes 11 et 12 en saison 1, 21 en saison 2.
EPISODES = [{"id": 11, "seasonNumber": 1}, {"id": 12, "seasonNumber": 1}, {"id": 21, "seasonNumber": 2}]


# --- Suppression des fichiers d'une saison ---------------------------------

def test_only_the_files_of_that_season_are_deleted():
    arr = FauxSonarr(fichiers=[fichier(1, 1), fichier(2, 1), fichier(3, 2), fichier(4, 3)])

    assert arr.delete_season_files(12, 1) is True
    assert arr.supprimes == [1, 2]


def test_the_other_seasons_survive_a_deletion():
    # Le defaut reproduit : sans filtre cote client, les quatre partaient.
    arr = FauxSonarr(fichiers=[fichier(1, 1), fichier(2, 2), fichier(3, 3), fichier(4, 3)])

    arr.delete_season_files(12, 3)
    assert arr.supprimes == [3, 4]


def test_the_season_filter_is_not_sent_to_sonarr():
    # L'envoyer entretiendrait l'illusion qu'il sert a quelque chose.
    arr = FauxSonarr(fichiers=[fichier(1, 1)])

    arr.delete_season_files(12, 1)
    assert "seasonNumber" not in arr.params_vus["/episodefile"]


def test_a_season_with_no_file_deletes_nothing_and_says_so():
    arr = FauxSonarr(fichiers=[fichier(1, 1)])

    assert arr.delete_season_files(12, 4) is True
    assert arr.supprimes is None


def test_an_unreachable_sonarr_is_a_failure_not_an_empty_library():
    # Ancien comportement : une requete en echec repondait True, donc
    # l'interface annoncait une suppression qui n'avait pas eu lieu.
    arr = FauxSonarr(get_renvoie_none=True)

    assert arr.delete_season_files(12, 1) is False
    assert arr.supprimes is None


# --- Recherche des torrents d'une saison -----------------------------------

def test_the_torrents_are_sorted_by_season():
    arr = FauxSonarr(episodes=EPISODES, historique=[
        evenement("aaa", 11), evenement("aaa", 12), evenement("bbb", 21), evenement("ccc", 12)])

    assert arr.get_download_ids_by_season(12) == {1: {"aaa", "ccc"}, 2: {"bbb"}}


def test_a_pack_shows_up_under_every_season_it_covers():
    arr = FauxSonarr(episodes=EPISODES, historique=[evenement("pack", 11), evenement("pack", 21)])

    assert arr.get_download_ids_by_season(12) == {1: {"pack"}, 2: {"pack"}}


def test_an_event_that_cannot_prove_its_season_is_left_out():
    # Un torrent qu'on ne sait pas situer est un torrent qu'on ne supprime pas.
    arr = FauxSonarr(episodes=EPISODES, historique=[evenement("aaa", 11), evenement("inconnu", 99)])

    assert arr.get_download_ids_by_season(12) == {1: {"aaa"}}


def test_the_season_is_not_expected_from_the_history_itself():
    # Sonarr ne joint pas l'episode a l'historique d'une serie entiere, meme
    # avec includeEpisode : 0 evenement sur 327 mesure sur une instance reelle.
    arr = FauxSonarr(episodes=[], historique=[evenement("aaa", 11)])

    assert arr.get_download_ids_by_season(12) == {}
    assert "/episode" in arr.params_vus


def test_half_an_answer_is_not_an_answer():
    # Une lecture partielle ferait passer un pack partage pour supprimable.
    for chemin in ("/history/series", "/episode"):
        arr = FauxSonarr(episodes=EPISODES, historique=[evenement("aaa", 11)], muet_sur=[chemin])

        assert arr.get_download_ids_by_season(12) is None


def test_the_whole_series_lookup_is_unchanged():
    arr = FauxSonarr(historique=[evenement("aaa", 11), evenement("aaa", 12), {"downloadId": "sans-episode"}])

    assert arr.get_download_ids(12) == ["aaa", "sans-episode"]


# --- La promesse des saisons suivantes --------------------------------------

@pytest.mark.parametrize("serie, attendu", [
    ({"monitored": True, "monitorNewItems": "all"}, True),
    ({"monitored": True, "monitorNewItems": "none"}, False),
    ({"monitored": False, "monitorNewItems": "all"}, False),
    ({"monitored": True}, True),     # Sonarr trop ancien pour le reglage
    (None, None),
])
def test_the_next_season_needs_both_settings(serie, attendu):
    assert FauxSonarr(serie=serie).takes_new_seasons(12) is attendu
