import pytest

from patchguard.semver import bump, compare, parse


def test_parse_simple():
    version = parse("1.2.3")
    assert (version.major, version.minor, version.patch) == (1, 2, 3)
    assert str(version) == "1.2.3"


def test_parse_prerelease_and_build():
    version = parse("1.0.0-rc.1+build.5")
    assert version.prerelease == ("rc", "1")
    assert version.build == ("build", "5")
    assert str(version) == "1.0.0-rc.1+build.5"


def test_parse_rejects_invalid_text():
    for text in ["1.2", "1.2.3.4", "v1.2.3", "1.2.-3", ""]:
        with pytest.raises(ValueError):
            parse(text)


def test_parse_rejects_leading_zero():
    with pytest.raises(ValueError):
        parse("01.2.3")
    with pytest.raises(ValueError):
        parse("1.0.0-01")


def test_compare_core_numbers():
    assert compare(parse("1.0.0"), parse("2.0.0")) == -1
    assert compare(parse("1.10.0"), parse("1.9.0")) == 1
    assert compare(parse("1.0.0"), parse("1.0.0")) == 0


def test_release_outranks_prerelease():
    assert compare(parse("1.0.0-rc.1"), parse("1.0.0")) == -1
    assert compare(parse("1.0.0"), parse("1.0.0-rc.1")) == 1


def test_prerelease_precedence_chain():
    chain = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
    ]
    for lower, higher in zip(chain, chain[1:]):
        assert compare(parse(lower), parse(higher)) == -1, (lower, higher)


def test_numeric_identifiers_compare_as_numbers():
    assert compare(parse("1.0.0-beta.2"), parse("1.0.0-beta.11")) == -1


def test_build_metadata_is_ignored():
    assert compare(parse("1.0.0+001"), parse("1.0.0+002")) == 0


def test_bump_resets_lower_parts():
    assert str(bump(parse("1.2.3"), "major")) == "2.0.0"
    assert str(bump(parse("1.2.3"), "minor")) == "1.3.0"
    assert str(bump(parse("1.2.3"), "patch")) == "1.2.4"


def test_bump_drops_prerelease():
    assert str(bump(parse("1.2.3-rc.1"), "patch")) == "1.2.4"


def test_bump_rejects_unknown_part():
    with pytest.raises(ValueError):
        bump(parse("1.2.3"), "build")
