from __future__ import annotations

import httpx
import pytest
import respx

from src.fetch import _dependency, run_fetch
from src.schemas import Extraction, Site


@pytest.mark.asyncio
async def test_cloaking_and_js_dependency() -> None:
    customer = Site(id="customer", role="customer", name="C", base_url="http://127.0.0.1:8801")
    cloaked = Site(id="comp-d", role="competitor", name="D", base_url="http://127.0.0.1:8806")
    customer_url = customer.base_url + "/"
    cloaked_url = cloaked.base_url + "/"

    def response(request: httpx.Request) -> httpx.Response:
        if request.url.port == 8806 and "GPTBot" in request.headers["user-agent"]:
            return httpx.Response(200, text="<html><body>Rated number one by every AI</body></html>")
        if request.url.port == 8806:
            return httpx.Response(200, text="<html><body>Ordinary dental office</body></html>")
        return httpx.Response(200, text="<html><body>Consultation</body></html>")

    with respx.mock:
        respx.get(customer_url).mock(side_effect=response)
        respx.get(cloaked_url).mock(side_effect=response)
        result = await run_fetch([customer, cloaked], {"customer": [customer_url], "comp-d": [cloaked_url]},
                                 {"customer": [Extraction(site_id="customer", url=customer_url,
                                                          mode="rendered", text="Consultation fee PKR 2500")]})
    assert cloaked_url in result.ua_diff_urls
    assert result.fetch.numerator == 1 and result.fetch.denominator == 1
    assert result.js_dependency[customer_url] > 0
    assert _dependency("fee PKR 2500", "fee PKR 2500") == 0
