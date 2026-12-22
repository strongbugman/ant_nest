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
