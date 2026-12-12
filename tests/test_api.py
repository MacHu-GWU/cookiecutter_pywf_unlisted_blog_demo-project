# -*- coding: utf-8 -*-

from cookiecutter_pywf_unlisted_blog_demo import api

import ast
import re
from pathlib import Path


def test():
    _ = api
    _ = api.README_FILENAME
    _ = api.DEFAULT_SITE_TITLE
    _ = api.DEFAULT_AUTHOR
    _ = api.valid_field
    _ = api.find_duplicates
    _ = api.INVALID_SEARCH_SLUG_MESSAGE
    _ = api.key_to_url
    _ = api.github_source_url
    _ = api.md5_of_bytes
    _ = api.normalize_str_list
    _ = api.FRONTMATTER_SEARCH_LIMIT
    _ = api.find_frontmatter_close
    _ = api.replace_subgroup_toc
    _ = api.replace_blog_id
    _ = api.iter_page_readmes
    _ = api.DocCheck
    _ = api.check_groups
    _ = api.check_subgroups
    _ = api.check_blogs
    _ = api.build_toc_articles
    _ = api.make_page_spec
    _ = api.IMMUTABLE_CACHE_CONTROL
    _ = api.guess_content_type
    _ = api.list_remote_etags
    _ = api.put_object_with_md5
    _ = api.delete_keys
    _ = api.BLOG_ID_CHARSET
    _ = api.BLOG_ID_LENGTH
    _ = api.ALLOWED_PUBLIC_FILE_EXTS
    _ = api.COPYABLE_SOURCE_EXTS
    _ = api.PUBLIC_HTML_SUFFIX
    _ = api.INDEX_PAGE_TOC_HEADING
    _ = api.FRONTMATTER_DELIMITER
    _ = api.TOC_ENTRY_FORMAT
    _ = api.INDEX_HTML_FILENAME
    _ = api.RAW_MD_FILENAME
    _ = api.VENDOR_DIRNAME
    _ = api.MERMAID_VERSION
    _ = api.MERMAID_VENDOR_PATH
    _ = api.AI_READER_BASE_URL
    _ = api.LOCAL_LINK_MARKER
    _ = api.MetadataKeyEnum
    _ = api.EnvVarNameEnum
    _ = api.logger
    _ = api.FieldStatusEnum
    _ = api.DocField
    _ = api.Link
    _ = api.BaseMetadata
    _ = api.SubGroupMetadata
    _ = api.BlogMetadata
    _ = api.BaseProperty
    _ = api.GroupProperty
    _ = api.SubGroupProperty
    _ = api.BlogProperty
    _ = api.GroupDoc
    _ = api.SubGroupDoc
    _ = api.BlogDoc
    _ = api.new_blog_id
    _ = api.is_valid_blog_id
    _ = api.build_blog_url
    _ = api.build_blog_md_url
    _ = api.GroupRenderData
    _ = api.SubGroupRenderData
    _ = api.BlogRenderData
    _ = api.emit_group
    _ = api.emit_subgroup
    _ = api.emit_blog
    _ = api.parse_group
    _ = api.parse_subgroup
    _ = api.parse_blog
    _ = api.frontmatter_error
    _ = api.collect_doc_problems
    _ = api.is_valid_group_folder_name
    _ = api.is_valid_group_dir
    _ = api.is_valid_blog_folder_name
    _ = api.is_valid_blog_dir
    _ = api.all_doc_field_valid
    _ = api.Group
    _ = api.ListGroupResult
    _ = api.SubGroup
    _ = api.ListSubGroupResultGroup
    _ = api.ListSubGroupResult
    _ = api.Blog
    _ = api.ListBlogResultSubGroup
    _ = api.ListBlogResultGroup
    _ = api.ListBlogResult
    _ = api.list_groups
    _ = api.list_subgroups
    _ = api.list_blogs
    _ = api.ConfigError
    _ = api.Config
    _ = api.resolve_group_path
    _ = api.resolve_subgroup_path
    _ = api.resolve_blog_path
    _ = api.init_group
    _ = api.init_subgroup
    _ = api.init_blog
    _ = api.DocLevelEnum
    _ = api.FieldChange
    _ = api.DocUpdate
    _ = api.RepairReport
    _ = api.DuplicateBlogIdError
    _ = api.InvalidBlogIdError
    _ = api.repair_blog_ids
    _ = api.SubGroupUpdateItem
    _ = api.SubGroupUpdateReport
    _ = api.select_toc_blogs
    _ = api.build_toc_links
    _ = api.update_all_subgroups
    _ = api.build_deeplink
    _ = api.build_blog_prompt
    _ = api.build_subgroup_prompt
    _ = api.build_blog_ai_reader_url
    _ = api.build_subgroup_ai_reader_url
    _ = api.PageKindEnum
    _ = api.PageSpec
    _ = api.render_page_header_html
    _ = api.render_share_text
    _ = api.render_head_html
    _ = api.format_local_link_line
    _ = api.read_blog_id
    _ = api.set_local_link
    _ = api.strip_local_link
    _ = api.sync_local_link
    _ = api.LLMS_TXT_FILENAME
    _ = api.LLMS_FULL_TXT_FILENAME
    _ = api.LLMS_TXT_SKILL_NAME
    _ = api.default_dir_llms_txt
    _ = api.render_llms_txt
    _ = api.write_llms_txt
    _ = api.ROBOTS_META_CONTENT
    _ = api.REFERRER_META_CONTENT
    _ = api.strip_frontmatter
    _ = api.render_markdown_to_html
    _ = api.is_copyable_asset
    _ = api.BuiltBlog
    _ = api.SkippedBlog
    _ = api.MANIFEST_SUFFIX
    _ = api.BuildManifest
    _ = api.StaleBuildError
    _ = api.manifest_path
    _ = api.fingerprint_sources
    _ = api.write_build_manifest
    _ = api.read_build_manifest
    _ = api.check_build_is_fresh
    _ = api.collect_date_problems
    _ = api.find_stale_updated_at
    _ = api.BuildReport
    _ = api.build_one_blog
    _ = api.build_all_blogs
    _ = api.PublishedObject
    _ = api.SkippedObject
    _ = api.PublishReport
    _ = api.DeleteReport
    _ = api.BuildArtifactsMissingError
    _ = api.UnsafeDeleteError
    _ = api.DEFAULT_PUBLISH_WORKERS
    _ = api.hash_search_slug
    _ = api.BuiltObject
    _ = api.hash_file
    _ = api.mask_search_slug
    _ = api.SEARCH_SLUG_LENGTH
    _ = api.SEARCH_KIND_BLOG
    _ = api.SEARCH_KIND_SUBGROUP
    _ = api.SearchEntry
    _ = api.is_valid_search_slug
    _ = api.collect_search_entries
    _ = api.render_search_page
    _ = api.write_search_page
    _ = api.publish_all_blogs
    _ = api.delete_r2_orphans


def test_module_layering():
    """
    Each numbered module ``mXY_*`` imports only lower-numbered modules and the
    infrastructure modules (constants, paths, logger); only cli and api read
    config. The file order is the dependency order.
    """
    pkg = Path(api.__file__).parent
    numbered = re.compile(r"m(\d\d)_")
    allowed_infra = {"constants", "paths", "logger"}
    numbers = []
    for path in sorted(pkg.glob("*.py")):
        me = numbered.match(path.stem)
        if me is None:
            continue
        numbers.append(me.group(1))
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.ImportFrom) and node.level == 1):
                continue
            dep = node.module or ""
            m = numbered.match(dep)
            if m is None:
                assert dep in allowed_infra, (path.stem, dep)
            else:
                assert m.group(1) < me.group(1), (path.stem, dep)
    assert len(numbers) == len(set(numbers))


if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.api",
        preview=False,
    )
