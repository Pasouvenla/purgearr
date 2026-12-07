"""Removing seasons without touching the rest of a series.

Three states have to move together and Sonarr keeps them apart: the files of a
season, the monitoring of that season, and the monitoring of the series.
Deleting files alone has Sonarr grab them back at the next search. Turning the
series off stops the future seasons the point of the whole gesture was to keep
getting. So a season deletion unmonitors the season, deletes its files, and
leaves the series exactly as it found it.

The torrents need the same care. A season pack belongs to one season, but a
complete series pack belongs to all of them: deleting it because season 1 is
going would take seasons 2 and 3 with it. Anything a kept season still depends
on is therefore held back, and said out loud rather than dropped quietly.
"""
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class PlanSaisons:
    """What a deletion would touch, with nothing deleted yet."""

    seasons: list = field(default_factory=list)          # saisons visees
    kept: list = field(default_factory=list)             # saisons conservees
    unknown: list = field(default_factory=list)          # numeros que Sonarr ignore
    size_bytes: int = 0
    episode_count: int = 0
    torrents: list = field(default_factory=list)         # infohashes supprimables
    shared_torrents: list = field(default_factory=list)  # retenus, une saison gardee en depend
    series_monitored: bool = True

    @property
    def season_numbers(self) -> list:
        return [s["season_number"] for s in self.seasons]

    def as_dict(self) -> dict:
        return {
            "seasons": self.seasons,
            "kept": self.kept,
            "unknown": self.unknown,
            "size_bytes": self.size_bytes,
            "episode_count": self.episode_count,
            "torrents": self.torrents,
            "shared_torrents": self.shared_torrents,
            "series_monitored": self.series_monitored,
        }


def plan(sonarr, sonarr_id: int, season_numbers, with_torrents: bool = False) -> PlanSaisons:
    """Describe the deletion without performing any part of it."""
    demandees = {int(n) for n in season_numbers}
    saisons = sonarr.get_seasons(sonarr_id) or []
    connues = {s["season_number"] for s in saisons}

    p = PlanSaisons(
        seasons=[s for s in saisons if s["season_number"] in demandees],
        kept=[s for s in saisons if s["season_number"] not in demandees],
        unknown=sorted(demandees - connues),
    )
    p.size_bytes = sum(s.get("size_on_disk") or 0 for s in p.seasons)
    p.episode_count = sum(s.get("episode_count") or 0 for s in p.seasons)

    surveillee = sonarr.is_series_monitored(sonarr_id)
    # Une reponse absente ne doit pas se lire comme une promesse tenue.
    p.series_monitored = bool(surveillee)

    if with_torrents:
        vises, gardes = set(), set()
        for s in p.seasons:
            vises |= set(sonarr.get_download_ids(sonarr_id, s["season_number"]))
        for s in p.kept:
            gardes |= set(sonarr.get_download_ids(sonarr_id, s["season_number"]))
        p.torrents = sorted(vises - gardes)
        p.shared_torrents = sorted(vises & gardes)

    return p


def execute(sonarr, qbit, sonarr_id: int, p: PlanSaisons,
            delete_files: bool = True, delete_torrent: bool = False) -> dict:
    """Carry out the plan. Returns one outcome per season, plus the torrents.

    The season is unmonitored before its files go, never after: between the
    two Sonarr is free to run a search, and it would grab back what is in the
    middle of being removed.
    """
    par_saison = []
    erreurs = []

    for saison in p.seasons:
        numero = saison["season_number"]
        detail = {"season_number": numero, "unmonitored": False, "files_deleted": False}

        if not sonarr.unmonitor_season(sonarr_id, numero):
            detail["error"] = f"Season {numero} could not be unmonitored"
            erreurs.append(detail["error"])
            # Supprimer les fichiers d'une saison restee surveillee la ferait
            # retelecharger : on s'arrete sur cette saison.
            par_saison.append(detail)
            continue
        detail["unmonitored"] = True

        if delete_files:
            if sonarr.delete_season_files(sonarr_id, numero):
                detail["files_deleted"] = True
            else:
                detail["error"] = f"Files of season {numero} could not be deleted"
                erreurs.append(detail["error"])

        par_saison.append(detail)

    torrents_supprimes = []
    if delete_torrent and p.torrents:
        if qbit is None:
            erreurs.append("qBittorrent is not configured")
        elif qbit.delete_torrents(p.torrents, delete_files=delete_files):
            torrents_supprimes = list(p.torrents)
        else:
            erreurs.append("qBittorrent deletion failed")

    return {
        "seasons": par_saison,
        "torrents_deleted": torrents_supprimes,
        "torrents_held": list(p.shared_torrents),
        "errors": erreurs,
        "success": not erreurs,
    }
