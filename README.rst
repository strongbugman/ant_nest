========
AntNest
========

.. image:: https://img.shields.io/pypi/v/ant_nest.svg
   :target: https://pypi.python.org/pypi/ant_nest

.. image:: https://github.com/strongbugman/ant_nest/actions/workflows/test-and-release.yml/badge.svg
   :target: https://github.com/strongbugman/ant_nest/actions/workflows/test-and-release.yml

.. image:: https://codecov.io/gh/strongbugman/ant_nest/branch/master/graph/badge.svg
  :target: https://codecov.io/gh/strongbugman/ant_nest

Overview
========

AntNest is a simple, clear and fast Web Crawler framework build on python3.10+, powered by asyncio.
It has only 600+ lines core code now(thanks powerful lib like httpx, tenacity and other else).

Features
========

* Useful http client out of box
* Easy pipelines, in async or not
* Easy item extractor, define data detail(by xpath, jpath or regex) and extract from html, json or strings.
* Easy async work flow, build in async task pool

Install
=======
::

    pip install ant_nest

Usage
=====

Create one demo project::

    >>> ant_nest -p examples

Then we get a project::

    drwxr-xr-x   5 bruce  staff  160 Jun 30 18:24 ants
    -rw-r--r--   1 bruce  staff  208 Jun 26 22:59 settings.py

Presume we want to get hot repos from github, let`s create "examples/ants/example2.py"::

    import re

    from lxml import html

    from ant_nest.ant import Ant
    from ant_nest.items import Extractor
    from ant_nest.pipelines import ItemFieldReplacePipeline


    class GithubAnt(Ant):
        """Crawl trending repositories from github"""

        item_pipelines = [
            ItemFieldReplacePipeline(
                ("meta_content",), excess_chars=("\r", "\n", "\t", "  ")
            )
        ]

        def __init__(self):
            super().__init__()
            self.item_extractor = Extractor(dict)
            # extract by xpath
            self.item_extractor.add_extractor(
                "title",
                lambda x: html.fromstring(x.text).xpath(
                    '//meta[@name="octolytics-dimension-repository_nwo"]/@content'
                )[0],
            )
            self.item_extractor.add_extractor(
                "meta_content",
                lambda x: html.fromstring(x.text).xpath(
                    '//meta[@property="og:description"]/@content'
                )[0],
            )
            # extract by regex
            self.item_extractor.add_extractor(
                "star", lambda x: re.findall(r'"stargazerCount":(\d+)', x.text)[0]
            )
            self.item_extractor.add_extractor(
                "fork", lambda x: re.findall(r'"forksCount":(\d+)', x.text)[0]
            )
            self.item_extractor.add_extractor("origin_url", lambda x: str(x.url))

        async def crawl_repo(self, url):
            """Crawl information from one repo"""
            response = await self.request(url)
            # extract item from response
            item = self.item_extractor.extract(response)

            await self.collect(item)  # let item go through pipelines(be cleaned)
            self.logger.info("*" * 70 + "I got one hot repo!\n" + str(item))

        async def run(self):
            """App entrance, our play ground"""
            response = await self.request("https://github.com/explore")
            urls = html.fromstring(response.text).xpath(
                '//article//h3/a[contains(@class, "text-bold")]/@href'
            )
            for url in set(urls):
                # crawl many repos with our coroutines pool
                self.pool.spawn(self.crawl_repo(response.url.join(url)))
            self.logger.info("Waiting...")


Then we can list all ants we defined (in "examples") ::

    >>> ant_nest -l
    ants.example1.GithubAnt
    ants.example2.GithubAnt

Run it! (without debug log)::

    >>> ant_nest -a ants.example2.GithubAnt
    INFO:GithubAnt:Opening
    INFO:GithubAnt:Waiting...
    INFO:GithubAnt:**********************************************************************I got one hot repo!
    {'title': 'google/GNM', 'meta_content': 'An open ecosystem of parametric human models and perception stacks, starting with GNM Head. - google/GNM', 'star': '7450', 'fork': '652', 'origin_url': 'https://github.com/google/GNM'}
    ...
    WARNING:Reporter:Get 18 Request in total
    WARNING:Reporter:Drop 0 Request in total
    WARNING:Reporter:Get 18 Response in total
    WARNING:Reporter:Drop 0 Response in total
    WARNING:Reporter:Get 17 dict in total
    WARNING:Reporter:Drop 0 dict in total
    INFO:GithubAnt:Closed
    INFO:GithubAnt:Run GithubAnt in 0.528115 seconds


Upgrade to 1.1
==============

* Python 3.10+, httpx 0.26+ and oxalis 0.6+ are required
* Remove ``proxies`` from ``HTTPX_CONFIG`` in your settings.py, use ``proxy`` or ``mounts`` instead
* Remove ``asyncio.get_event_loop().set_debug(True)`` from your settings.py, it fails on Python 3.14
* Add ``ExceptionFilter`` to log handlers, not to the root logger
* ``Ant.request`` uses ``HTTPX_CONFIG["auth"]`` by default now, pass ``auth=None`` to disable it
* ``RequestDuplicateFilterPipeline`` compares method, url and body now, not only url

About Item
==========

We use dict to store one item in examples, actually it support many way:
dict, normal class, atrrs's class, data class and ORM class, it depend on your need and choice.

Examples
========

You can get some example in "./examples"

Defect
======

* Complex exception handle

one coroutine's exception will break await chain especially in a loop, unless we handle it by hand. eg::

    for url in self.urls:
        try:
            await self.crawl(url)
        except Exception:  # may raise many exception in a await chain
            pass

but we can use the coroutines pool, eg::

    for url in self.urls:
        # exception in "self.crawl(url)" will be logged and will not break the loop
        self.pool.spawn(self.crawl(url))

* High memory usage

It`s a "feature" that asyncio eat large memory especially with high concurrent IO, we can set a
concurrent limit("limit" of "POOL_CONFIG" or "limits" of "HTTPX_CONFIG" in settings.py) simply, but it`s complex to get the balance between performance and limit.


Coding style
============

Lint and format by "Ruff", typing check by "MyPy", see Makefile for more detail.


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
 


Todo
====

[*] Log system
[*] Nest item extractor
[ ] Docs
