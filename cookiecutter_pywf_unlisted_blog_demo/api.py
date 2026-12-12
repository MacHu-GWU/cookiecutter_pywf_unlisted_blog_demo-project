# -*- coding: utf-8 -*-

"""
Public API. Users import from here::

    from cookiecutter_pywf_unlisted_blog_demo.api import build_all_blogs
    import cookiecutter_pywf_unlisted_blog_demo.api as cookiecutter_pywf_unlisted_blog_demo
"""

from .constants import BLOG_ID_CHARSET
from .constants import BLOG_ID_LENGTH
from .constants import ALLOWED_PUBLIC_FILE_EXTS
from .constants import COPYABLE_SOURCE_EXTS
from .constants import PUBLIC_HTML_SUFFIX
from .constants import INDEX_PAGE_TOC_HEADING
from .constants import FRONTMATTER_DELIMITER
from .constants import TOC_ENTRY_FORMAT
from .constants import INDEX_HTML_FILENAME
from .constants import RAW_MD_FILENAME
from .constants import VENDOR_DIRNAME
from .constants import MERMAID_VERSION
from .constants import MERMAID_VENDOR_PATH
from .constants import AI_READER_BASE_URL
from .constants import LOCAL_LINK_MARKER
from .constants import MetadataKeyEnum
from .constants import EnvVarNameEnum
from .constants import LLMS_TXT_FILENAME
from .constants import LLMS_FULL_TXT_FILENAME
from .constants import LLMS_TXT_SKILL_NAME
from .constants import SEARCH_SLUG_LENGTH
from .constants import SEARCH_KIND_BLOG
from .constants import SEARCH_KIND_SUBGROUP
from .constants import ROBOTS_META_CONTENT
from .constants import REFERRER_META_CONTENT
from .constants import MANIFEST_SUFFIX
from .constants import README_FILENAME
from .constants import DEFAULT_SITE_TITLE
from .constants import DEFAULT_AUTHOR

from .config import ConfigError
from .config import Config

from .logger import logger

from .m11_models import FieldStatusEnum
from .m11_models import DocField
from .m11_models import Link
from .m11_models import BaseMetadata
from .m11_models import SubGroupMetadata
from .m11_models import BlogMetadata
from .m11_models import BaseProperty
from .m11_models import GroupProperty
from .m11_models import SubGroupProperty
from .m11_models import BlogProperty
from .m11_models import GroupDoc
from .m11_models import SubGroupDoc
from .m11_models import BlogDoc
from .m11_models import collect_doc_problems
from .m11_models import all_doc_field_valid
from .m11_models import PageKindEnum
from .m11_models import valid_field

from .m12_ids import new_blog_id
from .m12_ids import is_valid_blog_id
from .m12_ids import is_valid_search_slug
from .m12_ids import hash_search_slug
from .m12_ids import mask_search_slug
from .m12_ids import find_duplicates
from .m12_ids import INVALID_SEARCH_SLUG_MESSAGE

from .m13_urls import build_blog_url
from .m13_urls import build_blog_md_url
from .m13_urls import key_to_url
from .m13_urls import github_source_url

from .m14_files import is_valid_group_folder_name
from .m14_files import is_valid_blog_folder_name
from .m14_files import is_copyable_asset
from .m14_files import hash_file
from .m14_files import md5_of_bytes

from .m15_cli_args import resolve_group_path
from .m15_cli_args import resolve_subgroup_path
from .m15_cli_args import resolve_blog_path
from .m15_cli_args import normalize_str_list

from .m21_frontmatter import strip_frontmatter
from .m21_frontmatter import FRONTMATTER_SEARCH_LIMIT
from .m21_frontmatter import find_frontmatter_close

from .m22_local_link import format_local_link_line
from .m22_local_link import read_blog_id
from .m22_local_link import set_local_link
from .m22_local_link import strip_local_link

from .m23_parser import parse_group
from .m23_parser import parse_subgroup
from .m23_parser import parse_blog
from .m23_parser import frontmatter_error

