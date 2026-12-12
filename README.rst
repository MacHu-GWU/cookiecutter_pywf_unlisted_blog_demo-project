
.. image:: https://readthedocs.org/projects/cookiecutter-pywf-unlisted-blog-demo/badge/?version=latest
    :target: https://cookiecutter-pywf-unlisted-blog-demo.readthedocs.io/en/latest/
    :alt: Documentation Status

.. image:: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/actions/workflows/main.yml/badge.svg
    :target: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/actions?query=workflow:CI

.. image:: https://codecov.io/gh/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/branch/main/graph/badge.svg
    :target: https://codecov.io/gh/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project

.. image:: https://img.shields.io/pypi/v/cookiecutter-pywf-unlisted-blog-demo.svg
    :target: https://pypi.python.org/pypi/cookiecutter-pywf-unlisted-blog-demo

.. image:: https://img.shields.io/pypi/l/cookiecutter-pywf-unlisted-blog-demo.svg
    :target: https://pypi.python.org/pypi/cookiecutter-pywf-unlisted-blog-demo

.. image:: https://img.shields.io/pypi/pyversions/cookiecutter-pywf-unlisted-blog-demo.svg
    :target: https://pypi.python.org/pypi/cookiecutter-pywf-unlisted-blog-demo

.. image:: https://img.shields.io/badge/✍️_Release_History!--None.svg?style=social&logo=github
    :target: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/blob/main/release-history.rst

.. image:: https://img.shields.io/badge/⭐_Star_me_on_GitHub!--None.svg?style=social&logo=github
    :target: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project

------

.. image:: https://img.shields.io/badge/Link-API-blue.svg
    :target: https://cookiecutter-pywf-unlisted-blog-demo.readthedocs.io/en/latest/py-modindex.html

.. image:: https://img.shields.io/badge/Link-Install-blue.svg
    :target: `install`_

.. image:: https://img.shields.io/badge/Link-GitHub-blue.svg
    :target: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project

.. image:: https://img.shields.io/badge/Link-Submit_Issue-blue.svg
    :target: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/issues

.. image:: https://img.shields.io/badge/Link-Request_Feature-blue.svg
    :target: https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/issues

.. image:: https://img.shields.io/badge/Link-Download-blue.svg
    :target: https://pypi.org/pypi/cookiecutter-pywf-unlisted-blog-demo#files


Welcome to ``cookiecutter_pywf_unlisted_blog_demo`` Documentation
==============================================================================
.. image:: https://cookiecutter-pywf-unlisted-blog-demo.readthedocs.io/en/latest/_static/cookiecutter_pywf_unlisted_blog_demo-logo.png
    :target: https://cookiecutter-pywf-unlisted-blog-demo.readthedocs.io/en/latest/

Publish a set of markdown blogs as static pages to a public Cloudflare R2 bucket, so that anyone with the link to one post can open it without logging in, but one link never leads to the other posts.

- Content is organized as group / subgroup / blog. Only a subgroup gets a shareable table-of-contents page, and it lists only its own posts.
- Every page lives under an unguessable 16-character ``blog_id`` (about 93 bits). There is no home page, archive, sitemap or RSS, and every page is ``noindex``.
- Metadata lives in YAML front matter. Every page gets a generated header with copy-link buttons and a 📖🤖 AI 伴读 link that hands a ready-made prompt to Claude, ChatGPT or Gemini; a series page asks the chatbot to guide the reader through the whole series. The raw markdown is published next to each page as ``index.md`` for AI readers.
- One ``ulblog`` CLI and a set of ``mise`` tasks cover the whole pipeline: assign IDs, regenerate tables of contents, build HTML, upload to R2, clean up orphans. Every command that changes something is a dry-run unless you ask for ``-real-run``.

Start with ``mise run inst``, then ``mise run ulblog-build-real-run``, and open ``tmp/build/blogs/<blog_id>/index.html``.


.. _install:

Install
------------------------------------------------------------------------------

``cookiecutter_pywf_unlisted_blog_demo`` is released on PyPI, so all you need is to:

.. code-block:: console

    $ pip install cookiecutter-pywf-unlisted-blog-demo

To upgrade to latest version:

.. code-block:: console

    $ pip install --upgrade cookiecutter-pywf-unlisted-blog-demo


.. _use-with-ai-coding-agents:

Use with AI Coding Agents
------------------------------------------------------------------------------

This repo ships an `Agent Skill <https://code.claude.com/docs/en/skills>`_ that documents the public API of ``cookiecutter_pywf_unlisted_blog_demo``, so an AI coding agent such as Claude Code can use the library without reading its source. It lives in `.claude/skills/pypi-cookiecutter_pywf_unlisted_blog_demo <https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project/tree/main/.claude/skills/pypi-cookiecutter_pywf_unlisted_blog_demo>`_. To use it in your project, copy it into your project's ``.claude/skills/`` folder. Run this from your project's root:

.. code-block:: console

    $ git clone --depth 1 https://github.com/MacHu-GWU/cookiecutter_pywf_unlisted_blog_demo-project.git /tmp/cookiecutter_pywf_unlisted_blog_demo-project
    $ mkdir -p .claude/skills
    $ cp -R /tmp/cookiecutter_pywf_unlisted_blog_demo-project/.claude/skills/pypi-cookiecutter_pywf_unlisted_blog_demo .claude/skills/
