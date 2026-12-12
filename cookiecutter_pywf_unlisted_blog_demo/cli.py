# -*- coding: utf-8 -*-

"""
CLI of the unlisted blog publishing system.

Invoked as ``ulblog <sub-command>``. Built on python-fire.

Command groups:

- ``ulblog list groups|subgroups|blogs`` — list the folder structure.
- ``ulblog check groups|subgroups|blogs`` — validate README.md files.
- ``ulblog init group|subgroup|blog`` — initialize README.md.
- Other top-level commands: ``log``, ``build``, ``publish``, ``delete-orphans``,
  ``repair-blog-ids``, ``update-subgroup``,
  ``new-blog-id``, ``is-valid-blog-id``, ``build-blog-url``.

Conventions:

- A single-value result is printed as one line of text.
- A compound result is always ``json.dumps(..., indent=4, ensure_ascii=False)``, so
  upstream programs / AI agents can parse it directly.
- Every action that changes state takes a ``--real-run`` boolean flag, ``False``
  by default, meaning dry-run. Dangerous actions require an explicit opt-in.
- Every batch command has two independent switches: ``--verbose`` (progress on
  stderr) and ``--print-json`` (result JSON on stdout).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import fire
from botocore.exceptions import ClientError

from . import api
from .build_manifest import StaleBuildError
from .builder import build_all_blogs
from .config import Config
from .config import ConfigError
from .defaults import resolve_blog_path
from .defaults import resolve_group_path
from .defaults import resolve_subgroup_path
from .freshness import collect_date_problems
from .freshness import find_stale_updated_at
from .init import init_blog as _init_blog
from .init import init_group as _init_group
from .init import init_subgroup as _init_subgroup
from .models import BlogDoc
from .models import Link
from .parser import parse_blog
from .paths import path_enum
from .publisher import BuildArtifactsMissingError
from .publisher import DEFAULT_PUBLISH_WORKERS
from .publisher import UnsafeDeleteError
from .publisher import delete_r2_orphans
from .publisher import mask_search_slug
from .publisher import publish_all_blogs
from .repair import DuplicateBlogIdError
from .repair import InvalidBlogIdError
from .repair import repair_blog_ids as _repair_blog_ids
from .search_page import SEARCH_SLUG_LENGTH
from .update_subgroup import update_all_subgroups
from .utils import build_blog_url
from .utils import is_valid_blog_id
from .utils import new_blog_id


def _print_json(value: dict, search_slug: str = "") -> None:
    """Print as JSON; the search page slug, if given, is masked."""
    print(
        mask_search_slug(json.dumps(value, indent=4, ensure_ascii=False), search_slug)
    )


def _normalize_str_list(value: str | list | tuple | None) -> list[str] | None:
    """Normalize a multi-value argument from fire to ``list[str] | None``.

    **Why:** fire gives the same argument in three shapes: ``--x a`` is a str,
    ``--x a,b`` is a tuple (fire runs literal_eval), ``--x '["a","b"]'`` is a list.
    Callers only want a list, so the normalization lives at the CLI boundary.

    An empty string / empty list counts as "not given" and returns None (= no
    filter), so ``--subgroups ""`` is not read as "update nothing".
    """
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        items = [str(v).strip() for v in value]
    else:
        items = [part.strip() for part in str(value).split(",")]
    items = [i for i in items if i]
    return items or None


def _load_config(**overrides: str | None) -> Config:
    """Load the config; non-empty arguments passed on the CLI take precedence."""
    return Config.load(**overrides)


def _require(config: Config, check) -> None:
    """Run a ``config`` check; if a value is missing, print the env vars and exit."""
    try:
        check()
    except ConfigError as e:
        print(f"🚨 {e}", file=sys.stderr)
        sys.exit(1)


def _link_config(domain: str | None, prefix: str | None) -> Config:
    """Config for building public links: requires domain and prefix."""
    config = _load_config(r2_domain_name=domain, r2_prefix_name=prefix)
    _require(config, config.require_link)
    return config


def _build_r2_s3_client(config: Config):
    """Factory: build an S3 client pointing at Cloudflare R2 (over the S3 protocol).

    The dry-runs of publish / delete-orphans also read remote objects to compare,
    so they need credentials too.
    """
    _require(config, config.require_r2)

    import boto3

    return boto3.client(
        "s3",
        aws_access_key_id=config.r2_access_key,
        aws_secret_access_key=config.r2_secret_key,
        endpoint_url=config.r2_endpoint,
        region_name="auto",
    )


def _exit_on_r2_error(e: ClientError, config: Config) -> None:
    """Print an R2 API error as JSON, with a hint for the common setup mistakes, and exit 1."""
    code = e.response.get("Error", {}).get("Code", "")
    hint = ""
    if code == "NoSuchBucket":
        hint = (
            f"R2 says bucket {config.r2_bucket_name!r} does not exist at this endpoint. "
            "Check that ULBLOG_R2_ENDPOINT is the S3 API endpoint of the account that owns "
            "the bucket, as https://<account_id>.r2.cloudflarestorage.com with no "
            "'/<bucket>' path at the end."
        )
    elif code in (
        "AccessDenied",
        "InvalidAccessKeyId",
        "SignatureDoesNotMatch",
        "Unauthorized",
    ):
        hint = (
            "Check that the R2 API token in ULBLOG_R2_ACCESS_KEY / ULBLOG_R2_SECRET_KEY "
            "belongs to the same account as ULBLOG_R2_ENDPOINT and has Object Read & Write "
            "on this bucket."
        )
    _print_json({"error": code or type(e).__name__, "message": str(e), "hint": hint})
    sys.exit(1)


def _blog_doc_to_json(doc: BlogDoc) -> dict:
    """Serialize a :class:`BlogDoc` to CLI-friendly JSON, with each field's status."""

    def _field_json(field) -> dict:
        value = field.value
        if isinstance(value, Link):
            value = value.url
        elif value is not None and not isinstance(value, (str, int, float, bool)):
            value = value.isoformat() if hasattr(value, "isoformat") else str(value)
        return {
            "status": field.status.value,
            "raw": field.raw,
            "value": value,
            "error": field.error,
        }

    return {
        "blog_id": _field_json(doc.metadata.blog_id),
        "description": _field_json(doc.metadata.description),
        "author": _field_json(doc.metadata.author),
        "draft": _field_json(doc.metadata.draft),
        "created_at": _field_json(doc.metadata.created_at),
        "updated_at": _field_json(doc.metadata.updated_at),
        "h1": _field_json(doc.prop.h1),
        "body": {
            "status": doc.prop.body.status.value,
            "error": doc.prop.body.error,
        },
    }


