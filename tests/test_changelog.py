"""Guards on the changelog the release workflow reads.

'.github/workflows/publish.yml' refuses to publish a tag whose version has no
CHANGELOG.md section, and fills the GitHub release body from it. These tests
keep that contract checkable locally instead of only at release time.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import changelog  # noqa: E402  (needs the sys.path entry above)
import release  # noqa: E402

CHANGELOG = ROOT / "CHANGELOG.md"

# The first release this changelog records. A released section is frozen, so
# pinning one keeps the parser honest about real input rather than only about
# the fixtures in 'test_release_tool.py'.
FIRST_RELEASE = "0.0.2"


def test_changelog_parses_into_sections():
    sections = changelog.parse_sections(CHANGELOG.read_text(encoding="utf-8"))
    assert FIRST_RELEASE in sections, f"parsed versions: {list(sections)}"


def test_every_released_section_has_content():
    """An empty section would publish a release with empty notes."""
    sections = changelog.parse_sections(CHANGELOG.read_text(encoding="utf-8"))
    empty = [
        v for v, body in sections.items() if v.lower() != "unreleased" and not body
    ]
    assert not empty, f"released versions with no notes: {empty}"


def test_versions_look_like_versions():
    """The workflow maps tag 'vX.Y.Z' onto the heading, so headings must match."""
    sections = changelog.parse_sections(CHANGELOG.read_text(encoding="utf-8"))
    bad = [
        v
        for v in sections
        if v.lower() != "unreleased" and not release._VERSION.fullmatch(v)
    ]
    assert not bad, f"headings that no tag can match: {bad}"


def test_the_changelog_keeps_an_unreleased_section():
    """'tools/release.py' promotes [Unreleased]; without it the tool refuses."""
    sections = changelog.parse_sections(CHANGELOG.read_text(encoding="utf-8"))
    assert "Unreleased" in sections


def _release_tags():
    """Well-formed release tags in this checkout, or None outside a git clone."""
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        return None
    out = subprocess.run(  # noqa: S603 - fixed arguments, no user input
        [git, "-C", str(ROOT), "tag", "--list", "v[0-9]*"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [t[1:] for t in out.split()]


def test_every_release_tag_has_a_section():
    """A tag without a section is a release whose notes were never written."""
    tags = _release_tags()
    if tags is None:
        pytest.skip("not a git checkout")
    sections = changelog.parse_sections(CHANGELOG.read_text(encoding="utf-8"))
    missing = [v for v in tags if v not in sections]
    assert not missing, f"tags with no CHANGELOG section: {missing}"


def test_link_definitions_are_not_part_of_a_section(tmp_path):
    """Trailing '[0.1.0]: https://...' lines must not leak into the notes."""
    path = tmp_path / "CHANGELOG.md"
    path.write_text(
        "# Changelog\n\n## [0.2.0] - 2026-08-02\n\n- b\n\n## [0.1.0] - 2026-08-01\n\n"
        "- a\n\n[0.2.0]: https://example.org/compare/v0.1.0...v0.2.0\n"
        "[0.1.0]: https://example.org/releases/tag/v0.1.0\n",
        encoding="utf-8",
    )
    assert changelog.notes_for("0.1.0", path) == "- a"
    assert changelog.notes_for("0.2.0", path) == "- b"


def test_leading_v_is_stripped():
    assert changelog.notes_for(f"v{FIRST_RELEASE}", CHANGELOG) == changelog.notes_for(
        FIRST_RELEASE, CHANGELOG
    )


def test_missing_version_is_a_hard_failure():
    with pytest.raises(SystemExit):
        changelog.notes_for("9.9.9", CHANGELOG)
