========
AntNest
========

.. image:: https://img.shields.io/pypi/v/ant_nest.svg
   :target: https://pypi.org/project/ant_nest/

.. image:: https://img.shields.io/pypi/pyversions/ant_nest.svg
   :target: https://pypi.org/project/ant_nest/

.. image:: https://github.com/strongbugman/ant_nest/actions/workflows/test-and-release.yml/badge.svg
   :target: https://github.com/strongbugman/ant_nest/actions/workflows/test-and-release.yml

.. image:: https://codecov.io/gh/strongbugman/ant_nest/branch/master/graph/badge.svg
   :target: https://codecov.io/gh/strongbugman/ant_nest

AntNest is a small web crawler framework for Python 3.10+, built on asyncio and
`httpx <https://www.python-httpx.org/>`_.

* **HTTP client**: an ``httpx.AsyncClient`` with shared settings and optional retries
* **Pipelines**: filter or change requests, responses and items, with sync or async code
* **Extractors**: declare how each item field is extracted, with any parser you like
* **Task pool**: run many coroutines with a concurrency limit and a timeout
* **Command line**: create a project, list and run crawlers, or open a URL in IPython

.. contents:: Contents
   :local:
   :depth: 1

Install
=======

.. code-block:: bash

    pip install ant_nest

AntNest does not include an HTML parser. The examples below use ``lxml``:

.. code-block:: bash

    pip install lxml

Quick start
===========

1. Create a project:

.. code-block:: bash

    ant_nest -p demo
    cd demo

It contains ``settings.py`` and an empty ``ants`` directory for your crawlers.

2. Create ``ants/quotes.py``. A crawler is a subclass of ``Ant``, and ``run`` is its
   entry point:

.. code-block:: python

    from lxml import html

    from ant_nest.ant import Ant
    from ant_nest.items import NestExtractor
    from ant_nest.pipelines import ItemJsonDumpPipeline


    class QuoteAnt(Ant):
        # save all items to "dict.json" when the crawler closes
        item_pipelines = [ItemJsonDumpPipeline(to_dict=dict)]

        def __init__(self):
            super().__init__()
            # one item for each quote in the page
            self.extractor = NestExtractor(
                dict, lambda res: html.fromstring(res.text).xpath('//div[@class="quote"]')
            )
            self.extractor.add_extractor(
                "text", lambda node: node.xpath('./span[@class="text"]/text()')[0]
            )
            self.extractor.add_extractor(
                "author", lambda node: node.xpath('.//small[@class="author"]/text()')[0]
            )

        async def crawl(self, page):
            response = await self.request(f"https://quotes.toscrape.com/page/{page}/")
            for item in self.extractor.extract_items(response):
                await self.collect(item)  # send the item through item_pipelines

        async def run(self):
            for page in range(1, 4):
                self.pool.spawn(self.crawl(page))  # crawl pages concurrently

3. Run it from the project directory:

.. code-block:: console

    $ ant_nest -l
    ants.quotes.QuoteAnt
    $ ANT_ENV=production ant_nest -a ants.quotes.QuoteAnt
    INFO:QuoteAnt:Opening
    INFO:httpx:HTTP Request: GET https://quotes.toscrape.com/page/3/ "HTTP/1.1 200 OK"
    ...
    WARNING:Reporter:Get 3 Request in total
    WARNING:Reporter:Drop 0 Request in total
    WARNING:Reporter:Get 3 Response in total
    WARNING:Reporter:Drop 0 Response in total
    WARNING:Reporter:Get 30 dict in total
    WARNING:Reporter:Drop 0 dict in total
    INFO:QuoteAnt:Closed
    INFO:QuoteAnt:Run QuoteAnt in 0.947391 seconds

``ANT_ENV=production`` turns off the debug log. The items are now in ``dict.json``.

See `examples <https://github.com/strongbugman/ant_nest/tree/master/examples>`_ for
crawlers which follow links on GitHub.

Command line
============

Run ``-l`` and ``-a`` in the directory which contains ``settings.py``.

=========================  ==========================================================
Command                    Description
=========================  ==========================================================
``ant_nest -p <name>``     Create a project
``ant_nest -l``            List the crawlers found in ``ANT_PACKAGES``
``ant_nest -a <names>``    Run crawlers. Join names with ``+``, or use a wildcard: ``"*"``
``ant_nest -u <url>``      Request a URL, then open IPython with ``res`` and ``cli_ant``
``ant_nest -v``            Show the version
=========================  ==========================================================

Press Ctrl-C once to refuse new tasks and wait for the accepted ones. Press it again to
cancel them.

Settings
========

``ant_nest -p`` creates a ``settings.py`` with these settings:

====================  ===============================================================
Name                  Description
====================  ===============================================================
``ANT_PACKAGES``      Modules or packages which contain your crawlers
``ANT_ENV``           Read from the environment, ``development`` by default. Any value
                      other than ``development`` or ``testing`` turns off the debug log
                      and hides the errors of dropped objects
``HTTPX_CONFIG``      Arguments of ``httpx.AsyncClient``, such as ``timeout``,
                      ``proxy``, ``headers`` and ``limits``
``POOL_CONFIG``       ``limit``: number of concurrent tasks. ``timeout``: seconds
                      before a task is cancelled