def _print_check_summary(level: str, total: int, errors: int) -> None:
    if errors == 0:
        print(f"All {total} {level}(s) passed.")
    else:
        print(f"\n{errors}/{total} {level}(s) have issues.")
        sys.exit(1)


# ============================================================================
# Sub-command group: list
# ============================================================================


class ListCli:
    """List the folder structure under blogs/."""

    def groups(self, dir_blogs: str | None = None) -> None:
        """List all Groups under blogs/."""
        result = api.list_groups(
            dir_blogs=Path(dir_blogs) if dir_blogs else None,
            valid_only=False,
        )
        result.print()

    def subgroups(self, dir_blogs: str | None = None) -> None:
        """List all SubGroups under blogs/, grouped by Group."""
        result = api.list_subgroups(
            dir_blogs=Path(dir_blogs) if dir_blogs else None,
            valid_only=False,
        )
        result.print()

    def blogs(self, dir_blogs: str | None = None) -> None:
        """List all Blogs under blogs/, grouped by Group / SubGroup."""
        result = api.list_blogs(
            dir_blogs=Path(dir_blogs) if dir_blogs else None,
            valid_only=False,
        )
        result.print()


# ============================================================================
# Sub-command group: check
# ============================================================================


class CheckCli:
    """Validate README.md files."""

    def groups(self, dir_blogs: str | None = None) -> None:
        """Check that the README.md of every Group is valid."""
        result = api.list_groups(
            dir_blogs=Path(dir_blogs) if dir_blogs else None,
            valid_only=False,
        )
        errors = 0
        for i, group in enumerate(result.groups, 1):
            if api.all_doc_field_valid(group.doc):
                continue
            errors += 1
            problems = api.collect_doc_problems(group.doc)
            print(f"- [{i}] {group.path}")
            for p in problems:
                print(f"       {p}")
        _print_check_summary("group", len(result.groups), errors)

    def subgroups(self, dir_blogs: str | None = None) -> None:
        """Check that the README.md of every SubGroup is valid."""
        result = api.list_subgroups(
            dir_blogs=Path(dir_blogs) if dir_blogs else None,
            valid_only=False,
        )
        errors = 0
        total = 0
        for group, subgroup in result.flatten():
            total += 1
            problems = api.collect_doc_problems(subgroup.doc)
            problems += collect_date_problems(subgroup.doc.metadata)
            if not problems:
                continue
            errors += 1
            print(f"- [{total}] {subgroup.path}")
            for p in problems:
                print(f"       {p}")
        _print_check_summary("subgroup", total, errors)

    def blogs(self, dir_blogs: str | None = None) -> None:
        """
        Check that the README.md of every Blog is valid, and warn (without
        failing) about posts whose body changed against git HEAD while
        ``updated_at`` did not.
        """
        path_blogs = Path(dir_blogs) if dir_blogs else path_enum.dir_blogs
        result = api.list_blogs(dir_blogs=path_blogs, valid_only=False)
        errors = 0
        total = 0
        for group, subgroup, blog in result.flatten():
            total += 1
            problems = api.collect_doc_problems(blog.doc)
            problems += collect_date_problems(blog.doc.metadata)
            if not problems:
                continue
            errors += 1
            print(f"- [{total}] {blog.path}")
            for p in problems:
                print(f"       {p}")
        for path in find_stale_updated_at(path_blogs):
            print(f"⚠️  body changed since git HEAD but updated_at did not: {path}")
        _print_check_summary("blog", total, errors)


