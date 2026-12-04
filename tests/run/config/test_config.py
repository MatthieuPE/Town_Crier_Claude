"""Tests of configuration merging, resolution and validation."""

import pytest

from towncrier import config, themes


@pytest.fixture
def plugin_themes():
    """Themes installed with the plugin."""
    return themes.load_local(config.SKILLS_DIR)


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_default_has_placeholders(plugin_themes, run_date):
    """The default configuration cannot run until its placeholders are filled."""
    cfg = config.load()
    resolved = config.resolve(cfg, plugin_themes, run_date)
    errors, _ = config.validate(cfg, resolved, plugin_themes)
    assert any("placeholder" in e for e in errors)


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_user_config_resolves(user_config, plugin_themes, run_date):
    """Sections are numbered; defaults and theme skills are filled in."""
    cfg = config.load(user_config)
    resolved = config.resolve(cfg, plugin_themes, run_date)
    errors, warnings = config.validate(cfg, resolved, plugin_themes)
    assert errors == []
    subs = {s["id"]: s for s in config.iter_subsections(resolved)}
    assert list(subs) == ["1.1", "1.2", "2.1", "2.2", "3.1"]
    assert subs["1.1"]["n_papers"] == 3 and subs["1.1"]["list_others"] is True
    assert subs["1.1"]["full_text"] == {"source": "alphaxiv", "sections": ["abstract", "methods", "results", "conclusions"]}
    assert subs["2.1"]["skills"] == {"extract": "tcc-extract-paper-cosmology", "summarize": "tcc-summarize-category-2-cosmology"}
    assert subs["1.2"]["skills"]["summarize"] == "tcc-summarize-category-2"
    assert resolved["period"]["start"] == "2026-10-12" and resolved["period"]["end"] == "2026-10-18"


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_wrong_category_skill_is_rejected(tmp_path, plugin_themes, run_date):
    """A category-2 theme skill cannot serve a category-1 subsection."""
    path = tmp_path / "bad.yaml"
    path.write_text("sections:\n  - title: X\n    subsections:\n"
                    "      - {theme: cosmology, category: 1, skills: {summarize: tcc-summarize-category-2-cosmology}}\n"
                    "      - {theme: nowhere, category: 2}\n")
    cfg = config.load(path)
    resolved = config.resolve(cfg, plugin_themes, run_date)
    errors, _ = config.validate(cfg, resolved, plugin_themes)
    assert any("tcc-summarize-category-1" in e for e in errors)
    assert any("unknown theme 'nowhere'" in e for e in errors)


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_plugin_themes_are_valid(plugin_themes):
    """Every theme shipped with the plugin passes validation."""
    for name, theme in plugin_themes.items():
        assert themes.validate(theme, name) == [], name


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_title_screening_default():
    """Pools above 40 candidates are screened on titles first by default."""
    assert config.load()["selection"]["title_screen_above"] == 40


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_sunday_schedule_and_screening_off(tmp_path, plugin_themes):
    """A Sunday schedule gives Sunday-Saturday weeks; screening can be off globally or per subsection."""
    import datetime as dt
    path = tmp_path / "c.yaml"
    path.write_text("schedule: {weekday: sunday}\nselection: {title_screen_above: off}\n"
                    "sections:\n  - title: X\n    subsections:\n"
                    "      - {theme: cosmology, category: 2}\n"
                    "      - {theme: cosmology, category: 2, title_screen_above: 25}\n")
    resolved = config.resolve(config.load(path), plugin_themes, dt.date(2026, 11, 8), anchor="calendar")
    assert (resolved["period"]["start"], resolved["period"]["end"]) == ("2026-11-01", "2026-11-07")
    subs = list(config.iter_subsections(resolved))
    assert subs[0]["title_screen_above"] is None and subs[1]["title_screen_above"] == 25


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_themes_written_in_configuration(repo_root, plugin_themes):
    """The shipped stream_digest example resolves with its own themes and guidance."""
    import datetime as dt
    cfg = config.load(repo_root / "configs" / "stream_digest.yaml")
    all_themes = themes.merge(plugin_themes, themes.from_config(cfg))
    resolved = config.resolve(cfg, all_themes, dt.date(2026, 11, 8), anchor="calendar")
    errors, _ = config.validate(cfg, resolved, all_themes)
    assert errors == []
    assert (resolved["period"]["start"], resolved["period"]["end"]) == ("2026-11-01", "2026-11-07")
    assert resolved["themes"]["streams-dark-matter"]["guidance"].startswith("On theme")
    subs = list(config.iter_subsections(resolved))
    assert subs[-1]["guidance"].startswith("Astronomy")
    assert [s["category"] for s in subs[:2]] == [1, 1]                  # same bullets in 1.1 and 1.2
    assert subs[0]["min_score"] == 3 and subs[0]["list_max"] == 5
    assert "chemistry" in subs[1]["summary_guidance"]                   # theme's writing guidance
    assert subs[-1]["n_papers"] == 1 and subs[-1]["list_others"] is True


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_category_inherited_in_section(tmp_path, plugin_themes, run_date):
    """A subsection without a category takes the first subsection's, or the section's."""
    path = tmp_path / "c.yaml"
    path.write_text("sections:\n  - title: A\n    subsections:\n"
                    "      - {theme: stellar-streams, category: 1}\n      - {theme: galactic-archaeology}\n"
                    "  - title: B\n    category: 2\n    subsections:\n      - {theme: cosmology}\n")
    resolved = config.resolve(config.load(path), plugin_themes, run_date)
    assert [s["category"] for s in config.iter_subsections(resolved)] == [1, 1, 2]
    assert config.validate(config.load(path), resolved, plugin_themes)[0] == []


@pytest.mark.run
@pytest.mark.config
@pytest.mark.unit
def test_marketplace_version_matches_plugin(repo_root):
    """The marketplace entry carries the plugin's version, so Claude sees updates."""
    import json
    plugin = json.loads((repo_root / "plugins" / "town-crier" / ".claude-plugin" / "plugin.json").read_text())
    market = json.loads((repo_root / ".claude-plugin" / "marketplace.json").read_text())
    assert market["plugins"][0]["version"] == plugin["version"]