``REPORTER``          ``slot``: seconds between two progress reports
``HTTP_RETRIES``      Number of retries after a failed request, ``0`` by default. Only
                      exceptions are retried, a response with status 500 is not
``HTTP_RETRY_DELAY``  Seconds between two retries
====================  ===============================================================

Pipelines
=========

Set ``request_pipelines``, ``response_pipelines`` or ``item_pipelines`` on your crawler.
Each object goes through the list in order. ``process`` returns the object for the next
pipeline, or raises ``Dropped`` to discard it:

.. code-block:: python

    from ant_nest.exceptions import Dropped
    from ant_nest.pipelines import Pipeline


    class ShortTextFilterPipeline(Pipeline):
        def process(self, obj):  # "async def" works too
            if len(obj["text"]) < 50:
                raise Dropped("Text is too short")
            return obj

``Dropped`` is also raised from ``self.request()`` or ``self.collect()``, so it ends the
current task unless you catch it.

Override ``on_spider_open`` and ``on_spider_close`` to prepare and release resources.

Built-in pipelines, all in ``ant_nest.pipelines``:

==========================================  =========================================
Name                                        Description
==========================================  =========================================
``RequestDuplicateFilterPipeline``          Drop requests with the same method, URL
                                            and body. File uploads are never dropped
``RequestUserAgentPipeline``                Set a fixed user agent
``RequestRandomUserAgentPipeline``          Set a random user agent
``RequestRandomComputerUserAgentPipeline``  Set a random desktop user agent
``RequestRandomMobileUserAgentPipeline``    Set a random mobile user agent
``ResponseFilterErrorPipeline``             Drop responses with status 400 or above
``ItemPrintPipeline``                       Print items
``ItemFieldReplacePipeline``                Remove characters from string fields
``ItemJsonDumpPipeline``                    Save items to ``<class name>.json`` when
                                            the crawler closes
``ItemBaseFileDumpPipeline``                Base class with a ``dump`` method to
                                            write files
==========================================  =========================================

Items and extractors
====================

An item can be a dict or an instance of any class which can be created without
arguments, such as a dataclass with default values.

* ``Extractor`` creates one item from a response.
* ``NestExtractor`` creates one item for each node returned by its root function.

Each field has a function which returns its value, so you can use XPath, regular
expressions, JSON or anything else:

.. code-block:: python

    import dataclasses
    import re

    from ant_nest.items import Extractor


    @dataclasses.dataclass
    class Page:
        title: str = ""
        url: str = ""


    extractor = Extractor(Page)
    extractor.add_extractor(
        "title", lambda res: re.findall(r"<title>(.*?)</title>", res.text)[0]
    )
    extractor.add_extractor("url", lambda res: str(res.url))
    # in a crawler: page = extractor.extract(response)

Concurrency and errors
======================

``self.pool.spawn(coroutine)`` runs a task in the background. An exception in a task is
logged and does not stop the other tasks. An exception in ``run`` is logged too, then the
crawler closes.

A task can spawn more tasks, for example to crawl the next page. The crawler closes after
``run`` returns and all tasks are done:

.. code-block:: python

    async def run(self):
        self.pool.spawn(self.crawl(1))  # "crawl" spawns a task for the next page

In 1.1.0 and earlier, add ``await self.pool.wait_done()`` at the end of ``run``, otherwise
``spawn`` raises ``RuntimeError`` in tasks after ``run`` returns.

If a crawler uses too much memory, lower ``limit`` in ``POOL_CONFIG``.

Upgrade to 1.1
==============

* Python 3.10+, httpx 0.26+ and oxalis 0.6+ are required
* Remove ``proxies`` from ``HTTPX_CONFIG`` in your settings.py, use ``proxy`` or ``mounts`` instead
* Remove ``asyncio.get_event_loop().set_debug(True)`` from your settings.py, it fails on Python 3.14
* Add ``ExceptionFilter`` to log handlers, not to the root logger
* ``Ant.request`` uses ``HTTPX_CONFIG["auth"]`` by default now, pass ``auth=None`` to disable it
* ``RequestDuplicateFilterPipeline`` compares method, url and body now, not only url

Development
===========

Install `uv <https://docs.astral.sh/uv/>`_ first.

.. code-block:: bash

    make test      # lint, type check and unit tests
    make format    # fix lint errors and format the code
    make test-all  # run the tests on all supported Python versions

Recommended Service
===================

.. note::

   This section contains an **affiliate link**. Signing up through it may earn
   ant_nest a commission at no extra cost to you, which helps support the
   project's maintenance.

If you need to scrape JavaScript-heavy sites or keep running into blocks,
`ScrapingAnt <https://scrapingant.com/?ref=nzvkzmy>`_
is worth a look. It handles headless-browser rendering, proxy rotation, and
CAPTCHA avoidance behind a single API call, and works cleanly under the async
HTTP clients that ``ant_nest`` is built around — so you can focus on parsing
instead of fighting anti-bot measures.

For low-volume scraping of static pages, plain ``ant_nest`` is already enough;
ScrapingAnt mainly earns its keep when rendering and proxies become a hassle.

License
=======

GNU Lesser General Public License, version 3 or any later version
(``LGPL-3.0-or-later``), see `LICENSE <https://github.com/strongbugman/ant_nest/blob/master/LICENSE>`_.