# ============================================================================
# Sub-command group: init
# ============================================================================


class InitCli:
    """Initialize the README.md of a Group / SubGroup / Blog."""

    def group(self, path: str) -> None:
        """
        Initialize the README.md of a Group folder.

        ``path`` may be absolute, repo-relative (``blogs/...``), or blogs-relative.
        """
        dir_path = resolve_group_path(path)
        try:
            readme = _init_group(dir_path, h1=dir_path.name)
        except FileExistsError as e:
            print(str(e), file=sys.stderr)
            sys.exit(1)
        print(f"Created: {readme}")

    def subgroup(
        self,
        path: str,
        description: str = "",
    ) -> None:
        """
        Initialize the README.md of a SubGroup folder.

        ``path`` may be absolute, repo-relative (``blogs/...``), or blogs-relative.
        Without ``description`` the field is written empty for you to fill in.
        """
        dir_path = resolve_subgroup_path(path)
        try:
            readme = _init_subgroup(
                dir_path,
                h1=dir_path.name,
                description=description,
            )
        except FileExistsError as e:
            print(str(e), file=sys.stderr)
            sys.exit(1)
        print(f"Created: {readme}")

    def blog(
        self,
        path: str,
        author: str = "UbdemoAuthor",
        description: str = "",
    ) -> None:
        """
        Initialize the README.md of a Blog folder.

        ``path`` may be absolute, repo-relative (``blogs/...``), or blogs-relative.
        ``author`` defaults to ``UbdemoAuthor``. Without ``description`` the
        field is written empty for you to fill in.
        """
        dir_path = resolve_blog_path(path)
        try:
            readme = _init_blog(
                dir_path,
                h1=dir_path.name,
                author=author,
                description=description,
            )
        except FileExistsError as e:
            print(str(e), file=sys.stderr)
            sys.exit(1)
        print(f"Created: {readme}")


# ============================================================================
# Root CLI — top-level commands + mounted sub-command groups
# ============================================================================


