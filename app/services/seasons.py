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
from typing import Optional

logger = logging.getLogger(__name__)


def season_list(numbers) -> str:
    """'season 2', 'seasons 1, 2 and 3', 'season 1 and the specials'."""
    numbered = [str(n) for n in sorted(numbers) if n]
    if len(numbered) > 1:
        text = f"seasons {', '.join(numbered[:-1])} and {numbered[-1]}"
    else:
        text = f"season {numbered[0]}" if numbered else ""
    if 0 in numbers:
        text = f"{text} and the specials" if text else "the specials"
    return text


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
    shared_with: list = field(default_factory=list)      # les saisons gardees en question
    shared_note: Optional[str] = None                    # la meme chose, en clair
    takes_new_seasons: bool = True
    actions: list = field(default_factory=list)          # ce qui va se passer, en clair
    warnings: list = field(default_factory=list)         # ce qui va rester, et pourquoi
    torrent_gap: Optional[str] = None                    # recherche de torrents incomplete
    by_season: dict = field(default_factory=dict, repr=False)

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
            "shared_with": self.shared_with,
            "shared_note": self.shared_note,
            "takes_new_seasons": self.takes_new_seasons,
            "actions": self.actions,
            "warnings": self.warnings,
        }


def plan(sonarr, sonarr_id: int, season_numbers, with_torrents: bool = False,
         qbit=None, with_files: bool = True) -> PlanSaisons:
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

    # Une reponse absente ne doit pas se lire comme une promesse tenue.
    p.takes_new_seasons = bool(sonarr.takes_new_seasons(sonarr_id))

    if not p.seasons:
        return p

    numeros = p.season_numbers
    leurs = "its" if len(numeros) == 1 and 0 not in numeros else "their"
    p.actions.append(
        f"Sonarr: stop monitoring {season_list(numeros)}, "
        f"{'delete' if with_files else 'keep'} {leurs} files"
    )
    if p.unknown:
        p.warnings.append(f"Sonarr does not know {season_list(p.unknown)}")
    if not p.takes_new_seasons:
        p.warnings.append("Sonarr is not set to pick up new seasons of this series")
    if with_torrents:
        _plan_torrents(p, sonarr, sonarr_id, qbit, with_files)
    return p


def _plan_torrents(p: PlanSaisons, sonarr, sonarr_id: int, qbit, with_files: bool) -> None:
    """Sort the torrents behind the seasons into what goes and what stays."""
    historique = sonarr.get_download_ids_by_season(sonarr_id)
    if historique is None:
        # Sans l'historique complet, rien ne dit qu'un torrent n'est pas partage.
        p.torrent_gap = "Sonarr did not return its download history, so no torrent is removed"
        p.warnings.append(p.torrent_gap)
        return

    p.by_season = {n: {h.lower() for h in ids} for n, ids in historique.items()}
    visees = set(p.season_numbers)
    vises = set().union(*(ids for n, ids in p.by_season.items() if n in visees))
    gardes = set().union(*(ids for n, ids in p.by_season.items() if n not in visees))

    if not vises:
        p.torrent_gap = (
            f"Sonarr recorded no download for {season_list(visees)}, so no torrent can be "
            "matched. One may still be seeding these files"
        )
        p.warnings.append(p.torrent_gap)
        return

    noms = {}
    if qbit is None:
        p.warnings.append("qBittorrent is not configured, so no torrent is removed")
    else:
        noms = {t["hash"].lower(): t["name"] for t in qbit.find_torrents_by_hashes(vises)}
        if len(noms) < len(vises) and not getattr(qbit, "last_listing_complete", True):
            p.torrent_gap = (
                "qBittorrent only returned part of its torrents, so some of them may be missed"
            )
            p.warnings.append(p.torrent_gap)
        elif not noms:
            p.actions.append(
                "qBittorrent: nothing to remove, none of the torrents Sonarr recorded is there any more"
            )
        vises = set(noms)

    p.torrents = sorted(vises - gardes)
    p.shared_torrents = sorted(vises & gardes)
    p.shared_with = sorted(n for n, ids in p.by_season.items()
                           if n not in visees and ids & vises)

    if noms and p.torrents:
        un = len(p.torrents) == 1
        cites = ", ".join(noms[h] for h in p.torrents[:3])
        suite = f" (+{len(p.torrents) - 3} more)" if len(p.torrents) > 3 else ""
        p.actions.append(
            f"qBittorrent: remove {len(p.torrents)} torrent{'' if un else 's'}, "
            f"{'delete' if with_files else 'keep'} {'its' if un else 'their'} data: {cites}{suite}"
        )
    if noms and p.shared_torrents:
        un = len(p.shared_torrents) == 1
        p.shared_note = (
            f"{len(p.shared_torrents)} torrent{'' if un else 's'} also "
            f"cover{'s' if un else ''} {season_list(p.shared_with)}, which you are keeping. "
            f"{'It stays' if un else 'They stay'} in qBittorrent, data included"
        )
        p.warnings.append(p.shared_note)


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
            detail["error"] = f"Season {numero} could not be unmonitored, so its files were left alone"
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
    if delete_torrent:
        # Une saison qui n'a pas pu partir garde aussi ses torrents.
        restees = {d["season_number"] for d in par_saison if d.get("error")}
        retenus = set().union(*(p.by_season.get(n, set()) for n in restees))
        a_supprimer = [h for h in p.torrents if h not in retenus]
        if p.torrent_gap:
            erreurs.append(p.torrent_gap)
        if a_supprimer and qbit is None:
            erreurs.append("qBittorrent is not configured")
        elif a_supprimer and qbit.delete_torrents(a_supprimer, delete_files=delete_files):
            torrents_supprimes = a_supprimer
        elif a_supprimer:
            erreurs.append("qBittorrent deletion failed")

    tailles = {s["season_number"]: s.get("size_on_disk") or 0 for s in p.seasons}
    return {
        "seasons": par_saison,
        "freed_bytes": sum(tailles[d["season_number"]] for d in par_saison if d["files_deleted"]),
        "torrents_deleted": torrents_supprimes,
        "torrents_held": list(p.shared_torrents),
        "errors": erreurs,
        "success": not erreurs,
    }
