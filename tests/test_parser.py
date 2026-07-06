import pytest

from nonebot_plugin_blhxwiki.models import SearchData, TextData
from nonebot_plugin_blhxwiki.parser import (
    normalize_build_time,
    parse_build_time,
    parse_wiki_page,
    search,
)


def test_search_normalizes_mixed_keyword():
    assert "拉菲" in search(["wiki", "拉-菲"])
    assert "PVE用舰船综合性能强度榜" in search(["wiki", "pve榜"])


def test_normalize_build_time():
    assert normalize_build_time("4:00") == "0:04:00"
    assert normalize_build_time("04:00") == "0:04:00"
    assert normalize_build_time("04:00:00") == "4:00:00"


def test_parse_build_time_panel():
    html = """
    <html><body>
    <div class="panel panel-info">活动池 拉菲、标枪 企业</div>
    </body></html>
    """
    data = parse_build_time(__import__("bs4").BeautifulSoup(html, "html.parser"), ["wiki", "建造时间"])
    assert isinstance(data, TextData)
    assert "活动池\n拉菲" in data.text


@pytest.mark.asyncio
async def test_parse_search_page_filters_results():
    html = """
    <h1 id="firstHeading">搜索结果</h1>
    <div class="searchresults">
      <div class="mw-search-result-heading"><a title="拉菲">拉菲</a></div>
      <div class="mw-search-result-heading"><a title="企业">企业</a></div>
    </div>
    """
    data = await parse_wiki_page(html, ["wiki", "拉菲"])
    assert isinstance(data, SearchData)
    assert data.result == ["拉菲"]