class Cli:
    """Entry point of the ulblog command line."""

    def __init__(self):
        self.list = ListCli()
        self.check = CheckCli()
        self.init = InitCli()

    # ------- pure utility commands -------

    def new_blog_id(self, length: int = api.BLOG_ID_LENGTH) -> None:
        """Generate a random blog_id."""
        print(new_blog_id(length=length))

    def is_valid_blog_id(
        self,
        blog_id: str,
        length: int = api.BLOG_ID_LENGTH,
    ) -> None:
        """Check that ``blog_id`` is valid (length + charset)."""
        print(is_valid_blog_id(blog_id, length=length))

    def build_blog_url(
        self,
        blog_id: str,
        domain: str | None = None,
        prefix: str | None = None,
        with_index_html: bool = True,
    ) -> None:
        """Build the public URL from ``blog_id`` / ``domain`` / ``prefix``."""
        config = _link_config(domain, prefix)
        blog_url = build_blog_url(
            blog_id=blog_id,
            domain=config.r2_domain_name,
            prefix=config.r2_prefix_name,
            with_index_html=with_index_html,
        )
        print(blog_url)

    def log(self, path: str) -> None:
        """
        Parse one blog ``.md`` and print each field's status / raw / value / error.

        The parser follows a collect-and-no-throw model, so every document returns
        a result, valid or not (unless the file itself cannot be read).
        """
        p = Path(path)
        try:
            content = p.read_text(encoding="utf-8")
        except (FileNotFoundError, OSError) as e:
            _print_json({"error": type(e).__name__, "message": str(e)})
            sys.exit(1)
        doc = parse_blog(content)
        _print_json(_blog_doc_to_json(doc))

    # ------- repair / update / generate -------

    def repair_blog_ids(
        self,
        dir_blogs: str | None = None,
        real_run: bool = False,
        verbose: bool = False,
        print_json: bool = True,
    ) -> None:
        """
        Scan every subgroup and blog README under ``blogs/`` and assign a
        ``blog_id`` where it is missing.

        - A VALID ``blog_id`` is never touched (it never changes for life).
        - MISSING ones get new IDs in bulk.
        - An INVALID or duplicate ``blog_id`` fails at once, before any file is
          written: restore it by hand.

        :param verbose: If True, print the checks / changes file by file.
        :param print_json: If True (the default), print the final result JSON to stdout.
        """
        try:
            report = _repair_blog_ids(
                dir_blogs=Path(dir_blogs) if dir_blogs else None,
                real_run=real_run,
                verbose=verbose,
            )
        except DuplicateBlogIdError as e:
            print(
                "🚨 Duplicate blog_id detected. Refusing to proceed.",
                file=sys.stderr,
            )
            print(str(e), file=sys.stderr)
            sys.exit(2)
        except InvalidBlogIdError as e:
            print(
                "🚨 Invalid blog_id detected. Refusing to proceed.",
                file=sys.stderr,
            )
            print(str(e), file=sys.stderr)
            sys.exit(2)
        except (FileNotFoundError, OSError) as e:
            _print_json({"error": type(e).__name__, "message": str(e)})
            sys.exit(1)

        if print_json:
            _print_json(
                {
                    "real_run": report.real_run,
                    "to_update": [
                        {
                            "path": u.path.absolute().as_uri(),
                            "level": u.level.value,
                            "blog_id": {"old": u.blog_id.old, "new": u.blog_id.new},
                        }
                        for u in report.to_update
                    ],
                    "summary": {
                        "in_scope": report.in_scope,
                        "blog_id_generated": report.blog_id_generated_count(),
                        "unreadable": [str(p) for p in report.unreadable],
                        "unchanged": report.in_scope - len(report.to_update),
                    },
                }
            )

    def update_subgroup(
        self,
        domain: str | None = None,
        prefix: str | None = None,
        dir_blogs: str | None = None,
        subgroups: str | list | tuple | None = None,
        real_run: bool = False,
        verbose: bool = False,
        print_json: bool = True,
    ) -> None:
        """
        Update the ``## 文章目录`` section of SubGroup README.md files in bulk.

        :param subgroups: Update only these SubGroups, by full name
            ``<group>/<subgroup>``; separate several with commas. Omit to update
            all. Example: ``--subgroups by-topic/sample-roadmap``.
        :param verbose: If True, print progress file by file.
        :param print_json: If True (the default), print the final result JSON to stdout.
        """
        config = _link_config(domain, prefix)
        report = update_all_subgroups(
            domain=config.r2_domain_name,
            prefix=config.r2_prefix_name,
            dir_blogs=Path(dir_blogs) if dir_blogs else None,
            subgroups=_normalize_str_list(subgroups),
            real_run=real_run,
            verbose=verbose,
        )
        if report.unmatched:
            print(
                "⚠️  no such subgroup: " + ", ".join(report.unmatched),
                file=sys.stderr,
            )
        for path in report.unreadable:
            print(
                f"⚠️  front matter is not valid YAML, skipped: {path}", file=sys.stderr
            )
        if print_json:
            _print_json(
                {
                    "real_run": report.real_run,
                    "updated": report.updated_count,
                    "unchanged": report.unchanged_count,
                    "unmatched": report.unmatched,
                    "unreadable": [str(p) for p in report.unreadable],
                    "items": [
                        {
                            "path": str(i.path),
                            "blog_count": i.blog_count,
                            "changed": i.changed,
                        }
                        for i in report.items
                    ],
                }
            )

    # ------- build -------

    def new_search_slug(self) -> None:
        """
        Print a new random slug for the private search page.

        Put it in ``mise.local.toml`` (git-ignored) as ``ULBLOG_SEARCH_SLUG``
        under ``[env]``, then rebuild and deploy. Rotating it (and running
        ``delete-orphans``) retires the old search page URL.
        """
        print(new_blog_id(length=SEARCH_SLUG_LENGTH))

    def build(
        self,
        domain: str | None = None,
        prefix: str | None = None,
        skip_invalid: bool = True,
        workers: int | None = None,
        real_run: bool = False,
        verbose: bool = False,
        print_json: bool = True,
    ) -> None:
        """
        Scan ``blogs/`` and render every valid blog into ``tmp/build/blogs/<blog_id>/``.

        With ``ULBLOG_SEARCH_SLUG`` set, a real run also writes the private
        search page ``tmp/build/blogs/<slug>/index.html`` (``search_entries`` in the
        JSON counts its pages; the slug is never printed).

        :param skip_invalid: True by default: blogs without a VALID blog_id are
            skipped silently.
        :param workers: Number of worker processes, ``os.cpu_count()`` by default.
            ``1`` forces serial execution.
        :param real_run: False by default, meaning dry-run. Only True actually
            cleans the output and renders.
        :param verbose: If True, print each file's scan / skip / render steps to
            stderr.
        :param print_json: If True (the default), print the final result JSON to stdout.
        """
        config = _link_config(domain, prefix)
        try:
            report = build_all_blogs(
                domain=config.r2_domain_name,
                prefix=config.r2_prefix_name,
                search_slug=config.search_slug,
                github_repo_url=config.github_repo_url,
                workers=workers,
                skip_invalid=skip_invalid,
                real_run=real_run,
                verbose=verbose,
            )
        except (FileNotFoundError, ValueError, OSError) as e:
            _print_json({"error": type(e).__name__, "message": str(e)})
            sys.exit(1)
        if print_json:
            _print_json(
                {
                    "real_run": real_run,
                    "built": [
                        {
                            "md_path": str(b.md_path),
                            "blog_id": b.blog_id,
                            "out_dir": str(b.out_dir),
                        }
                        for b in report.built
                    ],
                    "skipped": [
                        {"md_path": str(s.md_path), "reason": s.reason}
                        for s in report.skipped
                    ],
                    "link_updated": [str(p) for p in report.link_updated],
                    "llms_txt_updated": [str(p) for p in report.llms_txt_updated],
                    "drafts": [str(p) for p in report.drafts],
                    "search_entries": report.search_entries,
                }
            )

    # ------- publish / delete commands -------

    def publish(
        self,
        bucket: str | None = None,
        prefix: str | None = None,
        domain: str | None = None,
        dir_built: str | None = None,
        dir_blogs: str | None = None,
        real_run: bool = False,
        verbose: bool = False,
        print_json: bool = True,
        workers: int = DEFAULT_PUBLISH_WORKERS,
    ) -> None:
        """
        Sync ``tmp/build/blogs/`` up to the R2 bucket.

        Uploads only, never deletes; orphans are handled by ``delete-orphans``.
        Refuses (exit 2) when the build is stale: made from other sources, or
        with another domain or prefix (see :mod:`.build_manifest`). Local
        files are hashed, and changed ones uploaded, by a thread pool.

        :param domain: Public domain (to show full URLs in logs and the JSON report).
        :param verbose: If True, print one line per object to stderr.
        :param workers: Threads for hashing and uploading (16 by default).
        :param print_json: If True (the default), print the final result JSON to stdout.
        """
        config = _load_config(
            r2_bucket_name=bucket,
            r2_prefix_name=prefix,
            r2_domain_name=domain,
        )
        s3_client = _build_r2_s3_client(config)

        try:
            report = publish_all_blogs(
                s3_client=s3_client,
                bucket=config.r2_bucket_name,
                prefix=config.r2_prefix_name,
                domain=config.r2_domain_name,
                dir_built=Path(dir_built) if dir_built else None,
                real_run=real_run,
                verbose=verbose,
                dir_blogs=Path(dir_blogs) if dir_blogs else path_enum.dir_blogs,
                workers=workers,
                search_slug=config.search_slug,
            )
        except StaleBuildError as e:
            print("🚨 REFUSED TO PUBLISH", file=sys.stderr)
            print(str(e), file=sys.stderr)
            sys.exit(2)
        except ClientError as e:
            _exit_on_r2_error(e, config)
        except (FileNotFoundError, NotADirectoryError, ValueError, OSError) as e:
            _print_json({"error": type(e).__name__, "message": str(e)})
            sys.exit(1)

        if print_json:
            _print_json(
                {
                    "bucket": report.bucket,
                    "prefix": report.prefix,
                    "real_run": report.real_run,
                    "uploaded": [
                        {
                            "local_path": str(u.local_path),
                            "s3_key": u.s3_key,
                            "s3_url": u.s3_url,
                            "size": u.size,
                            "content_type": u.content_type,
                            "action": u.action,
                        }
                        for u in report.uploaded
                    ],
                    "skipped": [
                        {
                            "local_path": str(s.local_path),
                            "s3_key": s.s3_key,
                            "s3_url": s.s3_url,
                            "etag": s.etag,
                        }
                        for s in report.skipped
                    ],
                },
                search_slug=config.search_slug,
            )

    def delete_orphans(
        self,
        bucket: str | None = None,
        prefix: str | None = None,
        domain: str | None = None,
        dir_built: str | None = None,
        dir_blogs: str | None = None,
        real_run: bool = False,
        verbose: bool = False,
        print_json: bool = True,
    ) -> None:
        """
        Compare local ``tmp/build/blogs/`` with the R2 bucket prefix; list / delete orphans.

        Refuses (exit 2) when the build is missing or stale, when the last
        build skipped a page, or when an orphan's ``blog_id`` is still in a
        README that is not a draft.

        :param domain: Public domain (to show full URLs in logs).
        :param verbose: If True, print key by key.
        :param print_json: If True (the default), print the final result JSON to stdout.
        """
        config = _load_config(
            r2_bucket_name=bucket,
            r2_prefix_name=prefix,
            r2_domain_name=domain,
        )
        s3_client = _build_r2_s3_client(config)

        try:
            report = delete_r2_orphans(
                s3_client=s3_client,
                bucket=config.r2_bucket_name,
                prefix=config.r2_prefix_name,
                domain=config.r2_domain_name,
                dir_built=Path(dir_built) if dir_built else None,
                real_run=real_run,
                verbose=verbose,
                dir_blogs=Path(dir_blogs) if dir_blogs else path_enum.dir_blogs,
                search_slug=config.search_slug,
            )
        except (BuildArtifactsMissingError, StaleBuildError, UnsafeDeleteError) as e:
            print("🚨🚨🚨 REFUSED TO DELETE 🚨🚨🚨", file=sys.stderr)
            print(str(e), file=sys.stderr)
            sys.exit(2)
        except ClientError as e:
            _exit_on_r2_error(e, config)
        except (FileNotFoundError, NotADirectoryError, OSError) as e:
            _print_json({"error": type(e).__name__, "message": str(e)})
            sys.exit(1)

        if print_json:
            _print_json(
                {
                    "bucket": report.bucket,
                    "prefix": report.prefix,
                    "real_run": report.real_run,
                    "orphans": report.orphans,
                    "deleted": report.deleted,
                }
            )


def main():  # pragma: no cover
    """Console script entry point."""
    fire.Fire(Cli)
