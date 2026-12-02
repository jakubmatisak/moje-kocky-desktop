"""Hlavná téma a podtéma setu.

Rebrickable dáva setu najužšiu tému (Mining, Fire, Police), City je až jej
rodič. Filter, koláč aj karta setu majú ukazovať hlavnú tému (City): z Brickset,
keď ju účet vidí, inak koreň stromu tém Rebrickable. Najužšia téma Rebrickable
je podtéma, keď ju nedá BrickEconomy. Figúrky zo sérií ostávajú pod svojou
sériou. Staršie sety dostanú koreň jedným volaním zoznamu tém.
"""

import httpx
import respx
from httpx import AsyncClient

from lego_api.config import Settings
from lego_api.models import CatalogItem, CatalogKind
from lego_api.providers.rebrickable import RebrickableProvider
from lego_api.services import theme_roots

RB = "https://rebrickable.com/api/v3/lego"

#: City → Mining; Town → Police aj City → Police (rovnaké meno pod dvomi koreňmi).
THEMES = {
    "count": 6,
    "results": [
        {"id": 52, "parent_id": None, "name": "City"},
        {"id": 56, "parent_id": 52, "name": "Mining"},
        {"id": 61, "parent_id": 52, "name": "Police"},
        {"id": 50, "parent_id": None, "name": "Town"},
        {"id": 54, "parent_id": 50, "name": "Police"},
        {"id": 535, "parent_id": None, "name": "Collectible Minifigures"},
    ],
}

MINING_4X4 = {
    "set_num": "4200-1",
    "name": "Mining 4x4",
    "year": 2012,
    "theme_id": 56,
    "num_parts": 131,
    "set_img_url": None,
}


async def test_rebrickable_set_gets_the_root_theme() -> None:
    async with respx.mock(base_url=RB) as mock:
        mock.get("/sets/4200-1/").mock(return_value=httpx.Response(200, json=MINING_4X4))
        mock.get("/themes/56/").mock(
            return_value=httpx.Response(200, json={"id": 56, "parent_id": 52, "name": "Mining"})
        )
        mock.get("/themes/52/").mock(
            return_value=httpx.Response(200, json={"id": 52, "parent_id": None, "name": "City"})
        )
        meta = await RebrickableProvider(Settings(), "rb-key").get_item("4200-1")
    assert meta is not None
    assert (meta.theme, meta.theme_root) == ("Mining", "City")


def _set(**fields) -> CatalogItem:
    return CatalogItem(catalog_num="4200-1", name="Mining 4x4", kind=CatalogKind.SET, **fields)


def test_main_theme_is_the_root_and_the_leaf_is_the_subtheme() -> None:
    item = _set(theme="Mining", theme_root="City")
    assert (item.theme, item.subtheme) == ("City", "Mining")


def test_brickset_theme_wins_over_rebrickable() -> None:
    item = _set(theme="Modular Buildings", theme_root="Creator", bs_theme="Icons")
    assert (item.theme, item.subtheme) == ("Icons", "Modular Buildings")


def test_brickeconomy_subtheme_wins_over_the_rebrickable_leaf() -> None:
    item = _set(theme="Mining", theme_root="City", subtheme="Mine")
    assert (item.theme, item.subtheme) == ("City", "Mine")


def test_top_level_theme_has_no_subtheme() -> None:
    item = _set(theme="Technic", theme_root="Technic")
    assert (item.theme, item.subtheme) == ("Technic", None)


def test_series_figure_keeps_its_series_as_theme() -> None:
    item = CatalogItem(
        catalog_num="71046-1",
        name="Astronaut",
        kind=CatalogKind.MINIFIG,
        parent_num="71046",
        theme="Series 26 Minifigures",
        theme_root="Collectible Minifigures",
    )
    assert (item.theme, item.subtheme) == ("Series 26 Minifigures", None)


async def test_collection_filter_city_finds_the_mining_set(
    auth_client: AsyncClient, sessionmaker_
) -> None:
    async with sessionmaker_() as session:
        session.add(_set(theme="Mining", theme_root="City"))
        await session.commit()
    await auth_client.post("/items", json={"catalog_num": "4200-1"})

    rows = (await auth_client.get("/items", params={"theme": "City"})).json()
    assert [r["catalog_num"] for r in rows] == ["4200-1"]
    facets = (await auth_client.get("/items/facets")).json()
    assert [t["value"] for t in facets["theme"]] == ["City"]
    assert [t["value"] for t in facets["subtheme"]] == ["Mining"]


