# -*- coding: utf-8 -*-

"""
统计 blogs/ 下的博文数量.

打印三类指标:

1. 独立博文总数 (所有 Group / SubGroup 下 Blog 的总和)
2. 每个 Group 下有多少篇博文
3. 每个 Group 下有多少个 SubGroup, 以及 SubGroup 总数
"""

from cookiecutter_pywf_unlisted_blog_demo import api


def main() -> None:
    result = api.list_blogs(valid_only=False)

    total_blogs = 0
    total_subgroups = 0
    rows: list[tuple[str, int, int]] = []  # (group_name, n_subgroups, n_blogs)

    for group in result.groups:
        n_subgroups = len(group.subgroups)
        n_blogs = sum(len(sg.blogs) for sg in group.subgroups)
        rows.append((group.group.group_folder_name, n_subgroups, n_blogs))
        total_subgroups += n_subgroups
        total_blogs += n_blogs

    name_width = max(len(name) for name, _, _ in rows)

    print(f"独立博文总数: {total_blogs}")
    print(f"SubGroup 总数: {total_subgroups}")
    print(f"Group 数: {len(rows)}")
    print()
    print(f"{'Group':<{name_width}}  SubGroup 数  博文数")
    for name, n_subgroups, n_blogs in sorted(rows, key=lambda row: row[0]):
        print(f"{name:<{name_width}}  {n_subgroups:>9}  {n_blogs:>6}")


if __name__ == "__main__":
    main()
