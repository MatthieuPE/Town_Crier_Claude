"""Tests of digest assembly."""

import pytest

from towncrier import assemble


@pytest.fixture
def parts():
    """Minimal resolved configuration and selection."""
    resolved = {
        "output": {"title": "The Town Crier", "language": "English", "contents": True},
        "period": {"start": "2026-10-12", "end": "2026-10-18", "unit": "week", "length": 1},
        "sections": [
            {"id": "1", "title": "Streams", "subsections": [
                {"id": "1.1", "title": "Stellar streams", "category": 1, "count": True},
                {"id": "1.2", "title": "Empty theme", "category": 2, "count": True}]},
            {"id": "2", "title": "Science at large", "subsections": [
                {"id": "2.1", "title": "Science at large", "category": 3, "count": False}]}],
    }
    papers = {
        "arXiv:1": {"paper_id": "arXiv:1", "title": "A [new] stream", "url": "https://arxiv.org/abs/1",
                    "authors": ["Ada Lovelace", "Alan Turing"]},
        "arXiv:2": {"paper_id": "arXiv:2", "title": "Another stream", "url": "https://arxiv.org/abs/2",
                    "authors": ["Solo Author"]},
        "doi:x": {"paper_id": "doi:x", "title": "Superconductor", "url": "https://doi.org/x",
                  "authors": ["Marie Curie"], "journal": "Nature"},
    }
    selection = {"papers": papers, "subsections": {
        "1.1": {"count": 2, "summaries": [{"paper_id": "arXiv:1"}], "list": [{"paper_id": "arXiv:2"}]},
        "1.2": {"count": 0, "summaries": [], "list": []},
        "2.1": {"count": None, "summaries": [{"paper_id": "doi:x", "field": "Physics"}], "list": []},
    }}
    summaries = {"1.1": {"arXiv:1": "- **Context:** c"}, "2.1": {"doi:x": "Plain words."}}
    return resolved, selection, summaries


@pytest.mark.run
@pytest.mark.assemble
@pytest.mark.unit
def test_render(parts):
    """Headings, counts, lists, empty subsections and category-3 tags come from the data."""
    resolved, selection, summaries = parts
    news = {"doi:x": {"url": "https://news.example/a", "outlet": "Example News"}}
    notes = [{"text": "A note.", "section": "2.1"}, {"text": "Section note.", "section": "1"},
             {"text": "General note."}]
    text = assemble.render(resolved, selection, summaries, notes, news)
    assert text.startswith("# 📯 The Town Crier — this week\n*12 October 2026 → 18 October 2026*\n\n## Contents")
    assert "## 1. Streams\n\n> **Note:** Section note.\n" in text
    assert "### 2.1 Science at large\n\n> **Note:** A note.\n" in text
    assert text.index("## Notes\n\n- General note.") > text.index("### 2.1")      # end, never at the top
    assert "  - 1.1 Stellar streams (2)" in text
    assert "*2 papers released on this theme this week.*" in text
    assert "#### [A (new) stream](https://arxiv.org/abs/1)\n*Ada Lovelace et al.*" in text
    assert "**Other papers on this theme, closest first**\n\n- [Another stream](https://arxiv.org/abs/2) — Solo Author" in text
    assert "### 1.2 Empty theme\n*0 papers released on this theme this week.*\n\n*No new paper this period.*" in text
    assert "**Physics** · *Marie Curie* · *Nature* · [News: Example News](https://news.example/a)" in text


@pytest.mark.run
@pytest.mark.assemble
@pytest.mark.unit
def test_parse_summaries():
    """Bodies are split on paper markers."""
    text = "<!-- paper: arXiv:1 -->\nBody one.\n\n<!-- paper: doi:10.1/x -->\nBody two.\n"
    assert assemble.parse_summaries(text) == {"arXiv:1": "Body one.", "doi:10.1/x": "Body two."}


@pytest.mark.run
@pytest.mark.assemble
@pytest.mark.unit
def test_titles_cannot_become_html():
    """Angle brackets in titles are escaped; brackets cannot break the link."""
    rec = {"title": "Field <B> in galaxies at 0.4<z<4 [new]"}
    assert assemble.link_title(rec) == "Field &lt;B&gt; in galaxies at 0.4&lt;z&lt;4 (new)"


@pytest.mark.run
@pytest.mark.assemble
@pytest.mark.unit
def test_sheet_shows_theme_guidance():
    """Review sheets start with the theme's description and guidance and the subsection's guidance."""
    from towncrier import sheets
    sub = {"id": "1.1", "title": "T", "theme": "t", "category": 2, "rank_by": "impact", "guidance": "Prefer X."}
    text = sheets.render(sub, [], theme={"description": "Scope.", "guidance": "On theme: Y."})
    assert "Theme: Scope." in text and "On theme: Y." in text and "Prefer X." in text


@pytest.mark.run
@pytest.mark.assemble
@pytest.mark.unit
def test_no_close_fit_and_empty_section(parts):
    """A subsection with only a list says so; a section with nothing says it in one line."""
    resolved, selection, summaries = parts
    selection["subsections"]["1.1"]["summaries"] = []
    selection["subsections"]["2.1"]["summaries"] = []
    text = assemble.render(resolved, selection, summaries, [], {})
    assert "*No paper fit this theme closely enough for a summary this week.*\n\n**Other papers" in text
    assert "## 2. Science at large\n\n*No new paper matched this section this week.*" in text
    assert "### 2.1" not in text


@pytest.mark.run
@pytest.mark.assemble
@pytest.mark.unit
def test_counted_papers_shown_elsewhere(parts):
    """A subsection whose papers all appear elsewhere says so instead of 'no new paper'."""
    resolved, selection, summaries = parts
    selection["subsections"]["1.2"]["count"] = 1
    text = assemble.render(resolved, selection, summaries, [], {})
    assert "*1 paper released on this theme this week.*\n\n*This period's papers on this theme appear in another subsection.*" in text
