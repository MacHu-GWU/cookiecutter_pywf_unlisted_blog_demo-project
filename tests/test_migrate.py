# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo.migrate import LEGACY_AI_READING_TITLE
from cookiecutter_pywf_unlisted_blog_demo.migrate import LegacyQuoteKeyEnum
from cookiecutter_pywf_unlisted_blog_demo.migrate import MigrateItem
from cookiecutter_pywf_unlisted_blog_demo.migrate import MigrateLevelEnum
from cookiecutter_pywf_unlisted_blog_demo.migrate import MigrateReport
from cookiecutter_pywf_unlisted_blog_demo.migrate import migrate_metadata
from cookiecutter_pywf_unlisted_blog_demo.migrate import migrate_text

import pytest

from pathlib import Path

from cookiecutter_pywf_unlisted_blog_demo.constants import AI_READER_BASE_URL

DIR_DATA = Path(__file__).parent / "data" / "migrate"

BLOG_ID = "Hq7RtYp3MxVb9KcW"


def _read(name: str) -> str:
    return (DIR_DATA / name).read_text(encoding="utf-8")


def _subgroup(body_between: str) -> str:
    """An old-format subgroup README with ``body_between`` right above the TOC."""
    return (
        f"---\nblog_id: {BLOG_ID}\n---\n\n"
        "# Series\n\n"
        "> - **主题**: A series\n"
        "> - **更新时间**: 2026-01-01\n\n"
        "Intro.\n\n"
        f"{body_between}"
        "## 文章目录\n\n"
        "- [Post](https://blogs.example.com/blogs/Zp4WxN8kQrT2mVhD/index.html)\n"
    )


def test_legacy_enums():
    assert LegacyQuoteKeyEnum.topic.value == "主题"
    assert LegacyQuoteKeyEnum.author.value == "作者"
    assert LegacyQuoteKeyEnum.update_at.value == "更新时间"
    assert LegacyQuoteKeyEnum.link.value == "本文链接"
    assert LEGACY_AI_READING_TITLE == "让 AI 带你读完这个系列"


@pytest.mark.parametrize(
    "name,level",
    [
        ("blog", MigrateLevelEnum.blog),
        ("subgroup", MigrateLevelEnum.subgroup),
        ("subgroup_ai", MigrateLevelEnum.subgroup),
    ],
)
def test_migrate_text_fixture_pairs(name, level):
    before = _read(f"{name}_before.md")
    after = _read(f"{name}_after.md")
    assert migrate_text(before, level) == after
    # The new format is left alone: the migration is idempotent.
    assert migrate_text(after, level) is None
    # The link and the old AI reading line are gone.
    assert "本文链接" not in after
    assert LEGACY_AI_READING_TITLE not in after
    assert "> -" not in after


def test_migrate_text_blog_fields():
    out = migrate_text(_read("blog_before.md"), MigrateLevelEnum.blog)
    assert 'description: "How to process a CSV file that does not fit in memory"' in out
    assert 'author: "Jordan"' in out
    assert 'created_at: "2026-03-02"' in out
    assert 'updated_at: "2026-03-02"' in out


def test_migrate_text_not_old_format():
    """No blockquote, or a blockquote without fields, is not the old format."""
    assert migrate_text("# Title\n\nbody\n", MigrateLevelEnum.blog) is None
    assert (
        migrate_text("# Title\n\n> just a quote\n\nbody\n", MigrateLevelEnum.blog)
        is None
    )
    assert migrate_text("", MigrateLevelEnum.blog) is None


def test_migrate_text_front_matter_wins():
    text = (
        f"---\nblog_id: {BLOG_ID}\n"
        "description: keep me\n"
        "created_at: 2025-01-01\n"  # unquoted: YAML loads it as a date
        "---\n\n"
        "# T\n\n"
        "> - **主题**: replaced?\n"
        "> - **作者**: Someone\n"
        "> - **更新时间**: 2026-01-01\n\n"
        "body\n"
    )
    out = migrate_text(text, MigrateLevelEnum.blog)
    assert 'description: "keep me"' in out
    assert "replaced?" not in out
    assert 'created_at: "2025-01-01"' in out
    assert 'updated_at: "2026-01-01"' in out
    assert 'author: "Someone"' in out


def test_migrate_text_empty_front_matter_value_is_filled():
    text = (
        f'---\nblog_id: {BLOG_ID}\ndescription: ""\n---\n\n'
        "# T\n\n> - **主题**: filled\n\nbody\n"
    )
    out = migrate_text(text, MigrateLevelEnum.blog)
    assert 'description: "filled"' in out


def test_migrate_text_first_duplicate_and_fullwidth_colon():
    text = (
        f"---\nblog_id: {BLOG_ID}\n---\n\n# T\n\n"
        "> - **主题**：first\n"
        "> - **主题**: second\n\n"
        "body\n"
    )
    out = migrate_text(text, MigrateLevelEnum.blog)
    assert 'description: "first"' in out
    assert "second" not in out


def test_migrate_text_escapes_quotes_and_backslash():
    text = '# T\n\n> - **主题**: say "hi" \\ bye\n\nbody\n'
    out = migrate_text(text, MigrateLevelEnum.blog)
    assert 'description: "say \\"hi\\" \\\\ bye"' in out
    # No front matter at all: blog_id is written empty, for repair to fill in.
    assert out.startswith("---\nblog_id:")


def test_migrate_text_subgroup_drops_author():
    """Subgroups have no ``author``."""
    text = _subgroup("").replace(
        "> - **主题**: A series\n", "> - **主题**: A series\n> - **作者**: Someone\n"
    )
    out = migrate_text(text, MigrateLevelEnum.subgroup)
    assert "author" not in out
    assert "Someone" not in out