# --- staršie sety bez koreňa ------------------------------------------------


async def test_backfill_fills_roots_from_one_theme_list(sessionmaker_) -> None:
    async with sessionmaker_() as session:
        session.add(_set(theme="Mining"))
        session.add(CatalogItem(catalog_num="6000-1", name="X", kind=CatalogKind.SET, theme="City"))
        await session.commit()

    async with respx.mock(base_url=RB) as mock:
        route = mock.get("/themes/").mock(return_value=httpx.Response(200, json=THEMES))
        await theme_roots.backfill(sessionmaker_, RebrickableProvider(Settings(), "rb-key"))

    assert route.call_count == 1
    async with sessionmaker_() as session:
        assert (await session.get(CatalogItem, "4200-1")).base_theme_root == "City"
        assert (await session.get(CatalogItem, "6000-1")).base_theme_root == "City"


async def test_backfill_asks_for_the_set_when_the_name_is_ambiguous(sessionmaker_) -> None:
    """„Police“ je pod City aj pod Town: rozhodne theme_id setu, jedno volanie."""
    async with sessionmaker_() as session:
        session.add(
            CatalogItem(catalog_num="4205-1", name="Command", kind=CatalogKind.SET, theme="Police")
        )
        await session.commit()

    async with respx.mock(base_url=RB) as mock:
        mock.get("/themes/").mock(return_value=httpx.Response(200, json=THEMES))
        mock.get("/sets/4205-1/").mock(
            return_value=httpx.Response(
                200, json={**MINING_4X4, "set_num": "4205-1", "theme_id": 61}
            )
        )
        await theme_roots.backfill(sessionmaker_, RebrickableProvider(Settings(), "rb-key"))

    async with sessionmaker_() as session:
        assert (await session.get(CatalogItem, "4205-1")).base_theme_root == "City"


async def test_backfill_without_work_calls_nothing(sessionmaker_) -> None:
    async with sessionmaker_() as session:
        session.add(_set(theme="Mining", theme_root="City"))
        await session.commit()

    async with respx.mock(base_url=RB, assert_all_called=False) as mock:
        route = mock.get("/themes/").mock(return_value=httpx.Response(200, json=THEMES))
        await theme_roots.backfill(sessionmaker_, RebrickableProvider(Settings(), "rb-key"))

    assert route.call_count == 0


async def test_theme_names_are_kept_for_the_process() -> None:
    """Každá požiadavka má vlastný zdroj; témy sa nesmú pýtať pri každej znova."""
    async with respx.mock(base_url=RB) as mock:
        mock.get("/sets/4200-1/").mock(return_value=httpx.Response(200, json=MINING_4X4))
        mining = mock.get("/themes/56/").mock(
            return_value=httpx.Response(200, json={"id": 56, "parent_id": 52, "name": "Mining"})
        )
        mock.get("/themes/52/").mock(
            return_value=httpx.Response(200, json={"id": 52, "parent_id": None, "name": "City"})
        )
        await RebrickableProvider(Settings(), "rb-key").get_item("4200-1")
        await RebrickableProvider(Settings(), "rb-key").get_item("4200-1")
    assert mining.call_count == 1


async def test_name_that_is_itself_a_root_needs_no_lookup(sessionmaker_) -> None:
    """„Technic“ je hlavná téma aj podtéma inde: set s témou Technic patrí pod Technic."""
    themes = {
        "results": [
            {"id": 1, "parent_id": None, "name": "Technic"},
            {"id": 2, "parent_id": None, "name": "Bionicle"},
            {"id": 3, "parent_id": 2, "name": "Technic"},
        ]
    }
    async with sessionmaker_() as session:
        session.add(
            CatalogItem(catalog_num="42115-1", name="L", kind=CatalogKind.SET, theme="Technic")
        )
        await session.commit()

    async with respx.mock(base_url=RB) as mock:
        mock.get("/themes/").mock(return_value=httpx.Response(200, json=themes))
        await theme_roots.backfill(sessionmaker_, RebrickableProvider(Settings(), "rb-key"))

    async with sessionmaker_() as session:
        assert (await session.get(CatalogItem, "42115-1")).base_theme_root == "Technic"