from .m24_emitter import GroupRenderData
from .m24_emitter import SubGroupRenderData
from .m24_emitter import BlogRenderData
from .m24_emitter import emit_group
from .m24_emitter import emit_subgroup
from .m24_emitter import emit_blog

from .m25_rewrite import replace_subgroup_toc
from .m25_rewrite import replace_blog_id

from .m31_scanner import is_valid_group_dir
from .m31_scanner import is_valid_blog_dir
from .m31_scanner import Group
from .m31_scanner import ListGroupResult
from .m31_scanner import SubGroup
from .m31_scanner import ListSubGroupResultGroup
from .m31_scanner import ListSubGroupResult
from .m31_scanner import Blog
from .m31_scanner import ListBlogResultSubGroup
from .m31_scanner import ListBlogResultGroup
from .m31_scanner import ListBlogResult
from .m31_scanner import list_groups
from .m31_scanner import list_subgroups
from .m31_scanner import list_blogs
from .m31_scanner import iter_page_readmes

from .m41_check import collect_date_problems
from .m41_check import DocCheck
from .m41_check import check_groups
from .m41_check import check_subgroups
from .m41_check import check_blogs

from .m42_git_freshness import find_stale_updated_at

from .m51_ai_reader import build_deeplink
from .m51_ai_reader import build_blog_prompt
from .m51_ai_reader import build_subgroup_prompt
from .m51_ai_reader import build_blog_ai_reader_url
from .m51_ai_reader import build_subgroup_ai_reader_url

from .m52_toc import select_toc_blogs
from .m52_toc import build_toc_links
from .m52_toc import build_toc_articles

from .m53_page import PageSpec
from .m53_page import render_page_header_html
from .m53_page import render_share_text
from .m53_page import render_head_html
from .m53_page import make_page_spec

from .m54_renderer import render_markdown_to_html

from .m55_search_page import SearchEntry
from .m55_search_page import collect_search_entries
from .m55_search_page import render_search_page
from .m55_search_page import write_search_page

from .m56_llms_txt import default_dir_llms_txt
from .m56_llms_txt import render_llms_txt
from .m56_llms_txt import write_llms_txt

from .m61_build_manifest import BuildManifest
from .m61_build_manifest import StaleBuildError
from .m61_build_manifest import manifest_path
from .m61_build_manifest import fingerprint_sources
from .m61_build_manifest import write_build_manifest
from .m61_build_manifest import read_build_manifest
from .m61_build_manifest import check_build_is_fresh
from .m61_build_manifest import BuiltObject

from .m62_init import init_group
from .m62_init import init_subgroup
from .m62_init import init_blog

from .m63_repair import DocLevelEnum
from .m63_repair import FieldChange
from .m63_repair import DocUpdate
from .m63_repair import RepairReport
from .m63_repair import DuplicateBlogIdError
from .m63_repair import InvalidBlogIdError
from .m63_repair import repair_blog_ids

from .m64_update_subgroup import SubGroupUpdateItem
from .m64_update_subgroup import SubGroupUpdateReport
from .m64_update_subgroup import update_all_subgroups

from .m65_local_link_sync import sync_local_link

from .m66_build_worker import BuiltBlog
from .m66_build_worker import build_one_blog

from .m67_builder import SkippedBlog
from .m67_builder import BuildReport
from .m67_builder import build_all_blogs

from .m71_r2 import IMMUTABLE_CACHE_CONTROL
from .m71_r2 import guess_content_type
from .m71_r2 import list_remote_etags
from .m71_r2 import put_object_with_md5
from .m71_r2 import delete_keys

from .m72_publisher import PublishedObject
from .m72_publisher import SkippedObject
from .m72_publisher import PublishReport
from .m72_publisher import DeleteReport
from .m72_publisher import BuildArtifactsMissingError
from .m72_publisher import UnsafeDeleteError
from .m72_publisher import DEFAULT_PUBLISH_WORKERS
from .m72_publisher import publish_all_blogs
from .m72_publisher import delete_r2_orphans