def test_migrate_text_drops_ai_reading_by_base_url():
    line = f"> 📖 [Read with AI]({AI_READER_BASE_URL}abc)\n\n"
    out = migrate_text(_subgroup(line), MigrateLevelEnum.subgroup)
    assert "Read with AI" not in out
    assert "Intro.\n\n## 文章目录" in out


def test_migrate_text_drops_ai_reading_by_title():
    line = f"\n\n> 📖 [{LEGACY_AI_READING_TITLE}](https://tools.example.com/x)\n\n"
    out = migrate_text(_subgroup(line), MigrateLevelEnum.subgroup)
    assert LEGACY_AI_READING_TITLE not in out
    assert "Intro.\n\n## 文章目录" in out


@pytest.mark.parametrize(
    "between",
    [
        # Another link line: kept.
        "> [Some other link](https://other.example.com/)\n\n",
        # A plain paragraph: kept.
        "Plain paragraph.\n\n",
    ],
)
def test_migrate_text_keeps_other_lines_above_toc(between):
    out = migrate_text(_subgroup(between), MigrateLevelEnum.subgroup)
    assert between.strip() in out


def test_migrate_text_ai_reading_only_dropped_on_subgroup():
    line = f"> 📖 [{LEGACY_AI_READING_TITLE}](https://tools.example.com/x)\n\n"
    out = migrate_text(_subgroup(line), MigrateLevelEnum.blog)
    assert LEGACY_AI_READING_TITLE in out


def test_migrate_text_subgroup_without_toc():
    text = (
        f"---\nblog_id: {BLOG_ID}\n---\n\n# Series\n\n"
        "> - **主题**: A series\n\n"
        f"> 📖 [{LEGACY_AI_READING_TITLE}](https://tools.example.com/x)\n"
    )
    out = migrate_text(text, MigrateLevelEnum.subgroup)
    assert LEGACY_AI_READING_TITLE not in out


def test_migrate_text_subgroup_toc_right_after_quote():
    """Nothing between the blockquote and the TOC heading."""
    text = (
        f"---\nblog_id: {BLOG_ID}\n---\n\n# Series\n\n"
        "> - **主题**: A series\n"
        "## 文章目录\n\n"
        "- [Post](https://blogs.example.com/blogs/Zp4WxN8kQrT2mVhD/index.html)\n"
    )
    out = migrate_text(text, MigrateLevelEnum.subgroup)
    assert 'description: "A series"' in out
    assert "## 文章目录" in out


def _make_tree(root: Path) -> dict[str, Path]:
    sg = root / "data-group" / "data-subgroup"
    blog_old = sg / "01-chunks"
    blog_new = sg / "02-already-new"
    for d in (blog_old, blog_new):
        d.mkdir(parents=True)
    (sg / "README.md").write_text(_read("subgroup_ai_before.md"), encoding="utf-8")
    (blog_old / "README.md").write_text(_read("blog_before.md"), encoding="utf-8")
    (blog_new / "README.md").write_text(_read("blog_after.md"), encoding="utf-8")
    # Skipped: hidden dirs, a subgroup without README, a blog dir without README,
    # a non-blog folder and plain files.
    (root / ".hidden").mkdir()
    (root / "data-group" / "empty-subgroup").mkdir()
    (sg / "03-no-readme").mkdir()
    (sg / "assets").mkdir()
    (sg / "notes.md").write_text("> - **主题**: not a README\n", encoding="utf-8")
    (root / "README.md").write_text("# Root\n", encoding="utf-8")
    return dict(
        sg=sg / "README.md", old=blog_old / "README.md", new=blog_new / "README.md"
    )


def test_migrate_metadata_dry_run(tmp_path):
    paths = _make_tree(tmp_path)
    before = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    report = migrate_metadata(dir_blogs=tmp_path, real_run=False, verbose=True)
    assert isinstance(report, MigrateReport)
    assert report.real_run is False
    assert report.scanned == 3
    assert report.migrated == [
        MigrateItem(path=paths["sg"], level=MigrateLevelEnum.subgroup),
        MigrateItem(path=paths["old"], level=MigrateLevelEnum.blog),
    ]
    # Dry-run writes nothing.
    for k, p in paths.items():
        assert p.read_text(encoding="utf-8") == before[k]


def test_migrate_metadata_real_run_is_idempotent(tmp_path):
    paths = _make_tree(tmp_path)
    new_before = paths["new"].read_text(encoding="utf-8")
    report = migrate_metadata(dir_blogs=tmp_path, real_run=True)
    assert report.real_run is True
    assert len(report.migrated) == 2
    assert paths["sg"].read_text(encoding="utf-8") == _read("subgroup_ai_after.md")
    assert paths["old"].read_text(encoding="utf-8") == _read("blog_after.md")
    assert paths["new"].read_text(encoding="utf-8") == new_before
    # Second run: nothing left to migrate.
    report = migrate_metadata(dir_blogs=tmp_path, real_run=True)
    assert report.scanned == 3
    assert report.migrated == []


def test_migrate_metadata_default_dir_dry_run():
    """Default ``dir_blogs`` is the repo's ``blogs/``; dry-run touches nothing."""
    report = migrate_metadata()
    assert report.real_run is False
    assert report.scanned >= 1


def test_migrate_text_skips_unreadable_front_matter():
    """An old-format file whose front matter is not valid YAML is left for a human."""
    text = "---\nblog_id: [unclosed\n---\n\n# T\n\n> - **主题**: x\n\nBody.\n"
    assert migrate_text(text, MigrateLevelEnum.blog) is None


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.migrate",
        preview=False,
    )
