"""
Tests for reading the whole torrent list, and for refusing to conclude from
part of it.

QUI answers with a first page of 300 torrents when no limit is asked for.
Measured on the live instance on 2026-11-21: 300 out of 500, so 200 torrents
were invisible and every lookup that walked that list reported them as gone.
That is what made a purge announce "none of them is in qBittorrent any more"
about torrents that were still seeding, and 254 GB stayed on the seedbox while
the screen said the media had been removed.
"""
from app.connectors.qbittorrent import QBittorrentConnector


class FauxQui(QBittorrentConnector):
    def __init__(self, reponse):
        self.base_url = "http://qui.invalid"
        self.instance_id = 1
        self.reponse = reponse
        self.params_vus = None
        self.last_listing_complete = True

    def _get(self, path, params=None):
        self.params_vus = params
        return self.reponse


def page(n, total=None, encore=False):
    return {"torrents": [{"hash": "%040x" % i, "name": "T%d" % i} for i in range(n)],
            "total": total if total is not None else n,
            "hasMore": encore}


def test_the_listing_asks_for_more_than_the_default_page():
    arr = FauxQui(page(500))

    arr.get_torrents()
    assert arr.params_vus == {"limit": 2000}


def test_a_limit_above_what_qui_accepts_is_never_sent():
    # Mesure du 21/11 : a 2001 et au-dela, QUI ignore le parametre et renvoie
    # ses 300 par defaut. Demander plus n'est donc pas plus sur.
    assert QBittorrentConnector.LIMITE_QUI <= 2000


def test_a_complete_listing_is_flagged_as_complete():
    arr = FauxQui(page(500, total=500, encore=False))

    arr.get_torrents()
    assert arr.last_listing_complete is True


def test_a_truncated_listing_is_flagged():
    arr = FauxQui(page(300, total=500, encore=True))

    assert len(arr.get_torrents()) == 300
    assert arr.last_listing_complete is False


def test_a_short_answer_without_hasmore_is_still_caught():
    # Une reponse qui ment sur hasMore mais compte moins que son total.
    arr = FauxQui(page(300, total=500, encore=False))

    arr.get_torrents()
    assert arr.last_listing_complete is False


def test_an_unreachable_qui_is_not_taken_for_an_empty_qbittorrent():
    arr = FauxQui(None)

    assert arr.get_torrents() == []
    assert arr.last_listing_complete is False


def test_a_lookup_over_a_truncated_listing_finds_nothing_and_says_so():
    arr = FauxQui(page(300, total=500, encore=True))

    assert arr.find_torrents_by_hashes(["%040x" % 999]) == []
    assert arr.last_listing_complete is False
