# -*- coding: utf-8 -*-

"""
All configuration of the publishing system: R2 bucket, public domain, prefix, and
R2 API credentials.

Configuration has one source only: environment variables, whose names are defined in
:class:`~cookiecutter_pywf_unlisted_blog_demo.constants.EnvVarNameEnum`. In this repo
the ``[env]`` section of ``mise.toml`` provides them, so commands must run through
``mise run`` or ``mise exec --``. No ``.env`` file is used.
"""

from __future__ import annotations

import dataclasses
import os

from .constants import EnvVarNameEnum


class ConfigError(ValueError):
    """A required config field has no value."""


@dataclasses.dataclass(frozen=True)
class Config:
    """
    Publishing system configuration. Create it with :meth:`load`; check the fields a
    command needs with :meth:`require`.

    Field names match the member names of
    :class:`~cookiecutter_pywf_unlisted_blog_demo.constants.EnvVarNameEnum`. Secret
    fields are excluded from ``repr`` so they never show up in logs.
    """

    # fmt: off
    r2_bucket_name: str = ""  #: R2 bucket name.
    r2_domain_name: str = ""  #: Public domain, e.g. ``ubdemo-blogs.example.com``.
    r2_prefix_name: str = ""  #: Bucket key prefix, also the public URL path prefix.
    r2_access_key: str = dataclasses.field(default="", repr=False)  #: R2 Access Key ID.
    r2_secret_key: str = dataclasses.field(default="", repr=False)  #: R2 Secret Access Key.
    r2_endpoint: str = dataclasses.field(default="", repr=False)  #: R2 S3 API endpoint.
    search_slug: str = dataclasses.field(default="", repr=False)  #: Slug of the private search page (optional, secret).
    github_repo_url: str = ""  #: GitHub URL of this repo (optional), for source links.
    # fmt: on

    @classmethod
    def load(cls, **overrides: str | None) -> Config:
        """
        Read all configuration from environment variables.

        :param overrides: Mapping of field name to value. Non-empty values take
            precedence over environment variables, for arguments passed explicitly
            on the CLI; ``None`` or an empty string means no override.
        :raises TypeError: ``overrides`` contains an unknown field name.
        """
        unknown = set(overrides) - {member.name for member in EnvVarNameEnum}
        if unknown:
            raise TypeError(f"unknown config fields: {sorted(unknown)}")
        kwargs: dict[str, str] = {}
        for member in EnvVarNameEnum:
            explicit = overrides.get(member.name)
            if explicit:
                kwargs[member.name] = explicit
            else:
                kwargs[member.name] = os.environ.get(member.value, "")
        return cls(**kwargs)

    def require(self, *fields: str) -> None:
        """
        Check that all these fields have a value.

        :raises ConfigError: Lists the environment variable name of each missing field.
        """
        missing = [
            EnvVarNameEnum[name].value for name in fields if not getattr(self, name)
        ]
        if missing:
            raise ConfigError(
                "config not set: "
                + ", ".join(missing)
                + ". Set them in the [env] section of mise.toml, and run the command "
                "through `mise run` or `mise exec --`."
            )

    def require_link(self) -> None:
        """Check ``domain`` and ``prefix``, which are needed to build public links."""
        self.require("r2_domain_name", "r2_prefix_name")

    def require_r2(self) -> None:
        """Check all fields R2 access needs: bucket, domain, prefix, 3 credentials."""
        self.require(
            "r2_bucket_name",
            "r2_domain_name",
            "r2_prefix_name",
            "r2_access_key",
            "r2_secret_key",
            "r2_endpoint",
        )
