"""A small Semantic Versioning 2.0.0 implementation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

_PATTERN = re.compile(
    r"^(?P<major>0|[1-9]\d*)\."
    r"(?P<minor>0|[1-9]\d*)\."
    r"(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>[0-9A-Za-z.-]+))?"
    r"(?:\+(?P<build>[0-9A-Za-z.-]+))?$"
)
_IDENTIFIER = re.compile(r"^[0-9A-Za-z-]+$")


@dataclass(frozen=True)
class Version:
    major: int
    minor: int
    patch: int
    prerelease: tuple[str, ...] = field(default=())
    build: tuple[str, ...] = field(default=())

    def __str__(self) -> str:
        text = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            text += "-" + ".".join(self.prerelease)
        if self.build:
            text += "+" + ".".join(self.build)
        return text


def _split(part: str, *, allow_leading_zero: bool = False) -> tuple[str, ...]:
    if not part:
        return ()
    identifiers = tuple(part.split("."))
    for ident in identifiers:
        if not ident or not _IDENTIFIER.match(ident):
            raise ValueError(f"invalid version identifier: {ident!r}")
        if (
            not allow_leading_zero
            and ident.isdigit()
            and len(ident) > 1
            and ident.startswith("0")
        ):
            raise ValueError(f"numeric identifier has a leading zero: {ident!r}")
    return identifiers


def parse(text: str) -> Version:
    """Parse *text* into a :class:`Version`, raising ``ValueError`` when invalid."""
    match = _PATTERN.match(text.strip())
    if not match:
        raise ValueError(f"not a semantic version: {text!r}")
    return Version(
        major=int(match.group("major")),
        minor=int(match.group("minor")),
        patch=int(match.group("patch")),
        prerelease=_split(match.group("prerelease")),
        build=_split(match.group("build"), allow_leading_zero=True),
    )


def _compare_identifier(left: str, right: str) -> int:
    left_numeric = left.isdigit()
    right_numeric = right.isdigit()
    if left_numeric and right_numeric:
        return (int(left) > int(right)) - (int(left) < int(right))
    if left_numeric != right_numeric:
        return -1 if left_numeric else 1
    return (left > right) - (left < right)


def _compare_prerelease(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    if not left and not right:
        return 0
    if not left:
        return 1
    if not right:
        return -1
    for a, b in zip(left, right):
        result = _compare_identifier(a, b)
        if result:
            return result
    return (len(left) > len(right)) - (len(left) < len(right))


def compare(left: Version, right: Version) -> int:
    """Return -1, 0 or 1 following SemVer precedence. Build metadata is ignored."""
    core_left = (left.major, left.minor, left.patch)
    core_right = (right.major, right.minor, right.patch)
    if core_left != core_right:
        return (core_left > core_right) - (core_left < core_right)
    return _compare_prerelease(left.prerelease, right.prerelease)


def bump(version: Version, part: str) -> Version:
    """Return the next version after bumping ``major``, ``minor`` or ``patch``."""
    if part == "major":
        return replace(version, major=version.major + 1, minor=0, patch=0, prerelease=())
    if part == "minor":
        return replace(version, minor=version.minor + 1, patch=0, prerelease=())
    if part == "patch":
        return replace(version, patch=version.patch + 1, prerelease=())
    raise ValueError(f"unknown version part: {part!r}")
