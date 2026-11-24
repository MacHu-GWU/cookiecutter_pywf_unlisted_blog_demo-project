# -*- coding: utf-8 -*-

if __name__ == "__main__":
    from cookiecutter_pywf_unlisted_blog_demo.tests import run_cov_test

    run_cov_test(
        __file__,
        "cookiecutter_pywf_unlisted_blog_demo.example_package_1",
        is_folder=True,
        preview=False,
    )
