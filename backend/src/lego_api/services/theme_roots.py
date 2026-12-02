"""Hlavná téma pre sety uložené pred ňou (koreň stromu tém Rebrickable).

Rebrickable dáva setu najužšiu tému (Mining) a koreň (City) sa ukladá od
1.9.0 pri každom stiahnutí setu. Staršie riadky ho dostanú tu: jedno volanie
zoznamu všetkých tém (zadarmo, do limitu sa nič neráta) a podľa mena témy
koreň. Meno, ktoré je samo hlavnou témou (Technic), patrí pod ňu. Meno pod
viacerými koreňmi (Police pod City aj Town) rozhodne ``theme_id`` setu, jedno
volanie na set, najviac ``SET_LOOKUPS`` za beh. Spúšťa sa na pozadí pri
otvorení Zbierky; bez práce nevolá nič.
"""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lego_api.models import CatalogItem
from lego_api.providers.rebrickable import RebrickableProvider

log = logging.getLogger(__name__)

#: Koľko setov s nejednoznačnou témou sa za beh opýta zvlášť.
SET_LOOKUPS = 30

_lock = asyncio.Lock()


def _roots(themes: list[dict]) -> tuple[dict[int, str], dict[str, set[str]]]:
    """Koreň pre každé id témy a pre každé meno všetky jeho možné korene."""
    by_id = {t["id"]: t for t in themes if isinstance(t.get("id"), int)}

    def root_of(theme_id: int) -> str:
        theme = by_id[theme_id]
        for _ in range(6):
            parent = theme.get("parent_id")
            if parent not in by_id:
                break
            theme = by_id[parent]
        return theme.get("name") or ""

    root_by_id = {tid: root_of(tid) for tid in by_id}
    by_name: dict[str, set[str]] = {}
    for tid, theme in by_id.items():
        by_name.setdefault((theme.get("name") or "").lower(), set()).add(root_by_id[tid])
    return root_by_id, by_name


async def _pending(session: AsyncSession) -> list[CatalogItem]:
    stmt = select(CatalogItem).where(
        CatalogItem.base_theme.is_not(None), CatalogItem.base_theme_root.is_(None)
    )
    return list((await session.execute(stmt)).scalars())


async def backfill(
    sessionmaker: async_sessionmaker[AsyncSession], provider: RebrickableProvider
) -> int:
    """Doplní koreň témy, kde chýba. Vráti počet doplnených setov."""
    if not provider.enabled or _lock.locked():
        return 0
    async with _lock, sessionmaker() as session:
        items = await _pending(session)
        if not items:
            return 0
        themes = await provider.all_themes()
        if not themes:
            return 0
        root_by_id, by_name = _roots(themes)
        filled = 0
        lookups = 0
        for item in items:
            roots = by_name.get((item.base_theme or "").lower(), set())
            if len(roots) > 1 and item.base_theme in roots:
                # Technic je hlavná téma aj podtéma Bionicle: set s témou Technic
                # patrí takmer vždy pod hlavnú, netreba sa pýtať.
                roots = {item.base_theme}
            if len(roots) == 1:
                item.base_theme_root = next(iter(roots))
            elif len(roots) > 1 and lookups < SET_LOOKUPS:
                lookups += 1
                theme_id = await provider.set_theme_id(item.catalog_num)
                if theme_id in root_by_id:
                    item.base_theme_root = root_by_id[theme_id]
            else:
                # Téma, ktorú Rebrickable nepozná (ručne zadaná): sama sebe koreňom.
                if not roots:
                    item.base_theme_root = item.base_theme
            if item.base_theme_root is not None:
                filled += 1
        await session.commit()
        log.info("Hlavná téma doplnená %d setom", filled)
        return filled
