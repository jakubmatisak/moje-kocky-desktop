"""Číslo z krabice bez variantu: 4206 sú dva rôzne sety.

4206-1 sú koľajnice (Trains, 2007), 4206-2 smetiarske auto (City, 2012).
Pridať set aj Overiť cenu sa pri holom čísle najprv opýtajú, aké varianty
existujú (jedno hľadanie Rebrickable, zadarmo), a pri viacerých nechajú
vybrať. Séria pod holým číslom (71046) výber nedostane, má vlastný.
"""

import httpx
import respx
from httpx import AsyncClient

from lego_api.models import CatalogItem, CatalogKind
from lego_api.providers.rebrickable import RebrickableProvider

RB = "https://rebrickable.com/api/v3/lego"

SEARCH_4206 = {
    "count": 3,
    "results": [
        {
            "set_num": "4206-1",
            "name": "9V Train Switching Track Collection",
            "year": 2007,
            "theme_id": 233,
            "num_parts": 27,
            "set_img_url": "https://cdn.rebrickable.com/a.jpg",
        },
        {
            "set_num": "4206-2",
            "name": "Recycling Truck",
            "year": 2012,
            "theme_id": 52,
            "num_parts": 297,
            "set_img_url": "https://cdn.rebrickable.com/b.jpg",
        },
        # Hľadanie trafí aj iné čísla, ktoré 4206 obsahujú.
        {
            "set_num": "42061-1",
            "name": "Telehandler",
            "year": 2017,
            "theme_id": 1,
            "num_parts": 260,
            "set_img_url": None,
        },
    ],
}


def _enable_rebrickable(monkeypatch) -> None:
    monkeypatch.setattr(RebrickableProvider, "enabled", property(lambda self: True))


async def test_bare_number_lists_every_variant(auth_client: AsyncClient, monkeypatch) -> None:
    _enable_rebrickable(monkeypatch)
    async with respx.mock(base_url=RB, assert_all_called=False) as mock:
        route = mock.get("/sets/").mock(return_value=httpx.Response(200, json=SEARCH_4206))
        mock.get(url__regex=r".*/themes/\d+/").mock(
            return_value=httpx.Response(200, json={"id": 52, "parent_id": None, "name": "City"})
        )
        response = await auth_client.get("/catalog/4206/variants")

    assert response.status_code == 200, response.text
    body = response.json()
    assert [(v["catalog_num"], v["name"], v["year"]) for v in body] == [
        ("4206-1", "9V Train Switching Track Collection", 2007),
        ("4206-2", "Recycling Truck", 2012),
    ]
    assert route.calls[0].request.url.params["search"] == "4206"


async def test_number_with_variant_needs_no_choice(auth_client: AsyncClient, monkeypatch) -> None:
    _enable_rebrickable(monkeypatch)
    async with respx.mock(base_url=RB, assert_all_called=False) as mock:
        route = mock.get("/sets/").mock(return_value=httpx.Response(200, json=SEARCH_4206))
        body = (await auth_client.get("/catalog/4206-2/variants")).json()
    assert body == []
    assert route.call_count == 0


async def test_series_number_gets_no_variant_choice(
    auth_client: AsyncClient, sessionmaker_, monkeypatch
) -> None:
    _enable_rebrickable(monkeypatch)
    async with sessionmaker_() as session:
        session.add(
            CatalogItem(catalog_num="71046", name="Series 26", kind=CatalogKind.SET, series_size=12)
        )
        await session.commit()
    async with respx.mock(base_url=RB, assert_all_called=False) as mock:
        route = mock.get("/sets/").mock(return_value=httpx.Response(200, json=SEARCH_4206))
        body = (await auth_client.get("/catalog/71046/variants")).json()
    assert body == []
    assert route.call_count == 0


async def test_without_rebrickable_key_local_variants_only(
    auth_client: AsyncClient, sessionmaker_
) -> None:
    async with sessionmaker_() as session:
        for num, name in (("4206-1", "Koľajnice"), ("4206-2", "Smetiarske auto")):
            session.add(CatalogItem(catalog_num=num, name=name, kind=CatalogKind.SET, year=2012))
        await session.commit()
    body = (await auth_client.get("/catalog/4206/variants")).json()
    assert [v["catalog_num"] for v in body] == ["4206-1", "4206-2"]


async def test_unknown_series_number_is_left_to_the_series_picker(
    auth_client: AsyncClient, monkeypatch
) -> None:
    """Séria, ktorá ešte nie je v katalógu: figúrky pod CMF výber nedostanú."""
    _enable_rebrickable(monkeypatch)
    cmf = {
        "count": 2,
        "results": [
            {
                "set_num": f"71050-{i}",
                "name": f"Figúrka {i}",
                "year": 2025,
                "theme_id": 800,
                "num_parts": 8,
                "set_img_url": None,
            }
            for i in (1, 2)
        ],
    }
    async with respx.mock(base_url=RB) as mock:
        mock.get("/sets/").mock(return_value=httpx.Response(200, json=cmf))
        mock.get("/themes/800/").mock(
            return_value=httpx.Response(
                200, json={"id": 800, "parent_id": 535, "name": "Series 27"}
            )
        )
        mock.get("/themes/535/").mock(
            return_value=httpx.Response(
                200, json={"id": 535, "parent_id": None, "name": "Collectible Minifigures"}
            )
        )
        body = (await auth_client.get("/catalog/71050/variants")).json()
    assert body == []
